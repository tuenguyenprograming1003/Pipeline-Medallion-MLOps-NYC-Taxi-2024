USE nyc;

-- Q1. Số liệu theo lớp (bằng chứng pipeline đã chạy đủ)
SELECT layer, table_name, rows FROM pipeline_counts ORDER BY layer, table_name;

-- Q2. Chất lượng dữ liệu: vì sao dòng bị loại
SELECT metric, rows, pct_of_total FROM dq_summary ORDER BY rows DESC;

-- Q3. Doanh thu và số chuyến theo tháng
SELECT substr(CAST(trip_date AS STRING), 1, 7) AS month, SUM(trips) AS trips, ROUND(SUM(revenue), 0) AS revenue
FROM daily_summary GROUP BY substr(CAST(trip_date AS STRING), 1, 7) ORDER BY month;

-- Q4. Top 10 khu vực đón khách theo doanh thu
SELECT borough, zone, trips, revenue, avg_tip_pct FROM zone_revenue ORDER BY revenue DESC LIMIT 10;

-- Q5. Giờ cao điểm theo thứ trong tuần
SELECT dow_name, pickup_hour, trips FROM hourly_demand ORDER BY trips DESC LIMIT 10;

-- Q6. 10 tuyến phổ biến nhất
SELECT pickup_zone, dropoff_zone, trips, avg_fare FROM top_routes ORDER BY trips DESC LIMIT 10;

-- Q7. Tỷ lệ tip trung bình theo hình thức thanh toán
SELECT payment_type_name, SUM(trips) AS trips, ROUND(AVG(avg_tip_pct), 2) AS avg_tip_pct
FROM payment_monthly GROUP BY payment_type_name ORDER BY trips DESC;
