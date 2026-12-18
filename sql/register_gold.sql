-- Đăng ký các bảng Gold/Silver (Parquet ngoài) vào metastore để truy vấn bằng HiveQL qua beeline/JDBC
CREATE DATABASE IF NOT EXISTS nyc;
USE nyc;

DROP TABLE IF EXISTS daily_summary;
DROP TABLE IF EXISTS hourly_demand;
DROP TABLE IF EXISTS zone_revenue;
DROP TABLE IF EXISTS top_routes;
DROP TABLE IF EXISTS payment_monthly;
DROP TABLE IF EXISTS pipeline_counts;
DROP TABLE IF EXISTS dq_summary;

CREATE TABLE daily_summary    USING parquet LOCATION 's3a://lake/gold/daily_summary';
CREATE TABLE hourly_demand    USING parquet LOCATION 's3a://lake/gold/hourly_demand';
CREATE TABLE zone_revenue     USING parquet LOCATION 's3a://lake/gold/zone_revenue';
CREATE TABLE top_routes       USING parquet LOCATION 's3a://lake/gold/top_routes';
CREATE TABLE payment_monthly  USING parquet LOCATION 's3a://lake/gold/payment_monthly';
CREATE TABLE pipeline_counts  USING parquet LOCATION 's3a://lake/gold/pipeline_counts';
CREATE TABLE dq_summary       USING parquet LOCATION 's3a://lake/silver/dq_summary';

SHOW TABLES;
