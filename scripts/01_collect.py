"""Thu DỮ LIỆU THẬT từ một lab đang chạy (CẦN Docker + lab đã dựng).

Dùng config kiểu targets (giống bộ kiểm thử gốc): base_url + identities + operations.
Chạy nhiều seed, ghi ra data/raw/<lab>_seed<k>.jsonl.

Ví dụ:
  python scripts/01_collect.py --lab dvra --config config/dvra_targets.yaml --seeds 0 1 2 3 4
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bola_ml.collector import BOLADataCollector  # noqa: E402
from bola_ml.dataset import label_distribution, save_records  # noqa: E402
from bola_ml.model import World  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", required=True, help="tên lab, vd dvra")
    ap.add_argument("--config", required=True, help="YAML: base_url + identities + operations")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    ap.add_argument("--n-objects", type=int, default=8)
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    all_recs = []
    for seed in args.seeds:
        world = World(cfg["base_url"], cfg["identities"])
        status = world.login_all()
        if not all(status.values()):
            raise SystemExit(f"Đăng nhập thất bại: {status} — lab đã chạy chưa?")
        col = BOLADataCollector(world, args.lab, seed=seed, n_objects=args.n_objects)
        recs = col.collect(cfg["operations"])
        out = ROOT / "data" / "raw" / f"{args.lab}_seed{seed}.jsonl"
        save_records(recs, out)
        print(f"[seed {seed}] {len(recs)} record -> {out}")
        all_recs += recs
    print("Tổng:", label_distribution(all_recs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
