import sys; sys.path.insert(0, "/app")
import pandas as pd, train as T
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
con = T.connect(); S = "s3://data"
print("== DESCRIBE yellow_tripdata_2024-01.parquet =="); print(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{S}/yellow_tripdata_2024-01.parquet')").df()[["column_name","column_type"]].to_string(index=False))
print("\n== số dòng từng file =="); tot = 0
for m in range(1, 13):
    n = con.execute(f"SELECT count(*) FROM read_parquet('{S}/yellow_tripdata_2024-{m:02d}.parquet')").fetchone()[0]; tot += n; print(f"yellow_tripdata_2024-{m:02d}.parquet {n:>12,}")
print(f"{'TỔNG':35s}{tot:>12,}")
print("\n== 5 dòng mẫu =="); print(con.execute(f"SELECT tpep_pickup_datetime, PULocationID, DOLocationID, passenger_count, trip_distance, fare_amount, tip_amount, total_amount FROM read_parquet('{S}/yellow_tripdata_2024-01.parquet') LIMIT 5").df().to_string(index=False))
print("\n== taxi_zone_lookup.csv (10 dòng đầu) =="); print(con.execute(f"SELECT * FROM read_csv_auto('{S}/taxi_zone_lookup.csv') LIMIT 10").df().to_string(index=False))
