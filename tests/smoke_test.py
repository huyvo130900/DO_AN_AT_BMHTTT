"""SMOKE TEST — chỉ để chứng minh pipeline ML chạy end-to-end.

Dữ liệu ở đây là TỔNG HỢP (ngẫu nhiên có tín hiệu học được), DÙNG ĐỂ KIỂM THỬ CODE,
KHÔNG phải dữ liệu nghiên cứu và KHÔNG được đưa vào báo cáo/kết quả.
Dữ liệu thật phải sinh từ lab qua scripts/01_collect.py (cần Docker).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bola_ml.dataset import in_lab_split, label_distribution  # noqa: E402
from bola_ml.evaluate import train_and_evaluate  # noqa: E402
from bola_ml.explain import global_importance  # noqa: E402
from bola_ml.models import MAIN_MODEL, build_models  # noqa: E402


def make_synthetic(n=400, seed=0) -> list[dict]:
    rng = random.Random(seed)
    recs = []
    for i in range(n):
        attacker = rng.random() < 0.5
        other = attacker and rng.random() < 0.7
        leaked = other and rng.random() < 0.8          # tín hiệu BOLA
        status = 200 if (not attacker or leaked or rng.random() < 0.6) else rng.choice([403, 404])
        label = 1 if (attacker and other and leaked and status == 200) else 0
        recs.append({
            "lab": "synthetic",
            "endpoint_id": f"ep{i % 5}",
            "object_id": f"obj{i % 40}",
            "seed": seed, "seq_role": "PROBE" if attacker else "CONTROL",
            "actor_role": "attacker" if attacker else "victim",
            "method": rng.choice(["GET", "PUT", "PATCH"]),
            "status": status, "elapsed_ms": rng.uniform(5, 60),
            "resp_len": rng.randint(0, 800),
            "id_in_path": True, "id_in_body": False,
            "id_owner": "other" if other else ("self" if not attacker else "none"),
            "actor_has_token": True,
            "token_matches_owner": not attacker,
            "resp_contains_victim_marker": leaked,
            "label": label,
        })
    return recs


def main() -> int:
    recs = make_synthetic()
    print("Phân bố nhãn:", label_distribution(recs))

    # chạy cả 2 chế độ: có và không có đặc trưng rò rỉ
    for drop_leaky in (False, True):
        print(f"\n=== drop_leaky={drop_leaky} ===")
        Xtr, Xte, ytr, yte = in_lab_split(recs, test_size=0.3, seed=0, drop_leaky=drop_leaky)
        for name, model in build_models(seed=0).items():
            m = train_and_evaluate(model, Xtr, ytr, Xte, yte)
            print(f"  {name:14s} acc={m['accuracy']} f1={m['f1']} auroc={m['auroc']} cm={m['confusion_matrix']}")

    # SHAP trên mô hình chính
    Xtr, Xte, ytr, yte = in_lab_split(recs, test_size=0.3, seed=0)
    model = build_models(seed=0)[MAIN_MODEL]
    model.fit(Xtr, ytr)
    imp = global_importance(model, Xte)
    print(f"\nTop đặc trưng theo |SHAP| ({MAIN_MODEL}):")
    for k, v in list(imp.items())[:6]:
        print(f"  {k:30s} {v}")
    print("\nSMOKE TEST OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
