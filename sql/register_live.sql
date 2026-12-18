-- Đăng ký các bảng LIVE (Gold tính lại định kỳ từ Silver stream) để truy vấn bằng HiveQL
CREATE DATABASE IF NOT EXISTS nyc;
USE nyc;
DROP TABLE IF EXISTS live_kpi;
DROP TABLE IF EXISTS live_minutely;
DROP TABLE IF EXISTS live_zone;
CREATE TABLE live_kpi      USING parquet LOCATION 's3a://lake/gold/live_kpi';
CREATE TABLE live_minutely USING parquet LOCATION 's3a://lake/gold/live_minutely';
CREATE TABLE live_zone     USING parquet LOCATION 's3a://lake/gold/live_zone';
SHOW TABLES;
