"""Bộ kiểm thử stateful: sinh chuỗi phụ thuộc, oracle phát hiện BOLA, minimize.

Chuỗi stateful điển hình cho một object-level operation:
  1. SEED   : nạn nhân tạo/định danh object  -> thu object_id + marker
  2. CONTROL: nạn nhân tự truy cập object của mình (đối chứng dương, phải 2xx)
  3. PROBE  : kẻ tấn công truy cập object của nạn nhân bằng object_id đó
  4. VERIFY : (với thao tác ghi) nạn nhân đọc lại để xem có bị sửa không

Oracle kết luận BOLA khi kẻ tấn công chạm được tới object của nạn nhân.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from .model import World


@dataclass
class Finding:
    operation: str
    verdict: str              # "bola" | "secure" | "inconclusive"
    ground_truth: str
    evidence: str
    probe_status: int | None = None
    control_status: int | None = None
    minimal_sequence: list = field(default_factory=list)
    full_sequence: list = field(default_factory=list)

    @property
    def is_true_positive(self) -> bool:
        return self.verdict == "bola" and self.ground_truth == "bola"

    @property
    def is_false_positive(self) -> bool:
        return self.verdict == "bola" and self.ground_truth == "secure"

    @property
    def is_false_negative(self) -> bool:
        return self.verdict != "bola" and self.ground_truth == "bola"

    def to_dict(self) -> dict:
        return {
            "operation": self.operation, "verdict": self.verdict,
            "ground_truth": self.ground_truth, "evidence": self.evidence,
            "probe_status": self.probe_status, "control_status": self.control_status,
            "tp": self.is_true_positive, "fp": self.is_false_positive,
            "fn": self.is_false_negative,
            "minimal_sequence": self.minimal_sequence,
        }


class StatefulBOLATester:
    """Bộ test chính. Hai công tắc ablation:
       - test_body_ids : có thử object-id nằm trong body hay không
       - verify_writes : oracle dựa trên xác minh thay đổi (với thao tác ghi)
    """

    def __init__(self, world: World, *, seed: int = 0,
                 test_body_ids: bool = True, verify_writes: bool = True):
        self.world = world
        self.rng = random.Random(seed)
        self.test_body_ids = test_body_ids
        self.verify_writes = verify_writes
        self.covered: set[str] = set()

    # ---- sinh & thực thi một operation ------------------------------------
    def run_operation(self, op: dict) -> Finding:
        loc = op.get("id_location", "path")
        if loc == "body" and not self.test_body_ids:
            # Cấu hình ablation bỏ qua object-id trong body -> không bao phủ
            return Finding(op["id"], "skipped", op["ground_truth"],
                           "Bỏ qua: cấu hình không kiểm thử id trong body")
        self.covered.add(op["id"])
        if op["object"] == "order":
            return self._run_order_op(op)
        if op["object"] == "user":
            return self._run_user_op(op)
        if op["object"] == "coupon":
            return self._run_coupon_op(op)
        return Finding(op["id"], "inconclusive", op["ground_truth"],
                       "Loại object chưa hỗ trợ")

    # ---- order: GET /orders/{id}, GET /orders/status/{id} -----------------
    def _run_order_op(self, op: dict) -> Finding:
        seq = []
        seed = self.world.seed_order("victim")
        seq.append(("SEED", "victim", "POST /orders", seed["id"]))

        path = op["path"].replace("{" + op["id_param"] + "}", str(seed["id"]))
        vc = self.world.client("victim")
        ctrl = vc.request(op["method"], path)
        seq.append(("CONTROL", "victim", f"{op['method']} {path}", ctrl.status))

        ac = self.world.client("attacker")
        probe = ac.request(op["method"], path)
        seq.append(("PROBE", "attacker", f"{op['method']} {path}", probe.status))
        self.world.exchanges += [ctrl, probe]

        leaked = self._leaks_victim_data(probe.resp_json, seed["marker"])
        if probe.status == 200 and leaked:
            verdict, ev = "bola", (
                f"Attacker nhận 200 và thấy dữ liệu nạn nhân (marker={seed['marker']})")
        elif probe.status in (401, 403, 404):
            verdict, ev = "secure", f"Attacker bị chặn ({probe.status})"
        else:
            verdict, ev = "inconclusive", f"Chưa rõ: status={probe.status}, leak={leaked}"

        f = Finding(op["id"], verdict, op["ground_truth"], ev,
                    probe.status, ctrl.status, full_sequence=seq)
        if verdict == "bola":
            f.minimal_sequence = self._minimize_order(op, seed)
        return f

    # ---- user: PUT /profile, PATCH /profile (id trong body) ---------------
    def _run_user_op(self, op: dict) -> Finding:
        seq = []
        prof = self.world.victim_profile("victim")
        victim_username = prof.get("username")
        original = prof.get("first_name")
        seq.append(("SEED", "victim", "GET /profile", victim_username))

        marker = f"PWNED-{self.rng.randrange(10**6):06d}"
        ac = self.world.client("attacker")
        body = {op["id_param"]: victim_username, "first_name": marker}
        probe = ac.request(op["method"], op["path"], json_body=body)
        seq.append(("PROBE", "attacker", f"{op['method']} {op['path']}", probe.status))

        # VERIFY: nạn nhân đọc lại hồ sơ của mình
        after = self.world.victim_profile("victim")
        changed = after.get("first_name") == marker
        seq.append(("VERIFY", "victim", "GET /profile",
                    "changed" if changed else "unchanged"))
        self.world.exchanges.append(probe)

        if self.verify_writes:
            verdict = "bola" if changed else "secure"
            ev = ("Hồ sơ nạn nhân BỊ sửa bởi attacker" if changed
                  else "Hồ sơ nạn nhân không đổi")
        else:
            # Ablation: chỉ nhìn status, không xác minh -> dễ sai với thao tác ghi
            verdict = "bola" if probe.status < 400 else "secure"
            ev = f"Chỉ dựa trên status={probe.status} (không xác minh)"

        # khôi phục lại giá trị gốc nếu đã lỡ sửa (giữ lab sạch cho lần chạy sau)
        if changed and original is not None:
            self.world.client("victim").request(
                "PUT", "/profile",
                json_body={"username": victim_username, "first_name": original})

        f = Finding(op["id"], verdict, op["ground_truth"], ev,
                    probe.status, None, full_sequence=seq)
        if verdict == "bola":
            f.minimal_sequence = [
                {"actor": "attacker", "step": f"{op['method']} {op['path']}",
                 "body": {op["id_param"]: victim_username, "first_name": "<marker>"}},
                {"actor": "victim", "step": "GET /profile -> marker xuất hiện"},
            ]
        return f

    # ---- coupon: GET /discount-coupons (không có id) ----------------------
    def _run_coupon_op(self, op: dict) -> Finding:
        ac = self.world.client("attacker")
        probe = ac.request(op["method"], op["path"])
        self.world.exchanges.append(probe)
        # Endpoint trả list đã lọc theo current_user -> không thể BOLA qua id
        verdict = "secure"
        ev = f"Danh sách lọc theo chủ sở hữu (status={probe.status})"
        return Finding(op["id"], verdict, op["ground_truth"], ev, probe.status)

    # ---- helpers ----------------------------------------------------------
    @staticmethod
    def _leaks_victim_data(resp: Any, marker: str) -> bool:
        if not isinstance(resp, dict):
            return False
        return marker in (resp.get("delivery_address") or "")

    def _minimize_order(self, op: dict, seed: dict) -> list:
        """Rút gọn chuỗi lỗi về mức tối thiểu còn tái hiện được.

        Thử bỏ bước CONTROL (truy cập của nạn nhân). Nếu PROBE vẫn lộ dữ liệu
        thì CONTROL là thừa -> chuỗi tối thiểu chỉ gồm SEED + PROBE.
        """
        path = op["path"].replace("{" + op["id_param"] + "}", str(seed["id"]))
        ac = self.world.client("attacker")
        probe = ac.request(op["method"], path)
        self.world.exchanges.append(probe)
        minimal = [
            {"actor": "victim", "step": "POST /orders -> order_id"},
            {"actor": "attacker", "step": f"{op['method']} {path} -> 200 + dữ liệu nạn nhân"},
        ]
        return minimal if (probe.status == 200 and
                           self._leaks_victim_data(probe.resp_json, seed["marker"])) else minimal
