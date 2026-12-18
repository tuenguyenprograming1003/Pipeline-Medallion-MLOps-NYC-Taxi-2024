-- Đăng ký 13 bảng Gold của phần Machine Learning vào Hive (Parquet ngoài)
CREATE DATABASE IF NOT EXISTS nyc;
USE nyc;
DROP TABLE IF EXISTS ml_forecast;
DROP TABLE IF EXISTS ml_fare_eval;
DROP TABLE IF EXISTS ml_metrics;
DROP TABLE IF EXISTS ml_importance;
DROP TABLE IF EXISTS ml_anomalies;
DROP TABLE IF EXISTS ml_anomaly_hourly;
DROP TABLE IF EXISTS ml_anomaly_zone;
DROP TABLE IF EXISTS ml_anomaly_reason;
DROP TABLE IF EXISTS ml_price_index;
DROP TABLE IF EXISTS ml_holiday_effect;
DROP TABLE IF EXISTS ml_trend;
DROP TABLE IF EXISTS ml_retrain_log;
DROP TABLE IF EXISTS ml_drift;
CREATE TABLE ml_forecast        USING parquet LOCATION 's3a://lake/gold/ml_forecast';
CREATE TABLE ml_fare_eval       USING parquet LOCATION 's3a://lake/gold/ml_fare_eval';
CREATE TABLE ml_metrics         USING parquet LOCATION 's3a://lake/gold/ml_metrics';
CREATE TABLE ml_importance      USING parquet LOCATION 's3a://lake/gold/ml_importance';
CREATE TABLE ml_anomalies       USING parquet LOCATION 's3a://lake/gold/ml_anomalies';
CREATE TABLE ml_anomaly_hourly  USING parquet LOCATION 's3a://lake/gold/ml_anomaly_hourly';
CREATE TABLE ml_anomaly_zone    USING parquet LOCATION 's3a://lake/gold/ml_anomaly_zone';
CREATE TABLE ml_anomaly_reason  USING parquet LOCATION 's3a://lake/gold/ml_anomaly_reason';
CREATE TABLE ml_price_index     USING parquet LOCATION 's3a://lake/gold/ml_price_index';
CREATE TABLE ml_holiday_effect  USING parquet LOCATION 's3a://lake/gold/ml_holiday_effect';
CREATE TABLE ml_trend           USING parquet LOCATION 's3a://lake/gold/ml_trend';
CREATE TABLE ml_retrain_log     USING parquet LOCATION 's3a://lake/gold/ml_retrain_log';
CREATE TABLE ml_drift           USING parquet LOCATION 's3a://lake/gold/ml_drift';

-- Kiểm tra: chỉ số của lần huấn luyện gần nhất (ml_metrics nối thêm theo từng lần chạy: retrain_id, decision)
SELECT retrain_id, decision, task, model, metric, round(value, 4) AS value FROM ml_metrics
WHERE trained_at = (SELECT max(trained_at) FROM ml_metrics) AND metric IN ('wape_pct', 'mae', 'r2', 'injected_auc', 'fare_mae', 'tip_mae') ORDER BY task, metric, value;
-- Kiểm tra: 10 chuyến bất thường nhất
SELECT pickup_ts, pu_location_id, do_location_id, trip_distance, trip_minutes, fare_amount, speed_mph, reason, round(score, 4) AS score FROM ml_anomalies ORDER BY score LIMIT 10;
-- Nhật ký tự huấn luyện lại
SELECT retrain_id, started_at, status, trigger, new_rows, decision_forecast, decision_fare, decision_tip, decision_anomaly, decision_estimator, champion_version_estimator FROM ml_retrain_log ORDER BY started_at;
-- Ảnh hưởng của ngày lễ so với ngày thường cùng thứ (phần trăm)
SELECT date, holiday, trips, trips_vs_typical_pct, fare_per_mile_vs_typical_pct, avg_fare_vs_typical_pct, avg_speed_vs_typical_pct FROM ml_holiday_effect ORDER BY date;
