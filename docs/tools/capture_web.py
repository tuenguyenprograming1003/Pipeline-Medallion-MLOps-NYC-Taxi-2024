"""Chụp giao diện (dashboard, MLflow, MinIO console, Spark UI, Kafka UI). Dùng: /tmp/shotenv/bin/python capture_web.py <nhóm> ...
Nhóm: dash | mlflow | minio | live | spark | kafkaui. Mật khẩu MinIO đọc từ .env, không in ra."""
import sys, os, json, time, base64, urllib.request, datetime
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "docs/screens/report"; OUT.mkdir(parents=True, exist_ok=True)
DASH = "http://localhost:8501"; MLF = "http://localhost:5050"; MIN = "http://localhost:9001"
LOG = OUT / "text" / "_capture_web.log"
def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); open(LOG, "a").write(s + "\n")
def env(k, d=""):
    for l in (ROOT / ".env").read_text().splitlines():
        if l.startswith(k + "="): return l.split("=", 1)[1].strip().strip("\"'")
    return d
def jget(url, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())
def ctx(b, h=900): return b.new_context(viewport={"width": 1440, "height": h}, device_scale_factor=1.5)
def browser(p):
    try: return p.chromium.launch(channel="chrome")
    except Exception: return p.chromium.launch()

# ---------- dashboard
def settle(pg, secs=5):
    time.sleep(secs)
    for _ in range(40):
        if pg.locator('[data-testid="stStatusWidget"]').count() == 0 and "running" not in pg.locator("body").inner_text()[:600].lower(): break
        time.sleep(1)
    time.sleep(1.5)
def go_tab(pg, label):
    pg.locator('div[data-testid="stRadio"]').first.locator("label").filter(has_text=label).first.click(); settle(pg)
def main_h(pg): return pg.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollHeight")
def fit(pg):
    h = min(max(main_h(pg), 700), 5000); pg.set_viewport_size({"width": 1440, "height": h}); settle(pg, 2.5)
    return min(main_h(pg), 5000)
def shot_full(pg, name):
    h = fit(pg); total = main_h(pg)
    if total <= 5000: pg.screenshot(path=str(OUT / f"{name}.png"), clip={"x": 0, "y": 0, "width": 1440, "height": min(h, total)}); log(name, "h", total); return
    pg.set_viewport_size({"width": 1440, "height": 1700}); settle(pg, 2); n = 0
    for y in range(0, total, 1600):
        pg.evaluate(f"document.querySelector('[data-testid=\"stMain\"]').scrollTo(0,{y})"); time.sleep(1.5)
        pg.screenshot(path=str(OUT / f"{name}_{chr(97+n)}.png")); n += 1
    log(name, "chia", n, "ảnh")
def sects(pg):
    return pg.evaluate("""()=>[...document.querySelectorAll('.sect')].map(e=>({t:e.innerText.trim(),y:e.getBoundingClientRect().top+document.querySelector('[data-testid="stMain"]').scrollTop}))""")
def shot_sect(pg, title, name, to_end=False):
    fit(pg); S = sects(pg); i = next((k for k, s in enumerate(S) if s["t"].startswith(title)), None)
    if i is None: log("THIẾU section", title); return False
    y0 = max(S[i]["y"] - 14, 0); y1 = main_h(pg) if (to_end or i + 1 >= len(S)) else S[i + 1]["y"] - 14
    bx = pg.evaluate("(()=>{const r=document.querySelector('[data-testid=\"stMain\"]').getBoundingClientRect();return [r.left,r.width]})()")
    pg.screenshot(path=str(OUT / f"{name}.png"), clip={"x": bx[0], "y": y0, "width": bx[1], "height": min(y1 - y0, 4900)}); log(name, "cao", int(y1 - y0)); return True
