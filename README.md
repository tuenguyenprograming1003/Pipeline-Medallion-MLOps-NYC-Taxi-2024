# NYC Yellow Taxi 2024 — Medallion Pipeline bằng Docker

```
Parquet 2024 ─▶ Producer ─▶ Kafka ─▶ BRONZE (JSON thô) ─▶ Spark ETL ─▶ SILVER (sạch + DQ)
   (tháng 01-03)   (Python)  (KRaft)        ▲                              │
Parquet (tháng 04-12) ── nạp batch ─────────┘                              ▼
                                              Spark SQL ─▶ GOLD ─▶ Spark Thrift Server (beeline/HiveQL) + Dashboard
```

## Clone và chạy

```bash
git clone https://github.com/tuenguyenprograming1003/Pipeline-Medallion-MLOps-NYC-Taxi-2024.git
cd Pipeline-Medallion-MLOps-NYC-Taxi-2024
cp .env.example .env        # rồi sửa .env (xem bên dưới)
```

Cấu trúc thư mục mong đợi (thư mục `data/` và `minio/` nằm CÙNG CẤP với thư mục dự án, theo `DATA_DIR=../data` và `MINIO_DIR=../minio`):

```
nyc_taxi/
├── data/      12 file yellow_tripdata_2024-01..12.parquet + taxi_zone_lookup.csv (tự tải, repo không chứa)
├── minio/     dữ liệu MinIO (tự tạo khi chạy)
└── <thư mục repo vừa clone>/
```

## 1. Cài đặt một lần

1. Docker Desktop (hoặc Docker Engine + Compose v2). Cấp RAM **12 GB**, CPU **>= 6**, Swap 2 GB. Trên macOS nhớ chia sẻ ổ chứa `data/` và `minio/` trong Settings > Resources > File sharing.
2. Tải dữ liệu NYC TLC Yellow Taxi 2024 (12 file Parquet) vào `data/`, và bảng khu vực. Trang gốc: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page — hoặc tải thẳng từ các link dưới đây:

   ```bash
   mkdir -p ../data
   # 12 file dữ liệu chuyến (2024-01 .. 2024-12)
   for m in 01 02 03 04 05 06 07 08 09 10 11 12; do
     curl -L -o "../data/yellow_tripdata_2024-$m.parquet" \
       "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-$m.parquet"
   done
   # bảng tra cứu khu vực
   curl -L -o ../data/taxi_zone_lookup.csv https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv
   ```

   Link tải trực tiếp từng tháng (cùng nguồn cloudfront chính thức của NYC TLC):
   `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet` …
   `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-12.parquet`

   Gợi ý: chạy thử chỉ cần vài tháng đầu (xem `ALL_MONTHS`/`STREAM_MONTHS` ở bước 3); không bắt buộc tải đủ 12 file.
3. Sửa `.env`:
   - Chạy một máy: bỏ qua các dòng `MASTER_IP`/`WORKER*_IP` (chỉ cần cho chế độ cụm nhiều máy, xem `README-CLUSTER.md`).
   - Đổi `MINIO_PASSWORD`.
   - `ALL_MONTHS` và `STREAM_MONTHS` mặc định chỉ xử lý vài tháng để chạy thử; muốn đủ cả năm đặt `ALL_MONTHS="01 02 03 04 05 06 07 08 09 10 11 12"` và `STREAM_MONTHS="01 02 03"` (hoặc theo ý bạn).
   - Máy ít RAM: giảm `EXECUTOR_MEMORY` (ví dụ 2g) và `TOTAL_CORES`.

Chạy toàn bộ:

```bash
chmod +x run.sh
./run.sh all          # pipeline dữ liệu: Kafka -> Bronze -> Silver -> Gold -> Hive
./run.sh ml_up        # MLflow + Postgres (cổng 5050)
./run.sh ml_train     # huấn luyện 3 bài toán, đăng ký Registry
./run.sh ml_serve     # ml-serve (cổng 5001) cho tab "Dự đoán"
./run.sh ml_scheduler_up   # tự huấn luyện lại hàng tuần (Chủ nhật 02:00 giờ Việt Nam)
```

`./run.sh all` sẽ reset lake, bật container, producer đẩy dữ liệu vào Kafka, Bronze streaming và batch, Silver, Gold, báo cáo số dòng, đăng ký bảng Hive. Thời gian từng bước lưu ở `logs/timings.csv`. Thứ tự các lệnh ML có thể khác tùy bản; xem `./run.sh` để biết đủ lệnh, và `docs/ML-AUTO.md`, `docs/ML-RUNLOG.md` cho phần MLOps.

