Ngày giờ chụp: 2026-12-18, từ 14:24 đến khoảng 18:00 (giờ Việt Nam)
Số ảnh: 115 ảnh PNG, 60 file văn bản gốc trong text/
Dịch vụ đã chạy: dashboard, kafka, minio, ml-scheduler, ml-serve, mlflow, mlflow-postgres, spark-master, spark-thrift; bật tạm: live (đã dừng), kafka-ui (đã xóa)

| STT | Tên file | Nội dung ảnh | Nguồn (URL/lệnh) | Mục báo cáo gợi ý | Thời điểm chụp (giờ VN) |
|---|---|---|---|---|---|
| 1 | 60_cau-truc-thu-muc.png | Cấu trúc thư mục dự án | lệnh terminal / file cấu hình (text/) | Môi trường | 2026-12-18 16:17 |
| 2 | 61a_compose-minio-kafka.png | docker-compose: MinIO và Kafka | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 3 | 61b_compose-spark.png | docker-compose: Spark master và Thrift | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 4 | 61c_compose-dashboard.png | docker-compose: dashboard, producer | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 5 | 61d_compose-ml-1.png | docker-compose: nhóm dịch vụ ML (phần 1) | mã nguồn trong repo (có số dòng) | MLOps | 2026-12-18 16:51 |
| 6 | 61e_compose-ml-2.png | docker-compose: nhóm dịch vụ ML (phần 2) | mã nguồn trong repo (có số dòng) | MLOps | 2026-12-18 16:51 |
| 7 | 62a_dockerfile-spark.png | Dockerfile Spark | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 8 | 62b_dockerfile-dashboard.png | Dockerfile dashboard | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 9 | 62c_dockerfile-producer.png | Dockerfile producer | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 10 | 62d_dockerfile-ml.png | Dockerfile ML (phiên bản ghim) | mã nguồn trong repo (có số dòng) | MLOps | 2026-12-18 16:51 |
| 11 | 62e_dashboard-requirements.png | requirements của dashboard | mã nguồn trong repo (có số dòng) | Môi trường | 2026-12-18 16:51 |
| 12 | 63_bien-cau-hinh.png | Biến cấu hình .env (chỉ các khóa không nhạy cảm) | lệnh terminal / file cấu hình (text/) | Môi trường | 2026-12-18 16:17 |
| 13 | 64_docker-images-volumes.png | Docker images và volumes đang dùng | lệnh terminal / file cấu hình (text/) | Môi trường | 2026-12-18 16:17 |
| 14 | 65_du-lieu-nguon.png | Dữ liệu nguồn: 12 file Parquet 2024 | lệnh terminal / file cấu hình (text/) | Dữ liệu | 2026-12-18 16:17 |
| 15 | 66_ho-so-du-lieu-duckdb.png | Hồ sơ dữ liệu nguồn bằng DuckDB | lệnh terminal / file cấu hình (text/) | Dữ liệu | 2026-12-18 16:17 |
| 16 | 67a_log-01-up.png | Log bước 1: khởi động dịch vụ | logs/ của lần chạy pipeline (text/) | Pipeline | 2026-12-18 16:17 |
| 17 | 67b_log-02-upload.png | Log bước 2: nạp dữ liệu lên MinIO | logs/ của lần chạy pipeline (text/) | Pipeline | 2026-12-18 16:17 |
| 18 | 67c_log-03-produce.png | Log bước 3: producer đẩy vào Kafka | logs/ của lần chạy pipeline (text/) | Bronze | 2026-12-18 16:17 |
| 19 | 67d_log-04-bronze-stream.png | Log bước 4: Bronze streaming | logs/ của lần chạy pipeline (text/) | Bronze | 2026-12-18 16:17 |
| 20 | 67e_log-05-bronze-batch.png | Log bước 5: Bronze batch | logs/ của lần chạy pipeline (text/) | Bronze | 2026-12-18 16:17 |
| 21 | 67f_log-06-silver.png | Log bước 6: Silver (kiểm tra chất lượng, khử trùng) | logs/ của lần chạy pipeline (text/) | Silver | 2026-12-18 16:17 |
| 22 | 67g_log-07-gold.png | Log bước 7: Gold | logs/ của lần chạy pipeline (text/) | Gold | 2026-12-18 16:17 |
| 23 | 67h_log-08-report.png | Log bước 8: báo cáo | logs/ của lần chạy pipeline (text/) | Kết quả | 2026-12-18 16:17 |
| 24 | 67i_log-09-register-hive.png | Log bước 9: đăng ký bảng Hive | logs/ của lần chạy pipeline (text/) | Hive | 2026-12-18 16:17 |
| 25 | 68a_code-producer.png | Mã producer | mã nguồn trong repo (có số dòng) | Bronze | 2026-12-18 16:51 |
| 26 | 68b_code-bronze-stream.png | Mã Bronze streaming | mã nguồn trong repo (có số dòng) | Bronze | 2026-12-18 16:51 |
| 27 | 68c_code-silver-dq.png | Mã Silver: cổng chất lượng dữ liệu (dòng 84-143) | mã nguồn trong repo (có số dòng) | Silver | 2026-12-18 16:51 |
| 28 | 68d_code-gold.png | Mã Gold | mã nguồn trong repo (có số dòng) | Gold | 2026-12-18 16:51 |
| 29 | 68e_code-live-stream.png | Mã live stream | mã nguồn trong repo (có số dòng) | Live | 2026-12-18 16:51 |
| 30 | 68f_code-register-gold-sql.png | SQL đăng ký bảng Gold vào Hive | mã nguồn trong repo (có số dòng) | Hive | 2026-12-18 16:51 |
| 31 | 68g_code-train-fare.png | Mã huấn luyện mô hình cước (dòng 476-535) | mã nguồn trong repo (có số dòng) | MLOps | 2026-12-18 16:51 |
| 32 | 68h_code-train-registry.png | Mã đăng ký Registry (dòng 190-250) | mã nguồn trong repo (có số dòng) | MLOps | 2026-12-18 16:51 |
| 33 | 68i_code-retrain-decide.png | Mã quyết định thăng hạng (retrain.py dòng 73-130) | mã nguồn trong repo (có số dòng) | Tự huấn luyện lại | 2026-12-18 16:51 |
| 34 | 68j_code-serve-reload.png | Mã serve và nạp lại mô hình (dòng 30-85) | mã nguồn trong repo (có số dòng) | MLOps | 2026-12-18 16:51 |
| 35 | 69_kafka-hive-cau-hinh.png | Cấu hình Kafka và Hive | lệnh terminal / file cấu hình (text/) | Môi trường | 2026-12-18 16:17 |
| 36 | 01_trang-chao.png | Dashboard: trang chào | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:19 |
| 37 | 02_tong-quan.png | Dashboard: tab Tổng quan | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:19 |
| 38 | 03_theo-gio.png | Dashboard: tab Theo giờ | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:19 |
| 39 | 04_khu-vuc.png | Dashboard: tab Khu vực | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:19 |
| 40 | 04c_hover-bieu-do-tron.png | Biểu đồ tròn cơ cấu doanh thu: hover lát Manhattan | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:38 |
| 41 | 05_thanh-toan.png | Dashboard: tab Thanh toán | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:20 |
| 42 | 06_mo-rong.png | Dashboard: tab Mở rộng | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:21 |
| 43 | 07a_du-doan-kpi.png | Tab Dự đoán: KPI mô hình | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:21 |
| 44 | 07b_du-doan-du-bao-7-ngay.png | Tab Dự đoán: dự báo nhu cầu 7 ngày | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:21 |
| 45 | 07c_du-doan-du-bao-kiem-tra-60-ngay.png | Tab Dự đoán: kiểm tra 60 ngày | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:21 |
| 46 | 07d_du-doan-uoc-tinh-ngay-thuong.png | Ước tính cước ngày thường (05/01/2027) | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:25 |
| 47 | 07e_du-doan-uoc-tinh-25-12-2026.png | Ước tính cước ngày Giáng sinh (25/12/2026) | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:25 |
| 48 | 07f_du-doan-cuoc-theo-ngay.png | Cước ước tính theo ngày | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:25 |
| 49 | 07g_du-doan-ngay-le.png | Hiệu ứng ngày lễ | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:25 |
| 50 | 07h_du-doan-chi-so-gia.png | Chỉ số giá | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:26 |
| 51 | 07i_du-doan-tu-huan-luyen-lai.png | Tự huấn luyện lại: lịch sử và trạng thái | http://localhost:8501 (tab tương ứng) | Tự huấn luyện lại | 2026-12-18 16:37 |
| 52 | 07j_du-doan-chat-luong-uoc-tinh.png | Chất lượng ước tính | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:27 |
| 53 | 07k_du-doan-chuyen-bat-thuong.png | Chuyến bất thường | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:27 |
| 54 | 07l_du-doan-quan-ly-mo-hinh.png | Quản lý mô hình (champion/previous) | http://localhost:8501 (tab tương ứng) | Dự đoán | 2026-12-18 16:37 |
| 55 | 08_chat-luong.png | Dashboard: tab Chất lượng dữ liệu | http://localhost:8501 (tab tương ứng) | Dashboard | 2026-12-18 16:27 |
| 56 | 10_mlflow-trang-chu.png | MLflow: trang chủ các experiment | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:38 |
| 57 | 11a_mlflow-runs-taxi-anomaly.png | MLflow: runs của experiment taxi-anomaly (bản a) | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:38 |
| 58 | 11a_mlflow-runs-taxi-demand-forecast.png | MLflow: danh sách runs | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:49 |
| 59 | 11b_mlflow-runs-taxi-fare-tip.png | MLflow: runs taxi-fare-tip | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:49 |
| 60 | 11c_mlflow-runs-taxi-anomaly.png | MLflow: runs (experiment khác) | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:49 |
| 61 | 11c_mlflow-runs-taxi-demand-forecast.png | MLflow: runs (experiment khác) | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:38 |
| 62 | 11d_mlflow-runs-Default.png | MLflow: experiment Default | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:38 |
| 63 | 12_mlflow-compare.png | MLflow: so sánh runs | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:44 |
| 64 | 13_mlflow-run-gbm-fare.png | MLflow: chi tiết run GBM cước | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:45 |
| 65 | 14a_kafkaui-topics.png | Kafka UI: danh sách topic (taxi.trips.live 288.800 message) | http://localhost:8080 (Kafka UI, bật tạm) | Kafka | 2026-12-18 16:50 |
| 66 | 14a_mlflow-artifact-fare-scatter.png | MLflow artifact: biểu đồ phân tán cước | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:39 |
| 67 | 14b_kafkaui-messages.png | Kafka UI: nội dung message của topic live | http://localhost:8080 (Kafka UI, bật tạm) | Kafka | 2026-12-18 16:50 |
| 68 | 14b_mlflow-artifact-forecast.png | MLflow artifact: biểu đồ dự báo | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:39 |
| 69 | 14c_kafkaui-brokers.png | Kafka UI: brokers (1 broker, 6/6 phân vùng online) | http://localhost:8080 (Kafka UI, bật tạm) | Kafka | 2026-12-18 16:50 |
| 70 | 15_mlflow-registry.png | MLflow: Model Registry | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:46 |
| 71 | 16a_mlflow-model-taxi-trip-estimator.png | Registry: taxi-trip-estimator (alias champion/previous/rejected) | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:46 |
| 72 | 16b_mlflow-model-taxi-demand-forecaster.png | Registry: taxi-demand-forecaster | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:46 |
| 73 | 16c_mlflow-model-taxi-fare-regressor.png | Registry: taxi-fare-regressor | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:46 |
| 74 | 17_mlflow-version-estimator.png | Registry: một phiên bản của estimator | http://localhost:5050 (MLflow) | MLflow | 2026-12-18 16:46 |
| 75 | 20_minio-buckets.png | MinIO: các bucket data, lake, mlflow | http://localhost:9001 (MinIO console) | MinIO | 2026-12-18 16:40 |
| 76 | 21_minio-lake.png | MinIO: bucket lake | http://localhost:9001 (MinIO console) | MinIO | 2026-12-18 16:40 |
| 77 | 22_minio-silver-trips-clean.png | MinIO: silver/trips_clean theo tháng | http://localhost:9001 (MinIO console) | Silver | 2026-12-18 16:51 |
| 78 | 23_minio-gold.png | MinIO: các bảng Gold | http://localhost:9001 (MinIO console) | Gold | 2026-12-18 16:51 |
| 79 | 24_minio-mlflow-artifacts.png | MinIO: artifact của MLflow | http://localhost:9001 (MinIO console) | MLflow | 2026-12-18 16:51 |
| 80 | 25_minio-checkpoints.png | MinIO: checkpoint streaming | http://localhost:9001 (MinIO console) | Bronze | 2026-12-18 16:51 |
| 81 | 26_minio-data.png | MinIO: bucket data (Parquet nguồn) | http://localhost:9001 (MinIO console) | Dữ liệu | 2026-12-18 16:40 |
| 82 | 30_truc-tiep.png | Trang Trực tiếp: 315,9 nghìn chuyến đã nhận | http://localhost:8501 (trang Trực tiếp) | Live | 2026-12-18 16:44 |
| 83 | 31_truc-tiep-sau-40s.png | Trang Trực tiếp sau khoảng 40 giây: 321,7 nghìn chuyến | http://localhost:8501 (trang Trực tiếp) | Live | 2026-12-18 16:45 |
| 84 | 32_spark-jobs.png | Spark UI: Jobs | Spark UI cổng 4040 (Jobs/Stages/SQL/Streaming) | Live | 2026-12-18 16:46 |
| 85 | 32b_spark-stages.png | Spark UI: Stages | Spark UI cổng 4040 (Jobs/Stages/SQL/Streaming) | Live | 2026-12-18 16:46 |
| 86 | 32c_spark-sql.png | Spark UI: SQL / DataFrame | Spark UI cổng 4040 (Jobs/Stages/SQL/Streaming) | Live | 2026-12-18 16:46 |
| 87 | 33_spark-streaming.png | Spark UI: Structured Streaming (bronze_live, silver_live) | Spark UI cổng 4040 (Jobs/Stages/SQL/Streaming) | Live | 2026-12-18 16:46 |
| 88 | 34_producer-log.png | Log producer live | lệnh terminal / file cấu hình (text/) | Live | 2026-12-18 16:46 |
| 89 | 40_docker-compose-ps.png | docker compose ps: các dịch vụ đang chạy | lệnh terminal (xem text/40_docker-compose-ps.txt) | Kết quả | 2026-12-18 16:09 |
| 90 | 41_timings.png | Thời gian từng bước (timings.csv, tổng 2086 giây) | lệnh terminal (xem text/41_timings.txt) | Kết quả | 2026-12-18 16:09 |
| 91 | 42_kafka-offsets.png | Offset các topic Kafka | lệnh terminal (xem text/42_kafka-offsets.txt) | Kafka | 2026-12-18 16:46 |
| 92 | 43a_hive-show-tables.png | Hive: SHOW TABLES | lệnh terminal (xem text/43a_hive-show-tables.txt) | Hive | 2026-12-18 16:10 |
| 93 | 43b_hive-demo.png | Hive: truy vấn demo | lệnh terminal (xem text/43b_hive-demo.txt) | Hive | 2026-12-18 16:10 |
| 94 | 43c_hive-mo-rong.png | Hive: truy vấn mở rộng | lệnh terminal (xem text/43c_hive-mo-rong.txt) | Hive | 2026-12-18 16:10 |
| 95 | 44a_hive-ml-metrics.png | Hive: ml_metrics | lệnh terminal (xem text/44a_hive-ml-metrics.txt) | Hive | 2026-12-18 16:10 |
| 96 | 44b_hive-retrain-log.png | Hive: ml_retrain_log (có hàng error từ lần chạy dev) | lệnh terminal (xem text/44b_hive-retrain-log.txt) | Tự huấn luyện lại | 2026-12-18 16:21 |
| 97 | 44c_hive-holiday.png | Hive: ml_holiday_effect | lệnh terminal (xem text/44c_hive-holiday.txt) | Hive | 2026-12-18 16:15 |
| 98 | 44d_hive-drift.png | Hive: ml_drift | lệnh terminal (xem text/44d_hive-drift.txt) | Hive | 2026-12-18 16:15 |
| 99 | 44e_hive-anomalies.png | Hive: ml_anomaly_* | lệnh terminal (xem text/44e_hive-anomalies.txt) | Hive | 2026-12-18 16:15 |
| 100 | 45_medallion-duckdb.png | Số liệu Medallion đối chiếu bằng DuckDB | lệnh terminal (xem text/45_medallion-duckdb.txt) | Kết quả | 2026-12-18 16:16 |
| 101 | 46_ml-serve.png | Gọi ml-serve (/ping, /version, /invocations) | lệnh terminal (xem text/46_ml-serve.txt) | MLOps | 2026-12-18 16:16 |
| 102 | 47_registry.png | Registry: bảng phiên bản và alias | lệnh terminal (xem text/47_registry.txt) | MLOps | 2026-12-18 16:16 |
| 103 | 48_ml-history-status.png | Lịch sử và trạng thái tự huấn luyện lại | lệnh terminal (xem text/48_ml-history-status.txt) | Tự huấn luyện lại | 2026-12-18 16:16 |
| 104 | 49_test-lich-scheduler.png | Kiểm thử logic lịch scheduler | lệnh terminal (xem text/49_test-lich-scheduler.txt) | Tự huấn luyện lại | 2026-12-18 16:16 |
| 105 | 50_log-gold_extra.png | Log chạy: gold extra | lệnh terminal (xem text/50_log-gold_extra.txt) | Log | 2026-12-18 16:16 |
| 106 | 50_log-ml_train.png | Log chạy: ml train | lệnh terminal (xem text/50_log-ml_train.txt) | Log | 2026-12-18 16:16 |
| 107 | 50_log-ml_up.png | Log chạy: ml up | lệnh terminal (xem text/50_log-ml_up.txt) | Log | 2026-12-18 16:16 |
| 108 | 50a_log-retrain-bo-qua.png | Log retrain: bỏ qua do không có dữ liệu mới | lệnh terminal (xem text/50a_log-retrain-bo-qua.txt) | Tự huấn luyện lại | 2026-12-18 16:16 |
| 109 | 50b_log-retrain-thang-hang.png | Log retrain: thăng hạng | lệnh terminal (xem text/50b_log-retrain-thang-hang.txt) | Tự huấn luyện lại | 2026-12-18 16:16 |
| 110 | 50c_log-retrain-tu-choi.png | Log retrain: từ chối | lệnh terminal (xem text/50c_log-retrain-tu-choi.txt) | Tự huấn luyện lại | 2026-12-18 16:16 |
| 111 | 51_checkpoint-moi-nhat.png | Checkpoint retrain mới nhất | lệnh terminal (xem text/51_checkpoint-moi-nhat.txt) | Tự huấn luyện lại | 2026-12-18 16:16 |
| 112 | 52_aws-s3-ls.png | aws s3 ls các bucket | lệnh terminal (xem text/52_aws-s3-ls.txt) | MinIO | 2026-12-18 16:16 |
| 113 | 80_kien-truc-tong-the.png | Sơ đồ kiến trúc tổng thể | sơ đồ tự vẽ (docs/tools/gen_diagrams.py) | Sơ đồ | 2026-12-18 16:40 |
| 114 | 81_luong-mlops.png | Sơ đồ luồng MLOps và vòng huấn luyện lại hàng tuần | sơ đồ tự vẽ (docs/tools/gen_diagrams.py) | Sơ đồ | 2026-12-18 16:40 |
| 115 | 82_medallion-so-lieu-that.png | Sơ đồ Medallion với số liệu thật | sơ đồ tự vẽ (docs/tools/gen_diagrams.py) | Sơ đồ | 2026-12-18 16:40 |

Ghi chú quan trọng:
- Ảnh 30 "Chuyến đã nhận" = 315,9 nghìn; ảnh 31 (sau khoảng 40 giây) = 321,7 nghìn. Cả hai đều nhãn "Đang nhận dữ liệu". Dữ liệu live là phát lại dữ liệu 2024 với thời gian đổi thành hiện tại (mô phỏng).
- Ảnh 61b (compose Spark) đã che tham số master và mật khẩu mặc định; ảnh code 68x ghi kèm số dòng trong tiêu đề ảnh.
- Ảnh 14a/14b có hai nhóm trùng tiền tố: 14a_kafkaui-* (Kafka UI) và 14a_mlflow-* (artifact MLflow).
- Kafka UI: taxi.trips.raw hiện 0 message (đã hết hạn lưu giữ), taxi.trips.live 288.800 message, khoảng 20 MB.

Phần cần chụp tay (mục I, không tự động được): Docker Desktop > Containers; Docker Desktop > Volumes; Docker Desktop > Settings > Resources; Activity Monitor (CPU/bộ nhớ khi chạy pipeline).
