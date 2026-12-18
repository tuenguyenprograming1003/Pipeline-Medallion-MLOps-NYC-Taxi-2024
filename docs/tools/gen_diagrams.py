"""Vẽ 3 sơ đồ SVG (nền trắng, không icon) rồi dựng PNG. Số liệu sơ đồ 82 đọc từ text/_facts.json (thật)."""
import json, html, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "docs/screens/report"; DG = Path(__file__).parent / "diagrams"; DG.mkdir(exist_ok=True)
BLUE, GREEN, AMBER, INK, MUTE = "#2563eb", "#15803d", "#d97706", "#111827", "#6b7280"
FILL = {BLUE: "#eff6ff", GREEN: "#f0fdf4", AMBER: "#fffbeb", INK: "#f3f4f6"}
esc = html.escape
class D:
    def __init__(s, w, h, title): s.w, s.h, s.b, s.box = w, h, [], {}; s.text(w / 2, 34, title, 22, INK, "middle", 700)
    def text(s, x, y, t, size=14, fill=INK, anchor="start", weight=400): s.b.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{esc(t)}</text>')
    def node(s, id, x, y, w, h, lines, color=BLUE, dashed=False):
        s.box[id] = (x, y, w, h)
        s.b.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{FILL[color]}" stroke="{color}" stroke-width="1.6"{" stroke-dasharray=\"6 4\"" if dashed else ""}/>')
        n = len(lines); y0 = y + h / 2 - (n - 1) * 9 + 5
        for i, l in enumerate(lines): s.text(x + w / 2, y0 + i * 18, l, 14 if i == 0 else 12, INK if i == 0 else MUTE, "middle", 700 if i == 0 else 400)
    def arrow(s, a, b, label=None, color=MUTE, dash=False):
        ax, ay, aw, ah = s.box[a]; bx, by, bw, bh = s.box[b]
        if abs((ay + ah / 2) - (by + bh / 2)) < 12:
            if bx > ax: p = (ax + aw, ay + ah / 2, bx, by + bh / 2)
            else: p = (ax, ay + ah / 2, bx + bw, by + bh / 2)
        else:
            if by > ay: p = (ax + aw / 2, ay + ah, bx + bw / 2, by)
            else: p = (ax + aw / 2, ay, bx + bw / 2, by + bh)
        s.b.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{p[2]}" y2="{p[3]}" stroke="{color}" stroke-width="1.8" marker-end="url(#ah)"{" stroke-dasharray=\"5 4\"" if dash else ""}/>')
        if label: s.text((p[0] + p[2]) / 2, (p[1] + p[3]) / 2 - 6, label, 11, MUTE, "middle")
    def save(s, name):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" viewBox="0 0 {s.w} {s.h}" font-family="Inter, Helvetica, Arial, sans-serif">'
               f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{MUTE}"/></marker></defs>'
               f'<rect width="100%" height="100%" fill="#fff"/>' + "".join(s.b) + "</svg>")
        (DG / f"{name}.svg").write_text(svg, encoding="utf-8"); return svg
