"""LIVE (streaming liên tục): Kafka -> Bronze -> Silver (+ Gold live định kỳ), chạy mãi cho tới khi bị dừng.

Một ứng dụng Spark duy nhất (để dùng chung cổng driver 7078/7079), gồm hai truy vấn streaming nối tiếp nhau
và một luồng nền tính lại Gold live (xem live_gold.py):
  1) bronze_live:  Kafka topic taxi.trips.live -> Parquet  {LAKE}/bronze/trips_live   (giữ nguyên JSON gốc)
  2) silver_live:  đọc file Bronze mới -> parse -> Data Quality -> append
                   {LAKE}/silver/trips_live_clean  và  {LAKE}/silver/trips_live_rejected
Mỗi micro-batch (mặc định 10 giây) xử lý những message mới, checkpoint cho phép dừng rồi chạy tiếp
mà không mất và không đọc lại dữ liệu cũ.
Lưu ý: khử trùng chỉ trong từng micro-batch (không giữ state giữa các batch).
"""
import os
import sys

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (DateType, DoubleType, IntegerType, LongType, StringType, StructField,
                               StructType, TimestampType)

LAKE = os.environ.get("LAKE_URI", "/lake")
BOOTSTRAP = os.environ.get("BOOTSTRAP", "kafka:9092")
TOPIC = os.environ.get("LIVE_TOPIC", "taxi.trips.live")
INTERVAL = os.environ.get("LIVE_TRIGGER", "10 seconds")

SCHEMA = StructType([
    StructField("VendorID", LongType()), StructField("tpep_pickup_datetime", StringType()),
    StructField("tpep_dropoff_datetime", StringType()), StructField("passenger_count", LongType()),
    StructField("trip_distance", DoubleType()), StructField("RatecodeID", LongType()),
    StructField("store_and_fwd_flag", StringType()), StructField("PULocationID", LongType()),
    StructField("DOLocationID", LongType()), StructField("payment_type", LongType()),
    StructField("fare_amount", DoubleType()), StructField("extra", DoubleType()),
    StructField("mta_tax", DoubleType()), StructField("tip_amount", DoubleType()),
    StructField("tolls_amount", DoubleType()), StructField("improvement_surcharge", DoubleType()),
    StructField("total_amount", DoubleType()), StructField("congestion_surcharge", DoubleType()),
    StructField("Airport_fee", DoubleType()), StructField("_src_month", StringType()),
])
DEDUP_KEYS = ["vendor_id", "pickup_ts", "dropoff_ts", "pu_location_id", "do_location_id",
              "trip_distance", "total_amount"]


def to_bronze(kafka_df):
    """Chuẩn hóa dòng Kafka thành bản ghi Bronze: giữ nguyên JSON + metadata."""
    return kafka_df.select(
        F.col("value").cast("string").alias("value"), F.col("topic"), F.col("partition"), F.col("offset"),
        F.col("timestamp").alias("kafka_ts"), F.current_timestamp().alias("ingest_ts"),
        F.lit("kafka_live").alias("source"),
    ).withColumn("ingest_date", F.to_date("ingest_ts"))


def parse_and_flag(bronze_df):
    """JSON -> cột chuẩn (snake_case, đúng kiểu) -> gắn lý do loại (cùng luật với Silver lô, trừ luật năm 2024)."""
    j = bronze_df.select(F.from_json("value", SCHEMA).alias("j"), "source", "ingest_ts").select("j.*", "source", "ingest_ts")
    t = j.select(
        F.col("VendorID").cast("int").alias("vendor_id"),
        F.to_timestamp("tpep_pickup_datetime").alias("pickup_ts"),
        F.to_timestamp("tpep_dropoff_datetime").alias("dropoff_ts"),
        F.col("passenger_count").cast("int").alias("passenger_count"), "trip_distance",
        F.col("RatecodeID").cast("int").alias("rate_code_id"), "store_and_fwd_flag",
        F.col("PULocationID").cast("int").alias("pu_location_id"),
        F.col("DOLocationID").cast("int").alias("do_location_id"),
        F.col("payment_type").cast("int").alias("payment_type"),
        "fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount", "improvement_surcharge",
        "total_amount", "congestion_surcharge", F.col("Airport_fee").alias("airport_fee"), "source", "ingest_ts",
    ).withColumn("trip_minutes", F.round((F.unix_timestamp("dropoff_ts") - F.unix_timestamp("pickup_ts")) / 60.0, 2))

    def rule(cond, name):
        return F.when(cond, F.lit(name))

    reasons = F.filter(F.array(
        rule(F.col("pickup_ts").isNull() | F.col("dropoff_ts").isNull(), "null_timestamp"),
        rule(F.col("dropoff_ts") < F.col("pickup_ts"), "dropoff_before_pickup"),
        rule(F.col("trip_minutes") < 1, "duration_under_1min"),
        rule(F.col("trip_minutes") > 360, "duration_over_6h"),
        rule(F.col("trip_distance").isNull() | (F.col("trip_distance") <= 0) | (F.col("trip_distance") > 100), "distance_out_of_range"),
        rule(F.col("fare_amount").isNull() | (F.col("fare_amount") <= 0) | (F.col("fare_amount") > 1000), "fare_out_of_range"),
        rule(F.col("total_amount").isNull() | (F.col("total_amount") <= 0), "total_non_positive"),
        rule(F.col("tip_amount") < 0, "negative_tip"),
        rule(F.col("pu_location_id").isNull() | ~F.col("pu_location_id").between(1, 265), "invalid_pickup_zone"),
        rule(F.col("do_location_id").isNull() | ~F.col("do_location_id").between(1, 265), "invalid_dropoff_zone"),
        rule(F.col("passenger_count").isNotNull() & ~F.col("passenger_count").between(1, 6), "invalid_passenger_count"),
    ), lambda x: x.isNotNull())
    return t.withColumn("reject_reasons", reasons)


