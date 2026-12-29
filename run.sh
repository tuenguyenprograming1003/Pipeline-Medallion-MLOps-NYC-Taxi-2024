#!/usr/bin/env bash
# Điều khiển pipeline NYC Taxi (bản MinIO + cụm nhiều máy) trên máy MASTER.
# Dùng:  ./run.sh all | up | upload | produce | bronze | bronze_batch | silver | gold | register | report | demo | status | down | reset
#        LIVE (stream liên tục): live_start | live_status | live_stop | live_register
#        ML (MLflow): ml_up | ml_train [--task all|forecast|fare|anomaly --sample N] | ml_register | ml_serve | ml_stop
#        RETRAIN: ml_retrain [--force --no-live --min-gain X] | ml_rollback <model> | ml_history | ml_scheduler_up | ml_scheduler_stop
set -euo pipefail
cd "$(dirname "$0")"

# Giá trị truyền từ dòng lệnh (STREAM_MONTHS=01 ./run.sh all) được ưu tiên hơn .env
_SM="${STREAM_MONTHS:-}"; _AM="${ALL_MONTHS:-}"
set -a; source .env; set +a
[ -n "$_SM" ] && STREAM_MONTHS="$_SM"
[ -n "$_AM" ] && ALL_MONTHS="$_AM"
ALL_MONTHS="${ALL_MONTHS:-01 02 03 04 05 06 07 08 09 10 11 12}"
STREAM_MONTHS="${STREAM_MONTHS:-01}"
mkdir -p logs "${MINIO_DIR}"

BATCH_MONTHS=""
for m in $ALL_MONTHS; do
  case " $STREAM_MONTHS " in *" $m "*) ;; *) BATCH_MONTHS="$BATCH_MONTHS $m";; esac
done
BATCH_MONTHS="${BATCH_MONTHS# }"

S3_CONF=(
  --conf spark.hadoop.fs.s3a.endpoint=http://minio:9000
  --conf "spark.hadoop.fs.s3a.access.key=${MINIO_USER}"
  --conf "spark.hadoop.fs.s3a.secret.key=${MINIO_PASSWORD}"
  --conf spark.hadoop.fs.s3a.path.style.access=true
  --conf spark.hadoop.fs.s3a.connection.ssl.enabled=false
  --conf spark.hadoop.fs.s3a.impl=org.apache.hadoop.fs.s3a.S3AFileSystem
  --conf spark.hadoop.mapreduce.fileoutputcommitter.algorithm.version=2
)

submit() {  # submit <file.py> [args...]   (thư viện S3 và Kafka đã có sẵn trong image ./spark)
  local job=$1; shift
  docker compose exec -T spark-master /opt/spark/bin/spark-submit \
    --master "${SPARK_MASTER:-spark://spark-master:7077}" --deploy-mode client \
    --driver-memory "${DRIVER_MEMORY:-1g}" --executor-memory "${EXECUTOR_MEMORY}" --total-executor-cores "${TOTAL_CORES}" \
    --conf spark.jars.ivy=/ivy \
    --conf spark.driver.host=spark-master --conf spark.driver.bindAddress=0.0.0.0 \
    --conf spark.driver.port=7078 --conf spark.driver.blockManager.port=7079 \
    --conf spark.blockManager.port=7080 \
    --conf spark.sql.session.timeZone=UTC \
    --conf spark.sql.shuffle.partitions=48 \
    "${S3_CONF[@]}" \
    "/opt/jobs/${job}" "$@"
}

timed() {
  local name=$1; shift
  local t0; t0=$(date +%s)
  echo "▶ ${name}"
  "$@" 2>&1 | tee "logs/${name}.log"
  local t1; t1=$(date +%s)
  echo "${name},$((t1 - t0))" >> logs/timings.csv
  echo "✔ ${name}: $((t1 - t0))s"
}

