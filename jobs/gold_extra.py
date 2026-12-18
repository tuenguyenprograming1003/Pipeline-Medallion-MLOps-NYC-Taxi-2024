"""GOLD mở rộng: thêm số liệu từ Silver mà không đụng tới 5 bảng Gold cũ.

Đầu ra: /lake/gold/{distance_buckets, speed_hourly, passenger_mix, ratecode_summary, borough_monthly, fare_components}
Chạy: ./run.sh gold_extra  rồi  ./run.sh register_extra
"""
import os

from pyspark.sql import SparkSession

LAKE = os.environ.get("LAKE_URI", "/lake")

spark = SparkSession.builder.appName("gold_extra").getOrCreate()
spark.sparkContext.setLogLevel("WARN")
spark.read.parquet(f"{LAKE}/silver/trips_clean").createOrReplaceTempView("trips")
spark.read.parquet(f"{LAKE}/silver/dim_zone").createOrReplaceTempView("zones")

QUERIES = {
    "distance_buckets": """
        SELECT CASE WHEN trip_distance < 1 THEN 1 WHEN trip_distance < 3 THEN 2 WHEN trip_distance < 5 THEN 3
                    WHEN trip_distance < 10 THEN 4 WHEN trip_distance < 20 THEN 5 ELSE 6 END AS bucket_order,
               CASE WHEN trip_distance < 1 THEN 'Dưới 1' WHEN trip_distance < 3 THEN '1 đến 3'
                    WHEN trip_distance < 5 THEN '3 đến 5' WHEN trip_distance < 10 THEN '5 đến 10'
                    WHEN trip_distance < 20 THEN '10 đến 20' ELSE 'Từ 20' END AS bucket,
               COUNT(*)                       AS trips,
               ROUND(AVG(fare_amount), 2)     AS avg_fare,
               ROUND(AVG(trip_minutes), 2)    AS avg_minutes,
               ROUND(AVG(tip_pct), 2)         AS avg_tip_pct
        FROM trips
        GROUP BY 1, 2
        ORDER BY bucket_order
    """,
    "speed_hourly": """
        SELECT pickup_hour,
               CASE WHEN pickup_dow IN (1, 7) THEN 'Cuối tuần' ELSE 'Ngày thường' END AS day_type,
               COUNT(*)                                             AS trips,
               ROUND(SUM(trip_distance) / (SUM(trip_minutes) / 60.0), 2) AS avg_speed_mph
        FROM trips
        WHERE trip_minutes >= 1 AND trip_minutes <= 180 AND trip_distance > 0
          AND trip_distance / (trip_minutes / 60.0) < 80
        GROUP BY 1, 2
        ORDER BY pickup_hour, day_type
    """,
    "passenger_mix": """
        SELECT COALESCE(passenger_count, 0) AS passengers,
               COUNT(*)                     AS trips,
               ROUND(AVG(fare_amount), 2)   AS avg_fare,
               ROUND(AVG(trip_distance), 2) AS avg_distance_mi
        FROM trips
        GROUP BY 1
        ORDER BY 1
    """,
    "ratecode_summary": """
        SELECT CASE rate_code_id WHEN 1 THEN 'Giá chuẩn' WHEN 2 THEN 'Sân bay JFK' WHEN 3 THEN 'Sân bay Newark'
                                 WHEN 4 THEN 'Nassau hoặc Westchester' WHEN 5 THEN 'Giá thỏa thuận'
                                 WHEN 6 THEN 'Đi chung' ELSE 'Khác' END AS rate_name,
               COUNT(*)                      AS trips,
               ROUND(SUM(total_amount), 2)   AS revenue,
               ROUND(AVG(fare_amount), 2)    AS avg_fare,
               ROUND(AVG(trip_distance), 2)  AS avg_distance_mi
        FROM trips
        GROUP BY 1
        ORDER BY trips DESC
    """,
    "borough_monthly": """
        SELECT t.pickup_month AS month, z.borough,
               COUNT(*)                      AS trips,
               ROUND(SUM(t.total_amount), 2) AS revenue
        FROM trips t
        JOIN zones z ON t.pu_location_id = z.location_id
        GROUP BY t.pickup_month, z.borough
        ORDER BY month, borough
    """,
    "fare_components": """
        SELECT pickup_month AS month,
               ROUND(SUM(fare_amount), 2)                    AS fare,
               ROUND(SUM(tip_amount), 2)                     AS tip,
               ROUND(SUM(tolls_amount), 2)                   AS tolls,
               ROUND(SUM(congestion_surcharge), 2)           AS congestion,
               ROUND(SUM(COALESCE(airport_fee, 0)), 2)       AS airport,
               ROUND(SUM(total_amount) - SUM(fare_amount) - SUM(tip_amount) - SUM(tolls_amount)
                     - SUM(COALESCE(congestion_surcharge, 0)) - SUM(COALESCE(airport_fee, 0)), 2) AS other,
               ROUND(SUM(total_amount), 2)                   AS total
        FROM trips
        GROUP BY pickup_month
        ORDER BY month
    """,
}

for name, sql in QUERIES.items():
    out = f"{LAKE}/gold/{name}"
    spark.sql(sql).coalesce(1).write.mode("overwrite").parquet(out)
    print(f"[GOLD+] {name}: {spark.read.parquet(out).count():,} dòng")

spark.stop()
