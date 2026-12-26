# -*- coding: utf-8 -*-
"""In ra một trao đổi BOLA THẬT từ dữ liệu đã thu (data/raw/*.jsonl).

Không gọi mạng, không cần Docker: chỉ đọc lại các bản ghi request/phản hồi
mà công cụ kiểm thử có trạng thái đã thu được và lưu xuống đĩa. Dùng để minh
hoạ trong báo cáo rằng khung CONTROL/PROBE là dữ liệu thật, không phải dựng tay.

Cách chạy:
    python scripts/show_bola_exchange.py --lab dvra --seed 0
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def load(lab: str, seed: int) -> list[dict]:
    path = Path("data/raw") / f"{lab}_seed{seed}.jsonl"
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def pick(rows, endpoint, role, owner, status):
    for r in rows:
        if (r["endpoint_id"] == endpoint and r["seq_role"] == role
                and r["id_owner"] == owner and r["status"] == status):
            return r
    return None


def line(r: dict) -> str:
    oid = str(r["object_id"])[:28]
    mk = "marker=co " if r["resp_contains_victim_marker"] else "marker=khong"
    return (f"  {r['seq_role']:<8} actor={r['actor_role']:<8} {r['method']} "
            f"/{r['endpoint_id']}/{oid}  ->  {r['status']}  "
            f"{mk}  resp={r['resp_len']}B  label={r['label']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", default="dvra")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--endpoint", default="get_order")
    a = ap.parse_args()

    rows = load(a.lab, a.seed)
    ctrl = pick(rows, a.endpoint, "CONTROL", "self", 200)
    probe_bola = pick(rows, a.endpoint, "PROBE", "other", 200)
    probe_safe = pick(rows, a.endpoint, "PROBE", "none", 404)

    print(f"$ python scripts/show_bola_exchange.py --lab {a.lab} --seed {a.seed}")
    print()
    print(f"=== Trao doi THAT da thu  (lab={a.lab}, endpoint={a.endpoint}) ===")
    if ctrl:
        print(line(ctrl))
    if probe_bola:
        print(line(probe_bola))
    if probe_safe:
        print(line(probe_safe))
    print()
    print("Oracle: PROBE status=200 VA marker xuat hien  =>  BOLA (label=1)")
    print("        attacker doc duoc du lieu nan nhan du token khong phai cua ho.")


if __name__ == "__main__":
    main()
