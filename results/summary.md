# KẾT QUẢ THỰC NGHIỆM (số THẬT — DVRA + VAmPI + crAPI)

> Dữ liệu sinh từ **3 lab API lỗ hổng chạy Docker cục bộ**. Chi tiết tái lập ghi trong
> [`manifest.json`](manifest.json): commit, image Docker, hash OpenAPI, seed của từng lab.
> Mọi số lấy trực tiếp từ [`ml_metrics.json`](ml_metrics.json), **không điền tay**.

## 1. Dữ liệu

**Tổng: 410 record thật** — nhãn: **105 BOLA (1) / 305 an toàn (0)**.

| Lab | Tổng | BOLA (1) | An toàn (0) |
|-----|------|----------|-------------|
| DVRA  | 250 | 45  | 205 |
| VAmPI | 130 | 40  | 90  |
| crAPI | 30  | 20  | 10  |
| **Tổng** | **410** | **105** | **305** |

Nguồn lab (manifest):
- DVRA — commit `d32d099`, GPL-3.0, `http://localhost:8091`
- VAmPI — commit `9d79f9d`, `vulnerable=1`
- crAPI (OWASP) — commit `b5fc307`, Apache-2.0, BOLA: `GET /identity/api/v2/vehicle/{id}/location`

Chạy với 5 seed `[0, 1, 2, 3, 4]`.

## 2. Phân loại IN-LAB (trung bình 5 seed ± CI 95%)

Trên từng lab, cả 7 baseline + XGBoost phân loại BOLA rất tốt (**F1 ≈ 0.95–1.00, AUROC ≈ 0.99–1.00**),
**kể cả khi bỏ đặc trưng dễ rò rỉ (ablation)** → tín hiệu là thật, không nhờ một "mẹo" đặc trưng duy nhất.
Bảng đầy đủ từng mô hình: [`ml_metrics.json` → `in_lab`](ml_metrics.json).

## 3. ⭐ Tổng quát hóa CROSS-LAB (leave-one-lab-out)

Huấn luyện trên 2 lab, kiểm tra trên lab **chưa từng thấy**, xoay vòng 3 lần.

**Phát hiện chính:** điểm in-lab gần tuyệt đối **che giấu** vấn đề tổng quát hóa. Khi chuyển sang
lab mới, chỉ các **mô hình cây và mô hình tuyến tính có chuẩn hóa** còn giữ được chất lượng; các
đặc trưng **phụ thuộc thang đo của từng API** (độ dài phản hồi, thời gian) làm lệch ngưỡng quyết định
giữa các lab. Số chi tiết từng mô hình / từng lab giữ lại: [`ml_metrics.json` → `cross_lab`](ml_metrics.json).

## 4. Giải thích + Phân tích LỖI (trung thực)

- **SHAP** ([`shap_importance.json`](shap_importance.json)): đặc trưng mạnh nhất là
  `id_owner_is_other` (truy cập đối tượng của người khác), đúng bản chất BOLA.
- **Oracle có bước VERIFY**: có endpoint trả mã "thành công" nhưng thực tế không sửa/đọc chéo được;
  bước VERIFY gán nhãn an toàn đúng → **tránh được dương tính giả** mà bộ chỉ-nhìn-status sẽ mắc.

## 5. Tái lập

`manifest.json` ghi commit + image Docker + hash OpenAPI + seed của cả 3 lab. Quy trình:
`01_collect*.py` (sinh dữ liệu từ lab) → `03_train_eval.py` → `04_explain.py`.
Dữ liệu đã sinh sẵn trong [`../data/raw/`](../data/raw) nên có thể chạy thẳng bước train/eval mà không cần Docker.
