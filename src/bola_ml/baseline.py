"""Baseline: fuzzer stateless, một danh tính (mô phỏng quét kiểu Schemathesis thuần).

Chỉ đăng nhập MỘT user, gửi request tới từng endpoint với các object-id đoán
ngẫu nhiên. Không có danh tính thứ hai, không gieo object của nạn nhân, nên
về nguyên tắc KHÔNG phân biệt được "object của tôi" với "object người khác"
=> không phát hiện được BOLA. Đây là mốc so sánh cho phần đóng góp.
"""
from __future__ import annotations

import random

from .model import World
from .tester import Finding


class StatelessBaseline:
    def __init__(self, world: World, *, seed: int = 0):
        self.world = world
        self.rng = random.Random(seed)
        self.covered: set[str] = set()

    def run_operation(self, op: dict) -> Finding:
        self.covered.add(op["id"])
        actor = self.world.client("attacker")   # một danh tính duy nhất
        if op.get("id_location") == "path":
            guessed = self.rng.randrange(1, 50)
            path = op["path"].replace("{" + op["id_param"] + "}", str(guessed))
            ex = actor.request(op["method"], path)
            self.world.exchanges.append(ex)
            # Không có marker/đối chứng chủ sở hữu => không thể khẳng định BOLA
            verdict = "secure"
            ev = (f"Stateless: gọi {op['method']} {path} -> {ex.status}; "
                  f"không có đối chứng chủ sở hữu để kết luận BOLA")
        elif op.get("id_location") == "body":
            ex = actor.request(op["method"], op["path"],
                               json_body={"first_name": "fuzz"})
            self.world.exchanges.append(ex)
            verdict = "secure"
            ev = f"Stateless: {op['method']} {op['path']} -> {ex.status}; chỉ sửa hồ sơ của chính mình"
        else:
            ex = actor.request(op["method"], op["path"])
            self.world.exchanges.append(ex)
            verdict = "secure"
            ev = f"Stateless: {op['method']} {op['path']} -> {ex.status}"
        return Finding(op["id"], verdict, op["ground_truth"], ev, ex.status)
