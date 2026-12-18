-- Đăng ký 6 bảng Gold mở rộng vào Hive (Parquet ngoài)
CREATE DATABASE IF NOT EXISTS nyc;
USE nyc;
DROP TABLE IF EXISTS distance_buckets;
DROP TABLE IF EXISTS speed_hourly;
DROP TABLE IF EXISTS passenger_mix;
DROP TABLE IF EXISTS ratecode_summary;
DROP TABLE IF EXISTS borough_monthly;
DROP TABLE IF EXISTS fare_components;
CREATE TABLE distance_buckets  USING parquet LOCATION 's3a://lake/gold/distance_buckets';
CREATE TABLE speed_hourly      USING parquet LOCATION 's3a://lake/gold/speed_hourly';
CREATE TABLE passenger_mix     USING parquet LOCATION 's3a://lake/gold/passenger_mix';
CREATE TABLE ratecode_summary  USING parquet LOCATION 's3a://lake/gold/ratecode_summary';
CREATE TABLE borough_monthly   USING parquet LOCATION 's3a://lake/gold/borough_monthly';
CREATE TABLE fare_components   USING parquet LOCATION 's3a://lake/gold/fare_components';
-- Thử nhanh
SELECT bucket, trips, avg_fare FROM distance_buckets ORDER BY bucket_order;
SELECT rate_name, trips, revenue FROM ratecode_summary;
