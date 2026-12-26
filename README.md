# Phát hiện lỗ hổng BOLA trong REST API bằng kiểm thử có trạng thái + học máy có giải thích

Phát hiện lỗ hổng **Broken Object Level Authorization (BOLA / IDOR — OWASP API1:2023)** trong REST API theo 2 tầng:

1. **Kiểm thử có trạng thái** theo chuỗi `SEED → CONTROL → PROBE → VERIFY` kèm **oracle** gán nhãn, để **sinh dữ liệu BOLA thật** trên nhiều lab API lỗ hổng mã nguồn mở chạy Docker cục bộ.
2. **Học máy có giải thích (SHAP)**: trích **18 đặc trưng** từ mỗi cặp yêu cầu/phản hồi, huấn luyện **7 mô hình nền + XGBoost**, đánh giá **in-lab** và **cross-lab (leave-one-lab-out)** chống rò rỉ, kèm kiểm định thống kê.

## Số liệu thật (xem `results/`)

- **410 record** có nhãn — **105 BOLA / 305 an toàn** — từ **3 lab**: DVRA (250), VAmPI (130), crAPI (30); 5 seed `[0,1,2,3,4]`.
- Chi tiết tái lập (commit, image Docker, hash OpenAPI): [`results/manifest.json`](results/manifest.json).
- Mọi chỉ số: [`results/ml_metrics.json`](results/ml_metrics.json). Tóm tắt: [`results/summary.md`](results/summary.md).

## Cấu trúc thư mục

```
config/                 cấu hình lab + mục tiêu BOLA
  labs.yaml             3 lab (DVRA/VAmPI/crAPI): repo, base_url, license
  dvra_targets.yaml     operations + ground-truth của DVRA (mật khẩu để TRỐNG, tự điền cục bộ)
src/bola_ml/            máy kiểm thử stateful + tầng học máy
  client.py model.py tester.py baseline.py runner.py   # kiểm thử có trạng thái
  collector.py          sinh dữ liệu có nhãn từ lab (cần Docker)
  features.py           trích 18 đặc trưng -> bảng số cho ML
  dataset.py            nạp/lưu + chia chống rò rỉ (in-lab theo nhóm, cross-lab)
  models.py             7 baseline + XGBoost
  evaluate.py           Acc/P/R/F1/AUROC + ma trận nhầm lẫn + bootstrap CI + Mann-Whitney/A12
  explain.py            SHAP
scripts/
  01_collect.py         thu dữ liệu DVRA      -> data/raw/dvra_*.jsonl
  01_collect_vampi.py   thu dữ liệu VAmPI     -> data/raw/vampi_*.jsonl
  01_collect_crapi.py   thu dữ liệu crAPI     -> data/raw/crapi_*.jsonl
  03_train_eval.py      huấn luyện + đánh giá  -> results/ml_metrics.json
  04_explain.py         SHAP                   -> results/shap_*.{png,json}
  show_bola_exchange.py in ra một trao đổi BOLA mẫu từ dữ liệu đã thu (minh họa)
data/raw/               dữ liệu .jsonl đã sinh sẵn (410 record thật)
results/                ml_metrics.json, shap_importance.json, manifest.json, summary.md
figs/                   sơ đồ & biểu đồ dùng trong báo cáo
tests/smoke_test.py     kiểm thử code bằng dữ liệu TỔNG HỢP (không dùng cho báo cáo)
```

> Chạy lại `scripts/03_train_eval.py` và `scripts/04_explain.py` sẽ sinh lại các ảnh kết quả.

## Cài đặt

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Kiểm tra pipeline chạy (KHÔNG cần Docker)

```powershell
$env:PYTHONUTF8=1; .\.venv\Scripts\python.exe tests\smoke_test.py
```

> Smoke test dùng dữ liệu tổng hợp chỉ để xác nhận code chạy end-to-end. **Không** đưa số này vào báo cáo.

## Chạy lại ra SỐ THẬT

Dữ liệu thật đã có sẵn trong `data/raw/`, nên có thể **tạo lại kết quả mà không cần Docker**:

```powershell
.\.venv\Scripts\python.exe scripts\03_train_eval.py --data "data/raw/*.jsonl"
.\.venv\Scripts\python.exe scripts\04_explain.py     --data "data/raw/*.jsonl"
```

Muốn **thu lại dữ liệu từ đầu** (cần Docker Desktop):

1. Dựng lab, ví dụ DVRA:
   ```powershell
   git clone https://github.com/theowni/Damn-Vulnerable-RESTaurant-API-Game
   # theo README của lab: docker compose up   (DVRA ở http://localhost:8091)
   ```
2. Tạo tài khoản victim/attacker trong lab và **điền mật khẩu cục bộ** vào `config/dvra_targets.yaml`
   (các ô `password` đang để trống — không lưu mật khẩu trên GitHub).
3. Thu dữ liệu:
   ```powershell
   .\.venv\Scripts\python.exe scripts\01_collect.py --lab dvra --config config\dvra_targets.yaml --seeds 0 1 2 3 4
   ```
   Lặp lại tương tự cho VAmPI / crAPI (`01_collect_vampi.py`, `01_collect_crapi.py`) để có **cross-lab**.