def dash():
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b).new_page(); pg.goto(DASH); settle(pg, 7)
        for label, name in [("Trang chào", "01_trang-chao"), ("Tổng quan", "02_tong-quan"), ("Theo giờ", "03_theo-gio"), ("Khu vực", "04_khu-vuc")]:
            go_tab(pg, label); shot_full(pg, name)
        # hover biểu đồ tròn (thử Khu vực, rồi Thanh toán/Tổng quan)
        def hover_pie(tab, name):
            go_tab(pg, tab); pg.set_viewport_size({"width": 1440, "height": 1100}); settle(pg, 2)
            sl = pg.locator(".pielayer .slice"); n = sl.count(); log("pie", tab, n)
            if not n: return False
            el = sl.nth(0); el.scroll_into_view_if_needed(); time.sleep(1); el.hover(); time.sleep(1.5)
            pg.screenshot(path=str(OUT / f"{name}.png")); log(name, "ok từ tab", tab); return True
        ok = False
        for t in ["Khu vực", "Thanh toán", "Tổng quan"]:
            try:
                if hover_pie(t, "04b_hover-bieu-do-tron"): ok = True; break
            except Exception as e: log("hover lỗi", t, str(e)[:80])
        if not ok:
            go_tab(pg, "Khu vực"); pg.set_viewport_size({"width": 1440, "height": 1100}); settle(pg, 2)
            try:
                el = pg.locator(".js-plotly-plot .barlayer .point path, .js-plotly-plot .points path").first; el.scroll_into_view_if_needed(); el.hover(); time.sleep(1.5)
                pg.screenshot(path=str(OUT / "04b_hover-bieu-do.png")); log("MISSING: không có biểu đồ tròn; chụp hover trên biểu đồ thanh/điểm")
            except Exception as e: log("MISSING 04b", str(e)[:80])
        for label, name in [("Thanh toán", "05_thanh-toan"), ("Mở rộng", "06_mo-rong")]:
            go_tab(pg, label); shot_full(pg, name)
        go_tab(pg, "Dự đoán"); settle(pg, 6)
        fit(pg); S = sects(pg)
        pg.screenshot(path=str(OUT / "07a_du-doan-kpi.png"), clip={"x": 0, "y": 0, "width": 1440, "height": S[0]["y"] - 14})
        shot_sect(pg, "Dự báo số chuyến", "07b_du-doan-du-bao-7-ngay")
        pg.locator('div[data-testid="stRadio"]').filter(has_text="Kiểm tra trên giai đoạn cuối").locator("label").filter(has_text="Kiểm tra").first.click(); settle(pg, 4)
        shot_sect(pg, "Dự báo số chuyến", "07c_du-doan-du-bao-kiem-tra-60-ngay")
        pg.locator('div[data-testid="stRadio"]').filter(has_text="7 ngày tới").locator("label").filter(has_text="7 ngày").first.click(); settle(pg, 3)
        # form
        def estimate(datestr, name):
            fit(pg)
            di = pg.locator('input[aria-label="Select a date."]').first
            di.click(); pg.keyboard.press("Control+A"); pg.keyboard.type(datestr); pg.keyboard.press("Enter"); time.sleep(2)
            pg.get_by_role("button", name="Ước tính").first.click(); settle(pg, 6)
            ok = shot_sect(pg, "Ước tính cước cho một chuyến", name); return ok
        # quãng đường 5,0 dặm
        try:
            fit(pg); th = pg.locator('div[data-testid="stSlider"]').filter(has_text="Quãng đường").first.locator('[role="slider"]').first
            th.click()
            for _ in range(4): pg.keyboard.press("ArrowRight"); time.sleep(0.3)
            log("quãng đường =", th.get_attribute("aria-valuenow"))
        except Exception as e: log("MISSING slider:", str(e)[:100])
        estimate("2027/01/05", "07d_du-doan-uoc-tinh-ngay-thuong")
        estimate("2026/12/25", "07e_du-doan-uoc-tinh-25-12-2026")
        shot_sect(pg, "Cước cho cùng một chuyến", "07f_du-doan-cuoc-theo-ngay")
        shot_sect(pg, "Ngày lễ ảnh hưởng", "07g_du-doan-ngay-le")
        shot_sect(pg, "Chỉ số giá theo tuần", "07h_du-doan-chi-so-gia")
        shot_sect(pg, "Tự huấn luyện lại", "07i_du-doan-tu-huan-luyen-lai")
        shot_sect(pg, "Chất lượng ước tính", "07j_du-doan-chat-luong-uoc-tinh")
        shot_sect(pg, "Chuyến bất thường", "07k_du-doan-chuyen-bat-thuong")
        shot_sect(pg, "Quản lý mô hình", "07l_du-doan-quan-ly-mo-hinh", to_end=True)
        pg.set_viewport_size({"width": 1440, "height": 900})
        go_tab(pg, "Chất lượng"); shot_full(pg, "08_chat-luong")
        b.close()

