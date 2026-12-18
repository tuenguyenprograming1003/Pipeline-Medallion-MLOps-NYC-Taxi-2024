"""Đếm số dòng ở từng lớp -> in ra màn hình và lưu /lake/gold/pipeline_counts (dashboard dùng)."""
import os

from pyspark.sql import SparkSession

LAKE = os.environ.get("LAKE_URI", "/lake")

spark = SparkSession.builder.appName("report").getOrCreate()
spark.sparkContext.setLogLevel("WARN")


def path_exists(spark, path):
    """Kiểm tra đường dẫn tồn tại, dùng được cho cả thư mục cục bộ lẫn s3a://."""
    p = spark._jvm.org.apache.hadoop.fs.Path(path)
    return p.getFileSystem(spark._jsc.hadoopConfiguration()).exists(p)

rows = []
for sub in ("trips_kafka", "trips_batch"):
    p = f"{LAKE}/bronze/{sub}"
    if path_exists(spark, p):
        rows.append(("1_bronze", sub, spark.read.parquet(p).count()))
for layer, table in [("2_silver", "trips_clean"), ("2_silver", "trips_rejected"),
                     ("3_gold", "daily_summary"), ("3_gold", "hourly_demand"), ("3_gold", "zone_revenue"),
                     ("3_gold", "top_routes"), ("3_gold", "payment_monthly")]:
    sub = "silver" if layer == "2_silver" else "gold"
    rows.append((layer, table, spark.read.parquet(f"{LAKE}/{sub}/{table}").count()))

df = spark.createDataFrame(rows, ["layer", "table_name", "rows"]).orderBy("layer", "table_name")
df.show(truncate=False)
df.coalesce(1).write.mode("overwrite").parquet(f"{LAKE}/gold/pipeline_counts")
spark.stop()
