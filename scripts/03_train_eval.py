"""Huấn luyện + đánh giá trên DỮ LIỆU THẬT đã thu (data/raw/*.jsonl).

Chạy 2 kịch bản:
  (A) Trong-lab: chia theo nhóm endpoint+object, nhiều seed -> trung bình ± CI.
  (B) Cross-lab: train trên các lab này, test trên lab khác -> tổng quát hóa.
Cả 2 đều chạy 2 chế độ đặc trưng: đầy đủ và bỏ đặc trưng rò rỉ (drop_leaky).

Kết quả -> results/ml_metrics.json  (số thật, không bịa).

Ví dụ:
  python scripts/03_train_eval.py --data data/raw/*.jsonl
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bola_ml.dataset import (cross_lab_split, in_lab_split,  # noqa: E402
                             label_distribution, load_records)
from bola_ml.evaluate import bootstrap_ci, train_and_evaluate  # noqa: E402
from bola_ml.models import build_models  # noqa: E402


def in_lab(records, labs, seeds, drop_leaky):
    """Mỗi lab, mỗi seed: chia nhóm, train mọi mô hình; gộp theo mô hình -> CI."""
    per_model: dict[str, dict[str, list]] = {}
    for lab in labs:
        rec_lab = [r for r in records if r.get("lab") == lab]
        if not rec_lab:
            continue
        for seed in seeds:
            Xtr, Xte, ytr, yte = in_lab_split(rec_lab, seed=seed, drop_leaky=drop_leaky)
            if len(set(ytr)) < 2 or len(Xte) == 0:
                continue
            for name, model in build_models(seed=seed).items():
                m = train_and_evaluate(model, Xtr, ytr, Xte, yte)
                d = per_model.setdefault(name, {"f1": [], "auroc": [], "recall": []})
                d["f1"].append(m["f1"])
                if m["auroc"] is not None:
                    d["auroc"].append(m["auroc"])
                d["recall"].append(m["recall"])
    return {name: {k: bootstrap_ci(v) for k, v in d.items()} for name, d in per_model.items()}


def cross_lab(records, labs, drop_leaky):
    out = {}
    for test_lab in labs:
        train_labs = [l for l in labs if l != test_lab]
        if not train_labs:
            continue
        Xtr, Xte, ytr, yte = cross_lab_split(
            records, train_labs=train_labs, test_labs=[test_lab], drop_leaky=drop_leaky)
        if len(set(ytr)) < 2 or len(Xte) == 0:
            continue
        res = {}
        for name, model in build_models(seed=0).items():
            res[name] = train_and_evaluate(model, Xtr, ytr, Xte, yte)
        out[f"train={'+'.join(train_labs)}__test={test_lab}"] = res
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True, help="glob tới data/raw/*.jsonl")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    args = ap.parse_args()

    paths = [p for pat in args.data for p in glob.glob(pat)]
    if not paths:
        raise SystemExit("Không thấy file dữ liệu. Chạy scripts/01_collect.py trước (cần Docker).")
    records = load_records(*paths)
    labs = sorted({r.get("lab") for r in records})
    print("Dữ liệu:", label_distribution(records), "| labs:", labs)

    report = {"data": label_distribution(records), "labs": labs, "in_lab": {}, "cross_lab": {}}
    for drop_leaky in (False, True):
        key = "drop_leaky" if drop_leaky else "full"
        report["in_lab"][key] = in_lab(records, labs, args.seeds, drop_leaky)
        report["cross_lab"][key] = cross_lab(records, labs, drop_leaky)

    out = ROOT / "results" / "ml_metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Đã ghi:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
