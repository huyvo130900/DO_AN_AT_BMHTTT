"""Các mô hình: ~7 baseline cổ điển + mô hình chính (XGBoost).

Mọi mô hình bọc trong Pipeline có chuẩn hóa để so sánh công bằng.
Trả về predict_proba để tính AUROC.
"""
from __future__ import annotations

from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

try:
    from xgboost import XGBClassifier
    _HAS_XGB = True
except Exception:  # pragma: no cover
    _HAS_XGB = False


def _scaled(est):
    return Pipeline([("scaler", StandardScaler()), ("clf", est)])


def build_models(seed: int = 0) -> dict:
    """Trả về {tên: estimator}. 7 baseline + mô hình chính."""
    models = {
        "logreg": _scaled(LogisticRegression(max_iter=1000, random_state=seed)),
        "decision_tree": DecisionTreeClassifier(random_state=seed),
        "random_forest": RandomForestClassifier(n_estimators=200, random_state=seed),
        "svm_rbf": _scaled(CalibratedClassifierCV(
            SVC(kernel="rbf", random_state=seed), ensemble=False)),
        "knn": _scaled(KNeighborsClassifier(n_neighbors=5)),
        "gaussian_nb": _scaled(GaussianNB()),
    }
    if _HAS_XGB:
        # mô hình chính của đồ án
        models["xgboost"] = XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.1,
            subsample=0.9, colsample_bytree=0.9, eval_metric="logloss",
            random_state=seed, n_jobs=0,
        )
    return models


MAIN_MODEL = "xgboost"  # mô hình đề xuất của đồ án
