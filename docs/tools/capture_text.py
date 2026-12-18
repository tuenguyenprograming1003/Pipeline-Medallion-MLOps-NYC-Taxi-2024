"""Chạy các lệnh CHỈ ĐỌC (mục 7), lưu text/NN_*.txt và dựng PNG bằng render_terminal. Dùng: /tmp/shotenv/bin/python capture_text.py [prefix ...]"""
import subprocess, sys, os, re, datetime, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/screens/report"; TXT = OUT / "text"; TXT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).parent))
from render_terminal import render
from playwright.sync_api import sync_playwright

def secrets():
    s = {"minioadmin123"}
    for l in (ROOT / ".env").read_text().splitlines():
        if l.startswith("MINIO_PASSWORD=") and l.split("=", 1)[1].strip(): s.add(l.split("=", 1)[1].strip().strip('"\''))
    return s
SEC = secrets()
def scrub(t):
    for s in SEC: t = t.replace(s, "********")
    return t
BL = "docker compose exec -T spark-thrift /opt/spark/bin/beeline -u jdbc:hive2://localhost:10000 --silent=true"
D = "docker compose run --rm --no-deps -v $PWD/docs/tools:/tools ml python "
AWS = "docker compose run --rm --no-deps --entrypoint aws minio-init --endpoint-url http://minio:9000 "
INV = lambda d: ("curl -s -X POST localhost:5001/invocations -H 'Content-Type: application/json' -d "
  "'{\"dataframe_split\":{\"columns\":[\"trip_distance\",\"pu_location_id\",\"do_location_id\",\"pickup_hour\",\"passenger_count\",\"rate_code_id\",\"pickup_date\"],\"data\":[[5.0,161,236,18,1,1,\"%s\"]]}}'" % d)
ITEMS = [
 ("40_docker-compose-ps", "docker compose ps", "docker compose ps"),
 ("41_timings", "cat logs/timings.csv", "cat logs/timings.csv; echo; echo '--- thống kê chất lượng dữ liệu (log silver) ---'; grep -iE 'rejected|hợp lệ|loại|valid|clean' logs/06_silver.log | tail -15"),
 ("42_kafka-offsets", "kafka-get-offsets.sh (taxi.trips.raw, taxi.trips.live) + topics --describe",
  "for t in taxi.trips.raw taxi.trips.live; do echo \"== offset $t ==\"; docker compose exec -T kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server localhost:9092 --topic $t 2>&1 | grep -v WARN; done; docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe 2>&1 | grep -E 'Topic:' "),
 ("43a_hive-show-tables", "beeline: SHOW TABLES IN nyc", BL + " -e 'SHOW TABLES IN nyc;'"),
 ("43b_hive-demo", "./run.sh demo", "./run.sh demo 2>&1 | grep -v -E '^(WARN|SLF4J)'"),
 ("43c_hive-mo-rong", "beeline: truy vấn bảng mở rộng",
  BL + " -e \"SELECT bucket, trips, avg_fare FROM nyc.distance_buckets ORDER BY bucket_order; SELECT * FROM nyc.ratecode_summary LIMIT 10; SELECT * FROM nyc.passenger_mix LIMIT 10;\""),
 ("44a_hive-ml-metrics", "beeline: SELECT task, model, metric, value FROM nyc.ml_metrics ... LIMIT 30",
  BL + " -e \"SELECT task, model, metric, round(value,4) AS value, decision FROM nyc.ml_metrics ORDER BY trained_at DESC, task, model, metric LIMIT 30;\""),
 ("44b_hive-retrain-log", "beeline: SELECT retrain_id, status, trigger, new_rows, decision_* FROM nyc.ml_retrain_log",
  BL + " -e \"SELECT retrain_id, status, trigger, new_rows, decision_forecast AS d_fc, decision_fare AS d_fare, decision_tip AS d_tip, decision_anomaly AS d_anom, decision_estimator AS d_est FROM nyc.ml_retrain_log ORDER BY started_at;\""),
 ("44c_hive-holiday", "beeline: SELECT * FROM nyc.ml_holiday_effect ORDER BY date", BL + " -e \"SELECT * FROM nyc.ml_holiday_effect ORDER BY date;\""),
 ("44d_hive-drift", "beeline: SELECT * FROM nyc.ml_drift", BL + " -e \"SELECT * FROM nyc.ml_drift;\""),
 ("44e_hive-anomalies", "beeline: SELECT * FROM nyc.ml_anomalies LIMIT 10", BL + " -e \"SELECT * FROM nyc.ml_anomalies LIMIT 10;\""),
 ("45_medallion-duckdb", "docker compose run --rm ml python duck_samples.py", D + "/tools/duck_samples.py 2>&1 | grep -v -E 'Container|Creating|Created|Running|Waiting|Healthy|Started'"),
 ("46_ml-serve", "curl localhost:5001/ping, /version, /invocations (ngày thường 2027-01-05 và 2026-12-25)",
  "echo '$ curl -s localhost:5001/ping'; curl -s -w '  [HTTP %{http_code}]\\n' localhost:5001/ping; echo; echo '$ curl -s localhost:5001/version'; curl -s localhost:5001/version | python3 -m json.tool; echo; echo '--- POST /invocations, chuyến 5,0 dặm, 18h, khu 161 -> 236, thứ Ba 2027-01-05 (ngày thường) ---'; " + INV("2027-01-05") + " | python3 -m json.tool; echo; echo '--- cùng chuyến, 2026-12-25 (Christmas Day) ---'; " + INV("2026-12-25") + " | python3 -m json.tool"),
 ("47_registry", "python registry_table.py (container ml, REST MLflow)", D + "/tools/registry_table.py 2>&1 | grep -v -E 'Container|Creating|Created|Running|Waiting|Healthy|Started'"),
 ("48_ml-history-status", "./run.sh ml_history ; ./run.sh status", "./run.sh ml_history 2>&1 | grep -v -E 'Container|Creating|Created|Running|Waiting|Healthy|Started'; echo; echo '$ ./run.sh status'; ./run.sh status"),
 ("49_test-lich-scheduler", "unittest test_calendar ; scheduler.py --dry-run",
  "docker compose run --rm --no-deps -v $PWD/ml:/app ml python -m unittest discover -s tests -v 2>&1 | grep -v -E 'Container|Creating|Created|Running|Waiting|Healthy|Started'; echo; echo '$ python scheduler.py --dry-run'; docker compose exec -T ml-scheduler python scheduler.py --dry-run 2>&1"),
 ("51_checkpoint-moi-nhat", "python checkpoint_show.py (s3://lake/ml_state/checkpoints/)", D + "/tools/checkpoint_show.py 2>&1 | grep -v -E 'Container|Creating|Created|Running|Waiting|Healthy|Started'"),
 ("52_aws-s3-ls", "aws s3 ls (lake, mlflow) rút gọn",
  "echo '== s3://lake/ =='; " + AWS + "s3 ls s3://lake/ 2>&1 | grep -v Container; for p in bronze silver gold ml_state; do echo \"== s3://lake/$p/ ==\"; " + AWS + "s3 ls s3://lake/$p/ 2>&1 | grep -v Container; done; echo '== s3://mlflow/ =='; " + AWS + "s3 ls s3://mlflow/ 2>&1 | grep -v Container; echo '== s3://lake/ (tổng) =='; " + AWS + "s3 ls s3://lake/ --recursive --summarize 2>&1 | tail -3"),
]
def logfrag(path, pats, n=40, tail=False):
    L = (ROOT / path).read_text(errors="replace").splitlines()
    return "\n".join(L[-n:] if tail else L[:n])
