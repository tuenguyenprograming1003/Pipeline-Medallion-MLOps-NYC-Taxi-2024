"""In 10 dòng gần nhất của ml_retrain_log."""
import duckdb
import pandas as pd

import train as T

con = T.connect()
df = T.read_gold(con, "ml_retrain_log")
if df is None or df.empty:
    print("Chưa có ml_retrain_log. Chạy: ./run.sh ml_retrain --force")
else:
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 60)
    d = df.sort_values("started_at").tail(10)
    print(d[["retrain_id", "started_at", "status", "trigger", "data_until", "new_rows", "decision_forecast", "decision_fare", "decision_tip",
             "decision_anomaly", "decision_estimator", "champion_version_estimator", "note"]].to_string(index=False))