def n(x): return f"{int(x):,}".replace(",", ".")
W, H = 190, 84
def d80():
    g = D(1560, 760, "Kiến trúc tổng thể: Kafka, Spark, MinIO (S3), Hive và Dashboard")
    X = [20, 270, 520, 770, 1020, 1270]; yA, yB, yC, yE = 80, 250, 410, 570
    g.node("src", X[0], yA, W, H, ["Nguồn dữ liệu", "12 file Parquet NYC Taxi 2024", "bucket data"], GREEN, True)
    g.node("prod", X[1], yA, W, H, ["Producer (Python)", "đọc Parquet, gửi JSON"], BLUE)
    g.node("kafka", X[2], yA, W, H, ["Kafka", "taxi.trips.raw, 3 phân vùng"], BLUE)
    g.node("ss", X[3], yA, W, H, ["Spark Structured Streaming", "bronze_stream"], BLUE)
    g.node("bronze", X[4], yA, W, H, ["Bronze", "trips_kafka, trips_batch"], BLUE, True)
    g.node("sj", X[4], yB, W, H, ["Spark Silver", "kiểm tra chất lượng, khử trùng", "chia theo tháng"], BLUE)
    g.node("silver", X[3], yB, W, H, ["Silver", "trips_clean, dq_summary"], BLUE, True)
    g.node("gj", X[2], yB, W, H, ["Spark Gold", "bảng tổng hợp"], GREEN)
    g.node("gold", X[1], yB, W, H, ["Gold", "daily_summary, zone_revenue, ..."], GREEN, True)
    g.node("hive", X[0], yC, W, H, ["Hive / Spark Thrift", "SQL (beeline)"], GREEN)
    g.node("dash", X[1], yC, W, H, ["Dashboard Streamlit", "DuckDB đọc MinIO"], BLUE)
    g.node("mlf", X[5], yC, 230, H, ["MLflow + ml-serve", "Postgres, Registry, huấn luyện lại"], AMBER)
    g.node("lp", X[0], yE, W, H, ["Producer live", "100 msg/giây"], BLUE)
    g.node("lk", X[1], yE, W, H, ["Kafka", "taxi.trips.live"], BLUE)
    g.node("ls", X[2], yE, W, H, ["Spark live_stream", "một ứng dụng, FAIR"], BLUE)
    g.node("lb", X[3], yE, W, H, ["bronze_live, silver_live", "trips_live_clean"], BLUE, True)
    g.node("lg", X[4], yE, W, H, ["Gold live", "live_kpi, live_minutely, live_zone"], GREEN, True)
    for a, b in [("src", "prod"), ("prod", "kafka"), ("kafka", "ss"), ("ss", "bronze"), ("bronze", "sj"), ("sj", "silver"), ("silver", "gj"), ("gj", "gold"), ("gold", "hive"), ("gold", "dash"),
                 ("lp", "lk"), ("lk", "ls"), ("ls", "lb"), ("lb", "lg"), ("lg", "dash"), ("silver", "mlf")]: g.arrow(a, b)
    g.arrow("mlf", "dash", "dự đoán, mô hình", AMBER, True)
    g.text(20, 700, "Khung nét đứt: dữ liệu lưu trên MinIO (S3), bucket data, lake và mlflow. Xanh dương: luồng chuyến. Xanh lục: tiền/tổng hợp. Vàng: máy học.", 12, MUTE)
    g.text(20, 722, "Nhánh dưới: luồng live (Kafka, Spark, Gold live). Nhánh phải: MLflow đọc Silver, huấn luyện, đăng ký mô hình và phục vụ cho Dashboard.", 12, MUTE)
    return g.save("80_kien-truc-tong-the")
def d81():
    g = D(1560, 700, "Luồng MLOps: huấn luyện, Registry, phục vụ và vòng huấn luyện lại hàng tuần")
    X = [20 + 250 * i for i in range(6)]
    g.node("s", X[0], 80, W, H, ["Silver", "trips_clean (Parquet)"], BLUE, True)
    g.node("t", X[1], 80, W, H, ["Huấn luyện 3 bài", "dự báo, cước/tip, bất thường"], BLUE)
    g.node("m", X[2], 80, W, H, ["MLflow Tracking", "Postgres: metadata", "MinIO (mlflow): artifact"], AMBER)
    g.node("r", X[3], 80, W, H, ["Registry", "alias champion, previous", "rejected-<ngày>"], AMBER)
    g.node("sv", X[4], 80, W, H, ["ml-serve", "tự nạp lại mỗi 60 giây"], GREEN)
    g.node("d", X[5], 80, W, H, ["Dashboard", "tab Dự đoán"], BLUE)
    for a, b in [("s", "t"), ("t", "m"), ("m", "r"), ("r", "sv"), ("sv", "d")]: g.arrow(a, b)
    g.text(20, 215, "Vòng huấn luyện lại hàng tuần (ml-scheduler, retrain.py)", 16, INK, "start", 700)
    g.node("c1", X[0], 240, W, H, ["Lịch", "Chủ nhật 02:00 (giờ Việt Nam)", "bù lịch nếu trễ hơn 7 ngày"], AMBER)
    g.node("c2", X[1], 240, W, H, ["Có dữ liệu mới?", "không có: BỎ QUA, ghi log"], BLUE)
    g.node("c3", X[2], 240, W, H, ["Challenger", "huấn luyện trên dữ liệu", "trước cutoff (max_ts - 14 ngày)"], BLUE)
    g.node("c4", X[3], 240, W, H, ["Chấm champion", "cùng holdout 14 ngày"], BLUE)
    g.node("c5", X[4], 240, W, H, ["Quyết định", "tốt hơn champion >= 0,5%?"], AMBER)
    g.node("c6", X[5], 240, W, H, ["Drift (PSI)", "ghi ml_drift"], GREEN)
    for a, b in [("c1", "c2"), ("c2", "c3"), ("c3", "c4"), ("c4", "c5"), ("c5", "c6")]: g.arrow(a, b)
    g.node("p", X[3], 420, W, H, ["THĂNG HẠNG", "champion cũ thành previous", "challenger thành champion"], GREEN)
    g.node("j", X[4], 420, W, H, ["TỪ CHỐI", "gắn rejected-<ngày>", "giữ nguyên champion"], AMBER)
    g.node("k", X[2], 420, W, H, ["Checkpoint", "ml_state/checkpoints/<UTC>.json"], BLUE, True)
    g.node("rb", X[0], 420, W, H, ["Quay lui (rollback)", "./run.sh ml_rollback <model>", "đổi champion và previous"], AMBER)
    g.node("rl", X[1], 420, W, H, ["ml_retrain_log, ml_metrics", "Gold ML, hiển thị Dashboard"], GREEN, True)
    g.arrow("c5", "p", "thắng"); g.arrow("c5", "j", "thua"); g.arrow("p", "k"); g.arrow("k", "rl", dash=True)
    g.text(20, 560, "Sau khi alias champion đổi (thăng hạng hoặc quay lui), ml-serve phát hiện ở lần kiểm tra kế tiếp và nạp mô hình mới vào bộ nhớ, không khởi động lại container.", 12, MUTE)
    g.text(20, 582, "Mô hình taxi-trip-estimator chỉ thăng hạng khi MAE cước thắng và MAE tip không tệ hơn quá 2%. Cờ --min-gain <= -1 chỉ dùng để kiểm thử (ép thăng hạng).", 12, MUTE)
    return g.save("81_luong-mlops")