def find_logs():
    res = {}
    for f in sorted((ROOT / "logs").glob("*retrain*.log")):
        t = f.read_text(errors="replace")
        for k, pat in [("skip", "BỎ QUA"), ("promote", "promoted"), ("reject", "rejected")]:
            if pat in t and ("XONG" in t or k == "skip"): res.setdefault(k, []).append(f)
    return res
def main():
    only = sys.argv[1:]
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel="chrome")
        except Exception: b = p.chromium.launch()
        pg = b.new_context(device_scale_factor=1.5, viewport={"width": 1400, "height": 200}).new_page()
        jobs = []
        for name, shown, sh in ITEMS:
            if only and not any(name.startswith(o) for o in only): continue
            now = datetime.datetime.now().strftime("%H:%M:%S")
            r = subprocess.run(sh, shell=True, cwd=ROOT, capture_output=True, text=True, executable="/bin/bash")
            out = scrub(r.stdout + (("\n" + r.stderr) if r.returncode and r.stderr else ""))
            (TXT / f"{name}.txt").write_text(out, encoding="utf-8")
            render(shown, TXT / f"{name}.txt", str(OUT / f"{name}.png"), 45, pg)
            print(name, "rc", r.returncode, len(out.splitlines()), "dòng", flush=True)
        if not only or any("50" in o for o in only):
            lg = find_logs()
            parts = [("50_log-ml_train", "logs/ml_train.log", "logs/ml_train.log", 40, False),
                     ("50_log-gold_extra", "logs/gold_extra.log", "logs/gold_extra.log", 40, True),
                     ("50_log-ml_up", "logs/ml_up.log", "logs/ml_up.log", 40, True)]
            for key, nm in [("skip", "50a_log-retrain-bo-qua"), ("promote", "50b_log-retrain-thang-hang"), ("reject", "50c_log-retrain-tu-choi")]:
                if lg.get(key): parts.append((nm, str(lg[key][0].relative_to(ROOT)), str(lg[key][0].relative_to(ROOT)), 45, key != "skip"))
                else: print("THIẾU log", key)
            for name, shown, path, n, tail in parts:
                t = scrub((ROOT / path).read_text(errors="replace"))
                (TXT / f"{name}.txt").write_text(t, encoding="utf-8")
                L = t.splitlines(); sel = "\n".join(L[-n:] if tail else L[:n])
                tmp = TXT / f".{name}.tmp"; tmp.write_text(sel, encoding="utf-8")
                render(("tail -n %d " % n if tail else "head -n %d " % n) + shown, tmp, str(OUT / f"{name}.png"), n + 2, pg); tmp.unlink()
                print(name, "ok", flush=True)
        b.close()
if __name__ == "__main__":
    main()
