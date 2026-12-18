# Nhật ký phần Machine Learning (MLflow + 3 bài toán + tab "Dự đoán")

Ngày chạy: 18/12/2026. Dữ liệu: NYC Yellow Taxi 2024, Silver sạch 39.176.669 chuyến (41.169.720 dòng gốc).

## a. Kiến trúc MLflow

```
 MinIO (S3)                                                   Máy master (Docker Compose)
 ├─ lake/silver/trips_clean  ──đọc (DuckDB)──►  [ml]  container huấn luyện (train.py, scikit-learn)   (chạy một lần)
 ├─ lake/gold/ml_*  ◄──ghi 8 bảng Gold──────────┤        │ log run: tham số, chỉ số, hình, mô hình
 └─ mlflow/artifacts ◄── artifact (qua proxy) ──┼────────▼
                                                └──►  [mlflow]  máy chủ tracking + Registry   cổng host 5050 (trong Docker: 5000)
                                                        │ metadata run, model, alias
                                                        ▼
                                                     [postgres]  mlflow-postgres (volume mlflow-pg)

 Registry: taxi-demand-forecaster, taxi-fare-regressor, taxi-tip-regressor, taxi-anomaly-detector, taxi-trip-estimator
           mỗi model có alias "champion" (chỉ chuyển sang phiên bản mới nếu chỉ số tốt hơn)

 [ml-serve]  mlflow models serve  models:/taxi-trip-estimator@champion   cổng 5001  ◄── POST /invocations ── [dashboard] tab "Dự đoán" (cổng 8501)
 Hive (spark-thrift): nyc.ml_* đọc cùng 8 thư mục Gold bằng SQL
```

Ghi chú: cổng 5000 trên macOS đang do AirPlay Receiver chiếm, nên MLflow được map ra cổng host **5050** (đổi bằng biến `MLFLOW_HOST_PORT`). Trong mạng Docker vẫn là `mlflow:5000`.

## b. Kết quả: mô hình so với đường cơ sở (số thật từ `ml_metrics`)

| Bài toán | Mô hình | Chỉ số chính | Đường cơ sở | Kết luận |
|---|---|---|---|---|
| Dự báo số chuyến theo giờ (test 60 ngày cuối, 1.440 giờ) | gbm_hourly_forecaster | WAPE 15,49%, MAE 733, R² 0,861 | Cùng giờ tuần trước: WAPE 19,71%, MAE 933, R² 0,722. TB 4 tuần: WAPE 16,78%, MAE 794, R² 0,810 | Hơn cả hai đường cơ sở, nhưng hơn TB 4 tuần chỉ khoảng 1,3 điểm %. Bỏ các ngày quanh lễ: WAPE 13,0% |
| Cước (test: tháng 11 và 12, 176.788 chuyến) | gbm_fare_regressor | MAE $2,44, R² 0,936, WAPE 12,2% | Tuyến tính theo quãng đường: MAE $3,66, R² 0,867, WAPE 18,3% | GBM tốt hơn rõ |
| Tip % (chỉ thẻ tín dụng) | gbm_tip_regressor | MAE 6,83 điểm %, R² 0,238 | Trung bình: MAE 7,82 điểm %, R² 0,000 | Hơn cơ sở nhưng R² thấp, tip khó đoán |
| Chuyến bất thường | isolation_forest | AUC 0,963 (bất thường chèn thêm), gắn cờ 1,21% chuyến test | Không có | Đạt AUC trên 0,9; recall 17,3%, tỉ lệ cờ nhầm 1,26% |

Cách làm dự báo: sai số dồn vào các ngày lễ (25/12 sai số 144% theo đường TB 4 tuần, Lễ Tạ ơn 85%). Một năm dữ liệu chỉ có khoảng 8 ngày lễ để học. Thêm đặc trưng hôm trước lễ, hôm sau lễ và "tuần lag có rơi vào lễ" giúp WAPE giảm từ 16,2% xuống 15,5%.