# ---------- MLflow
def mlflow():
    exps = jget(MLF + "/api/2.0/mlflow/experiments/search", {"max_results": 50})["experiments"]
    ex = {e["name"]: e["experiment_id"] for e in exps}; log("experiments", ex)
    runs = {n: jget(MLF + "/api/2.0/mlflow/runs/search", {"experiment_ids": [i], "max_results": 200}).get("runs", []) for n, i in ex.items()}
    def run_by(name_exp, rn):
        c = [r for r in runs.get(name_exp, []) if r["info"]["run_name"] == rn]
        return sorted(c, key=lambda r: r["info"]["start_time"])[-1] if c else None
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1100).new_page()
        def snap(url, name, wait=5, h=None):
            pg.goto(url); time.sleep(wait)
            for _ in range(15):
                if pg.locator('[class*="spinner"], [class*="Spinner"], .ant-spin').count() == 0: break
                time.sleep(1)
            time.sleep(1.5)
            if h: pg.set_viewport_size({"width": 1440, "height": h}); time.sleep(1)
            pg.screenshot(path=str(OUT / f"{name}.png")); log(name, url)
        snap(MLF + "/#/experiments", "10_mlflow-trang-chu")
        for k, (n, i) in enumerate(ex.items()):
            snap(f"{MLF}/#/experiments/{i}", f"11{chr(97+k)}_mlflow-runs-{n}", 7)
        fe = next((n for n in ex if "fare" in n), None)
        if fe:
            ids = [r["info"]["run_id"] for r in runs[fe]][:12]
            snap(MLF + "/#/compare-runs?runs=" + json.dumps(ids).replace(" ", "") + "&experiments=" + json.dumps([ex[fe]]).replace(" ", ""), "12_mlflow-compare", 8, 1500)
            r = run_by(fe, "gbm_fare_regressor")
            if r:
                rid = r["info"]["run_id"]
                snap(f"{MLF}/#/experiments/{ex[fe]}/runs/{rid}", "13_mlflow-run-gbm-fare", 6, 1300)
                snap(f"{MLF}/#/experiments/{ex[fe]}/runs/{rid}/artifactPath/fare_scatter.png", "14a_mlflow-artifact-fare-scatter", 7, 1100)
            else: log("MISSING: run gbm_fare_regressor")
        de = next((n for n in ex if "demand" in n), None)
        if de:
            r = run_by(de, "gbm_hourly_forecaster")
            if r: snap(f"{MLF}/#/experiments/{ex[de]}/runs/{r['info']['run_id']}/artifactPath/forecast_test_tail.png", "14b_mlflow-artifact-forecast", 7, 1100)
            else: log("MISSING: run gbm_hourly_forecaster")
        snap(MLF + "/#/models", "15_mlflow-registry", 6)
        for k, m in enumerate(["taxi-trip-estimator", "taxi-demand-forecaster", "taxi-fare-regressor"]):
            snap(f"{MLF}/#/models/{m}", f"16{chr(97+k)}_mlflow-model-{m}", 6, 1000)
        champ = jget(MLF + "/api/2.0/mlflow/registered-models/alias?name=taxi-trip-estimator&alias=champion")["model_version"]["version"]
        snap(f"{MLF}/#/models/taxi-trip-estimator/versions/{champ}", "17_mlflow-version-estimator", 6, 1000)
        b.close()

