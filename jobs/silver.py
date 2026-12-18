"""SILVER: parse JSON -> chuẩn hóa schema (snake_case, đúng kiểu) -> Data Quality gate.

Đầu ra (trong /lake/silver):
  trips_clean     dòng hợp lệ, đã khử trùng, partition theo pickup_month
  trips_rejected  dòng bị loại kèm danh sách lý do (reject_reasons)
  dq_summary      thống kê số dòng theo từng lý do loại
  dim_zone        bảng tra khu vực (taxi_zone_lookup.csv)
"""
import os

from pyspark import StorageLevel
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

DATA = os.environ.get("DATA_URI", "/data")
LAKE = os.environ.get("LAKE_URI", "/lake")

spark = SparkSession.builder.appName("silver").getOrCreate()
spark.sparkContext.setLogLevel("WARN")


def path_exists(spark, path):
    """Kiểm tra đường dẫn tồn tại, dùng được cho cả thư mục cục bộ lẫn s3a://."""
    p = spark._jvm.org.apache.hadoop.fs.Path(path)
    return p.getFileSystem(spark._jsc.hadoopConfiguration()).exists(p)

SCHEMA = StructType([
    StructField("VendorID", LongType()),
    StructField("tpep_pickup_datetime", StringType()),
    StructField("tpep_dropoff_datetime", StringType()),
    StructField("passenger_count", LongType()),
    StructField("trip_distance", DoubleType()),
    StructField("RatecodeID", LongType()),
    StructField("store_and_fwd_flag", StringType()),
    StructField("PULocationID", LongType()),
    StructField("DOLocationID", LongType()),
    StructField("payment_type", LongType()),
    StructField("fare_amount", DoubleType()),
    StructField("extra", DoubleType()),
    StructField("mta_tax", DoubleType()),
    StructField("tip_amount", DoubleType()),
    StructField("tolls_amount", DoubleType()),
    StructField("improvement_surcharge", DoubleType()),
    StructField("total_amount", DoubleType()),
    StructField("congestion_surcharge", DoubleType()),
    StructField("Airport_fee", DoubleType()),
    StructField("_src_month", StringType()),
])

# ---------- 1. Parse + chuẩn hóa tên/kiểu ----------
# Bronze gồm 2 thư mục: trips_kafka (streaming) và trips_batch (backfill). Đọc riêng rồi gộp
# (thư mục do streaming sink ghi có _spark_metadata nên không trộn chung file batch vào đó).
parts = [spark.read.parquet(p).select("value", "source")
         for p in (f"{LAKE}/bronze/trips_kafka", f"{LAKE}/bronze/trips_batch") if path_exists(spark, p)]
raw = parts[0]
for extra in parts[1:]:
    raw = raw.unionByName(extra)
parsed = raw.select(F.from_json("value", SCHEMA).alias("j"), F.col("source")).select("j.*", "source")

t = parsed.select(
    F.col("VendorID").cast("int").alias("vendor_id"),
    F.to_timestamp("tpep_pickup_datetime").alias("pickup_ts"),
    F.to_timestamp("tpep_dropoff_datetime").alias("dropoff_ts"),
    F.col("passenger_count").cast("int").alias("passenger_count"),
    F.col("trip_distance"),
    F.col("RatecodeID").cast("int").alias("rate_code_id"),
    F.col("store_and_fwd_flag"),
    F.col("PULocationID").cast("int").alias("pu_location_id"),
    F.col("DOLocationID").cast("int").alias("do_location_id"),
    F.col("payment_type").cast("int").alias("payment_type"),
    F.col("fare_amount"),
    F.col("extra"),
    F.col("mta_tax"),
    F.col("tip_amount"),
    F.col("tolls_amount"),
    F.col("improvement_surcharge"),
    F.col("total_amount"),
    F.col("congestion_surcharge"),
    F.col("Airport_fee").alias("airport_fee"),
    F.col("_src_month").alias("src_month"),
    F.col("source"),
).withColumn("trip_minutes", F.round((F.unix_timestamp("dropoff_ts") - F.unix_timestamp("pickup_ts")) / 60.0, 2))

# ---------- 2. Data Quality gate: gắn lý do loại ----------
def rule(cond, name):
    return F.when(cond, F.lit(name))