Mô hình phục vụ `taxi-trip-estimator` (gộp cước, tip, tổng tiền) trả về, ví dụ chuyến 3,2 dặm đón 18h thứ Sáu: cước $21,25, tip 22,3%, tổng $29,99; chuyến JFK (mã giá 2) 17,5 dặm: cước $70,13, tổng $87,28.

## c. Các lệnh đã chạy và đầu ra rút gọn

| Bước | Lệnh | Kết quả rút gọn |
|---|---|---|
| 0 | `docker exec spark-master sh -c 'touch /tmp/x'` | `Read-only file system`, `df` lỗi `Input/output error` (ổ ảo Docker hỏng) |
| 0 | Thoát và mở lại Docker Desktop (không đụng volume) | Các container tự khởi động; ghi `/tmp` được; `spark-thrift` healthy sau khoảng 40 giây |
| 0 | `./run.sh live_stop` | Live vốn không chạy, lệnh xong không lỗi |
| 1 | `DRIVER_MEMORY=3g ./run.sh gold_extra` (chạy trên máy master) | 6 bảng: distance_buckets 6 dòng, speed_hourly 48, passenger_mix 7, ratecode_summary 7, borough_monthly 96, fare_components 12 |
| 1 | `./run.sh register_extra` | 2 SELECT cuối trả dữ liệu (ví dụ cước TB nhóm Dưới 1 dặm $7,99, Từ 20 dặm $91,30) |
| 2 | `./run.sh ml_up` | Lần 1 lỗi cổng 5000 bị chiếm; đổi cổng host 5050; lần 2 `curl localhost:5050/health` trả `OK`, `mlflow` và `postgres` healthy |
| 3 | `./run.sh ml_train --sample 100000` | Chạy sạch trong 53 giây |
| 3 | `./run.sh ml_train --sample 1000000` | Bài 1: WAPE 15,5%; bài 2: cước MAE $2,44, tip R² 0,238; bài 3: AUC 0,963; 55 đến 66 giây |
| 3 | `./run.sh ml_register` | Lần đầu lỗi `Illegal Parquet type: INT64 (TIMESTAMP(NANOS))` (Spark 3.5 không đọc timestamp nanosecond), đã sửa `write_gold`; lần sau 22 dòng ml_metrics và 10 chuyến bất thường |
| 3 | `./run.sh ml_serve` | `ml-serve sẵn sàng`, `curl /invocations` trả `{"predictions": [{"fare_amount":..., "tip_pct":..., "tip_amount":..., "total_amount":...}]}` |
| 4 | `docker compose build dashboard && docker compose up -d dashboard` | `AppTest`: 9 trang, 0 exception; nút Ước tính gọi ml-serve thành công |

Các lỗi đã gặp và sửa trong quá trình: (1) lý do bất thường luôn là "Phí cầu đường bất thường" do MAD của `log_tolls` bằng 0, đã dùng độ lệch chuẩn khi MAD quá nhỏ; (2) `ml_metrics` bị ghi đè khi chạy từng task riêng, đã gộp theo task; (3) timestamp nanosecond như trên.

## d. Ảnh màn hình cần chụp làm bằng chứng

1. Trang chủ MLflow `http://localhost:5050`, thấy 3 experiment: taxi-demand-forecast, taxi-fare-tip, taxi-anomaly.
2. So sánh run trong một experiment (chọn các run của taxi-fare-tip, bấm Compare).
3. Một run có hình và artifact (ví dụ gbm_fare_regressor: fare_scatter.png và thư mục model).
4. Trang Models (Registry) có alias `champion` của 5 model.
5. MinIO `http://localhost:9001`, bucket `mlflow` và thư mục `artifacts`.
6. Kết quả `curl -X POST localhost:5001/invocations ...` tới ml-serve.
7. Tab "Dự đoán" trong dashboard `http://localhost:8501` (bản chụp tự động nếu có nằm ở `docs/screens/`).
8. Truy vấn Hive: `SELECT task, model, metric, value FROM nyc.ml_metrics;` qua `./run.sh ml_register` hoặc beeline.

