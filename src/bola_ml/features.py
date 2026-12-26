"""Trích đặc trưng từ các "record" trao đổi có nhãn -> bảng cho học máy.

Mỗi record là một lần truy cập (request/response) trong ngữ cảnh phiên stateful,
đã được gán nhãn label (1 = truy cập BOLA thành công, 0 = hợp lệ/bị chặn).
Các đặc trưng ở đây KHÔNG được nhìn thẳng vào nhãn; đặc trưng mạnh nhất
(`resp_contains_victim_marker`) có thể bị loại qua tham số drop_leaky để
đo độ khó thật của bài toán (ablation chống rò rỉ).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

# Thứ tự bước trong chuỗi stateful -> số thứ tự
SEQ_ORDER = {"SEED": 0, "CONTROL": 1, "PROBE": 2, "VERIFY": 3}
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]

LABEL_COLUMN = "label"
GROUP_COLUMNS = ["lab", "endpoint_id", "object_id"]  # dùng để chia tránh rò rỉ

# Đặc trưng có thể "rò rỉ" (phản ánh gần như trực tiếp định nghĩa BOLA)
LEAKY_FEATURES = ["resp_contains_victim_marker"]


def record_to_features(rec: dict[str, Any]) -> dict[str, float]:
    """Một record -> dict đặc trưng số. Giữ nguyên, dễ kiểm tra."""
    method = str(rec.get("method", "")).upper()
    status = int(rec.get("status") or 0)
    feats: dict[str, float] = {}
    # method one-hot
    for m in METHODS:
        feats[f"method_{m}"] = 1.0 if method == m else 0.0
    # status
    feats["status"] = float(status)
    feats["status_2xx"] = 1.0 if 200 <= status < 300 else 0.0
    feats["status_4xx"] = 1.0 if 400 <= status < 500 else 0.0
    # thời gian & kích thước
    feats["elapsed_ms"] = float(rec.get("elapsed_ms") or 0.0)
    feats["resp_len"] = float(rec.get("resp_len") or 0.0)
    # định danh đối tượng
    feats["id_in_path"] = 1.0 if rec.get("id_in_path") else 0.0
    feats["id_in_body"] = 1.0 if rec.get("id_in_body") else 0.0
    feats["id_owner_is_other"] = 1.0 if rec.get("id_owner") == "other" else 0.0
    # phân quyền / ngữ cảnh
    feats["actor_is_attacker"] = 1.0 if rec.get("actor_role") == "attacker" else 0.0
    feats["actor_has_token"] = 1.0 if rec.get("actor_has_token") else 0.0
    feats["token_matches_owner"] = 1.0 if rec.get("token_matches_owner") else 0.0
    # chuỗi
    feats["seq_pos"] = float(SEQ_ORDER.get(str(rec.get("seq_role")), 0))
    # đặc trưng mạnh (có thể rò rỉ)
    feats["resp_contains_victim_marker"] = 1.0 if rec.get("resp_contains_victim_marker") else 0.0
    return feats


def records_to_frame(records: list[dict], *, drop_leaky: bool = False):
    """Danh sách record -> (X: DataFrame, y: Series, groups: DataFrame).

    groups giữ các cột lab/endpoint/object để chia dữ liệu theo nhóm.
    """
    rows = [record_to_features(r) for r in records]
    X = pd.DataFrame(rows).fillna(0.0)
    if drop_leaky:
        X = X.drop(columns=[c for c in LEAKY_FEATURES if c in X.columns])
    y = pd.Series([int(r.get(LABEL_COLUMN, 0)) for r in records], name=LABEL_COLUMN)
    groups = pd.DataFrame([{k: r.get(k) for k in GROUP_COLUMNS} for r in records])
    return X, y, groups


def feature_names(drop_leaky: bool = False) -> list[str]:
    sample = record_to_features({})
    names = list(sample.keys())
    if drop_leaky:
        names = [n for n in names if n not in LEAKY_FEATURES]
    return names