cmd_up() {
  docker compose up -d --build --wait kafka minio spark-master spark-thrift dashboard
  docker compose run --rm minio-init
}
cmd_upload()  { docker compose run --rm uploader; }
cmd_produce() { docker compose run --rm producer python producer.py --months ${1:-$STREAM_MONTHS}; }
cmd_bronze()  { submit bronze_stream.py; }
cmd_bronze_batch() { submit bronze_batch.py ${1:-$BATCH_MONTHS}; }
cmd_silver()  { submit silver.py; }
cmd_gold()    { submit gold.py; }
cmd_report()  { submit report.py; }
cmd_gold_extra() { submit gold_extra.py; }
cmd_register_extra() { docker compose exec -T spark-thrift /opt/spark/bin/beeline -u jdbc:hive2://localhost:10000 -f /opt/sql/register_extra.sql; }
cmd_register(){ docker compose exec -T spark-thrift /opt/spark/bin/beeline -u jdbc:hive2://localhost:10000 -f /opt/sql/register_gold.sql; }
cmd_demo()    { docker compose exec -T spark-thrift /opt/spark/bin/beeline -u jdbc:hive2://localhost:10000 -f /opt/sql/demo_queries.sql; }
cmd_status()  { docker compose ps; echo; cat logs/timings.csv 2>/dev/null || true; }
cmd_down()    { docker compose down; }

cmd_reset() {  # xóa dữ liệu pipeline trong bucket lake (giữ bucket data và dữ liệu gốc)
  docker compose up -d minio > /dev/null 2>&1 || true
  docker compose run --rm --entrypoint /bin/sh minio-init -c \
    "until aws --endpoint-url http://minio:9000 s3 ls >/dev/null 2>&1; do sleep 2; done; aws --endpoint-url http://minio:9000 s3 rm s3://lake --recursive" || true
  docker compose down || true
  docker volume rm -f nyc-taxi-minio_kafka-data nyc-taxi-minio_metastore > /dev/null 2>&1 || true
  rm -f logs/timings.csv
  echo "Đã reset lake và Kafka"
}

# ---------- LIVE: stream liên tục, không dừng ----------
LIVE_RATE="${LIVE_RATE:-300}"           # message/giây do producer live gửi
LIVE_CORES="${LIVE_CORES:-4}"           # core cho ứng dụng live (để lại phần còn lại cho truy vấn khác)
LIVE_GOLD_INTERVAL="${LIVE_GOLD_INTERVAL:-20}"    # giây giữa hai lần tính lại Gold live (nhỏ -> biểu đồ live cập nhật mượt hơn)

submit_bg() {  # submit_bg <job.py> <cores> <logfile>: chạy nền trong container spark-master (cùng bộ cổng với submit)
  local job=$1 cores=$2 log=$3
  docker compose exec -d spark-master bash -c "LIVE_GOLD_INTERVAL=${LIVE_GOLD_INTERVAL} /opt/spark/bin/spark-submit \
    --master '${SPARK_MASTER:-spark://spark-master:7077}' --deploy-mode client --driver-memory ${DRIVER_MEMORY:-1g} \
    --executor-memory ${EXECUTOR_MEMORY} --total-executor-cores ${cores} \
    --conf spark.jars.ivy=/ivy --conf spark.driver.host=spark-master --conf spark.driver.bindAddress=0.0.0.0 \
    --conf spark.driver.port=7078 --conf spark.driver.blockManager.port=7079 --conf spark.blockManager.port=7080 \
    --conf spark.scheduler.mode=FAIR \
    --conf spark.sql.session.timeZone=UTC --conf spark.sql.shuffle.partitions=12 \
    $(printf '%q ' "${S3_CONF[@]}") /opt/jobs/${job} > ${log} 2>&1"
}

cmd_live_start() {
  docker compose up -d --wait kafka minio spark-master
  # 1) Producer live (container nền, chạy mãi)
  docker rm -f taxi-live-producer > /dev/null 2>&1 || true
  docker compose run -d --name taxi-live-producer producer python live_producer.py --rate "${LIVE_RATE}" > /dev/null
  # 2) MỘT ứng dụng Spark: Kafka -> Bronze -> Silver (streaming) + Gold live định kỳ
  docker compose exec -T spark-master pkill -f live_stream.py > /dev/null 2>&1 || true
  sleep 2
  submit_bg live_stream.py "${LIVE_CORES}" /tmp/live_stream.log
  echo "Đã chạy LIVE: producer ${LIVE_RATE} msg/s; Spark ${LIVE_CORES} core, Gold live mỗi ${LIVE_GOLD_INTERVAL}s."
  echo "Lưu ý: khi LIVE đang chạy, các job lô (silver, gold...) sẽ phải chờ core. Dừng LIVE bằng ./run.sh live_stop trước khi chạy lại pipeline lô."
  echo "Xem: ./run.sh live_status | Dashboard trang 'Trực tiếp': http://localhost:8501 | Spark UI: http://localhost:8080"
}

cmd_live_status() {
  echo "--- producer ---"; docker logs --tail 3 taxi-live-producer 2>&1 || echo "producer chưa chạy"
  echo "--- spark (stream + gold live) ---"; docker compose exec -T spark-master tail -n 8 /tmp/live_stream.log 2>&1 || true
}

cmd_live_stop() {
  docker stop taxi-live-producer > /dev/null 2>&1 || true
  docker rm -f taxi-live-producer > /dev/null 2>&1 || true
  docker compose exec -T spark-master pkill -f live_stream.py > /dev/null 2>&1 || true
  echo "Đã dừng LIVE. Dữ liệu đã có vẫn nằm trong MinIO; chạy lại live_start sẽ tiếp tục từ checkpoint."
}

cmd_live_register() { docker compose exec -T spark-thrift /opt/spark/bin/beeline -u jdbc:hive2://localhost:10000 -f /opt/sql/register_live.sql; }

# ---------- ML: MLflow + huấn luyện + phục vụ mô hình ----------
cmd_ml_up() {
  docker compose up -d minio
  docker compose run --rm --entrypoint /bin/sh minio-init -c "until aws --endpoint-url http://minio:9000 s3 ls >/dev/null 2>&1; do sleep 2; done; aws --endpoint-url http://minio:9000 s3 mb s3://mlflow || true"
  docker compose up -d --build --wait postgres mlflow
  echo "MLflow: http://localhost:${MLFLOW_HOST_PORT:-5050}"
}
cmd_ml_train() { docker compose run --rm ml python train.py "$@"; }
cmd_ml_register() { docker compose exec -T spark-thrift /opt/spark/bin/beeline -u jdbc:hive2://localhost:10000 -f /opt/sql/register_ml.sql; }
cmd_ml_serve() {
  docker compose --profile serve up -d ml-serve
  for i in $(seq 1 36); do
    if curl -sf localhost:5001/ping > /dev/null 2>&1; then echo "ml-serve sẵn sàng: http://localhost:5001/ping"; return 0; fi
    sleep 5
  done
  echo "ml-serve chưa phản hồi sau 3 phút; xem: docker logs ml-serve" >&2; return 1
}
cmd_ml_stop() { docker compose stop ml-serve ml-scheduler mlflow postgres; }
cmd_ml_retrain() { docker compose run --rm ml python retrain.py "$@"; }
cmd_ml_rollback() { docker compose run --rm ml python rollback.py "$@"; }
cmd_ml_history() { docker compose run --rm ml python history.py; }
cmd_ml_scheduler_up() { docker compose --profile serve up -d --build ml-scheduler; }
cmd_ml_scheduler_stop() { docker compose stop ml-scheduler; }

cmd_all() {
  cmd_reset
  : > logs/timings.csv
  timed 01_up            cmd_up
  timed 02_upload_data   cmd_upload
  timed 03_produce       cmd_produce
  timed 04_bronze_stream cmd_bronze
  if [ -n "$BATCH_MONTHS" ]; then timed 05_bronze_batch cmd_bronze_batch; fi
  timed 06_silver        cmd_silver
  timed 07_gold          cmd_gold
  timed 08_report        cmd_report
  timed 09_register_hive cmd_register
  echo; echo "XONG. Dashboard: http://localhost:8501 | Spark UI: http://localhost:8080 | MinIO: http://localhost:9001"
  echo "Thời gian từng bước (giây):"; cat logs/timings.csv
}

case "${1:-}" in
  all) cmd_all ;;
  up) cmd_up ;;
  upload) cmd_upload ;;
  produce) shift; cmd_produce "$@" ;;
  bronze) cmd_bronze ;;
  bronze_batch) shift; cmd_bronze_batch "$@" ;;
  silver) cmd_silver ;;
  gold) cmd_gold ;;
  report) cmd_report ;;
  gold_extra) cmd_gold_extra ;;
  register_extra) cmd_register_extra ;;
  register) cmd_register ;;
  demo) cmd_demo ;;
  status) cmd_status ;;
  down) cmd_down ;;
  reset) cmd_reset ;;
  live_start) cmd_live_start ;;
  live_status) cmd_live_status ;;
  live_stop) cmd_live_stop ;;
  live_register) cmd_live_register ;;
  ml_up) cmd_ml_up ;;
  ml_train) shift; cmd_ml_train "$@" ;;
  ml_register) cmd_ml_register ;;
  ml_serve) cmd_ml_serve ;;
  ml_stop) cmd_ml_stop ;;
  ml_retrain) shift; cmd_ml_retrain "$@" ;;
  ml_rollback) shift; cmd_ml_rollback "$@" ;;
  ml_history) cmd_ml_history ;;
  ml_scheduler_up) cmd_ml_scheduler_up ;;
  ml_scheduler_stop) cmd_ml_scheduler_stop ;;
  *) sed -n '2,3p' "$0"; exit 1 ;;
esac
