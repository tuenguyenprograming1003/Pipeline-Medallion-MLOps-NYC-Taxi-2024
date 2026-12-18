# Thu số liệu THẬT cho sơ đồ và KET-QUA-TONG-HOP (chỉ đọc). Chạy trong container ml.
import sys, json; sys.path.insert(0, "/app")
import pandas as pd, train as T, mlstate
con = T.connect(); L = T.LAKE; out = {}
out["dq_summary"] = con.execute(f"SELECT * FROM read_parquet('{L}/silver/dq_summary/*.parquet')").df().to_dict("records")
s3 = mlstate.s3(); sizes = {}; tables = {}
for bucket in ("lake", "data", "mlflow"):
    tot = {}; pg = s3.get_paginator("list_objects_v2")
    for pgi in pg.paginate(Bucket=bucket):
        for o in pgi.get("Contents", []):
            parts = o["Key"].split("/"); top = "/".join(parts[:2]) if bucket == "lake" and parts[0] in ("gold",) else parts[0]
            d = tot.setdefault(top, [0, 0]); d[0] += 1; d[1] += o["Size"]
    sizes[bucket] = tot
out["sizes"] = sizes
out["daily_summary"] = con.execute(f"SELECT sum(trips) trips, sum(revenue) revenue, sum(revenue)/sum(trips) avg_total, sum(avg_fare*trips)/sum(trips) avg_fare FROM read_parquet('{L}/gold/daily_summary/*.parquet')").df().to_dict("records")
out["ml_metrics"] = con.execute(f"SELECT task, model, metric, value, decision, trained_at FROM read_parquet('{L}/gold/ml_metrics/*.parquet') WHERE retrain_id IN (SELECT retrain_id FROM read_parquet('{L}/gold/ml_metrics/*.parquet') ORDER BY trained_at DESC LIMIT 1) ORDER BY task, model, metric").df().astype(str).to_dict("records")
print(json.dumps(out, ensure_ascii=False, default=str, indent=1))
