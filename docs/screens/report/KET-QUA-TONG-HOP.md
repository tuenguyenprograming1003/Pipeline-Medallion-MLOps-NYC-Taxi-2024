# Kết quả tổng hợp (số thật, mỗi số ghi nguồn)

Sinh bằng `docs/tools/gen_summary.py` ngày 18/12/2026. Số nào không có thì ghi "không có dữ liệu".

## 1. Chất lượng dữ liệu (nguồn: s3://lake/silver/dq_summary, đọc bằng DuckDB)

| Chỉ tiêu | Số dòng | Tỉ lệ |
|---|---:|---:|
| total_rows | 41.169.720 | 100,0% |
| valid_rows | 39.176.672 | 95,159% |
| rejected_rows | 1.993.048 | 4,841% |
| duplicates_removed | 3 | 0,0% |
| clean_rows | 39.176.669 | 95,159% |

Dòng bị loại theo từng lý do (một dòng có thể vi phạm nhiều luật):

| Lý do | Số dòng | Tỉ lệ trên tổng |
|---|---:|---:|
| distance_out_of_range | 777.918 | 1,89% |
| fare_out_of_range | 748.320 | 1,818% |
| total_non_positive | 614.406 | 1,492% |
| duration_under_1min | 501.570 | 1,218% |
| invalid_passenger_count | 401.638 | 0,976% |
| duration_over_6h | 22.023 | 0,053% |
| dropoff_before_pickup | 1.575 | 0,004% |
| negative_tip | 1.331 | 0,003% |
| pickup_outside_2024 | 56 | 0,0% |

## 2. Thời gian từng bước (nguồn: logs/timings.csv, đơn vị giây)

| Bước | Giây |
|---|---:|
| 01_up | 18 |
| 02_upload_data | 1 |
| 03_produce | 47 |
| 04_bronze_stream | 143 |
| 05_bronze_batch | 440 |
| 06_silver | 1224 |
| 07_gold | 182 |
| 08_report | 28 |
| 09_register_hive | 3 |
| **Tổng** | **2086** (34 phút 46 giây) |

## 3. Số bảng và dung lượng trong MinIO (nguồn: liệt kê boto3 toàn bộ bucket)

| Bucket / lớp | Số object | Dung lượng |
|---|---:|---:|
| lake/bronze | 1.014 | 2.575,1 MiB |
| lake/silver | 624 | 1.185,7 MiB |
| lake/_checkpoints | 514 | 1,7 MiB |
| lake/ml_state | 10 | 0,0 MiB |
| lake/gold (28 bảng) | 43 | 0,2 MiB |
| data (13 object: 12 Parquet + CSV) | 13 | 660,9 MiB |
| mlflow | 499 | 99,2 MiB |

Ghi chú: `silver` gồm cả `trips_live_clean` do luồng live ghi thêm sau lần chạy lô.

## 4. KPI chính (nguồn: gold/daily_summary, 366 ngày)

- Tổng chuyến: 39.176.669
- Tổng doanh thu: $1.121.496.091
- Doanh thu trung bình mỗi chuyến: $28,63
- Cước (fare_amount) trung bình theo trọng số chuyến: $19,79

## 5. Registry (nguồn: MLflow REST /registered-models/search, /model-versions/search)

| Model | Số phiên bản | Alias hiện tại |
|---|---:|---|
| taxi-anomaly-detector | 12 | rejected-20261218=v11, previous=v10, champion=v12 |
| taxi-demand-forecaster | 12 | rejected-20261218=v11, previous=v10, champion=v12 |
| taxi-fare-regressor | 11 | rejected-20261218=v10, previous=v9, champion=v11 |
| taxi-tip-regressor | 11 | rejected-20261218=v10, previous=v9, champion=v11 |
| taxi-trip-estimator | 11 | rejected-20261218=v10, previous=v9, champion=v11 |

Tổng: 5 model.

## 6. Kết quả mô hình trong lần chạy gần nhất (nguồn: gold/ml_metrics, retrain_id mới nhất, holdout 17 đến 31/12/2024)

