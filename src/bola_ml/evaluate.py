"""Đánh giá mô hình: Accuracy/Precision/Recall/F1/AUROC + ma trận nhầm lẫn,
khoảng tin cậy bootstrap, và kiểm định thống kê so sánh (Mann-Whitney + A12).
"""
from __future__ import annotations

import numpy as np
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)


def _proba(model, X):
    """Lấy xác suất lớp dương một cách an toàn."""
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    if hasattr(model, "decision_function"):
        d = model.decision_function(X)
        return (d - d.min()) / (d.ptp() + 1e-9)
    return model.predict(X).astype(float)


def evaluate_fitted(model, X_test, y_test) -> dict:
    y_pred = model.predict(X_test)
    y_score = _proba(model, X_test)
    y_test = np.asarray(y_test)
    # AUROC cần cả 2 lớp trong y_test
    try:
        auroc = roc_auc_score(y_test, y_score) if len(set(y_test)) > 1 else float("nan")
    except ValueError:
        auroc = float("nan")
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel() if cm.size == 4 else (0, 0, 0, 0)
    return {
        "accuracy": round(accuracy_score(y_test, y_pred), 4),
        "precision": round(precision_score(y_test, y_pred, zero_division=0), 4),
        "recall": round(recall_score(y_test, y_pred, zero_division=0), 4),
        "f1": round(f1_score(y_test, y_pred, zero_division=0), 4),
        "auroc": round(auroc, 4) if auroc == auroc else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "n_test": int(len(y_test)),
    }


def train_and_evaluate(model, X_tr, y_tr, X_te, y_te) -> dict:
    model.fit(X_tr, y_tr)
    return evaluate_fitted(model, X_te, y_te)


def bootstrap_ci(values: list[float], *, n_boot=2000, alpha=0.05, seed=0) -> dict:
    """Khoảng tin cậy phần trăm cho trung bình (dùng cho nhiều seed)."""
    rng = np.random.default_rng(seed)
    arr = np.asarray(values, dtype=float)
    if len(arr) == 0:
        return {"mean": None, "lo": None, "hi": None}
    boots = [rng.choice(arr, size=len(arr), replace=True).mean() for _ in range(n_boot)]
    return {
        "mean": round(float(arr.mean()), 4),
        "lo": round(float(np.percentile(boots, 100 * alpha / 2)), 4),
        "hi": round(float(np.percentile(boots, 100 * (1 - alpha / 2))), 4),
    }


def vargha_delaney_a12(a: list[float], b: list[float]) -> float:
    """Effect size A12: xác suất một giá trị của a lớn hơn một giá trị của b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) == 0 or len(b) == 0:
        return float("nan")
    more = sum(1.0 for x in a for y in b if x > y)
    eq = sum(0.5 for x in a for y in b if x == y)
    return round((more + eq) / (len(a) * len(b)), 4)


def compare(a: list[float], b: list[float]) -> dict:
    """So sánh thống kê hai nhóm (ví dụ F1 của stateful vs stateless)."""
    from scipy.stats import mannwhitneyu  # scipy đi kèm scikit-learn
    a, b = list(a), list(b)
    try:
        _, p = mannwhitneyu(a, b, alternative="two-sided")
    except ValueError:
        p = float("nan")
    return {
        "a_mean": round(float(np.mean(a)), 4) if a else None,
        "b_mean": round(float(np.mean(b)), 4) if b else None,
        "p_value": round(float(p), 5) if p == p else None,
        "a12": vargha_delaney_a12(a, b),
    }