reasons = F.filter(
    F.array(
        rule(F.col("pickup_ts").isNull() | F.col("dropoff_ts").isNull(), "null_timestamp"),
        rule(F.col("dropoff_ts") < F.col("pickup_ts"), "dropoff_before_pickup"),
        rule(
            (F.col("pickup_ts") < F.to_timestamp(F.lit("2024-01-01")))
            | (F.col("pickup_ts") >= F.to_timestamp(F.lit("2025-01-01"))),
            "pickup_outside_2024",
        ),
        rule(F.col("trip_minutes") < 1, "duration_under_1min"),
        rule(F.col("trip_minutes") > 360, "duration_over_6h"),
        rule(F.col("trip_distance").isNull() | (F.col("trip_distance") <= 0) | (F.col("trip_distance") > 100),
             "distance_out_of_range"),
        rule(F.col("fare_amount").isNull() | (F.col("fare_amount") <= 0) | (F.col("fare_amount") > 1000),
             "fare_out_of_range"),
        rule(F.col("total_amount").isNull() | (F.col("total_amount") <= 0), "total_non_positive"),
        rule(F.col("tip_amount") < 0, "negative_tip"),
        rule(F.col("pu_location_id").isNull() | ~F.col("pu_location_id").between(1, 265), "invalid_pickup_zone"),
        rule(F.col("do_location_id").isNull() | ~F.col("do_location_id").between(1, 265), "invalid_dropoff_zone"),
        rule(F.col("passenger_count").isNotNull() & ~F.col("passenger_count").between(1, 6),
             "invalid_passenger_count"),
    ),
    lambda x: x.isNotNull(),
)

flagged = t.withColumn("reject_reasons", reasons).persist(StorageLevel.DISK_ONLY)
n_total = flagged.count()
print(f"[SILVER] đã parse {n_total:,} dòng từ Bronze")

# ---------- 3. Dòng hợp lệ -> trips_clean (khử trùng + cột dẫn xuất) ----------
DEDUP_KEYS = ["vendor_id", "pickup_ts", "dropoff_ts", "pu_location_id", "do_location_id",
              "trip_distance", "total_amount"]

clean = (
    flagged.filter(F.size("reject_reasons") == 0)
    .drop("reject_reasons")
    .dropDuplicates(DEDUP_KEYS)
    .withColumn("pickup_date", F.to_date("pickup_ts"))
    .withColumn("pickup_hour", F.hour("pickup_ts"))
    .withColumn("pickup_dow", F.dayofweek("pickup_ts"))  # 1 = Chủ nhật
    .withColumn("pickup_month", F.date_format("pickup_ts", "yyyy-MM"))
    # Tiền tip chỉ được ghi nhận với thẻ tín dụng (payment_type = 1)
    .withColumn("tip_pct", F.when((F.col("payment_type") == 1) & (F.col("fare_amount") > 0),
                                  F.round(F.col("tip_amount") / F.col("fare_amount") * 100, 2)))
)
(clean.repartition(12, "pickup_month").write.mode("overwrite")
 .partitionBy("pickup_month").parquet(f"{LAKE}/silver/trips_clean"))
n_clean = spark.read.parquet(f"{LAKE}/silver/trips_clean").count()

# ---------- 4. Dòng bị loại ----------
rejected = flagged.filter(F.size("reject_reasons") > 0)
rejected.coalesce(4).write.mode("overwrite").parquet(f"{LAKE}/silver/trips_rejected")

# ---------- 5. Báo cáo chất lượng dữ liệu ----------
n_valid = flagged.filter(F.size("reject_reasons") == 0).count()
by_reason = (
    rejected.select(F.explode("reject_reasons").alias("metric")).groupBy("metric").count()
    .withColumnRenamed("count", "rows")
)
summary = spark.createDataFrame(
    [("total_rows", n_total), ("valid_rows", n_valid), ("rejected_rows", n_total - n_valid),
     ("duplicates_removed", n_valid - n_clean), ("clean_rows", n_clean)],
    ["metric", "rows"],
)
dq = (summary.unionByName(by_reason)
      .withColumn("pct_of_total", F.round(F.col("rows") / F.lit(n_total) * 100, 3)))
dq.coalesce(1).write.mode("overwrite").parquet(f"{LAKE}/silver/dq_summary")
print("[SILVER] Data Quality summary:")
dq.orderBy(F.col("rows").desc()).show(30, truncate=False)

# ---------- 6. Dimension khu vực ----------
zones = (
    spark.read.option("header", True).option("inferSchema", True).csv(f"{DATA}/taxi_zone_lookup.csv")
    .select(
        F.col("LocationID").cast("int").alias("location_id"),
        F.col("Borough").alias("borough"),
        F.col("Zone").alias("zone"),
        F.col("service_zone"),
    )
)
zones.coalesce(1).write.mode("overwrite").parquet(f"{LAKE}/silver/dim_zone")
print(f"[SILVER] dim_zone: {zones.count()} khu vực | clean={n_clean:,} | rejected={n_total - n_valid:,}")

flagged.unpersist()
spark.stop()