| Bài | Mô hình | Chỉ số | Giá trị | Quyết định |
|---|---|---|---:|---|
| anomaly | isolation_forest | flag_rate_pct | 1.6524 | promoted |
| anomaly | isolation_forest | injected_auc | 0.9661 | promoted |
| anomaly | isolation_forest | injected_false_flag_rate | 0.0151 | promoted |
| anomaly | isolation_forest | injected_recall | 0.2220 | promoted |
| fare | baseline_linear_distance | mae | 3.8498 | promoted |
| fare | baseline_linear_distance | mape_pct | 24.7859 | promoted |
| fare | baseline_linear_distance | r2 | 0.8539 | promoted |
| fare | baseline_linear_distance | rmse | 6.4919 | promoted |
| fare | baseline_linear_distance | wape_pct | 19.4130 | promoted |
| fare | gbm_fare_regressor | mae | 2.7685 | promoted |
| fare | gbm_fare_regressor | mape_pct | 17.6076 | promoted |
| fare | gbm_fare_regressor | r2 | 0.9309 | promoted |
| fare | gbm_fare_regressor | rmse | 4.4654 | promoted |
| fare | gbm_fare_regressor | wape_pct | 13.9603 | promoted |
| forecast | baseline_mean_same_hour_4_weeks | mae | 1310.0670 | promoted |
| forecast | baseline_mean_same_hour_4_weeks | mape_pct | 51.7189 | promoted |
| forecast | baseline_mean_same_hour_4_weeks | r2 | 0.4780 | promoted |
| forecast | baseline_mean_same_hour_4_weeks | rmse | 1825.8571 | promoted |
| forecast | baseline_mean_same_hour_4_weeks | wape_ex_holiday_pct | 20.8225 | promoted |
| forecast | baseline_mean_same_hour_4_weeks | wape_pct | 33.6680 | promoted |
| forecast | baseline_same_hour_last_week | mae | 1405.0327 | promoted |
| forecast | baseline_same_hour_last_week | mape_pct | 53.9812 | promoted |
| forecast | baseline_same_hour_last_week | r2 | 0.3885 | promoted |
| forecast | baseline_same_hour_last_week | rmse | 1976.2365 | promoted |
| forecast | baseline_same_hour_last_week | wape_ex_holiday_pct | 25.1100 | promoted |
| forecast | baseline_same_hour_last_week | wape_pct | 36.1086 | promoted |
| forecast | gbm_hourly_forecaster | mae | 922.5017 | promoted |
| forecast | gbm_hourly_forecaster | mape_pct | 41.4528 | promoted |
| forecast | gbm_hourly_forecaster | r2 | 0.7642 | promoted |
| forecast | gbm_hourly_forecaster | rmse | 1227.0329 | promoted |
| forecast | gbm_hourly_forecaster | wape_ex_holiday_pct | 15.8253 | promoted |
| forecast | gbm_hourly_forecaster | wape_pct | 23.7078 | promoted |
| serving | trip_estimator_serving | fare_mae | 2.7692 | promoted |
| serving | trip_estimator_serving | tip_mae | 7.4471 | promoted |
| tip | baseline_mean_tip_pct | mae | 8.1643 | promoted |
| tip | baseline_mean_tip_pct | mape_pct | 133.2860 | promoted |
| tip | baseline_mean_tip_pct | r2 | -0.0012 | promoted |
| tip | baseline_mean_tip_pct | rmse | 11.3743 | promoted |
| tip | baseline_mean_tip_pct | wape_pct | 32.7150 | promoted |
| tip | gbm_tip_regressor | mae | 6.9948 | promoted |
| tip | gbm_tip_regressor | mape_pct | 116.0682 | promoted |
| tip | gbm_tip_regressor | r2 | 0.2469 | promoted |
| tip | gbm_tip_regressor | rmse | 9.8648 | promoted |
| tip | gbm_tip_regressor | wape_pct | 28.0286 | promoted |

Chú ý: lần chạy gần nhất là lần "baseline sạch" ép thăng hạng (`--force --no-live --min-gain=-1`), nên cột Quyết định là `promoted` bất kể hơn thua.
