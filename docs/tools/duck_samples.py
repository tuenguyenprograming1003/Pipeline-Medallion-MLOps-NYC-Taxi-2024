# Mẫu dữ liệu từng lớp medallion (chỉ đọc). Chạy trong container ml: python /tools/duck_samples.py
import sys; sys.path.insert(0, "/app")
import pandas as pd, train as T
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 60)
con = T.connect(); L = T.LAKE
def q(sql): return con.execute(sql).df()
print("== BRONZE trips_kafka (3 dòng, cột value cắt ngắn) ==")
b = q(f"SELECT * FROM read_parquet('{L}/bronze/trips_kafka/*.parquet') LIMIT 3") if False else q(f"SELECT * FROM read_parquet('{L}/bronze/trips_kafka/**/*.parquet') LIMIT 3")
for c in b.columns:
    if b[c].dtype == object: b[c] = b[c].astype(str).str.slice(0, 70)
print(b.to_string())
print("\n== SILVER trips_clean (5 dòng) ==")
print(q(f"SELECT * FROM read_parquet('{L}/silver/trips_clean/**/*.parquet', hive_partitioning=true) LIMIT 5").to_string())
print("\n== GOLD daily_summary (5 dòng) ==")
print(q(f"SELECT * FROM read_parquet('{L}/gold/daily_summary/*.parquet') ORDER BY 1 LIMIT 5").to_string())
print("\n== Số dòng từng lớp ==")
for n, p in [("bronze/trips_kafka", "bronze/trips_kafka/**/*.parquet"), ("bronze/trips_batch", "bronze/trips_batch/**/*.parquet"),
             ("silver/trips_clean", "silver/trips_clean/**/*.parquet"), ("silver/trips_live_clean", "silver/trips_live_clean/**/*.parquet"),
             ("gold/daily_summary", "gold/daily_summary/*.parquet")]:
    try: print(f"{n:28s} {q(f'SELECT count(*) c FROM read_parquet({chr(39)}{L}/{p}{chr(39)}, hive_partitioning=true)').c[0]:>14,}")
    except Exception as e: print(f"{n:28s} (không đọc được: {str(e)[:60]})")