def make_silver_writer(lake):
    def process(batch_df, batch_id):
        if batch_df.rdd.isEmpty():
            return
        flagged = parse_and_flag(batch_df).persist()
        clean = (flagged.filter(F.size("reject_reasons") == 0).drop("reject_reasons").dropDuplicates(DEDUP_KEYS)
                 .withColumn("pickup_date", F.to_date("pickup_ts")).withColumn("pickup_hour", F.hour("pickup_ts"))
                 .withColumn("pickup_dow", F.dayofweek("pickup_ts"))
                 .withColumn("tip_pct", F.when((F.col("payment_type") == 1) & (F.col("fare_amount") > 0),
                                               F.round(F.col("tip_amount") / F.col("fare_amount") * 100, 2))))
        rej = flagged.filter(F.size("reject_reasons") > 0)
        clean.coalesce(1).write.mode("append").parquet(f"{lake}/silver/trips_live_clean")
        rej.coalesce(1).write.mode("append").parquet(f"{lake}/silver/trips_live_rejected")
        flagged.unpersist()
    return process


def start_bronze(spark, lake=LAKE, trigger=None, starting="earliest"):
    kafka = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", BOOTSTRAP)
             .option("subscribe", TOPIC).option("startingOffsets", starting)
             .option("maxOffsetsPerTrigger", 500_000).option("failOnDataLoss", "false").load())
    return (to_bronze(kafka).writeStream.format("parquet").queryName("bronze_live")
            .option("path", f"{lake}/bronze/trips_live").option("checkpointLocation", f"{lake}/_checkpoints/bronze_live")
            .partitionBy("source", "ingest_date").trigger(**(trigger or {"processingTime": INTERVAL})).start())


BRONZE_SCHEMA = StructType([
    StructField("value", StringType()), StructField("topic", StringType()), StructField("partition", IntegerType()),
    StructField("offset", LongType()), StructField("kafka_ts", TimestampType()), StructField("ingest_ts", TimestampType()),
    StructField("source", StringType()), StructField("ingest_date", DateType())])


def start_silver(spark, lake=LAKE, trigger=None):
    path = f"{lake}/bronze/trips_live"
    p = spark._jvm.org.apache.hadoop.fs.Path(path)
    p.getFileSystem(spark._jsc.hadoopConfiguration()).mkdirs(p)  # file source cần thư mục tồn tại
    src = spark.readStream.schema(BRONZE_SCHEMA).option("maxFilesPerTrigger", 50).parquet(path)
    return (src.writeStream.queryName("silver_live").foreachBatch(make_silver_writer(lake))
            .option("checkpointLocation", f"{lake}/_checkpoints/silver_live")
            .trigger(**(trigger or {"processingTime": INTERVAL})).start())


def _exists(spark, path):
    p = spark._jvm.org.apache.hadoop.fs.Path(path)
    return p.getFileSystem(spark._jsc.hadoopConfiguration()).exists(p)


def gold_loop(spark):
    """Chạy ngầm trong cùng ứng dụng: tính lại Gold live định kỳ (dùng chung SparkSession và cổng mạng)."""
    import time
    import traceback
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import live_gold
    while True:
        t0 = time.time()
        try:
            live_gold.refresh(spark, LAKE)
        except Exception:
            traceback.print_exc()
        time.sleep(max(1, live_gold.INTERVAL - (time.time() - t0)))


def main():
    import threading
    spark = SparkSession.builder.appName("live_stream").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    start_bronze(spark)
    start_silver(spark)
    threading.Thread(target=gold_loop, args=(spark,), daemon=True, name="gold_live").start()
    print(f"[LIVE] bronze_live và silver_live đang chạy, micro-batch {INTERVAL}. Dừng bằng ./run.sh live_stop", flush=True)
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