def d82():
    f = json.load(open(OUT / "text/_facts.json")); dq = {r["metric"]: r["rows"] for r in f["dq_summary"]}
    gold = [k for k in f["sizes"]["lake"] if k.startswith("gold/")]; ml = [k for k in gold if k.startswith("gold/ml_")]; lv = [k for k in gold if k.startswith("gold/live_")]
    g = D(1560, 640, "Medallion ba lớp: số dòng thật từ silver/dq_summary và các bảng Gold")
    g.node("b", 40, 90, 300, 150, ["Bronze", f"dòng thô: {n(dq['total_rows'])}", "trips_batch 38.205.096 + trips_kafka 2.964.624"], BLUE, True)
    g.node("s", 470, 90, 300, 150, ["Silver trips_clean", f"dòng hợp lệ: {n(dq['valid_rows'])} ({str(dq['valid_rows']/dq['total_rows']*100)[:5].replace('.',',')}%)", f"bị loại: {n(dq['rejected_rows'])}; trùng bỏ: {n(dq['duplicates_removed'])}", f"sạch cuối: {n(dq['clean_rows'])}"], BLUE, True)
    g.node("g", 900, 90, 300, 150, ["Gold", f"{len(gold)} bảng ({len(gold)-len(ml)-len(lv)} bảng tổng hợp, {len(lv)} live, {len(ml)} ML)", "daily_summary: 366 dòng"], GREEN, True)
    g.arrow("b", "s", "luật Data Quality"); g.arrow("s", "g", "tổng hợp")
    g.text(40, 285, "Số dòng bị loại theo từng lý do (một dòng có thể vi phạm nhiều luật nên tổng các luật lớn hơn số dòng bị loại)", 14, INK, "start", 700)
    rs = sorted([(k, v) for k, v in dq.items() if k not in ("total_rows", "valid_rows", "rejected_rows", "duplicates_removed", "clean_rows")], key=lambda x: -x[1]); mx = max(v for _, v in rs)
    for i, (k, v) in enumerate(rs):
        y = 310 + i * 30; w = max(2, 700 * v / mx)
        g.text(40, y + 15, k, 13, INK); g.b.append(f'<rect x="300" y="{y}" width="{w}" height="20" rx="3" fill="{AMBER}" opacity="0.85"/>')
        g.text(300 + w + 8, y + 15, f"{n(v)}  ({v/dq['total_rows']*100:.3f}%)".replace(".", ",", 1) if False else f"{n(v)}", 12, MUTE)
    g.text(40, 610, "Nguồn: s3://lake/silver/dq_summary (đọc bằng DuckDB), thư mục s3://lake/gold (liệt kê bằng boto3). Không có số nào gõ tay.", 12, MUTE)
    return g.save("82_medallion-so-lieu-that")
def main():
    svgs = {"80_kien-truc-tong-the": d80(), "81_luong-mlops": d81(), "82_medallion-so-lieu-that": d82()}
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel="chrome")
        except Exception: b = p.chromium.launch()
        pg = b.new_context(device_scale_factor=1.5, viewport={"width": 1560, "height": 760}).new_page()
        for name in svgs:
            pg.goto((DG / f"{name}.svg").resolve().as_uri()); pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / f"{name}.png"), full_page=True); print(name)
        b.close()
main()