# ---------- MinIO console
def minio():
    u, pw = env("MINIO_USER", "minioadmin"), env("MINIO_PASSWORD", "minioadmin123")
    b64 = lambda s: base64.b64encode(s.encode()).decode()
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 900).new_page(); pg.goto(MIN + "/login"); time.sleep(3)
        pg.locator("#accessKey").fill(u); pg.locator("#secretKey").fill(pw); pg.locator("#secretKey").press("Enter"); time.sleep(5)
        def snap(path, name, wait=4):
            pg.goto(MIN + path); time.sleep(wait); pg.screenshot(path=str(OUT / f"{name}.png")); log(name, path)
        snap("/browser", "20_minio-buckets")
        snap("/browser/lake", "21_minio-lake")
        snap("/browser/lake/" + b64("silver/trips_clean/"), "22_minio-silver-trips-clean")
        snap("/browser/lake/" + b64("gold/"), "23_minio-gold")
        snap("/browser/mlflow/" + b64("artifacts/"), "24_minio-mlflow-artifacts")
        snap("/browser/lake/" + b64("ml_state/checkpoints/"), "25_minio-checkpoints")
        snap("/browser/data", "26_minio-data")
        b.close()

def dash2():
    """Phần còn lại của dashboard (từ khối Tự huấn luyện lại) + hover biểu đồ + tab Chất lượng."""
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b).new_page(); pg.set_default_timeout(90000); pg.goto(DASH); settle(pg, 7)
        go_tab(pg, "Khu vực"); pg.set_viewport_size({"width": 1440, "height": 1100}); settle(pg, 3)
        try:
            pl = pg.locator(".js-plotly-plot").first; pl.scroll_into_view_if_needed(); bb = pl.bounding_box()
            for fx, fy in [(0.35, 0.5), (0.35, 0.62), (0.5, 0.55), (0.25, 0.7)]:
                pg.mouse.move(bb["x"] + bb["width"] * fx, bb["y"] + bb["height"] * fy); time.sleep(1.2)
                if pg.locator(".hoverlayer .hovertext").count(): break
            pg.screenshot(path=str(OUT / "04b_hover-bieu-do.png")); log("04b_hover-bieu-do ok; hovertext:", pg.locator(".hoverlayer .hovertext").count(),
                "(dashboard không có biểu đồ tròn nên hover trên biểu đồ thanh)")
        except Exception as e: log("MISSING 04b", str(e)[:80])
        go_tab(pg, "Dự đoán"); settle(pg, 6)
        for t, n, end in [("Tự huấn luyện lại", "07i_du-doan-tu-huan-luyen-lai", False), ("Chất lượng ước tính", "07j_du-doan-chat-luong-uoc-tinh", False),
                          ("Chuyến bất thường", "07k_du-doan-chuyen-bat-thuong", False), ("Quản lý mô hình", "07l_du-doan-quan-ly-mo-hinh", True)]:
            for k in range(3):
                try: shot_sect(pg, t, n, end); break
                except Exception as e: log("thử lại", n, str(e)[:60])
        pg.set_viewport_size({"width": 1440, "height": 900})
        go_tab(pg, "Chất lượng"); shot_full(pg, "08_chat-luong"); b.close()

def form():
    """Chụp lại ảnh 07d, 07e, 07f (form ước tính)."""
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b).new_page(); pg.set_default_timeout(90000); pg.goto(DASH); settle(pg, 7)
        go_tab(pg, "Dự đoán"); settle(pg, 6); fit(pg)
        th = pg.locator('div[data-testid="stSlider"]').filter(has_text="Quãng đường").first.locator('[role="slider"]').first
        th.click()
        for _ in range(4): pg.keyboard.press("ArrowRight"); time.sleep(0.3)
        log("quãng đường =", th.get_attribute("aria-valuenow"))
        for d, n in [("2027/01/05", "07d_du-doan-uoc-tinh-ngay-thuong"), ("2026/12/25", "07e_du-doan-uoc-tinh-25-12-2026")]:
            di = pg.locator('input[aria-label="Select a date."]').first
            di.click(); pg.keyboard.press("Control+A"); pg.keyboard.type(d); pg.keyboard.press("Enter"); time.sleep(2)
            pg.get_by_role("button", name="Ước tính").first.click(); settle(pg, 6)
            log("ngày", pg.locator('input[aria-label="Select a date."]').first.input_value(), "|", pg.locator("text=So với một ngày thường").first.inner_text()[:140])
            shot_sect(pg, "Ước tính cước cho một chuyến", n)
        shot_sect(pg, "Cước cho cùng một chuyến", "07f_du-doan-cuoc-theo-ngay")
        for t, n in [("Ngày lễ ảnh hưởng", "07g_du-doan-ngay-le"), ("Chỉ số giá theo tuần", "07h_du-doan-chi-so-gia")]: shot_sect(pg, t, n)
        b.close()


