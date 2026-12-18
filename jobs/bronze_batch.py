"""BRONZE (batch backfill): đọc thẳng Parquet gốc, ghi cùng định dạng với Bronze streaming
(mỗi dòng = 1 chuỗi JSON gốc), partition source=batch.

Dùng: spark-submit bronze_batch.py 04 05 06 ...
"""
import os
import sys

from pyspark.sql import SparkSession, functions as F

DATA = os.environ.get("DATA_URI", "/data")
LAKE = os.environ.get("LAKE_URI", "/lake")

months = sys.argv[1:]
if not months:
    print("[BRONZE-BATCH] không có tháng nào cần nạp batch, bỏ qua.")
    sys.exit(0)

spark = SparkSession.builder.appName("bronze_batch").getOrCreate()
spark.sparkContext.setLogLevel("WARN")

paths = [f"{DATA}/yellow_tripdata_2024-{m}.parquet" for m in months]
df = spark.read.parquet(*paths).withColumn(
    "_src_month", F.regexp_extract(F.input_file_name(), r"2024-(\d{2})\.parquet", 1)
)

bronze = (
    df.select(F.to_json(F.struct(*[F.col(c) for c in df.columns])).alias("value"))
    .withColumn("topic", F.lit("batch"))
    .withColumn("partition", F.lit(None).cast("int"))
    .withColumn("offset", F.lit(None).cast("long"))
    .withColumn("kafka_ts", F.lit(None).cast("timestamp"))
    .withColumn("ingest_ts", F.current_timestamp())
    .withColumn("source", F.lit("batch"))
    .withColumn("ingest_date", F.to_date("ingest_ts"))
)

bronze.write.mode("append").partitionBy("source", "ingest_date").parquet(f"{LAKE}/bronze/trips_batch")

n = spark.read.parquet(f"{LAKE}/bronze/trips_batch").count()
print(f"[BRONZE-BATCH] tháng {months} -> tổng số dòng source=batch: {n:,}")
spark.stop()
