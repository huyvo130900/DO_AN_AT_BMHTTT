"""Giải thích mô hình bằng SHAP (bắt buộc theo yêu cầu thầy).

- shap_values: tính giá trị SHAP (TreeExplainer cho mô hình cây, nếu không
  thì KernelExplainer trên một mẫu nhỏ).
- save_summary_plot: lưu biểu đồ tóm tắt tầm quan trọng đặc trưng.
- global_importance: trung bình |SHAP| cho từng đặc trưng (trả JSON-able).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

try:
    import shap
    _HAS_SHAP = True
except Exception:  # pragma: no cover
    _HAS_SHAP = False


def _unwrap(model):
    """Nếu là Pipeline thì lấy estimator cuối + transform X ngoài."""
    if hasattr(model, "named_steps") and "clf" in getattr(model, "named_steps", {}):
        return model.named_steps["clf"], model[:-1]
    return model, None


def shap_values(model, X):
    if not _HAS_SHAP:
        raise RuntimeError("Chưa cài shap")
    clf, pre = _unwrap(model)
    Xt = pre.transform(X) if pre is not None else X
    name = type(clf).__name__.lower()
    if any(k in name for k in ("xgb", "forest", "tree", "boost")):
        explainer = shap.TreeExplainer(clf)
        vals = explainer.shap_values(Xt)
    else:
        bg = shap.sample(Xt, min(50, len(Xt)), random_state=0)
        explainer = shap.KernelExplainer(
            clf.predict_proba if hasattr(clf, "predict_proba") else clf.predict, bg)
        vals = explainer.shap_values(Xt, nsamples=100)
    # một số phiên bản trả list theo lớp -> lấy lớp dương
    if isinstance(vals, list):
        vals = vals[-1]
    return np.asarray(vals)


def global_importance(model, X) -> dict:
    """Trung bình |SHAP| theo đặc trưng -> {feature: importance}, giảm dần."""
    vals = shap_values(model, X)
    if vals.ndim == 3:            # (n, features, classes)
        vals = vals[..., -1]
    imp = np.abs(vals).mean(axis=0)
    pairs = sorted(zip(list(X.columns), imp.tolist()), key=lambda t: -t[1])
    return {k: round(float(v), 5) for k, v in pairs}


def save_summary_plot(model, X, out_path: str | Path, title: str = "SHAP summary") -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    vals = shap_values(model, X)
    if vals.ndim == 3:
        vals = vals[..., -1]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Gọn, khổ ngang để nhúng slide không bị tràn: chỉ 8 đặc trưng quan trọng nhất
    shap.summary_plot(vals, X, show=False, max_display=8, plot_size=(9.0, 4.2))
    plt.title(title)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close()
    return str(out_path)
