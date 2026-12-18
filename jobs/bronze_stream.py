"""BRONZE (streaming): Kafka -> Parquet, giữ nguyên JSON gốc (kể cả dòng lỗi).

Dùng Structured Streaming với trigger availableNow: đọc hết những gì đang có trong
topic (chia nhiều micro-batch), ghi checkpoint rồi tự dừng.
"""
import os

from pyspark.sql import SparkSession, functions as F

LAKE = os.environ.get("LAKE_URI", "/lake")
BOOTSTRAP = os.environ.get("BOOTSTRAP", "kafka:9092")
TOPIC = os.environ.get("TOPIC", "taxi.trips.raw")

spark = SparkSession.builder.appName("bronze_stream").getOrCreate()
spark.sparkContext.setLogLevel("WARN")

stream = (
    spark.readStream.format("kafka")
    .option("kafka.bootstrap.servers", BOOTSTRAP)
    .option("subscribe", TOPIC)
    .option("startingOffsets", "earliest")
    .option("maxOffsetsPerTrigger", 2_000_000)
    .option("failOnDataLoss", "false")
    .load()
)

bronze = stream.select(
    F.col("value").cast("string").alias("value"),
    F.col("topic"),
    F.col("partition"),
    F.col("offset"),
    F.col("timestamp").alias("kafka_ts"),
    F.current_timestamp().alias("ingest_ts"),
    F.lit("kafka").alias("source"),
).withColumn("ingest_date", F.to_date("ingest_ts"))

query = (
    bronze.writeStream.format("parquet")
    .option("path", f"{LAKE}/bronze/trips_kafka")
    .option("checkpointLocation", f"{LAKE}/_checkpoints/bronze_trips")
    .partitionBy("source", "ingest_date")
    .trigger(availableNow=True)
    .start()
)
query.awaitTermination()

n = spark.read.parquet(f"{LAKE}/bronze/trips_kafka").count()
print(f"[BRONZE-STREAM] tổng số dòng source=kafka: {n:,}")
spark.stop()
