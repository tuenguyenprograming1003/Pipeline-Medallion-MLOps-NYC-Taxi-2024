"""LIVE GOLD: tính lại các bảng tổng hợp từ Silver live mỗi LIVE_GOLD_INTERVAL giây (mặc định 120).

Đầu ra (ghi đè mỗi vòng, dashboard và Hive đọc trực tiếp):
  {LAKE}/gold/live_kpi       một dòng: tổng chuyến, doanh thu, số dòng bị loại, thời điểm sự kiện đầu/cuối, thời điểm cập nhật
  {LAKE}/gold/live_minutely  số chuyến và doanh thu theo từng phút
  {LAKE}/gold/live_zone      top khu vực đón khách trong 30 phút gần nhất
Chạy mãi; một vòng lỗi (ví dụ chưa có dữ liệu) chỉ bỏ qua rồi thử lại.
"""
import os
import time
import traceback

from pyspark.sql import SparkSession, functions as F

LAKE = os.environ.get("LAKE_URI", "/lake")
INTERVAL = int(os.environ.get("LIVE_GOLD_INTERVAL", "120"))
WINDOW_MIN = int(os.environ.get("LIVE_ZONE_WINDOW_MIN", "30"))


def path_exists(spark, path):
    p = spark._jvm.org.apache.hadoop.fs.Path(path)
    return p.getFileSystem(spark._jsc.hadoopConfiguration()).exists(p)


def refresh(spark, lake=LAKE, window_min=WINDOW_MIN):
    src = f"{lake}/silver/trips_live_clean"
    if not path_exists(spark, src):
        print("[LIVE-GOLD] chưa có Silver live, chờ vòng sau", flush=True)
        return None
    clean = spark.read.parquet(src)
    rej_path = f"{lake}/silver/trips_live_rejected"
    n_rej = spark.read.parquet(rej_path).count() if path_exists(spark, rej_path) else 0

    kpi = clean.agg(F.count("*").alias("trips"), F.round(F.sum("total_amount"), 2).alias("revenue"),
                    F.min("pickup_ts").alias("first_event_ts"), F.max("pickup_ts").alias("last_event_ts")
                    ).withColumn("rejected", F.lit(n_rej).cast("long")).withColumn("updated_at", F.current_timestamp())
    kpi.coalesce(1).write.mode("overwrite").parquet(f"{lake}/gold/live_kpi")

    (clean.groupBy(F.date_trunc("minute", "pickup_ts").alias("minute"))
     .agg(F.count("*").alias("trips"), F.round(F.sum("total_amount"), 2).alias("revenue"),
          F.round(F.avg("fare_amount"), 2).alias("avg_fare"))
     .orderBy("minute").coalesce(1).write.mode("overwrite").parquet(f"{lake}/gold/live_minutely"))

    # mốc 10 giây, chỉ 60 phút gần nhất: để biểu đồ live chuyển động rõ (điểm mới mỗi ~10s)
    max_ts = clean.agg(F.max("pickup_ts")).first()[0]
    recent60 = clean.filter(F.col("pickup_ts") >= F.lit(max_ts) - F.expr("INTERVAL 60 MINUTES"))
    (recent60.withColumn("bucket", (F.unix_timestamp("pickup_ts") / 10).cast("long") * 10)
     .withColumn("ts", F.timestamp_seconds("bucket"))
     .groupBy("ts").agg(F.count("*").alias("trips"), F.round(F.sum("total_amount"), 2).alias("revenue"))
     .orderBy("ts").coalesce(1).write.mode("overwrite").parquet(f"{lake}/gold/live_secondly"))

    last = clean.agg(F.max("pickup_ts")).first()[0]
    recent = clean.filter(F.col("pickup_ts") >= F.lit(last) - F.expr(f"INTERVAL {window_min} MINUTES"))
    zones_path = f"{lake}/silver/dim_zone"
    z = recent.groupBy("pu_location_id").agg(F.count("*").alias("trips"), F.round(F.sum("total_amount"), 2).alias("revenue"))
    if path_exists(spark, zones_path):
        z = z.join(spark.read.parquet(zones_path), z.pu_location_id == F.col("location_id"), "left") \
             .select("borough", "zone", "pu_location_id", "trips", "revenue")
    else:
        z = z.withColumn("borough", F.lit(None).cast("string")).withColumn("zone", F.concat(F.lit("Zone "), F.col("pu_location_id")))
        z = z.select("borough", "zone", "pu_location_id", "trips", "revenue")
    z.orderBy(F.col("trips").desc()).limit(30).coalesce(1).write.mode("overwrite").parquet(f"{lake}/gold/live_zone")
    row = kpi.first()
    print(f"[LIVE-GOLD] {row['trips']:,} chuyến, {n_rej:,} dòng bị loại, sự kiện cuối {row['last_event_ts']}", flush=True)
    return row


def main():
    spark = SparkSession.builder.appName("live_gold").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    while True:
        t0 = time.time()
        try:
            refresh(spark)
        except Exception:
            traceback.print_exc()
        time.sleep(max(1, INTERVAL - (time.time() - t0)))


if __name__ == "__main__":
    main()