## e. Hạn chế

- **Tip khó đoán:** hầu hết khách chọn mức tip mặc định trên màn hình, nên R² chỉ 0,238 dù đã hơn đường cơ sở. Tip tiền mặt không được ghi nhận nên chỉ học trên thẻ tín dụng.
- **Bất thường không có nhãn thật:** độ chính xác chỉ kiểm chứng bằng bất thường chèn thêm (nhân cước 8, rút thời gian 8 lần, nhân quãng đường 6). AUC cao (0,963) nhưng recall chỉ 17,3% ở ngưỡng gắn cờ 1%, vì nhiều chuyến chèn vẫn nằm trong vùng bình thường (ví dụ chuyến ngắn nhân 6 vẫn là chuyến ngắn). Chuyến bị gắn cờ là chuyến lạ so với số đông, chưa chắc là lỗi.
- **Một năm dữ liệu:** mô hình dự báo chưa thấy mùa vụ năm sau, chỉ có khoảng 8 ngày lễ để học, nên sai số quanh lễ lớn. Tuần dự báo (1 đến 7/1/2025) bắt đầu bằng ngày Năm mới, nên đáng tin ít hơn các tuần thường.
- **Mẫu 1 triệu chuyến:** bài cước và bất thường học trên mẫu khoảng 2,6% của Silver, chia theo thời gian (test là tháng 11 và 12).
- **Cước tham khảo:** mô hình không biết đường đi, ùn tắc hay phụ phí từng chuyến, nên $21,25 cho chuyến 3,2 dặm giờ cao điểm là ước tính trung bình, không phải giá chính xác.


## f. Bổ sung (lần 2): đặc trưng thời gian, tự huấn luyện lại, hot reload

Chi tiết và số liệu nằm trong `docs/ML-AUTO.md`. Tóm tắt các thay đổi so với phần trên:

- Mô hình phục vụ `taxi-trip-estimator` nay nhận `pickup_date` (YYYY-MM-DD) thay cho `pickup_dow`; tự đủ lịch ngày lễ (`calendar.json`) và hệ số xu hướng (`trend.json`). Dịch vụ `ml-serve` chạy `ml/serve.py` (tự nạp lại khi alias champion đổi) thay cho `mlflow models serve`; thêm `GET /version`.
- `ml_metrics` nay nối thêm theo từng lần chạy (cột `retrain_id`, `decision`); thêm các bảng Gold `ml_price_index`, `ml_holiday_effect`, `ml_trend`, `ml_retrain_log`, `ml_drift` (tổng 13 bảng `ml_*`, đã đăng ký trong `sql/register_ml.sql`).
- Lệnh mới: `./run.sh ml_retrain [--force --no-live --min-gain X]`, `ml_rollback <model>`, `ml_history`, `ml_scheduler_up`, `ml_scheduler_stop` (`ml_stop` dừng cả scheduler).
- Dịch vụ mới `ml-scheduler` (profile `serve`): Chủ nhật 02:00 giờ Việt Nam, có bù lịch.
- Kết quả đặc trưng thời gian: dự báo số chuyến tốt hơn (WAPE 15,49% xuống 14,33%); cước kém đi nhẹ (MAE $2,438 lên $2,488) vì `month`/`doy` không ngoại suy sang tháng chưa thấy.

Cập nhật mục e (Hạn chế): ngoài các điểm ở trên, tập kiểm tra của bài cước là tháng 11 và 12 nên đặc trưng theo mùa không được kiểm chứng đúng nghĩa; dữ liệu live chỉ là phát lại mô phỏng; nhận xét về ngày lễ và xu hướng giá chỉ dựa trên một năm dữ liệu.
