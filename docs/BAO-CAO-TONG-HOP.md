# Tổng hợp công việc đã làm (nguyên liệu cho báo cáo)

Dự án: pipeline dữ liệu NYC Taxi 2024 theo kiến trúc Medallion, kèm học máy (MLOps) và dashboard. Thư mục: `pipeline-minio` (docker compose project `nyc-taxi-minio`). Số liệu bên dưới lấy từ lần chạy thật; chi tiết xem `screens/report/KET-QUA-TONG-HOP.md`.

## 1. Kiến trúc và luồng dữ liệu
Kafka (topic `taxi.trips.raw`, `taxi.trips.live`, mỗi topic 3 phân vùng) -> Spark Structured Streaming -> Bronze (`trips_kafka`, `trips_batch`, `trips_live`) -> Spark Silver (cổng chất lượng dữ liệu, khử trùng, chia theo tháng) -> Gold (28 bảng: 12 tổng hợp, 3 live, 13 ML) -> Hive/Spark Thrift (database `nyc`) và Dashboard Streamlit (DuckDB đọc MinIO). MinIO có 3 bucket: `data`, `lake`, `mlflow`. Sơ đồ: ảnh 80, 81, 82.

## 2. Kết quả dữ liệu
- Dữ liệu nguồn: 12 file Parquet 2024 và `taxi_zone_lookup.csv`, tổng 41.169.720 dòng.
- Qua cổng chất lượng: 39.176.672 hợp lệ (95,159%), 1.993.048 bị loại, 3 bản trùng; Silver sạch 39.176.669 dòng.
- Doanh thu 1.121.496.091 USD, 28,63 USD/chuyến, cước trung bình 19,79 USD.
- Thời gian chạy toàn pipeline: 2086 giây (34 phút 46 giây).
- Dung lượng MinIO: bronze 2.575,1 MiB, silver 1.185,7 MiB, gold 0,2 MiB, data 660,9 MiB, mlflow 99,2 MiB.

## 3. Học máy và MLflow (nhiệm vụ 1)
- 3 bài toán: dự báo nhu cầu, ước tính cước/tip, phát hiện chuyến bất thường. 5 mô hình trong Registry: taxi-anomaly, taxi-demand-forecaster (12 phiên bản), taxi-fare-regressor, taxi-tip-regressor, taxi-trip-estimator (11 phiên bản).
- MLflow 2.17.2 (Postgres lưu metadata, MinIO lưu artifact), alias `champion`/`previous`/`rejected-<ngày>`. Champion hiện tại: anomaly v12, forecaster v12, fare v11, tip v11, estimator v11.
- `ml-serve` (cổng 5001: `/ping`, `/version`, `/invocations`) tự nạp lại mô hình sau 60 giây khi alias đổi.
- Tab "Dự đoán" trên dashboard: dự báo 7 ngày, kiểm tra 60 ngày, ước tính cước theo ngày/giờ/quãng đường, ngày lễ, chỉ số giá, chuyến bất thường, quản lý mô hình.
- Phiên bản thư viện được ghim: Python 3.11, mlflow 2.17.2, scikit-learn 1.5.2, pandas 2.2.3, duckdb 1.1.3, numpy<2, sqlalchemy 2.0.36, alembic 1.14.0.

