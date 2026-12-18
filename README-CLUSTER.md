# Bản MinIO + cụm nhiều máy (ZeroTier)

Kiến trúc: máy MASTER chạy Kafka, MinIO, Spark master (cũng là driver), Thrift (Hive SQL), dashboard.
3 máy WORKER chỉ chạy một container `spark-worker`. Dữ liệu dùng chung nằm trong MinIO
(`s3a://data` cho dữ liệu gốc, `s3a://lake` cho Bronze/Silver/Gold). Các máy gọi nhau bằng IP ZeroTier.

## A. Máy MASTER (một lần)
1. Mở `.env`, điền IP ZeroTier thật của master và 3 worker (`MASTER_IP`, `WORKER1_IP`...).
   Đổi `MINIO_PASSWORD` nếu muốn.
2. Chạy: `chmod +x run.sh && ./run.sh up` (bật Kafka, MinIO, Spark master, Thrift, dashboard).

## B. Mỗi máy WORKER (làm trên máy của từng bạn)
1. Cài Docker Desktop (hoặc Docker Engine), cài ZeroTier và tham gia mạng.
2. Nhận thư mục này (hoặc chỉ cần 2 file `docker-compose.worker.yml` và `.env.worker.example`).
3. Sao chép `.env.worker.example` thành `.env.worker`, sửa `WORKER_ID` (1, 2 hoặc 3), `MASTER_IP`,
   và 2 dòng `PEER` (tên + IP của 2 worker còn lại).
4. Chạy: `docker compose -f docker-compose.worker.yml --env-file .env.worker up -d`
5. Mở tường lửa cho các cổng 7078, 7080, 8081 nếu hệ điều hành chặn.

Kiểm tra: mở `http://<MASTER_IP>:8080` trên máy master, phải thấy 3 worker ở trạng thái ALIVE.

## C. Chạy pipeline (trên máy MASTER)
```bash
./run.sh all          # reset -> up -> upload dữ liệu -> producer -> Bronze -> Silver -> Gold -> Hive
```
Hoặc từng bước: `up`, `upload`, `produce`, `bronze`, `bronze_batch`, `silver`, `gold`, `register`, `demo`.
Mặc định `.env` chỉ xử lý 3 tháng đầu (khoảng 9,5 triệu dòng) vì dữ liệu phải đi qua Internet giữa các máy.
Muốn chạy cả năm, đặt `ALL_MONTHS="01 02 03 04 05 06 07 08 09 10 11 12"` (sẽ chậm hơn nhiều).

## D. Giao diện
| URL | Nội dung |
|---|---|
| http://localhost:8080 | Spark Master: các worker, ứng dụng đang chạy |
| http://localhost:4040 | Spark UI khi job đang chạy |
| http://localhost:9001 | MinIO console: bucket data, lake |
| http://localhost:8501 | Dashboard |
| `./run.sh demo` | Truy vấn Hive SQL qua beeline |

## E. Xử lý sự cố
- **Job treo ở "Initial job has not accepted any resources"**: chưa có worker nào ALIVE hoặc executor không đủ RAM.
  Giảm `EXECUTOR_MEMORY` trong `.env` (phải nhỏ hơn `WORKER_MEMORY` của máy yếu nhất) hoặc giảm `TOTAL_CORES`.
- **Executor không kết nối về driver / "Connection refused"**: kiểm tra tường lửa ở máy master (cổng 7077, 7078, 7079,
  9000, 9092) và ở máy worker (7078, 7080). Đảm bảo `ping <IP>` giữa các máy vẫn thông.
- **Spark báo không phân giải được `spark-worker-N`**: IP trong `.env` của master sai hoặc thiếu.
- **Chậm**: bình thường khi các máy ở khác nhà, dữ liệu đi qua Internet. Thu nhỏ `ALL_MONTHS`.
- **Làm lại từ đầu**: `./run.sh reset`.
