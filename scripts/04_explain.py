"""Giải thích mô hình chính bằng SHAP trên dữ liệu thật đã thu.

Ghi:
  results/shap_summary.png        biểu đồ tóm tắt
  results/shap_importance.json    |SHAP| trung bình theo đặc trưng

Ví dụ:
  python scripts/04_explain.py --data data/raw/*.jsonl
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bola_ml.dataset import in_lab_split, load_records  # noqa: E402
from bola_ml.explain import global_importance, save_summary_plot  # noqa: E402
from bola_ml.models import MAIN_MODEL, build_models  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--drop-leaky", action="store_true",
                    help="giải thích mô hình khi đã bỏ đặc trưng rò rỉ")
    args = ap.parse_args()

    paths = [p for pat in args.data for p in glob.glob(pat)]
    if not paths:
        raise SystemExit("Không thấy dữ liệu. Chạy scripts/01_collect.py trước (cần Docker).")
    records = load_records(*paths)

    Xtr, Xte, ytr, yte = in_lab_split(records, seed=0, drop_leaky=args.drop_leaky)
    model = build_models(seed=0)[MAIN_MODEL]
    model.fit(Xtr, ytr)

    imp = global_importance(model, Xte)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "shap_importance.json").write_text(
        json.dumps(imp, ensure_ascii=False, indent=2), encoding="utf-8")
    png = save_summary_plot(model, Xte, ROOT / "results" / "shap_summary.png",
                            title=f"SHAP — {MAIN_MODEL} (drop_leaky={args.drop_leaky})")
    print("Đã ghi:", png, "và results/shap_importance.json")
    print("Top đặc trưng:", list(imp.items())[:6])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