## 4. Tự huấn luyện lại hàng tuần và đặc trưng thời gian (nhiệm vụ 2)
- `ml-scheduler` chạy Chủ nhật 02:00 giờ Việt Nam, bù lịch nếu trễ hơn 7 ngày.
- Quy trình `retrain.py`: kiểm tra có dữ liệu mới (không có thì bỏ qua và ghi log) -> huấn luyện challenger trên dữ liệu trước mốc cắt (max_ts - 14 ngày) -> chấm champion và challenger cùng holdout 14 ngày -> thăng hạng nếu tốt hơn champion từ 0,5% (estimator còn yêu cầu MAE tip không tệ hơn quá 2%) hoặc từ chối (gắn `rejected-<ngày>`) -> ghi `ml_drift` (PSI), `ml_retrain_log`, `ml_metrics`, checkpoint JSON.
- Hoàn tác: `./run.sh ml_rollback <model>` đổi champion và previous.
- Đã có bằng chứng cả hai đường: thăng hạng (ảnh 50b) và từ chối (ảnh 50c, alias rejected-20261218). Bảng `ml_retrain_log` có một hàng `error` từ lần chạy phát triển bị lỗi sớm (ảnh 44b), giữ nguyên làm bằng chứng.
- Đặc trưng thời gian: ngày lễ (bảng `ml_holiday_effect`, đã đối chiếu), thứ trong tuần, chỉ số giá. Mô tả chi tiết: `ML-RUNLOG.md`, `ML-AUTO.md`.

## 4b. Sửa lỗi và hiệu chỉnh đáng ghi
- Phát hiện bất thường: đặc trưng gần như hằng (ví dụ phí cầu đường bằng 0 phần lớn) làm MAD bằng 0; đã thay bằng độ lệch chuẩn khi MAD quá nhỏ trong `ml/train.py`.
- Một số con số viết từ trí nhớ trong tài liệu ML đã được đối chiếu và sửa theo dữ liệu thật.

## 5. Thu thập bằng chứng (nhiệm vụ 3)
- 115 ảnh PNG và 60 file văn bản gốc trong `screens/report/`, danh mục theo thứ tự báo cáo ở `INDEX.md`, các điểm thiếu ở `MISSING.md`, nén ở `screens/report_evidence.zip`.
- Nhóm ảnh: A dashboard (01-08 và 07a-07l), B MLflow (10-17), B2 Kafka UI (14a-c kafkaui), C MinIO (20-26), live và Spark UI (30-34), đầu ra lệnh (40-52), F các bước đầu và mã nguồn (60-69), G sơ đồ (80-82), H `KET-QUA-TONG-HOP.md`.
- Công cụ tái tạo: `docs/tools/` (`capture_all.py` gọi `capture_text.py`, `capture_extra.py`, `capture_web.py`, `gen_diagrams.py`, `gen_summary.py`, `gen_index.py`).
- Quy tắc đã giữ: chỉ đọc, không chạy lại pipeline hay huấn luyện; mật khẩu không xuất hiện (đã quét cả văn bản); ảnh compose đã che tham số master và mật khẩu mặc định; Spark UI chỉ chụp Jobs, Stages, SQL, Structured Streaming. Chỉ bật tạm live (đã `live_stop`) và kafka-ui (đã dừng và xóa container).

## 6. Quan sát cần nêu trong báo cáo
- Dữ liệu live là phát lại dữ liệu 2024 với thời gian đổi thành hiện tại (mô phỏng); số "Chuyến đã nhận" tăng từ 315,9 nghìn (ảnh 30) lên 321,7 nghìn (ảnh 31) sau khoảng 40 giây.
- Topic `taxi.trips.raw` hiện 0 message do hết hạn lưu giữ; `taxi.trips.live` 288.800 message (khoảng 20 MB).
- `.env` ghi ALL_MONTHS="01 02 03" và STREAM_MONTHS="01" nhưng dữ liệu thực tế đủ 12 tháng.
- So sánh ước tính cước một chuyến đơn lẻ giữa hai ngày khác thứ trong tuần (ảnh 46) khác với so sánh cùng thứ trong dashboard (Giáng sinh -9,4% so với thứ Sáu 18/12/2026); không mâu thuẫn.

## 7. Trạng thái cuối
Dịch vụ đang chạy: dashboard, kafka, minio, ml-scheduler, ml-serve, mlflow, mlflow-postgres, spark-master, spark-thrift. Live đã dừng; kafka-ui đã xóa. Phần chụp tay còn lại (mục I): Docker Desktop Containers/Volumes/Settings Resources và Activity Monitor.