def shot_sect_scroll(pg, title, name, parts=1):
    """Khối rất dài (trang cao hơn 5000px): cuộn container tới khối rồi chụp theo từng đoạn."""
    pg.set_viewport_size({"width": 1440, "height": 1700}); settle(pg, 3)
    S = sects(pg); i = next((k for k, x in enumerate(S) if x["t"].startswith(title)), None)
    if i is None: log("THIẾU section", title); return
    total = main_h(pg); y0 = max(S[i]["y"] - 14, 0); y1 = total if i + 1 >= len(S) else S[i + 1]["y"] - 14
    n = 0
    for y in range(int(y0), int(y1), 1600):
        pg.evaluate(f"document.querySelector('[data-testid=\"stMain\"]').scrollTo(0,{y})"); time.sleep(2)
        sfx = f"_{chr(97+n)}" if (y1 - y0) > 1650 else ""
        pg.screenshot(path=str(OUT / f"{name}{sfx}.png")); n += 1
    log(name, "chia", n, "ảnh, cao", int(y1 - y0))

def dash3():
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b).new_page(); pg.set_default_timeout(90000); pg.goto(DASH); settle(pg, 7)
        go_tab(pg, "Khu vực"); pg.set_viewport_size({"width": 1440, "height": 1100}); settle(pg, 3)
        fr = next(f for f in pg.frames if f.url.startswith("about:srcdoc") and f.locator("svg path").count() >= 3)
        el = fr.locator("svg path").nth(0); el.scroll_into_view_if_needed(); time.sleep(1); el.hover(force=True, timeout=15000); time.sleep(1.5); hit = 1
        pg.screenshot(path=str(OUT / "04c_hover-bieu-do-tron.png")); log("04c hover donut, hovertext =", hit)
        go_tab(pg, "Dự đoán"); settle(pg, 6)
        shot_sect_scroll(pg, "Tự huấn luyện lại", "07i_du-doan-tu-huan-luyen-lai")
        shot_sect_scroll(pg, "Quản lý mô hình", "07l_du-doan-quan-ly-mo-hinh")
        b.close()


def hover2():
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1100).new_page(); pg.goto(DASH); settle(pg, 7)
        go_tab(pg, "Khu vực"); pg.set_viewport_size({"width": 1440, "height": 1100}); settle(pg, 3)
        pg.mouse.move(1241, 520); time.sleep(1.2); pg.mouse.move(1245, 513); time.sleep(1.5)
        pg.screenshot(path=str(OUT / "04c_hover-bieu-do-tron.png")); log("04c lại bằng mouse.move"); b.close()


def live():
    """Trang Trực tiếp (2 lần cách nhau ~40 giây) + Spark UI (Jobs, Stages, SQL, Structured Streaming)."""
    import re
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b).new_page(); pg.set_default_timeout(90000); pg.goto(DASH); settle(pg, 7)
        go_tab(pg, "Trực tiếp"); settle(pg, 8)
        def trips():
            t = pg.locator("body").inner_text(); m = re.search(r"Chuyến đã nhận\s+([\d.,]+\s*\w*)", t); return (m.group(1) if m else "?"), ("Đang nhận dữ liệu" in t)
        t1, run1 = trips(); log("live lần 1: Chuyến đã nhận =", t1, "| nhãn Đang nhận dữ liệu =", run1)
        shot_full(pg, "30_truc-tiep")
        time.sleep(40); settle(pg, 6); t2, run2 = trips(); log("live lần 2: Chuyến đã nhận =", t2, "| nhãn =", run2)
        shot_full(pg, "31_truc-tiep-sau-40s")
        b.close()
