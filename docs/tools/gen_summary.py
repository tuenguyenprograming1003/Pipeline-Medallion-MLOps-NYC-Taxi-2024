"""Sinh KET-QUA-TONG-HOP.md từ số liệu thật (text/_facts.json, logs/timings.csv, MLflow REST). Không ước đoán."""
import json, csv, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "docs/screens/report"
f = json.load(open(OUT / "text/_facts.json")); dq = {r["metric"]: r["rows"] for r in f["dq_summary"]}
n = lambda x: f"{int(x):,}".replace(",", "."); mb = lambda b: f"{b/1048576:,.1f} MiB".replace(",", "x").replace(".", ",").replace("x", ".")
L = ["# Kết quả tổng hợp (số thật, mỗi số ghi nguồn)", "", "Sinh bằng `docs/tools/gen_summary.py` ngày 18/12/2026. Số nào không có thì ghi \"không có dữ liệu\".", ""]
L += ["## 1. Chất lượng dữ liệu (nguồn: s3://lake/silver/dq_summary, đọc bằng DuckDB)", "", "| Chỉ tiêu | Số dòng | Tỉ lệ |", "|---|---:|---:|"]
for k in ("total_rows", "valid_rows", "rejected_rows", "duplicates_removed", "clean_rows"):
    r = next(x for x in f["dq_summary"] if x["metric"] == k); L.append(f"| {k} | {n(r['rows'])} | {str(r['pct_of_total']).replace('.', ',')}% |")
L += ["", "Dòng bị loại theo từng lý do (một dòng có thể vi phạm nhiều luật):", "", "| Lý do | Số dòng | Tỉ lệ trên tổng |", "|---|---:|---:|"]
for r in sorted([x for x in f["dq_summary"] if x["metric"] not in ("total_rows", "valid_rows", "rejected_rows", "duplicates_removed", "clean_rows")], key=lambda x: -x["rows"]):
    L.append(f"| {r['metric']} | {n(r['rows'])} | {str(r['pct_of_total']).replace('.', ',')}% |")
L += ["", "## 2. Thời gian từng bước (nguồn: logs/timings.csv, đơn vị giây)", "", "| Bước | Giây |", "|---|---:|"]
tot = 0
for row in csv.reader(open(ROOT / "logs/timings.csv")):
    if len(row) == 2: L.append(f"| {row[0]} | {row[1]} |"); tot += int(row[1])
L += [f"| **Tổng** | **{tot}** ({tot//60} phút {tot%60} giây) |", ""]
sz = f["sizes"]; L += ["## 3. Số bảng và dung lượng trong MinIO (nguồn: liệt kê boto3 toàn bộ bucket)", "", "| Bucket / lớp | Số object | Dung lượng |", "|---|---:|---:|"]
g = {k: v for k, v in sz["lake"].items() if k.startswith("gold/")}
for k in ("bronze", "silver", "_checkpoints", "ml_state"): L.append(f"| lake/{k} | {n(sz['lake'][k][0])} | {mb(sz['lake'][k][1])} |")
L.append(f"| lake/gold ({len(g)} bảng) | {n(sum(v[0] for v in g.values()))} | {mb(sum(v[1] for v in g.values()))} |")
L.append(f"| data ({len(sz['data'])} object: 12 Parquet + CSV) | {n(sum(v[0] for v in sz['data'].values()))} | {mb(sum(v[1] for v in sz['data'].values()))} |")
L.append(f"| mlflow | {n(sum(v[0] for v in sz['mlflow'].values()))} | {mb(sum(v[1] for v in sz['mlflow'].values()))} |")
L += ["", "Ghi chú: `silver` gồm cả `trips_live_clean` do luồng live ghi thêm sau lần chạy lô.", ""]
d = f["daily_summary"][0]; L += ["## 4. KPI chính (nguồn: gold/daily_summary, 366 ngày)", "", f"- Tổng chuyến: {n(d['trips'])}", f"- Tổng doanh thu: ${n(d['revenue'])}", f"- Doanh thu trung bình mỗi chuyến: ${str(round(d['avg_total'],2)).replace('.', ',')}", f"- Cước (fare_amount) trung bình theo trọng số chuyến: ${str(round(d['avg_fare'],2)).replace('.', ',')}", ""]
R = json.load(urllib.request.urlopen(urllib.request.Request("http://localhost:5050/api/2.0/mlflow/registered-models/search?max_results=50")))["registered_models"]
L += ["## 5. Registry (nguồn: MLflow REST /registered-models/search, /model-versions/search)", "", "| Model | Số phiên bản | Alias hiện tại |", "|---|---:|---|"]
for m in sorted(R, key=lambda m: m["name"]):
    vs = json.load(urllib.request.urlopen(f"http://localhost:5050/api/2.0/mlflow/model-versions/search?filter=name%3D%27{m['name']}%27&max_results=200"))["model_versions"]
    al = ", ".join(f"{a['alias']}=v{a['version']}" for a in m.get("aliases", [])); L.append(f"| {m['name']} | {len(vs)} | {al} |")
L += ["", f"Tổng: {len(R)} model.", "", "## 6. Kết quả mô hình trong lần chạy gần nhất (nguồn: gold/ml_metrics, retrain_id mới nhất, holdout 17 đến 31/12/2024)", "", "| Bài | Mô hình | Chỉ số | Giá trị | Quyết định |", "|---|---|---|---:|---|"]
for r in f["ml_metrics"]:
    try: v = f"{float(r['value']):.4f}"
    except Exception: v = r["value"]
    L.append(f"| {r['task']} | {r['model']} | {r['metric']} | {v} | {r['decision']} |")
L += ["", "Chú ý: lần chạy gần nhất là lần \"baseline sạch\" ép thăng hạng (`--force --no-live --min-gain=-1`), nên cột Quyết định là `promoted` bất kể hơn thua.", ""]
(OUT / "KET-QUA-TONG-HOP.md").write_text("\n".join(L), encoding="utf-8"); print("ok", len(L), "dòng")
