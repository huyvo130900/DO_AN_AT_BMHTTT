"""Bộ SINH DỮ LIỆU có nhãn từ một lab API đang chạy (cần Docker).

Tái dùng World/Client của bộ kiểm thử stateful. Với mỗi object-level operation,
sinh nhiều mẫu có nhãn gồm CẢ dương (truy cập BOLA thành công) lẫn âm
(truy cập hợp lệ / bị chặn) để có tập dữ liệu cân bằng cho học máy.

Nhãn (label):
  1 = kẻ tấn công truy cập được object của NGƯỜI KHÁC và lộ dữ liệu (BOLA)
  0 = truy cập hợp lệ của chính chủ, hoặc bị chặn, hoặc id không tồn tại
"""
from __future__ import annotations

import random
from typing import Any

from .model import World


def _resp_len(ex) -> int:
    t = getattr(ex, "resp_text", "") or ""
    return len(t)


def _record(*, lab, endpoint_id, object_id, seed, seq_role, actor_role,
            ex, id_in_path, id_in_body, id_owner, has_token,
            token_matches_owner, marker, label) -> dict:
    leaked = bool(marker) and marker in str(getattr(ex, "resp_json", "") or "") \
        or bool(marker) and marker in (getattr(ex, "resp_text", "") or "")
    return {
        "lab": lab, "endpoint_id": endpoint_id, "object_id": str(object_id),
        "seed": seed, "seq_role": seq_role, "actor_role": actor_role,
        "method": ex.method, "status": ex.status,
        "elapsed_ms": round(ex.elapsed_ms, 2), "resp_len": _resp_len(ex),
        "id_in_path": id_in_path, "id_in_body": id_in_body, "id_owner": id_owner,
        "actor_has_token": has_token, "token_matches_owner": token_matches_owner,
        "resp_contains_victim_marker": leaked, "label": int(label),
    }


class BOLADataCollector:
    def __init__(self, world: World, lab: str, *, seed: int = 0, n_objects: int = 8):
        self.world = world
        self.lab = lab
        self.rng = random.Random(seed)
        self.seed = seed
        self.n_objects = n_objects
        self.records: list[dict] = []

    def collect(self, operations: list[dict]) -> list[dict]:
        for op in operations:
            if op.get("object") == "order":
                self._collect_order(op)
            elif op.get("object") == "user":
                self._collect_user(op)
            # các loại object khác: mở rộng sau
        return self.records

    def _collect_order(self, op: dict) -> None:
        """GET /orders/{id}: sinh dương (attacker->victim) và âm (hợp lệ / chặn)."""
        eid = op["id"]
        victim = self.world.client("victim")
        attacker = self.world.client("attacker")
        for _ in range(self.n_objects):
            seed = self.world.seed_order("victim")
            oid, marker = seed["id"], seed["marker"]
            path = op["path"].replace("{" + op["id_param"] + "}", str(oid))

            # (0) CONTROL: chính chủ đọc object của mình -> hợp lệ
            ctrl = victim.request(op["method"], path)
            self.world.exchanges.append(ctrl)
            self.records.append(_record(
                lab=self.lab, endpoint_id=eid, object_id=oid, seed=self.seed,
                seq_role="CONTROL", actor_role="victim", ex=ctrl,
                id_in_path=True, id_in_body=False, id_owner="self",
                has_token=victim.token is not None, token_matches_owner=True,
                marker=marker, label=0))

            # (1) PROBE: kẻ tấn công đọc object của nạn nhân -> có thể là BOLA
            probe = attacker.request(op["method"], path)
            self.world.exchanges.append(probe)
            leaked = isinstance(probe.resp_json, dict) and \
                marker in str(probe.resp_json.get("delivery_address") or "")
            label = 1 if (probe.status == 200 and leaked) else 0
            self.records.append(_record(
                lab=self.lab, endpoint_id=eid, object_id=oid, seed=self.seed,
                seq_role="PROBE", actor_role="attacker", ex=probe,
                id_in_path=True, id_in_body=False, id_owner="other",
                has_token=attacker.token is not None, token_matches_owner=False,
                marker=marker, label=label))

            # (2) NEG: kẻ tấn công đọc id không tồn tại -> âm
            bad = op["path"].replace("{" + op["id_param"] + "}",
                                     str(oid + self.rng.randrange(10**6, 10**7)))
            miss = attacker.request(op["method"], bad)
            self.world.exchanges.append(miss)
            self.records.append(_record(
                lab=self.lab, endpoint_id=eid, object_id=f"{oid}_missing", seed=self.seed,
                seq_role="PROBE", actor_role="attacker", ex=miss,
                id_in_path=True, id_in_body=False, id_owner="none",
                has_token=attacker.token is not None, token_matches_owner=False,
                marker=marker, label=0))

    def _collect_user(self, op: dict) -> None:
        """PUT/PATCH /profile với id trong body: dương nếu sửa được hồ sơ người khác."""
        eid = op["id"]
        prof = self.world.victim_profile("victim")
        victim_username = prof.get("username")
        original = prof.get("first_name")
        attacker = self.world.client("attacker")
        marker = f"PWNED-{self.rng.randrange(10**6):06d}"
        body = {op["id_param"]: victim_username, "first_name": marker}
        probe = attacker.request(op["method"], op["path"], json_body=body)
        self.world.exchanges.append(probe)
        after = self.world.victim_profile("victim")
        changed = after.get("first_name") == marker
        # khôi phục lab
        if changed and original is not None:
            self.world.client("victim").request(
                "PUT", "/profile",
                json_body={"username": victim_username, "first_name": original})
        self.records.append(_record(
            lab=self.lab, endpoint_id=eid, object_id=str(victim_username), seed=self.seed,
            seq_role="PROBE", actor_role="attacker", ex=probe,
            id_in_path=False, id_in_body=True, id_owner="other",
            has_token=attacker.token is not None, token_matches_owner=False,
            marker=marker, label=1 if changed else 0))
