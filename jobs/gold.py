"""GOLD: tổng hợp bằng Spark SQL từ Silver, sẵn sàng cho dashboard/BI.

Đầu ra: /lake/gold/{daily_summary, hourly_demand, zone_revenue, top_routes, payment_monthly}
"""
import os

from pyspark.sql import SparkSession

LAKE = os.environ.get("LAKE_URI", "/lake")

spark = SparkSession.builder.appName("gold").getOrCreate()
spark.sparkContext.setLogLevel("WARN")

spark.read.parquet(f"{LAKE}/silver/trips_clean").createOrReplaceTempView("trips")
spark.read.parquet(f"{LAKE}/silver/dim_zone").createOrReplaceTempView("zones")

QUERIES = {
    "daily_summary": """
        SELECT pickup_date AS trip_date,
               COUNT(*)                         AS trips,
               ROUND(SUM(total_amount), 2)      AS revenue,
               ROUND(AVG(fare_amount), 2)       AS avg_fare,
               ROUND(AVG(trip_distance), 2)     AS avg_distance_mi,
               ROUND(AVG(trip_minutes), 2)      AS avg_trip_minutes,
               ROUND(AVG(tip_pct), 2)           AS avg_tip_pct
        FROM trips
        GROUP BY pickup_date
        ORDER BY trip_date
    """,
    "hourly_demand": """
        SELECT pickup_dow,
               CASE pickup_dow WHEN 1 THEN 'Sun' WHEN 2 THEN 'Mon' WHEN 3 THEN 'Tue' WHEN 4 THEN 'Wed'
                               WHEN 5 THEN 'Thu' WHEN 6 THEN 'Fri' ELSE 'Sat' END AS dow_name,
               pickup_hour,
               COUNT(*)                     AS trips,
               ROUND(AVG(fare_amount), 2)   AS avg_fare,
               ROUND(AVG(trip_distance), 2) AS avg_distance_mi
        FROM trips
        GROUP BY pickup_dow, pickup_hour
        ORDER BY pickup_dow, pickup_hour
    """,
    "zone_revenue": """
        SELECT z.borough, z.zone,
               COUNT(*)                     AS trips,
               ROUND(SUM(t.total_amount), 2) AS revenue,
               ROUND(AVG(t.fare_amount), 2)  AS avg_fare,
               ROUND(AVG(t.tip_pct), 2)      AS avg_tip_pct
        FROM trips t
        JOIN zones z ON t.pu_location_id = z.location_id
        GROUP BY z.borough, z.zone
        ORDER BY revenue DESC
    """,
    "top_routes": """
        SELECT zp.zone AS pickup_zone, zd.zone AS dropoff_zone,
               COUNT(*)                      AS trips,
               ROUND(AVG(t.fare_amount), 2)  AS avg_fare,
               ROUND(AVG(t.trip_distance), 2) AS avg_distance_mi
        FROM trips t
        JOIN zones zp ON t.pu_location_id = zp.location_id
        JOIN zones zd ON t.do_location_id = zd.location_id
        GROUP BY zp.zone, zd.zone
        ORDER BY trips DESC
        LIMIT 200
    """,
    "payment_monthly": """
        SELECT pickup_month AS month,
               CASE payment_type WHEN 1 THEN 'Credit card' WHEN 2 THEN 'Cash' WHEN 3 THEN 'No charge'
                                 WHEN 4 THEN 'Dispute' WHEN 5 THEN 'Unknown' WHEN 6 THEN 'Voided'
                                 ELSE 'Other' END AS payment_type_name,
               COUNT(*)                     AS trips,
               ROUND(SUM(total_amount), 2)  AS revenue,
               ROUND(AVG(tip_pct), 2)       AS avg_tip_pct
        FROM trips
        GROUP BY pickup_month, payment_type
        ORDER BY month, payment_type_name
    """,
}

for name, sql in QUERIES.items():
    out = f"{LAKE}/gold/{name}"
    spark.sql(sql).coalesce(1).write.mode("overwrite").parquet(out)
    print(f"[GOLD] {name}: {spark.read.parquet(out).count():,} dòng")

spark.stop()