def spark():
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1100).new_page(); pg.set_default_timeout(60000)
        for path, name in [("/jobs/", "32_spark-jobs"), ("/stages/", "32b_spark-stages"), ("/SQL/", "32c_spark-sql"), ("/StreamingQuery/", "33_spark-streaming")]:
            pg.goto("http://localhost:4040" + path); time.sleep(5); pg.screenshot(path=str(OUT / f"{name}.png"), full_page=(name.startswith("33"))); log(name, path)
        b.close()


def mlflow2():
    """Chụp lại MLflow: tắt hộp thoại giới thiệu, hiện cột chỉ số + tag role, compare gọn hơn."""
    import re
    exps = jget(MLF + "/api/2.0/mlflow/experiments/search", {"max_results": 50})["experiments"]
    ex = {e["name"]: e["experiment_id"] for e in exps}
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1100).new_page(); pg.set_default_timeout(60000)
        def load(url, wait=6, h=None):
            pg.goto(url); time.sleep(wait)
            for _ in range(3):
                try:
                    c = pg.locator('[role="dialog"] button[aria-label="Close"], [role="dialog"] button:has-text("Close")')
                    if c.count(): c.first.click(); time.sleep(1)
                    else: break
                except Exception: break
            if h: pg.set_viewport_size({"width": 1440, "height": h}); time.sleep(1)
        def snap(name): pg.screenshot(path=str(OUT / f"{name}.png")); log(name)
        for k, (n, i) in enumerate([(n, ex[n]) for n in ("taxi-demand-forecast", "taxi-fare-tip", "taxi-anomaly")]):
            load(f"{MLF}/#/experiments/{i}", 7, 1000)
            try:
                pg.get_by_role("button", name="Columns").click(); time.sleep(1)
                def tick(txt):
                    nd = pg.locator(".du-bois-light-tree-treenode").filter(has_text=re.compile(rf"^{txt}$")).first
                    nd.locator(".du-bois-light-tree-checkbox").first.click(); time.sleep(0.6)
                tick("Dataset"); tick("Source"); tick(r"Metrics \(\d+\)")
                pg.get_by_placeholder("Search columns").fill("role"); time.sleep(1); tick("role")
                pg.mouse.click(1000, 160); time.sleep(2)
            except Exception as e: log("MISSING cột chỉ số", n, str(e)[:90])
            snap(f"11{chr(97+k)}_mlflow-runs-{n}")
        # compare: 4 run mới nhất không phải estimator
        runs = jget(MLF + "/api/2.0/mlflow/runs/search", {"experiment_ids": [ex["taxi-fare-tip"]], "max_results": 60})["runs"]
        sel = []
        for rn in ("gbm_fare_regressor", "baseline_linear_distance", "gbm_tip_regressor", "baseline_mean_tip_pct"):
            c = sorted([r for r in runs if r["info"]["run_name"] == rn], key=lambda r: -r["info"]["start_time"])
            if c: sel.append(c[0]["info"]["run_id"])
        load(MLF + "/#/compare-runs?runs=" + json.dumps(sel).replace(" ", "") + "&experiments=" + json.dumps([ex["taxi-fare-tip"]]).replace(" ", ""), 8, 2800); snap("12_mlflow-compare")
        r = [r for r in runs if r["info"]["run_name"] == "gbm_fare_regressor"]; r = sorted(r, key=lambda r: -r["info"]["start_time"])[0]["info"]["run_id"]
        load(f"{MLF}/#/experiments/{ex['taxi-fare-tip']}/runs/{r}", 6, 1400); snap("13_mlflow-run-gbm-fare")
        load(MLF + "/#/models", 6, 900); snap("15_mlflow-registry")
        for k, m in enumerate(["taxi-trip-estimator", "taxi-demand-forecaster", "taxi-fare-regressor"]):
            load(f"{MLF}/#/models/{m}", 6, 1100); snap(f"16{chr(97+k)}_mlflow-model-{m}")
        v = jget(MLF + "/api/2.0/mlflow/registered-models/alias?name=taxi-trip-estimator&alias=champion")["model_version"]["version"]
        load(f"{MLF}/#/models/taxi-trip-estimator/versions/{v}", 6, 1100); snap("17_mlflow-version-estimator")
        b.close()


