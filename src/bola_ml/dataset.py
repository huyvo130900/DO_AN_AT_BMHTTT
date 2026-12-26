"""Nạp/lưu dataset record và chia tập CHỐNG RÒ RỈ.

- in_lab_split : chia theo nhóm (endpoint+object) trong cùng lab -> một
  endpoint/object không vừa ở train vừa ở test.
- cross_lab_split : train trên (các) lab này, test trên lab khác -> đo tổng quát hóa.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from .features import records_to_frame


def save_records(records: list[dict], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_records(*paths: str | Path) -> list[dict]:
    recs: list[dict] = []
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    recs.append(json.loads(line))
    return recs


def label_distribution(records: list[dict]) -> dict:
    df = pd.DataFrame(records)
    out = {"total": len(df)}
    if "label" in df:
        out["by_label"] = df["label"].value_counts().to_dict()
    if "lab" in df:
        out["by_lab"] = df["lab"].value_counts().to_dict()
    return out


def in_lab_split(records: list[dict], *, test_size=0.3, seed=0, drop_leaky=False):
    """Chia trong-lab theo nhóm endpoint+object (tránh rò rỉ)."""
    X, y, groups = records_to_frame(records, drop_leaky=drop_leaky)
    key = (groups["endpoint_id"].astype(str) + "|" + groups["object_id"].astype(str))
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    tr, te = next(gss.split(X, y, groups=key))
    return X.iloc[tr], X.iloc[te], y.iloc[tr], y.iloc[te]


def cross_lab_split(records: list[dict], *, train_labs: list[str],
                    test_labs: list[str], drop_leaky=False):
    """Train trên train_labs, test trên test_labs (tổng quát hóa)."""
    train = [r for r in records if r.get("lab") in train_labs]
    test = [r for r in records if r.get("lab") in test_labs]
    Xtr, ytr, _ = records_to_frame(train, drop_leaky=drop_leaky)
    Xte, yte, _ = records_to_frame(test, drop_leaky=drop_leaky)
    # đồng bộ cột (phòng khi lab thiếu method nào đó)
    Xte = Xte.reindex(columns=Xtr.columns, fill_value=0.0)
    return Xtr, Xte, ytr, yte