Lưu ý: `./run.sh all` và `reset` xóa dữ liệu lake cũ. Dashboard: http://localhost:8501, MLflow: http://localhost:5050.

## 2. Chạy từng bước (để chụp ảnh báo cáo)

| Lệnh | Việc làm |
|---|---|
| `./run.sh up` | Bật Kafka, Spark master/worker, Thrift server, dashboard |
| `./run.sh produce` | Producer đẩy tháng trong `STREAM_MONTHS` vào topic `taxi.trips.raw` |
| `./run.sh bronze` | Spark đọc Kafka → ghi Bronze |
| `./run.sh bronze_batch` | Nạp các tháng còn lại thẳng vào Bronze |
| `./run.sh silver` | Parse, làm sạch, DQ gate, khử trùng |
| `./run.sh gold` | Spark SQL tạo các bảng Gold |
| `./run.sh report` | Đếm số dòng từng lớp |
| `./run.sh register` | Đăng ký bảng Gold vào metastore (Hive SQL) |
| `./run.sh demo` | Chạy 7 truy vấn mẫu bằng beeline |
| `./run.sh status` / `down` / `reset` | Xem trạng thái / tắt / xóa sạch lake |

Chạy thử nhanh 1 tháng trước: `STREAM_MONTHS="01" ./run.sh all`.

## 3. Giao diện để chụp màn hình

| URL | Nội dung |
|---|---|
| http://localhost:8080 | Spark Master: worker, ứng dụng đã chạy |
| http://localhost:4040 | Spark UI của job đang chạy (stage, task) |
| http://localhost:8501 | Dashboard (KPI, xu hướng, heatmap, top khu vực, DQ, xem bảng trong MinIO ở tab "Kho MinIO") |
| http://localhost:8089 | Kafka UI (chạy `docker compose --profile ui up -d kafka-ui`) |
| `./run.sh demo` | Kết quả truy vấn Hive SQL qua beeline (cổng 10000) |

Gợi ý bằng chứng cho báo cáo: (1) `docker compose ps`; (2) log producer (msg/s); (3) Kafka UI với topic; (4) `ls` thư mục `lake/bronze|silver|gold`; (5) bảng DQ summary; (6) bảng `pipeline_counts`; (7) Spark UI; (8) dashboard; (9) `logs/timings.csv`.

## 4. Thiết kế

- **Bronze**: giữ nguyên bản ghi gốc dưới dạng chuỗi JSON (`value`) cùng metadata Kafka (topic, partition, offset, kafka_ts, ingest_ts). Không sửa gì ở lớp này.
  `bronze/trips_kafka` (streaming) và `bronze/trips_batch` (nạp thẳng) tách thư mục vì sink streaming giữ `_spark_metadata`.
- **Silver**: `from_json` với schema tường minh, đổi tên snake_case, tính `trip_minutes`; gắn danh sách `reject_reasons` (timestamp lỗi, drop-off trước pick-up, ngoài năm 2024, quãng đường/cước/thời lượng bất thường, zone ngoài 1–265, số khách ngoài 1–6, tip âm); khử trùng theo 7 cột khóa. Dòng bị loại được lưu ở `silver/trips_rejected`, thống kê ở `silver/dq_summary`.
- **Gold**: `daily_summary`, `hourly_demand`, `zone_revenue`, `top_routes`, `payment_monthly`.
- **Hive**: dùng **Spark Thrift Server** (giao thức HiveServer2, kết nối bằng beeline/JDBC) với metastore Derby nhúng, thay cho container Hive riêng để tránh lỗi tương thích phiên bản. Nên nói rõ điều này trong báo cáo.

## 5. Xử lý sự cố

- **Container Spark bị kill / OOM**: giảm `WORKER_MEMORY`, `EXECUTOR_MEMORY` trong `.env` (ví dụ 4g / 3g), hoặc tăng RAM Docker Desktop.
- **`mounts denied` / không thấy `/data`**: chưa chia sẻ `/Volumes` trong Docker Desktop.
- **Producer chậm**: đây là thông số cần đo; dùng `STREAM_MONTHS="01"` để ước lượng rồi nhân lên.
- **Cổng bị chiếm** (8080, 8501, 10000): đổi cổng bên trái trong `docker-compose.yml`.
- **Làm lại từ đầu**: `./run.sh reset`.