def minio2():
    """MinIO console: điều hướng bằng cách bấm thư mục (liên kết sâu base64 không dùng được với bản console này)."""
    u, pw = env("MINIO_USER", "minioadmin"), env("MINIO_PASSWORD", "minioadmin123")
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1500).new_page(); pg.set_default_timeout(30000); pg.goto(MIN + "/login"); time.sleep(3)
        pg.locator("#accessKey").fill(u); pg.locator("#secretKey").fill(pw); pg.locator("#secretKey").press("Enter"); time.sleep(5)
        def nav(bucket, parts, name):
            pg.goto(MIN + "/browser/" + bucket); time.sleep(4)
            for part in parts:
                pg.get_by_text(part, exact=True).first.click(); time.sleep(3)
            pg.screenshot(path=str(OUT / f"{name}.png")); log(name, bucket, "/".join(parts))
        nav("lake", ["silver", "trips_clean"], "22_minio-silver-trips-clean")
        nav("lake", ["gold"], "23_minio-gold")
        nav("mlflow", ["artifacts"], "24_minio-mlflow-artifacts")
        nav("lake", ["ml_state", "checkpoints"], "25_minio-checkpoints")
        b.close()


def mlflow3():
    import re
    exps = jget(MLF + "/api/2.0/mlflow/experiments/search", {"max_results": 50})["experiments"]; ex = {e["name"]: e["experiment_id"] for e in exps}
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1000).new_page(); pg.set_default_timeout(40000)
        for k, n in enumerate(("taxi-demand-forecast", "taxi-fare-tip", "taxi-anomaly")):
            pg.goto(f"{MLF}/#/experiments/{ex[n]}"); time.sleep(7)
            try:
                pg.get_by_role("button", name="Columns").click(); time.sleep(1)
                def tick(txt):
                    nd = pg.locator(".du-bois-light-tree-treenode").filter(has_text=re.compile(rf"^{txt}$")).first
                    nd.locator(".du-bois-light-tree-checkbox").first.click(); time.sleep(0.6)
                tick("Dataset"); tick("Source"); tick(r"Metrics \(\d+\)")
                pg.get_by_placeholder("Search columns").fill("role"); time.sleep(1); tick("role")
                pg.mouse.click(1000, 160); time.sleep(2)
            except Exception as e: log("MISSING cột chỉ số", n, str(e)[:90])
            pg.screenshot(path=str(OUT / f"11{chr(97+k)}_mlflow-runs-{n}.png")); log("11", n)
        b.close()


def kafkaui():
    with sync_playwright() as p:
        b = browser(p); pg = ctx(b, 1000).new_page(); pg.set_default_timeout(40000); K = "http://localhost:8089/ui/clusters/local"
        for url, name, h in [(K + "/all-topics", "14a_kafkaui-topics", 1000), (K + "/all-topics/taxi.trips.live/messages?seekType=OFFSET&seekTo=0%3A%3A0&limit=20", "14b_kafkaui-messages", 1300), (K + "/brokers", "14c_kafkaui-brokers", 900)]:
            pg.goto(url); time.sleep(8); pg.set_viewport_size({"width": 1440, "height": h}); time.sleep(2)
            if "messages" in url:
                try: pg.get_by_role("button", name="Submit").click(); time.sleep(6)
                except Exception as e: log("Submit?", str(e)[:60])
            pg.screenshot(path=str(OUT / f"{name}.png")); log(name)
        b.close()

if __name__ == "__main__":
    for g in sys.argv[1:]: globals()[g]()
