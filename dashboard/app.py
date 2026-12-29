"""NYC Taxi 2024 - dashboard 5 trang, đọc lớp Gold/Silver bằng DuckDB (S3/MinIO hoặc thư mục local)."""
import os

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------- cấu hình
LAKE = os.environ.get("LAKE_URI", "/lake")
DATA = os.environ.get("DATA_URI", "s3://data" if LAKE.startswith("s3://") else "")  # bucket dữ liệu gốc
S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "")
S3_KEY = os.environ.get("S3_KEY", "")
S3_SECRET = os.environ.get("S3_SECRET", "")

# Bảng màu nền trắng: 8 màu phân loại đã validate (thứ tự cố định). Màu có nghĩa: xanh dương = lượt chuyến, xanh lục = tiền.
ACCENT, ACCENT_TILE = "#257de0", "#2370cd"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
CATEGORICAL = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, "#008a17", "#6a4ce2", "#ec4647"]
SEQ = [[0, "#84b9f3"], [0.5, "#2370cd"], [1, "#0e3d7e"]]
MONEY, SLATE, WARN, BAD = "#0f7f57", "#243049", "#a86f00", "#c0353b"  # màu nền thẻ KPI: tiền, trung tính, cảnh báo, lỗi
BG, SURFACE, INK, INK2, GRID = "#ffffff", "#f6f7f9", "#17171a", "#66666d", "rgba(23,23,26,0.08)"
BOROUGH_COLOR = {}  # màu theo thực thể (borough), không theo thứ hạng
DOW_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DOW_VN = {"Mon": "Thứ Hai", "Tue": "Thứ Ba", "Wed": "Thứ Tư", "Thu": "Thứ Năm", "Fri": "Thứ Sáu", "Sat": "Thứ Bảy", "Sun": "Chủ nhật"}
PAGES = ["Trang chào", "Tổng quan", "Nhu cầu theo giờ", "Khu vực và tuyến", "Thanh toán", "Phân tích mở rộng", "Dự đoán", "Chất lượng dữ liệu", "Kho dữ liệu (MinIO)", "Trực tiếp (Kafka)"]
FONTS = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"

st.set_page_config(page_title="NYC Taxi 2024", layout="wide")
st.markdown(
    f"""
<style>
@import url('{FONTS}');
/* thang chữ: 12 phụ, 13 dữ liệu, 14 nội dung, 15 tiêu đề thẻ, 17 mục, 28 tiêu đề trang, 34 số KPI */
html, body, .stApp, .stMarkdown, .stCaption, label, h1, h2, h3, button, input, textarea, [data-baseweb] {{font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif !important;}}
.stApp {{font-size:14px; color:{INK};}}
.stMarkdown p, .stMarkdown li {{font-size:14px; line-height:1.6;}}
h1, .ph-t {{font-size:1.75rem !important; font-weight:700 !important; letter-spacing:-.02em; line-height:1.2; margin:0 0 4px !important; color:{INK};}}
h2, h3, .sect {{font-size:1.0625rem !important; font-weight:650 !important; color:{INK}; letter-spacing:-.005em;}}
.sect {{margin:26px 0 10px;}}
[data-testid="stCaptionContainer"], .stCaption, .ph-s {{font-size:12.5px !important; color:{INK2} !important;}}
[data-testid="stWidgetLabel"] p {{font-size:13px; font-weight:500; color:#3a3f4a;}}
[data-testid="stSlider"] * {{font-family:'Inter',sans-serif !important;}}
[data-testid="stSliderThumbValue"] {{font-size:12.5px !important; font-weight:600 !important; font-variant-numeric:tabular-nums; color:{ACCENT} !important;}}
[data-testid="stTickBar"] {{display:none;}}
.stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3 {{font-family:'Inter',system-ui,sans-serif !important;}}
[data-testid="stSidebar"] .stButton button p {{font-size:13px; font-weight:600; margin:0;}}
.block-container {{padding-top: 2.2rem; max-width: 1320px;}}
header[data-testid="stHeader"] {{background: transparent;}}
.stDeployButton, #MainMenu {{display: none !important;}}
.ph {{margin-bottom:14px;}}
.ph-s {{margin-top:2px;}}
/* thanh bên */
[data-testid="stSidebar"] {{background: {SURFACE}; border-right: 1px solid #e6e9ef;}}
[data-testid="stSidebar"] > div:first-child {{padding-top:1.2rem;}}
.brand {{display:flex; align-items:center; gap:10px; margin: 2px 0 2px 0;}}
.brand .bar {{width:4px; height:26px; background:{ACCENT}; border-radius:2px;}}
.brand .name {{font-size:1.2rem; font-weight:700; line-height:1; color:{INK}; letter-spacing:-.01em;}}
.brand-sub {{color:{INK2}; font-size:12.5px; margin: 4px 0 18px 14px;}}
.side-t {{font-size:13px; font-weight:600; color:{INK}; margin:0 0 6px;}}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"]:not(:has([data-testid="stVerticalBlockBorderWrapper"])) {{background:#fff; border:1px solid #e6e9ef !important; border-radius:10px; box-shadow:0 1px 2px rgba(16,24,40,.04);}}
.range {{display:inline-block; background:#eef4fd; color:#1b5fb8; font-size:12.5px; font-weight:600; padding:3px 10px; border-radius:999px; margin:4px 0 2px;}}
.side-n {{font-size:12px; color:{INK2}; line-height:1.55; margin-top:6px; padding-bottom:8px;}}
.kv {{display:grid; grid-template-columns:auto 1fr; gap:6px 12px; font-size:13px; margin-top:2px; padding-bottom:10px;}}
.kv .k {{color:{INK2};}} .kv .v {{color:{INK}; font-weight:500; text-align:right; font-variant-numeric:tabular-nums;}}
[data-testid="stSidebar"] .stButton button {{width:100%; border:1px solid #d9dde3; border-radius:8px; background:#fff; font-size:13px; font-weight:600; color:{INK}; padding:.45rem .8rem; transition:background .15s, border-color .15s;}}
[data-testid="stSidebar"] .stButton button:hover {{background:#f1f4f9; border-color:#c3cad6; color:{ACCENT};}}
.note {{color:{INK2}; font-size:14px; margin:-2px 0 16px 0; max-width: 78ch;}}
[data-testid="stPlotlyChart"] {{background:#fff; border:1px solid #e6e9ef; border-radius:10px; padding:10px 12px 4px; box-shadow:0 1px 2px rgba(16,24,40,.05);}}
.pill {{display:inline-block; padding:3px 12px; border-radius:999px; font-size:12.5px; font-weight:600; margin: 2px 10px 14px 0;}}
.pill.ok {{background:#e3f5ec; color:#0b6b48;}}
.pill.off {{background:#fde8e9; color:#a3262c;}}
.state-note {{color:{INK2}; font-size:13px;}}
.callout {{border:1px solid #cfe0f7; background:#f4f8fe; color:#1d3b66; border-radius:10px; padding:12px 16px; font-size:14px; line-height:1.6; margin:8px 0 14px;}}
.callout.warn {{border-color:#f3dfae; background:#fff9e8; color:#6b4a00;}}
.callout code {{background:rgba(0,0,0,.06); padding:1px 6px; border-radius:4px; font-size:13px;}}
/* bảng dữ liệu */
.tbl {{width:100%; border-collapse:separate; border-spacing:0; border:1px solid #e6e9ef; border-radius:10px; overflow:hidden; font-size:13px; background:#fff;}}
.tbl th {{background:{SURFACE}; color:#4a4f5a; font-size:12.5px; font-weight:600; text-align:left; padding:10px 14px; border-bottom:1px solid #e6e9ef;}}
.tbl td {{padding:9px 14px; border-bottom:1px solid #f0f2f6; color:{INK}; font-variant-numeric:tabular-nums;}}
.tbl tr:last-child td {{border-bottom:none;}}
.tbl tbody tr {{transition:background .12s;}} .tbl tbody tr:hover {{background:#f4f8fe;}}
.tbl .r {{text-align:right;}}
.tbl .cell {{position:relative; display:flex; justify-content:flex-end; align-items:center; min-height:20px;}}
.tbl .fill {{position:absolute; left:0; top:2px; bottom:2px; background:rgba(37,125,224,.14); border-radius:4px;}}
.tbl .cell span {{position:relative;}}
.chk {{display:flex; align-items:center; gap:4px; font-size:14px; margin:2px 0;}}
.chk .pill {{margin:0 10px 0 0;}}
/* tab điều hướng ngang ở đầu trang */
div[data-testid="stRadio"] > div[role="radiogroup"] {{display:flex; flex-wrap:wrap; gap:4px; border-bottom:1px solid #e6e9ef; margin-bottom:18px; padding-bottom:0;}}
div[data-testid="stRadio"] label[data-baseweb="radio"] {{margin:0 !important; padding:10px 16px 11px; border-bottom:2px solid transparent; border-radius:8px 8px 0 0; cursor:pointer; transition:background .15s, color .15s, border-color .15s;}}
div[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {{display:none;}}
div[data-testid="stRadio"] label[data-baseweb="radio"] p {{font-size:14px; font-weight:500; color:{INK2}; margin:0;}}
div[data-testid="stRadio"] label[data-baseweb="radio"]:hover {{background:#f1f4f9;}}
div[data-testid="stRadio"] label[data-baseweb="radio"]:hover p {{color:{INK};}}
div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {{border-bottom-color:{ACCENT}; background:#f4f8fe;}}
div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p {{color:{ACCENT}; font-weight:600;}}
/* hiệu ứng khi di chuột */
[data-testid="stPlotlyChart"] {{transition: box-shadow .2s ease, border-color .2s ease;}}
[data-testid="stPlotlyChart"]:hover {{box-shadow:0 8px 22px -10px rgba(16,24,40,.22); border-color:#d3d9e3;}}
/* trang chào */
.hero-t {{font-size:2.4rem; font-weight:700; letter-spacing:-.025em; line-height:1.1; color:{INK}; margin:2px 0 8px;}}
.hero-s {{color:#4a4f5a; font-size:1.05rem; line-height:1.6; max-width:68ch; margin:0 0 22px;}}
.flow {{display:grid; grid-template-columns:repeat(5,1fr); gap:14px;}}
.step, .ins, .defs > div {{background:#fff; border:1px solid #e6e9ef; border-radius:10px; padding:14px 16px; transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease;}}
.step {{position:relative;}}
.step:not(:last-child)::after {{content:""; position:absolute; right:-14px; top:50%; width:14px; height:2px; background:#cfd6e2;}}
.step:hover, .ins:hover, .defs > div:hover {{transform:translateY(-3px); box-shadow:0 10px 24px -10px rgba(16,24,40,.22); border-color:#cfd6e2;}}
.step .n {{font-size:12px; font-weight:700; color:{ACCENT};}}
.step .t {{font-weight:650; font-size:15px; margin:2px 0 4px; color:{INK};}}
.step .d {{font-size:13px; color:#5a606b; line-height:1.5;}}
.step .c {{margin-top:10px; font-size:13px; font-weight:600; color:{INK}; font-variant-numeric:tabular-nums;}}
.insights {{display:grid; grid-template-columns:repeat(4,1fr); gap:14px;}}
.ins .big {{font-size:1.5rem; font-weight:700; letter-spacing:-.02em; color:{INK}; font-variant-numeric:tabular-nums;}}
.ins .big.money {{color:{MONEY};}} .ins .big.acc {{color:{ACCENT};}}
.ins .lab {{font-size:13px; color:#4a4f5a; margin-top:4px; line-height:1.5;}}
.defs {{display:grid; grid-template-columns:repeat(3,1fr); gap:14px;}}
.defs .t {{font-weight:650; margin-bottom:4px; color:{INK};}}
.defs .d {{font-size:.9rem; color:#4a4f5a; line-height:1.6;}}
@media (max-width:900px) {{.flow, .insights, .defs {{grid-template-columns:1fr 1fr;}} .step::after {{display:none;}}}}
</style>
""",
    unsafe_allow_html=True,
)


def compact(n: float):
    """Rút gọn số lớn: (giá trị, số chữ số thập phân, đơn vị) để hiển thị và chạy số."""
    n = float(n)
    if abs(n) >= 1e9:
        return n / 1e9, 2, "tỷ"
    if abs(n) >= 1e6:
        return n / 1e6, 1, "triệu"
    if abs(n) >= 1e3:
        return n / 1e3, 1, "nghìn"
    return n, 0, ""


def meter(items, animate: bool = True, height: int = 134):
    """Dải thẻ KPI nền màu. items: [{label, value, decimals, unit, prefix, sub, color}]. Số chạy lên một lần khi mở trang."""
    import json
    import streamlit.components.v1 as components

    html = f"""
<link rel="stylesheet" href="{FONTS}">
<style>
body {{margin:0; background:transparent; font-family:'Inter',system-ui,sans-serif;}}
.m {{display:grid; grid-template-columns:repeat({len(items)}, 1fr); gap:12px; padding:4px 0 10px;}}
.c {{padding:14px 16px 12px; border-radius:10px; min-width:0; overflow:hidden; color:#fff; transition:transform .18s ease, box-shadow .18s ease;
     background-image:linear-gradient(135deg, rgba(255,255,255,.16), rgba(0,0,0,.14)); box-shadow:0 1px 3px rgba(16,24,40,.18);}}
.c:hover {{transform:translateY(-3px); box-shadow:0 12px 24px -10px rgba(16,24,40,.45);}}
.l {{font-size:12.5px; font-weight:500; opacity:.88;}}
.v {{font-size:clamp(24px,2.6vw,34px); font-weight:700; line-height:1.15; letter-spacing:-.02em; font-variant-numeric:tabular-nums;
     margin-top:6px; display:flex; flex-wrap:wrap; align-items:baseline; column-gap:6px;}}
.u {{font-size:13px; font-weight:500; opacity:.85; letter-spacing:0;}}
.s {{font-size:12px; margin-top:4px; min-height:15px; opacity:.85;}}
@media (max-width:760px) {{.m {{grid-template-columns:repeat(2,1fr);}}}}
</style>
<div class="m" id="m"></div>
<script>
const items = {json.dumps(items)};
const animate = {str(animate).lower()} && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const fmt = (v, d) => v.toLocaleString('vi-VN', {{minimumFractionDigits:d, maximumFractionDigits:d}});
const root = document.getElementById('m');
items.forEach((it, i) => {{
  const c = document.createElement('div'); c.className = 'c';
  c.style.backgroundColor = it.color || '{SLATE}';
  c.innerHTML = '<div class="l"></div><div class="v"><span class="n"></span><span class="u"></span></div><div class="s"></div>';
  c.querySelector('.l').textContent = it.label;
  c.querySelector('.u').textContent = it.unit || '';
  c.querySelector('.s').textContent = it.sub || '';
  root.appendChild(c);
  const n = c.querySelector('.n'), p = it.prefix || '';
  const show = v => n.textContent = (it.value === null) ? '\u2014' : p + fmt(v, it.decimals || 0);
  if (!animate || it.value === null) {{ show(it.value); return; }}
  const t0 = performance.now() + i * 90, dur = 1000;
  const tick = now => {{
    const k = Math.min(1, Math.max(0, (now - t0) / dur)), e = 1 - Math.pow(1 - k, 3);
    show(it.value * e); if (k < 1) requestAnimationFrame(tick);
  }};
  show(0); requestAnimationFrame(tick);
}});
</script>"""
    components.html(html, height=height)


def mi(label, n, prefix="", sub="", unit_override=None, decimals=None, color=None):
    v, d, u = compact(n)
    return {"label": label, "value": round(v, 4), "decimals": d if decimals is None else decimals,
            "unit": u if unit_override is None else unit_override, "prefix": prefix, "sub": sub, "color": color or SLATE}


# ---------------------------------------------------------------- dữ liệu
def connect():
    con = duckdb.connect()
    if LAKE.startswith("s3://"):
        con.execute("INSTALL httpfs; LOAD httpfs;")
        con.execute(f"SET s3_endpoint='{S3_ENDPOINT}'")
        con.execute(f"SET s3_access_key_id='{S3_KEY}'")
        con.execute(f"SET s3_secret_access_key='{S3_SECRET}'")
        con.execute("SET s3_url_style='path'")
        con.execute("SET s3_use_ssl=false")
    return con


@st.cache_data(ttl=60, show_spinner=False)
def load(layer: str, table: str) -> pd.DataFrame | None:
    try:
        return connect().execute(f"SELECT * FROM read_parquet('{LAKE}/{layer}/{table}/*.parquet')").df()
    except Exception:
        return None


# ---- trang Kho dữ liệu: duyệt bảng trong MinIO (chỉ đọc)
def q_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def q_str(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


@st.cache_data(ttl=60, show_spinner=False)
def lake_catalog() -> dict:
    """{tầng: {bảng: (mẫu đường dẫn, số file)}}. Lake gom theo <tầng>/<bảng>, bucket dữ liệu gốc thì mỗi file là một bảng."""
    con, found = connect(), {}
    for (f,) in con.execute("SELECT file FROM glob(?) ORDER BY file", [f"{LAKE}/**/*.parquet"]).fetchall():
        parts = f[len(LAKE):].strip("/").split("/")
        if len(parts) < 3 or any(x.startswith("_") for x in parts):  # bỏ _checkpoints, _temporary, _spark_metadata
            continue
        tables = found.setdefault(parts[0], {})
        tables[parts[1]] = (f"{LAKE}/{parts[0]}/{parts[1]}/**/*.parquet", tables.get(parts[1], ("", 0))[1] + 1)
    out = {k: found[k] for k in sorted(found, key=lambda k: (["bronze", "silver", "gold"].index(k) if k in ("bronze", "silver", "gold") else 9, k))}
    if DATA:
        for (f,) in con.execute("SELECT file FROM glob(?) ORDER BY file", [f"{DATA}/*"]).fetchall():
            if f.endswith((".parquet", ".csv")):
                out.setdefault("data", {})[f.rsplit("/", 1)[-1]] = (f, 1)
    return out


def table_source(path: str) -> str:
    if path.endswith(".csv"):
        return f"read_csv_auto({q_str(path)})"
    return f"read_parquet({q_str(path)}, hive_partitioning=true, union_by_name=true)"


@st.cache_data(ttl=60, show_spinner=False)
def table_schema(path: str) -> pd.DataFrame:
    return connect().execute(f"DESCRIBE SELECT * FROM {table_source(path)}").df()[["column_name", "column_type"]]


@st.cache_data(ttl=60, show_spinner=False)
def table_count(path: str, where: str = "", params: tuple = ()) -> int:
    return connect().execute(f"SELECT count(*) FROM {table_source(path)} {where}", list(params)).fetchone()[0]


@st.cache_data(ttl=60, show_spinner=False, max_entries=50)
def table_rows(path: str, cols: tuple, where: str, params: tuple, order: str, limit: int, offset: int) -> pd.DataFrame:
    sel_cols = ", ".join(q_ident(c) for c in cols)
    return connect().execute(f"SELECT {sel_cols} FROM {table_source(path)} {where} {order} LIMIT {int(limit)} OFFSET {int(offset)}", list(params)).df()


def fmt(n: float) -> str:
    """Số lớn gọn: 39,2 triệu / 1,02 tỷ."""
    if abs(n) >= 1e9:
        return f"{n / 1e9:.2f} tỷ"
    if abs(n) >= 1e6:
        return f"{n / 1e6:.1f} triệu"
    if abs(n) >= 1e3:
        return f"{n / 1e3:.1f} nghìn"
    return f"{n:,.0f}"


def style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=(72 if legend else 44), b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Helvetica, Arial, sans-serif", size=12, color=INK2),
        title=dict(font=dict(family="Inter, Helvetica, Arial, sans-serif", size=15, color=INK), x=0, xanchor="left", y=0.97, yanchor="top"),
        colorway=CATEGORICAL, hovermode=(fig.layout.hovermode or "closest"), showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title=None),
        hoverlabel=dict(bgcolor="#1f2530", bordercolor="#1f2530", font=dict(color="#ffffff", size=12)),
        transition=dict(duration=300, easing="cubic-in-out"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#d9dde3", ticks="outside", tickcolor="#d9dde3")
    if fig.layout.hovermode in ("x unified", "x"):
        fig.update_xaxes(showspikes=True, spikemode="across", spikesnap="cursor", spikecolor="#aab2bf", spikethickness=1, spikedash="dot")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)")
    return fig


def donut(title: str, labels, values, colors, height: int = 470, center_label: str = "Tổng"):
    """Biểu đồ tròn dạng vòng: rê chuột vào lát hoặc dòng chú thích thì lát nổi ra, số liệu hiện ở giữa."""
    import json
    import streamlit.components.v1 as components

    tot = float(sum(values))
    data = [{"name": str(n), "value": float(v), "pct": (v / tot * 100 if tot else 0.0), "color": c}
            for n, v, c in zip(labels, values, colors)]
    html = f"""
<link rel="stylesheet" href="{FONTS}">
<style>
html,body {{margin:0; font-family:'Inter',system-ui,sans-serif; color:{INK};}}
.card {{box-sizing:border-box; height:{height - 4}px; border:1px solid #e6e9ef; border-radius:10px; padding:14px 16px; display:flex; flex-direction:column; background:#fff; box-shadow:0 1px 2px rgba(16,24,40,.05);}}
.ttl {{font-size:15px; font-weight:600; letter-spacing:-.005em;}}
.body {{flex:1; display:flex; flex-direction:column; align-items:center; justify-content:flex-start; gap:8px; min-height:0; padding-top:6px;}}
svg {{width:196px; height:196px; flex:none; overflow:visible;}}
.arc {{cursor:pointer; transition:transform .2s ease, opacity .2s ease; stroke:#fff; stroke-width:2;}}
.dim {{opacity:.3;}}
.ring {{animation:rise .7s ease both; transform-origin:120px 120px;}}
@keyframes rise {{from {{opacity:0; transform:rotate(-25deg) scale(.92);}} to {{opacity:1; transform:none;}}}}
@media (prefers-reduced-motion: reduce) {{.ring {{animation:none;}} .arc {{transition:none;}}}}
.cn {{font-size:12px; fill:{INK2};}} .cv {{font-size:22px; font-weight:700; fill:{INK};}} .cp {{font-size:12px; font-weight:600; fill:{INK2};}}
.leg {{width:100%; flex:none;}}
.row {{display:grid; grid-template-columns:12px 1fr auto auto; align-items:center; gap:8px; padding:4px 8px; border-radius:6px; font-size:13px; cursor:pointer; transition:background .15s;}}
.row:hover, .row.on {{background:#f1f4f9;}}
.sw {{width:10px; height:10px; border-radius:3px;}}
.nm {{overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}}
.pc {{font-weight:600; font-variant-numeric:tabular-nums; text-align:right; min-width:44px;}}
.am {{color:{INK2}; font-variant-numeric:tabular-nums; text-align:right; min-width:62px;}}
</style>
<div class="card"><div class="ttl">{title}</div>
<div class="body"><svg viewBox="0 0 240 240" id="s"><g class="ring" id="g"></g>
<text class="cn" x="120" y="108" text-anchor="middle" id="cn"></text>
<text class="cv" x="120" y="134" text-anchor="middle" id="cv"></text>
<text class="cp" x="120" y="153" text-anchor="middle" id="cp"></text></svg>
<div class="leg" id="leg"></div></div></div>
<script>
const D = {json.dumps(data)}, TOTAL = {tot}, CL = {json.dumps(center_label)};
const money = v => v >= 1e9 ? '$' + (v/1e9).toLocaleString('vi-VN', {{minimumFractionDigits:2, maximumFractionDigits:2}}) + ' tỷ' : v >= 1e6 ? '$' + (v/1e6).toLocaleString('vi-VN', {{minimumFractionDigits:1, maximumFractionDigits:1}}) + ' triệu' : '$' + Math.round(v).toLocaleString('vi-VN');
const pct = p => p < 0.1 ? '<0,1%' : p.toFixed(1).replace('.', ',') + '%';
const cx = 120, cy = 120, R = 104, r = 66, NS = 'http://www.w3.org/2000/svg';
const pt = (rad, a) => [cx + rad * Math.cos(a), cy + rad * Math.sin(a)];
const g = document.getElementById('g'), leg = document.getElementById('leg');
const cn = document.getElementById('cn'), cv = document.getElementById('cv'), cp = document.getElementById('cp');
const arcs = [], rows = [];
let a0 = -Math.PI / 2;
D.forEach((d, i) => {{
  const span = Math.min(2 * Math.PI * (TOTAL ? d.value / TOTAL : 0), 2 * Math.PI - 0.0001), a1 = a0 + span, big = span > Math.PI ? 1 : 0;
  const [x0, y0] = pt(R, a0), [x1, y1] = pt(R, a1), [x2, y2] = pt(r, a1), [x3, y3] = pt(r, a0);
  const p = document.createElementNS(NS, 'path');
  p.setAttribute('d', `M${{x0}},${{y0}} A${{R}},${{R}} 0 ${{big}} 1 ${{x1}},${{y1}} L${{x2}},${{y2}} A${{r}},${{r}} 0 ${{big}} 0 ${{x3}},${{y3}} Z`);
  p.setAttribute('fill', d.color); p.setAttribute('class', 'arc');
  const mid = (a0 + a1) / 2; p.dataset.dx = Math.cos(mid) * 9; p.dataset.dy = Math.sin(mid) * 9;
  g.appendChild(p); arcs.push(p); a0 = a1;
  const row = document.createElement('div'); row.className = 'row';
  row.innerHTML = '<span class="sw" style="background:' + d.color + '"></span><span class="nm"></span><span class="pc"></span><span class="am"></span>';
  row.querySelector('.nm').textContent = d.name; row.querySelector('.pc').textContent = pct(d.pct); row.querySelector('.am').textContent = money(d.value);
  leg.appendChild(row); rows.push(row);
  [p, row].forEach(el => {{ el.addEventListener('mouseenter', () => on(i)); el.addEventListener('mouseleave', off); }});
}});
function reset() {{ cn.textContent = CL; cv.textContent = money(TOTAL); cp.textContent = ''; }}
function on(i) {{
  arcs.forEach((p, k) => {{ p.classList.toggle('dim', k !== i); p.style.transform = k === i ? `translate(${{p.dataset.dx}}px, ${{p.dataset.dy}}px)` : ''; rows[k].classList.toggle('on', k === i); }});
  cn.textContent = D[i].name; cv.textContent = money(D[i].value); cp.textContent = pct(D[i].pct) + ' tổng';
}}
function off() {{ arcs.forEach((p, k) => {{ p.classList.remove('dim'); p.style.transform = ''; rows[k].classList.remove('on'); }}); reset(); }}
reset();
</script>"""
    components.html(html, height=height)


def callout(msg: str, kind: str = "info"):
    import re as _re
    body = _re.sub(r"`([^`]+)`", r"<code>\1</code>", msg)
    st.markdown(f'<div class="callout {kind}">{body}</div>', unsafe_allow_html=True)


def callout_warn(msg: str):
    callout(msg, "warn")


def table(df: pd.DataFrame, cols):
    """Bảng HTML cùng font với toàn trang. cols: [(khóa, tiêu đề, kiểu)] với kiểu: text, int, money, num, bar."""
    import html as _h

    def cell(v, kind, mx):
        if kind == "text":
            return f"<td>{_h.escape(str(v))}</td>"
        v = float(v) if pd.notna(v) else None
        if v is None:
            return '<td class="r">\u2014</td>'
        txt = {"int": f"{v:,.0f}", "bar": f"{v:,.0f}", "money": f"${v:,.2f}", "num": f"{v:,.2f}"}[kind]
        if kind == "bar":
            w = (v / mx * 100) if mx else 0
            return f'<td class="r"><div class="cell"><div class="fill" style="width:{w:.1f}%"></div><span>{txt}</span></div></td>'
        return f'<td class="r">{txt}</td>'

    mx = {k: float(df[k].max()) for k, _, kd in cols if kd == "bar"}
    head = "".join(f'<th class="{"" if kd == "text" else "r"}">{_h.escape(t)}</th>' for _, t, kd in cols)
    body = "".join("<tr>" + "".join(cell(r[k], kd, mx.get(k, 0)) for k, _, kd in cols) + "</tr>" for _, r in df.iterrows())
    st.markdown(f'<table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>', unsafe_allow_html=True)


def note(txt: str):
    st.markdown(f'<div class="note">{txt}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- tải Gold
daily = load("gold", "daily_summary")
has_hist = daily is not None and not daily.empty
if has_hist:
    daily["trip_date"] = pd.to_datetime(daily["trip_date"])
    daily["month"] = daily["trip_date"].dt.strftime("%Y-%m")
    months = sorted(daily["month"].unique())
else:
    months = []
hourly, zones, routes = load("gold", "hourly_demand"), load("gold", "zone_revenue"), load("gold", "top_routes")
pay, counts, dq = load("gold", "payment_monthly"), load("gold", "pipeline_counts"), load("silver", "dq_summary")

# ---------------------------------------------------------------- thanh bên
if zones is not None:
    for i, b in enumerate(sorted(zones["borough"].dropna().unique())):
        BOROUGH_COLOR[b] = CATEGORICAL[i % len(CATEGORICAL)]
cnt_all = {r.table_name: int(r.rows) for r in counts.itertuples()} if counts is not None else {}
with st.sidebar:
    st.markdown('<div class="brand"><div class="bar"></div><div class="name">NYC Taxi 2024</div></div>'
                '<div class="brand-sub">Kafka, Spark, MinIO, Hive</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown('<div class="side-t">Khoảng thời gian</div>', unsafe_allow_html=True)
        if months:
            m_from, m_to = st.select_slider("Khoảng tháng", options=months, value=(months[0], months[-1]), label_visibility="collapsed")
            n_m = months.index(m_to) - months.index(m_from) + 1
            st.markdown(f'<span class="range">{m_from} đến {m_to}</span><span class="state-note"> {n_m} tháng</span>', unsafe_allow_html=True)
            st.markdown('<div class="side-n">Lọc các trang Trang chào, Tổng quan, Thanh toán và Mở rộng. Trang giờ và khu vực luôn là cả năm.</div>', unsafe_allow_html=True)
        else:
            m_from = m_to = ""
            st.markdown('<div class="side-n">Chưa có dữ liệu Gold.</div>', unsafe_allow_html=True)
    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown('<div class="side-t">Nguồn dữ liệu</div>', unsafe_allow_html=True)
        raw_rows = cnt_all.get("trips_batch", 0) + cnt_all.get("trips_kafka", 0)
        st.markdown('<div class="kv"><span class="k">Lưu trữ</span><span class="v">MinIO (S3)</span>'
                    '<span class="k">Xử lý</span><span class="v">Spark</span>'
                    '<span class="k">Truy vấn</span><span class="v">Hive SQL</span>'
                    + (f'<span class="k">Dòng nạp</span><span class="v">{fmt(raw_rows)}</span>' if raw_rows else "")
                    + '</div>', unsafe_allow_html=True)
    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    if st.button("Tải lại dữ liệu", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

NAV = {"Nhu cầu theo giờ": "Theo giờ", "Khu vực và tuyến": "Khu vực", "Phân tích mở rộng": "Mở rộng", "Dự đoán": "Dự đoán", "Chất lượng dữ liệu": "Chất lượng", "Kho dữ liệu (MinIO)": "Kho MinIO", "Trực tiếp (Kafka)": "Trực tiếp"}
page = st.radio("Trang", PAGES, horizontal=True, label_visibility="collapsed", key="page_nav", format_func=lambda p: NAV.get(p, p))

if page not in ("Trực tiếp (Kafka)", "Kho dữ liệu (MinIO)"):  # hai trang này không cần Gold
    if not has_hist:
        st.title("NYC Yellow Taxi 2024")
        callout("Chưa có dữ liệu Gold. Chạy `./run.sh gold` rồi tải lại trang.")
        st.stop()
    sel = daily[(daily["month"] >= m_from) & (daily["month"] <= m_to)]
    if sel.empty:
        callout_warn("Khoảng tháng không có dữ liệu.")
        st.stop()

# ================================================================ TRANG CHÀO
if page == "Trang chào":
    cnt = cnt_all
    total_trips, total_rev = sel["trips"].sum(), sel["revenue"].sum()
    st.markdown(f'<div class="ph"><div class="ph-t">NYC Yellow Taxi 2024</div>'
                f'<div class="ph-s">Tổng quan điều hành, từ {m_from} đến {m_to}, {len(sel)} ngày</div></div>', unsafe_allow_html=True)

    # hàng 1: KPI, có so sánh với tháng trước (tính theo trung bình mỗi ngày)
    mm = sel.groupby("month").agg(trips=("trips", "sum"), revenue=("revenue", "sum"), days=("trips", "size"))
    sub_t = sub_r = ""
    if len(mm) >= 2 and mm["days"].iloc[-1] >= 15 and mm["days"].iloc[-2] >= 15:
        dt = (mm["trips"].iloc[-1] / mm["days"].iloc[-1]) / (mm["trips"].iloc[-2] / mm["days"].iloc[-2]) - 1
        dr = (mm["revenue"].iloc[-1] / mm["days"].iloc[-1]) / (mm["revenue"].iloc[-2] / mm["days"].iloc[-2]) - 1
        lab = f"Tháng {int(mm.index[-1][5:])} so với tháng {int(mm.index[-2][5:])}, theo ngày: "
        sub_t, sub_r = lab + f"{dt * 100:+.1f}%".replace(".", ","), lab + f"{dr * 100:+.1f}%".replace(".", ",")
    tip = (sel["avg_tip_pct"] * sel["trips"]).sum() / total_trips
    tiles = [mi("Số chuyến", total_trips, color=ACCENT_TILE, sub=sub_t),
             mi("Doanh thu", total_rev, prefix="$", color=MONEY, sub=sub_r),
             {"label": "Doanh thu mỗi chuyến", "value": round(total_rev / total_trips, 2), "decimals": 2, "prefix": "$", "unit": "", "sub": "", "color": SLATE},
             {"label": "Tip TB (thẻ)", "value": (None if pd.isna(tip) else round(float(tip), 1)), "decimals": 1, "unit": "%", "sub": "", "color": SLATE}]
    raw = cnt.get("trips_batch", 0) + cnt.get("trips_kafka", 0)
    if cnt.get("trips_clean") and raw:
        tiles.append({"label": "Dữ liệu sạch", "value": round(cnt["trips_clean"] / raw * 100, 2), "decimals": 2, "unit": "%", "sub": f"{fmt(cnt['trips_clean'])} trên {fmt(raw)} dòng", "color": SLATE})
    meter(tiles)

    # hàng 2: xu hướng theo tháng và cơ cấu doanh thu theo quận
    left, right = st.columns([2, 1])
    mo = sel.groupby("month", as_index=False).agg(trips=("trips", "sum"))
    f = go.Figure(go.Bar(x=mo["month"], y=mo["trips"], marker_color=ACCENT, marker_cornerradius=4, hovertemplate="%{x}<br>%{y:,} chuyến<extra></extra>"))
    f.update_layout(title="Số chuyến theo tháng"); f.update_xaxes(type="category")
    left.plotly_chart(style(f, 394, False), use_container_width=True)
    with right:
        if zones is not None and not zones.empty:
            bz = zones.groupby("borough")["revenue"].sum().sort_values(ascending=False)
            names, vals, cols = list(bz.index[:5]), list(bz.values[:5]), [BOROUGH_COLOR[b] for b in bz.index[:5]]
            if len(bz) > 5:
                names.append("Khác"); vals.append(float(bz.values[5:].sum())); cols.append("#9aa4b2")
            donut("Doanh thu theo quận (cả năm)", names, vals, cols, height=398, center_label="Tổng doanh thu")

    # hàng 3: nhịp trong ngày và hình thức thanh toán
    c1, c2 = st.columns(2)
    if hourly is not None and not hourly.empty:
        h = hourly.copy()
        h["kind"] = h["pickup_dow"].isin([1, 7]).map({True: "Cuối tuần", False: "Ngày thường"})
        g = h.groupby(["kind", "pickup_hour"])["trips"].sum().reset_index()
        g["avg"] = g.apply(lambda r: r["trips"] / (2 if r["kind"] == "Cuối tuần" else 5), axis=1)
        f = go.Figure()
        for name, col in (("Ngày thường", BLUE), ("Cuối tuần", ORANGE)):
            d = g[g["kind"] == name].sort_values("pickup_hour")
            f.add_scatter(x=d["pickup_hour"], y=d["avg"], name=name, mode="lines", line=dict(color=col, width=2.4),
                          hovertemplate="%{x}h: %{y:,.0f} chuyến<extra></extra>")
        f.update_layout(title="Nhịp một ngày (trung bình mỗi thứ)", hovermode="x unified"); f.update_xaxes(dtick=3)
        c1.plotly_chart(style(f, 340), use_container_width=True)
    if pay is not None and not pay.empty:
        pp = pay[(pay["month"] >= m_from) & (pay["month"] <= m_to)].groupby("payment_type_name")["trips"].sum().sort_values()
        f = go.Figure(go.Bar(x=pp.values, y=pp.index, orientation="h", marker_color=ACCENT, marker_cornerradius=4,
                             hovertemplate="%{y}<br>%{x:,} chuyến<extra></extra>"))
        f.update_layout(title="Số chuyến theo hình thức thanh toán")
        c2.plotly_chart(style(f, 340, False), use_container_width=True)

    # hàng 4: điểm nổi bật, tính từ dữ liệu đang chọn
    cards = []
    day = sel.loc[sel["trips"].idxmax()]
    cards.append((fmt(day["trips"]), "acc", f"Ngày đông nhất: {day['trip_date']:%d/%m/%Y}."))
    if hourly is not None and not hourly.empty:
        hh = hourly.groupby("pickup_hour")["trips"].sum()
        cards.append((f"{int(hh.idxmax())}:00", "acc", f"Giờ đón khách đông nhất, chiếm {hh.max() / hh.sum() * 100:.1f}% số chuyến cả năm."))
    if zones is not None and not zones.empty:
        bz = zones.groupby("borough")["revenue"].sum().sort_values(ascending=False)
        cards.append((f"{bz.iloc[0] / bz.sum() * 100:.1f}%", "money", f"Doanh thu đến từ {bz.index[0]}, cao nhất trong các quận."))
    if pay is not None and not pay.empty:
        pp = pay[(pay["month"] >= m_from) & (pay["month"] <= m_to)].groupby("payment_type_name")["trips"].sum().sort_values(ascending=False)
        if len(pp):
            cards.append((f"{pp.iloc[0] / pp.sum() * 100:.1f}%", "", f"Số chuyến trả bằng {pp.index[0]}, hình thức phổ biến nhất."))
    st.markdown('<div class="sect">Điểm nổi bật</div>', unsafe_allow_html=True)
    st.markdown('<div class="insights">' + "".join(
        f'<div class="ins"><div class="big {k}">{v}</div><div class="lab">{t}</div></div>' for v, k, t in cards) + '</div>', unsafe_allow_html=True)

    # hàng 5: pipeline
    steps = [("Kafka", f"{fmt(cnt['trips_kafka'])} dòng" if cnt.get("trips_kafka") else "Luồng chuyến đi"),
             ("Bronze", f"{fmt(raw)} dòng" if raw else "Bản thô"),
             ("Silver", f"{fmt(cnt['trips_clean'])} dòng sạch" if cnt.get("trips_clean") else "Đã làm sạch"),
             ("Gold", "Bảng tổng hợp"),
             ("Hive và dashboard", "Truy vấn và biểu đồ")]
    st.markdown('<div class="sect">Pipeline dữ liệu</div>', unsafe_allow_html=True)
    st.markdown('<div class="flow">' + "".join(
        f'<div class="step"><div class="n">Bước {i}</div><div class="t">{t}</div><div class="c">{c}</div></div>'
        for i, (t, c) in enumerate(steps, 1)) + '</div>', unsafe_allow_html=True)

# ================================================================ TRANG 1
elif page == "Tổng quan":
    st.title("Tổng quan")
    note(f"Câu hỏi của trang: nhu cầu và doanh thu thay đổi thế nào theo thời gian? Dữ liệu từ {m_from} đến {m_to}, {len(sel)} ngày. So với tháng trước tính theo trung bình mỗi ngày.")
    trips, rev = sel["trips"].sum(), sel["revenue"].sum()
    tip = (sel["avg_tip_pct"] * sel["trips"]).sum() / sel["trips"].sum()
    mm = sel.groupby("month").agg(trips=("trips", "sum"), revenue=("revenue", "sum"), days=("trips", "size"))
    sub_t = sub_r = ""
    if len(mm) >= 2 and mm["days"].iloc[-1] >= 15 and mm["days"].iloc[-2] >= 15:
        dt = (mm["trips"].iloc[-1] / mm["days"].iloc[-1]) / (mm["trips"].iloc[-2] / mm["days"].iloc[-2]) - 1
        dr = (mm["revenue"].iloc[-1] / mm["days"].iloc[-1]) / (mm["revenue"].iloc[-2] / mm["days"].iloc[-2]) - 1
        lab = f"Tháng {int(mm.index[-1][5:])} so với tháng {int(mm.index[-2][5:])}, theo ngày: "
        sub_t = lab + f"{dt * 100:+.1f}%".replace(".", ",")
        sub_r = lab + f"{dr * 100:+.1f}%".replace(".", ",")
    meter([mi("Số chuyến", trips, color=ACCENT_TILE, sub=sub_t), mi("Doanh thu", rev, prefix="$", color=MONEY, sub=sub_r),
           {"label": "Doanh thu mỗi chuyến", "value": round(rev / trips, 2), "decimals": 2, "prefix": "$", "color": MONEY, "unit": "", "sub": ""},
           {"label": "Quãng đường TB", "value": round((sel['avg_distance_mi'] * sel['trips']).sum() / trips, 2), "decimals": 2, "unit": "dặm", "sub": ""},
           {"label": "Tip TB (thẻ)", "value": (None if pd.isna(tip) else round(float(tip), 1)), "decimals": 1, "unit": "%", "sub": ""}])

    ma = sel.set_index("trip_date")["trips"].rolling(7, min_periods=1).mean()
    fig = go.Figure()
    fig.add_bar(x=sel["trip_date"], y=sel["trips"], name="Mỗi ngày", marker_color="rgba(37,125,224,0.28)",
                hovertemplate="%{x|%d/%m/%Y}<br>%{y:,} chuyến<extra></extra>")
    fig.add_scatter(x=ma.index, y=ma.values, name="Trung bình 7 ngày", line=dict(color=ACCENT, width=2.4),
                    hovertemplate="%{x|%d/%m/%Y}<br>TB 7 ngày: %{y:,.0f}<extra></extra>")
    fig.update_layout(title="Số chuyến mỗi ngày", bargap=0.15, hovermode="x unified")
    st.plotly_chart(style(fig, 360), use_container_width=True)

    left, right = st.columns(2)
    mo = sel.groupby("month", as_index=False).agg(trips=("trips", "sum"), revenue=("revenue", "sum"))
    f1 = go.Figure(go.Bar(x=mo["month"], y=mo["trips"], marker_color=ACCENT, marker_cornerradius=4,
                          hovertemplate="%{x}<br>%{y:,} chuyến<extra></extra>"))
    f1.update_layout(title="Số chuyến theo tháng"); f1.update_xaxes(type="category")
    left.plotly_chart(style(f1, 320, False), use_container_width=True)
    f2 = go.Figure(go.Bar(x=mo["month"], y=mo["revenue"], marker_color=MONEY, marker_cornerradius=4,
                          hovertemplate="%{x}<br>$%{y:,.0f}<extra></extra>"))
    f2.update_layout(title="Doanh thu theo tháng (USD)"); f2.update_xaxes(type="category")
    right.plotly_chart(style(f2, 320, False), use_container_width=True)

    best = sel.loc[sel["trips"].idxmax()]
    worst = sel.loc[sel["trips"].idxmin()]
    st.markdown(f"**Ngày đông nhất:** {best['trip_date']:%d/%m/%Y} ({best['trips']:,} chuyến). "
                f"**Ngày vắng nhất:** {worst['trip_date']:%d/%m/%Y} ({worst['trips']:,} chuyến).")

# ================================================================ TRANG 2
elif page == "Nhu cầu theo giờ":
    st.title("Nhu cầu theo giờ")
    if hourly is None:
        callout("Chưa có bảng hourly_demand."); st.stop()
    note("Tổng cả năm. Màu đậm hơn là nhiều chuyến hơn.")
    pv = hourly.pivot(index="dow_name", columns="pickup_hour", values="trips").reindex(DOW_ORDER)
    fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=pv.index, colorscale=SEQ, xgap=2, ygap=2,
                               colorbar=dict(title="Chuyến", thickness=12),
                               hovertemplate="%{y} lúc %{x}h<br>%{z:,} chuyến<extra></extra>"))
    fig.update_yaxes(autorange="reversed"); fig.update_xaxes(dtick=2, title="Giờ trong ngày")
    fig.update_layout(title="Số chuyến theo giờ và thứ trong tuần")
    st.plotly_chart(style(fig, 360, False), use_container_width=True)

    h = hourly.copy()
    h["loai"] = h["dow_name"].map(lambda d: "Cuối tuần" if d in ("Sat", "Sun") else "Ngày thường")
    g = h.groupby(["loai", "pickup_hour"]).agg(trips=("trips", "sum")).reset_index()
    days = {"Cuối tuần": 2, "Ngày thường": 5}
    g["tb"] = g.apply(lambda r: r["trips"] / days[r["loai"]], axis=1)
    f2 = go.Figure()
    for name, col in (("Ngày thường", BLUE), ("Cuối tuần", ORANGE)):
        d = g[g["loai"] == name]
        f2.add_scatter(x=d["pickup_hour"], y=d["tb"], name=name, line=dict(color=col, width=2),
                       hovertemplate=name + "<br>%{x}h: %{y:,.0f} chuyến/ngày-trong-tuần<extra></extra>")
    f2.update_layout(title="Hình dạng một ngày: ngày thường và cuối tuần (TB mỗi thứ)", hovermode="x unified")
    f2.update_xaxes(dtick=2, title="Giờ trong ngày")
    st.plotly_chart(style(f2, 340), use_container_width=True)

    top = h.sort_values("trips", ascending=False).head(5)
    st.markdown('<div class="sect">Năm khung giờ đông nhất</div>', unsafe_allow_html=True)
    table(top.assign(khung=[f"{DOW_VN[r.dow_name]}, {r.pickup_hour}h" for r in top.itertuples()]),
          [("khung", "Khung giờ", "text"), ("trips", "Số chuyến cả năm", "bar"), ("avg_fare", "Cước TB", "money")])

# ================================================================ TRANG 3
elif page == "Khu vực và tuyến":
    st.title("Khu vực và tuyến")
    if zones is None:
        callout("Chưa có bảng zone_revenue."); st.stop()
    boroughs = sorted(zones["borough"].dropna().unique())
    for i, b in enumerate(boroughs):
        BOROUGH_COLOR[b] = CATEGORICAL[i % len(CATEGORICAL)]
    pick = st.multiselect("Quận (borough)", boroughs, default=boroughs)
    z = zones[zones["borough"].isin(pick)] if pick else zones
    note("Tổng cả năm theo điểm đón khách.")

    c1, c2 = st.columns([3, 2])
    zt = z.head(15).sort_values("revenue")
    f1 = go.Figure(go.Bar(x=zt["revenue"], y=zt["zone"], orientation="h", marker_color=[BOROUGH_COLOR[b] for b in zt["borough"]],
                          marker_cornerradius=4, customdata=zt[["borough", "trips"]].values,
                          hovertemplate="%{y} (%{customdata[0]})<br>$%{x:,.0f}<br>%{customdata[1]:,} chuyến<extra></extra>"))
    f1.update_layout(title="Top 15 khu vực theo doanh thu (USD)")
    c1.plotly_chart(style(f1, 470, False), use_container_width=True)
    bs = z.groupby("borough", as_index=False).agg(revenue=("revenue", "sum"), trips=("trips", "sum")).sort_values("revenue", ascending=False)
    with c2:
        donut("Cơ cấu doanh thu theo quận", bs["borough"].tolist(), bs["revenue"].tolist(), [BOROUGH_COLOR[b] for b in bs["borough"]], height=470, center_label="Tổng doanh thu")
    st.caption("Màu của từng quận giữ nguyên ở cả hai biểu đồ. Rê chuột vào lát tròn hoặc dòng chú thích để xem số liệu.")

    if routes is not None:
        st.markdown('<div class="sect">Top tuyến phổ biến</div>', unsafe_allow_html=True)
        r = routes.head(20).copy()
        r["tuyen"] = r["pickup_zone"] + " tới " + r["dropoff_zone"]
        table(r, [("tuyen", "Tuyến", "text"), ("trips", "Số chuyến", "bar"), ("avg_fare", "Cước TB", "money"), ("avg_distance_mi", "Quãng đường TB (dặm)", "num")])

# ================================================================ TRANG 4
elif page == "Thanh toán":
    st.title("Thanh toán")
    if pay is None:
        callout("Chưa có bảng payment_monthly."); st.stop()
    p = pay[(pay["month"] >= m_from) & (pay["month"] <= m_to)]
    tot = p.groupby("payment_type_name", as_index=False)["trips"].sum().sort_values("trips", ascending=False)
    order = list(tot["payment_type_name"])
    color = {n: CATEGORICAL[i % len(CATEGORICAL)] for i, n in enumerate(order)}
    gt = tot["trips"].sum()
    meter([mi(r.payment_type_name, r.trips, sub=f"{r.trips / gt * 100:.1f}% tổng chuyến") for r in tot.head(4).itertuples()])

    f = go.Figure()
    for n in order:
        d = p[p["payment_type_name"] == n]
        f.add_bar(x=d["month"], y=d["trips"], name=n, marker_color=color[n],
                  hovertemplate=n + "<br>%{x}: %{y:,} chuyến<extra></extra>")
    f.update_layout(title="Số chuyến theo hình thức thanh toán", barmode="stack", bargap=0.25)
    f.update_traces(marker_line_color=BG, marker_line_width=1.5); f.update_xaxes(type="category")
    st.plotly_chart(style(f, 380), use_container_width=True)

    cc = p[p["payment_type_name"] == "Credit card"]
    if not cc.empty and cc["avg_tip_pct"].notna().any():
        f2 = go.Figure(go.Scatter(x=cc["month"], y=cc["avg_tip_pct"], mode="lines+markers", line=dict(color=ACCENT, width=2.4),
                                  marker=dict(size=8, color=ACCENT, line=dict(color=BG, width=2)),
                                  hovertemplate="%{x}<br>Tip TB %{y:.2f}%<extra></extra>"))
        f2.update_layout(title="Tip trung bình của thẻ tín dụng (% cước)")
        f2.update_yaxes(ticksuffix="%", rangemode="tozero"); f2.update_xaxes(type="category")
        st.plotly_chart(style(f2, 300, False), use_container_width=True)
    st.caption("Dữ liệu gốc chỉ ghi tip của khách trả bằng thẻ, nên tip của tiền mặt và các loại khác để trống.")

# ================================================================ TRANG 5
elif page == "Phân tích mở rộng":
    st.title("Phân tích mở rộng")
    note("Câu hỏi của trang: chuyến đi dài hay ngắn, nhanh hay chậm, trả tiền cho khoản nào? Số liệu từ Silver, tạo bằng ./run.sh gold_extra.")
    db, sp, pm = load("gold", "distance_buckets"), load("gold", "speed_hourly"), load("gold", "passenger_mix")
    rc, bm, fc = load("gold", "ratecode_summary"), load("gold", "borough_monthly"), load("gold", "fare_components")
    if all(x is None for x in (db, sp, pm, rc, bm, fc)):
        callout("Chưa có bảng mở rộng. Chạy `./run.sh gold_extra` (và `./run.sh register_extra` cho Hive), rồi bấm Tải lại dữ liệu ở thanh bên.")
        st.stop()

    if db is not None:
        db = db.sort_values("bucket_order")
        a, b = st.columns(2)
        f1 = go.Figure(go.Bar(x=db["bucket"], y=db["trips"], marker_color=ACCENT, marker_cornerradius=4,
                              hovertemplate="%{x}<br>%{y:,} chuyến<extra></extra>"))
        f1.update_layout(title="Số chuyến theo quãng đường"); f1.update_xaxes(type="category", title="Quãng đường (dặm)", tickangle=0)
        a.plotly_chart(style(f1, 320, False), use_container_width=True)
        f2 = go.Figure(go.Bar(x=db["bucket"], y=db["avg_fare"], marker_color=MONEY, marker_cornerradius=4,
                              hovertemplate="%{x}<br>$%{y:,.2f} mỗi chuyến<extra></extra>"))
        f2.update_layout(title="Cước trung bình theo quãng đường (USD)"); f2.update_xaxes(type="category", title="Quãng đường (dặm)", tickangle=0)
        b.plotly_chart(style(f2, 320, False), use_container_width=True)

    if sp is not None:
        fig = go.Figure()
        for name, col in (("Ngày thường", BLUE), ("Cuối tuần", ORANGE)):
            d = sp[sp["day_type"] == name].sort_values("pickup_hour")
            fig.add_scatter(x=d["pickup_hour"], y=d["avg_speed_mph"], name=name, mode="lines", line=dict(color=col, width=2.4),
                            hovertemplate="%{x}h<br>%{y:.1f} dặm/giờ<extra></extra>")
        fig.update_layout(title="Tốc độ trung bình theo giờ (dặm/giờ)", hovermode="x unified")
        fig.update_xaxes(title="Giờ trong ngày", dtick=2)
        st.plotly_chart(style(fig, 340), use_container_width=True)
        st.caption("Tốc độ thấp ở giờ cao điểm cho thấy đường đông. Tính bằng tổng dặm chia tổng giờ, bỏ chuyến dưới 1 phút, trên 180 phút hoặc trên 80 dặm/giờ.")

    c1, c2 = st.columns(2)
    if rc is not None:
        r = rc.sort_values("revenue")
        f = go.Figure(go.Bar(x=r["revenue"], y=r["rate_name"], orientation="h", marker_color=MONEY, marker_cornerradius=4,
                             customdata=r[["trips", "avg_fare"]].values,
                             hovertemplate="%{y}<br>$%{x:,.0f}<br>%{customdata[0]:,} chuyến, cước TB $%{customdata[1]:.2f}<extra></extra>"))
        f.update_layout(title="Doanh thu theo mã giá (USD)")
        c1.plotly_chart(style(f, 340, False), use_container_width=True)
    if pm is not None:
        p = pm.copy()
        p["label"] = p["passengers"].map(lambda n: "Không ghi" if n == 0 else str(int(n)))
        f = go.Figure(go.Bar(x=p["label"], y=p["trips"], marker_color=ACCENT, marker_cornerradius=4,
                             hovertemplate="%{x} hành khách<br>%{y:,} chuyến<extra></extra>"))
        f.update_layout(title="Số chuyến theo số hành khách"); f.update_xaxes(type="category")
        c2.plotly_chart(style(f, 340, False), use_container_width=True)

    if bm is not None:
        b2 = bm[(bm["month"] >= m_from) & (bm["month"] <= m_to)]
        names = sorted(bm["borough"].dropna().unique())
        f = go.Figure()
        for i, nm in enumerate(names):
            d = b2[b2["borough"] == nm]
            f.add_bar(x=d["month"], y=d["revenue"], name=nm, marker_color=CATEGORICAL[i % len(CATEGORICAL)],
                      hovertemplate=nm + "<br>%{x}<br>$%{y:,.0f}<extra></extra>")
        f.update_layout(title="Doanh thu theo quận và tháng (USD)", barmode="stack")
        f.update_traces(marker_line_color=BG, marker_line_width=1.5); f.update_xaxes(type="category")
        st.plotly_chart(style(f, 380), use_container_width=True)

    if fc is not None:
        c3 = fc[(fc["month"] >= m_from) & (fc["month"] <= m_to)]
        parts = [("fare", "Cước"), ("tip", "Tip"), ("tolls", "Phí cầu đường"), ("congestion", "Phụ phí ùn tắc"), ("airport", "Phí sân bay"), ("other", "Khác")]
        f = go.Figure()
        for i, (col, nm) in enumerate(parts):
            share = (c3[col] / c3["total"] * 100).round(2)
            f.add_bar(x=c3["month"], y=share, name=nm, marker_color=CATEGORICAL[i], customdata=c3[col].values,
                      hovertemplate=nm + "<br>%{x}<br>%{y:.1f}% tổng, $%{customdata:,.0f}<extra></extra>")
        f.update_layout(title="Cơ cấu doanh thu theo thành phần (% tổng mỗi tháng)", barmode="stack")
        f.update_traces(marker_line_color=BG, marker_line_width=1.5); f.update_xaxes(type="category"); f.update_yaxes(range=[0, 100], ticksuffix="%")
        st.plotly_chart(style(f, 380), use_container_width=True)

elif page == "Dự đoán":
    import datetime as _dt
    import html as _html
    import json as _json
    import urllib.request as _rq

    try:
        import calendar_features as CAL
        HOLS = {h["date"]: h["name"] for h in CAL.holidays_json()}
    except Exception:  # noqa: BLE001
        CAL, HOLS = None, {}

    ML_SERVE_URL = os.environ.get("ML_SERVE_URL", "http://ml-serve:5001").rstrip("/")
    MLFLOW_URL = os.environ.get("MLFLOW_URL", "http://localhost:5050")
    SERVE_COLS = ["trip_distance", "pu_location_id", "do_location_id", "pickup_hour", "passenger_count", "rate_code_id", "pickup_date"]
    st.title("Dự đoán")
    note("Câu hỏi của trang: tuần tới có bao nhiêu chuyến, một chuyến vào một ngày cụ thể (ngày lễ, cuối tuần) có giá khoảng bao nhiêu, "
         "giá có tăng theo thời gian không, và hệ thống tự huấn luyện lại ra sao? Mô hình học từ Silver, theo dõi bằng MLflow.")
    fc_df, fe_df, mt_raw = load("gold", "ml_forecast"), load("gold", "ml_fare_eval"), load("gold", "ml_metrics")
    imp_df, an_df = load("gold", "ml_importance"), load("gold", "ml_anomalies")
    anh_df, anr_df = load("gold", "ml_anomaly_hourly"), load("gold", "ml_anomaly_reason")
    dz, dbk = load("silver", "dim_zone"), load("gold", "distance_buckets")
    he_df, pi_df, tr_df_ = load("gold", "ml_holiday_effect"), load("gold", "ml_price_index"), load("gold", "ml_trend")
    rl_df, dr_df = load("gold", "ml_retrain_log"), load("gold", "ml_drift")
    if all(x is None for x in (fc_df, fe_df, mt_raw, imp_df, an_df)):
        callout("Chưa có kết quả mô hình. Chạy `./run.sh ml_up` rồi `./run.sh ml_train`, sau đó bấm Tải lại dữ liệu ở thanh bên.")
        st.stop()

    # chỉ số của mô hình đang được dùng: lần chạy mới nhất mà mô hình được thăng hạng (bỏ các lần bị từ chối hoặc lỗi)
    mt_df = None
    if mt_raw is not None and not mt_raw.empty:
        okm = mt_raw[mt_raw["decision"].isin(["promoted", "initial"])] if "decision" in mt_raw else mt_raw
        mt_df = okm.sort_values("trained_at").groupby(["task", "model", "metric"], as_index=False).last()

    def vn(x, d=1):
        return f"{x:.{d}f}".replace(".", ",")

    def vns(x, d=1):
        return f"{x:+.{d}f}".replace(".", ",")

    def mval(task, model, metric):
        if mt_df is None:
            return None
        r = mt_df[(mt_df["task"] == task) & (mt_df["model"] == model) & (mt_df["metric"] == metric)]
        return float(r["value"].iloc[0]) if len(r) else None

    def sub_vs(label, v, d=1, suffix=""):
        return f"{label}: {vn(v, d)}{suffix}" if v is not None else ""

    w_gbm, w_b4 = mval("forecast", "gbm_hourly_forecaster", "wape_pct"), mval("forecast", "baseline_mean_same_hour_4_weeks", "wape_pct")
    r2_gbm, r2_lin = mval("fare", "gbm_fare_regressor", "r2"), mval("fare", "baseline_linear_distance", "r2")
    t_gbm, t_base = mval("tip", "gbm_tip_regressor", "mae"), mval("tip", "baseline_mean_tip_pct", "mae")
    an_rate, an_auc = mval("anomaly", "isolation_forest", "flag_rate_pct"), mval("anomaly", "isolation_forest", "injected_auc")
    meter([
        {"label": "Sai số dự báo theo giờ (WAPE, tập kiểm tra)", "value": None if w_gbm is None else round(w_gbm, 1), "decimals": 1, "unit": "%",
         "sub": sub_vs("Cơ sở TB 4 tuần", w_b4, 1, "%"), "color": ACCENT_TILE},
        {"label": "R² của cước ước tính", "value": None if r2_gbm is None else round(r2_gbm, 3), "decimals": 3, "unit": "",
         "sub": sub_vs("Cơ sở tuyến tính theo quãng đường", r2_lin, 3), "color": MONEY},
        {"label": "Sai số tip (MAE)", "value": None if t_gbm is None else round(t_gbm, 2), "decimals": 2, "unit": "điểm %",
         "sub": sub_vs("Cơ sở trung bình", t_base, 2, " điểm %"), "color": MONEY},
        {"label": "Tỉ lệ chuyến bị gắn cờ bất thường", "value": None if an_rate is None else round(an_rate, 2), "decimals": 2, "unit": "%",
         "sub": sub_vs("AUC khi chèn bất thường", an_auc, 3), "color": WARN},
    ])

    # ---------------- dự báo số chuyến
    st.markdown('<div class="sect">Dự báo số chuyến theo giờ</div>', unsafe_allow_html=True)
    if fc_df is None:
        callout("Chưa có `ml_forecast`. Chạy `./run.sh ml_train --task forecast`.")
    else:
        fc_df = fc_df.copy()
        fc_df["ts"] = pd.to_datetime(fc_df["ts"])
        view = st.radio("Khoảng hiển thị", ["7 ngày tới", "Kiểm tra trên giai đoạn cuối"], horizontal=True, label_visibility="collapsed", key="fc_view")
        te_d = fc_df[fc_df["split"] == "test"].sort_values("ts")
        fu_d = fc_df[fc_df["split"] == "future"].sort_values("ts")
        show_future = view == "7 ngày tới" and not fu_d.empty
        if view == "7 ngày tới":
            te_d = te_d.tail(168)
        fig = go.Figure()
        fig.add_scatter(x=te_d["ts"], y=te_d["actual"], name="Thực tế", mode="lines", line=dict(color=SLATE, width=1.8),
                        hovertemplate="%{y:,.0f} chuyến<extra>Thực tế</extra>")
        fig.add_scatter(x=te_d["ts"], y=te_d["predicted"], name="Mô hình", mode="lines", line=dict(color=BLUE, width=2),
                        hovertemplate="%{y:,.0f} chuyến<extra>Mô hình</extra>")
        fig.add_scatter(x=te_d["ts"], y=te_d["baseline"], name="Tuần trước", mode="lines", line=dict(color=ORANGE, width=1.2),
                        hovertemplate="%{y:,.0f} chuyến<extra>Tuần trước</extra>")
        if show_future:
            lt = te_d.tail(1)
            link = pd.concat([lt.assign(predicted=lt["actual"], baseline=lt["actual"]), fu_d])
            fig.add_vrect(x0=fu_d["ts"].min().strftime("%Y-%m-%d %H:%M:%S"), x1=fu_d["ts"].max().strftime("%Y-%m-%d %H:%M:%S"),
                          fillcolor="rgba(37,125,224,0.07)", line_width=0, layer="below")
            fig.add_annotation(x=fu_d["ts"].min().strftime("%Y-%m-%d %H:%M:%S"), y=1, yref="paper", text="Dự báo 7 ngày tới", showarrow=False,
                               xanchor="left", yanchor="top", font=dict(size=12, color=INK2))
            fig.add_scatter(x=link["ts"], y=link["predicted"], name="Mô hình (dự báo)", mode="lines", line=dict(color=BLUE, width=2.2, dash="dash"),
                            hovertemplate="%{y:,.0f} chuyến<extra>Mô hình (dự báo)</extra>")
            fig.add_scatter(x=link["ts"], y=link["baseline"], name="Tuần trước (dự báo)", mode="lines", line=dict(color=ORANGE, width=1.2, dash="dash"),
                            hovertemplate="%{y:,.0f} chuyến<extra>Tuần trước (dự báo)</extra>")
        fig.update_layout(title="Số chuyến mỗi giờ" + (": 7 ngày gần nhất của tập kiểm tra và 7 ngày tới" if show_future else ": giai đoạn cuối (tập kiểm tra)"),
                          hovermode="x unified")
        fig.update_yaxes(title="Chuyến mỗi giờ", tickformat=",")
        st.plotly_chart(style(fig, 400), use_container_width=True)
        st.caption("Mô hình chỉ dùng thông tin có sẵn trước thời điểm dự báo: giờ, thứ, lịch ngày lễ và số chuyến cùng giờ 1 đến 4 tuần trước. "
                   "Đường Tuần trước là cách đoán đơn giản nhất: lặp lại đúng số chuyến cùng giờ tuần trước.")
        if mt_df is not None:
            f = mt_df[mt_df["task"] == "forecast"].pivot_table(index="model", columns="metric", values="value").reset_index()
            if not f.empty and "wape_pct" in f:
                f["vai_tro"] = f["model"].map(lambda m: "Mô hình" if m.startswith("gbm") else "Đường cơ sở")
                f = f.sort_values("wape_pct")
                cols = [("model", "Mô hình", "text"), ("vai_tro", "Vai trò", "text"), ("mae", "MAE (chuyến/giờ)", "int"), ("wape_pct", "WAPE (%)", "num")]
                if "wape_ex_holiday_pct" in f:
                    cols.append(("wape_ex_holiday_pct", "WAPE bỏ ngày quanh lễ (%)", "num"))
                if "r2" in f:
                    cols.append(("r2", "R²", "num"))
                st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
                table(f, cols)

    # ---------------- ước tính cước một chuyến vào một ngày
    st.markdown('<div class="sect">Ước tính cước cho một chuyến</div>', unsafe_allow_html=True)
    if dz is not None and not dz.empty:
        zl = dz.dropna(subset=["zone"]).sort_values("zone")
        zone_label = {int(r.location_id): f"{r.zone} ({r.borough})" for r in zl.itertuples()}
    else:
        zone_label = {i: f"Khu vực {i}" for i in range(1, 264)}
    zone_ids = list(zone_label.keys())
    RATE_CHOICES = [("Giá chuẩn", 1), ("Sân bay JFK", 2), ("Sân bay Newark", 3), ("Nassau hoặc Westchester", 4), ("Giá thỏa thuận", 5)]
    today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize().date()

    def serve_call(rows, path="/invocations", timeout=8):
        body = _json.dumps({"dataframe_split": {"columns": SERVE_COLS, "data": rows}}).encode("utf-8")
        req = _rq.Request(ML_SERVE_URL + path, data=body, headers={"Content-Type": "application/json"})
        with _rq.urlopen(req, timeout=timeout) as resp:
            return _json.loads(resp.read().decode("utf-8"))["predictions"]

    @st.cache_data(ttl=120, show_spinner=False)
    def serve_days(dist_, pu_, do_, hr_, pax_, rt_, d0, n):
        ds = [(pd.Timestamp(d0) + pd.Timedelta(days=i)).strftime("%Y-%m-%d") for i in range(n)]
        try:
            pr = serve_call([[float(dist_), int(pu_), int(do_), int(hr_), int(pax_), int(rt_), d] for d in ds], timeout=15)
            return ds, [float(p["fare_amount"]) for p in pr]
        except Exception:  # noqa: BLE001
            return ds, None

    def typical_day(d):
        """Ngày thường gần nhất cùng thứ trong ±3 tuần (không phải ngày lễ)."""
        cands = [d + _dt.timedelta(days=7 * k) for k in (1, -1, 2, -2, 3, -3)]
        for c in cands:  # ưu tiên ngày không nằm trong cửa sổ 3 ngày quanh lễ
            if c.strftime("%Y-%m-%d") not in HOLS and (CAL is None or CAL.calendar_row(c)["is_holiday_week"] == 0):
                return c
        for c in cands:
            if c.strftime("%Y-%m-%d") not in HOLS:
                return c
        return d - _dt.timedelta(days=7)

    with st.form("estimate_form"):
        a1, a2 = st.columns(2)
        pu = a1.selectbox("Khu vực đón", zone_ids, index=zone_ids.index(161) if 161 in zone_ids else 0, format_func=lambda i: zone_label[i])
        do = a2.selectbox("Khu vực trả", zone_ids, index=zone_ids.index(236) if 236 in zone_ids else 0, format_func=lambda i: zone_label[i])
        dist = st.slider("Quãng đường (dặm)", 0.5, 40.0, 3.0, 0.5)
        b1, b2, b3, b4 = st.columns(4)
        pdate = b1.date_input("Ngày đón", value=today + _dt.timedelta(days=1), min_value=today, max_value=today + _dt.timedelta(days=400))
        hr = b2.slider("Giờ đón", 0, 23, 18)
        pax = b3.slider("Số hành khách", 1, 6, 1)
        rt = b4.selectbox("Loại giá", RATE_CHOICES, format_func=lambda x: x[0])
        go_est = st.form_submit_button("Ước tính")
    if go_est:
        typ = typical_day(pdate)
        row = lambda d: [float(dist), int(pu), int(do), int(hr), int(pax), int(rt[1]), d.strftime("%Y-%m-%d")]  # noqa: E731
        try:
            pr = serve_call([row(pdate), row(typ)])
            ver = None
            try:
                with _rq.urlopen(ML_SERVE_URL + "/version", timeout=3) as rv:
                    ver = _json.loads(rv.read().decode("utf-8"))
            except Exception:  # noqa: BLE001
                pass
            st.session_state["est_result"] = {"pred": pr[0], "typ": pr[1], "date": pdate, "typ_date": typ, "version": ver, "dist": float(dist)}
        except Exception:  # noqa: BLE001
            st.session_state.pop("est_result", None)
            callout_warn("Chưa gọi được dịch vụ ước tính (ml-serve). Chạy `./run.sh ml_serve`, đợi vài chục giây rồi bấm Ước tính lại.")
    res = st.session_state.get("est_result")
    if res:
        p, tp = res["pred"], res["typ"]
        meter([
            {"label": "Cước ước tính (fare_amount)", "value": float(p["fare_amount"]), "decimals": 2, "unit": "", "prefix": "$", "sub": "Chưa gồm tip và phụ phí", "color": MONEY},
            {"label": "Tip ước tính (tip_pct)", "value": float(p["tip_pct"]), "decimals": 1, "unit": "%", "prefix": "",
             "sub": f"Khoảng ${vn(float(p['tip_amount']), 2)}, nếu trả bằng thẻ", "color": SLATE},
            {"label": "Tổng tiền ước tính (total_amount)", "value": float(p["total_amount"]), "decimals": 2, "unit": "", "prefix": "$",
             "sub": "Cước, tip và phụ phí điển hình", "color": MONEY},
        ], animate=False)
        base_f = float(tp["fare_amount"])
        delta = (float(p["fare_amount"]) / base_f - 1) * 100 if base_f else 0.0
        hname = HOLS.get(res["date"].strftime("%Y-%m-%d"))
        line = (f"So với một ngày thường cùng thứ và giờ ({res['typ_date']:%d/%m/%Y}): {vns(delta)}%"
                f" (cước {vn(float(p['fare_amount']), 2)} so với {vn(base_f, 2)} USD).")
        if hname:
            line = f"Ngày {res['date']:%d/%m/%Y} là {hname}. " + line
        st.caption(line)
        if abs(delta) < 0.05:
            st.caption("Mô hình đang phục vụ chưa tách riêng tác động của ngày này (chênh lệch bằng 0). Nếu mô hình là bản cũ chưa có đặc trưng lịch, hãy chạy `./run.sh ml_train` hoặc `./run.sh ml_retrain --force`.")
        if res.get("version"):
            v = res["version"]
            st.caption(f"Mô hình đang phục vụ: {v.get('model')} phiên bản {v.get('version')}, nạp lúc {str(v.get('loaded_at'))[:19].replace('T', ' ')} UTC.")
        if dbk is not None and not dbk.empty:
            idx = sum(res["dist"] >= e for e in [1, 3, 5, 10, 20]) + 1
            r_ = dbk[dbk["bucket_order"] == idx]
            if len(r_):
                st.caption(f"Đối chiếu: cước thực tế trung bình năm 2024 của nhóm quãng đường {r_['bucket'].iloc[0]} dặm là ${vn(float(r_['avg_fare'].iloc[0]), 2)} "
                           f"({fmt(float(r_['trips'].iloc[0]))} chuyến).")

    # ---------------- cước theo từng ngày cho cùng một chuyến
    st.markdown('<div class="sect">Cước cho cùng một chuyến theo từng ngày</div>', unsafe_allow_html=True)
    ds, fares = serve_days(dist, pu, do, hr, pax, rt[1], (today + _dt.timedelta(days=1)).strftime("%Y-%m-%d"), 60)
    if fares is None:
        callout_warn("Chưa gọi được dịch vụ ước tính (ml-serve) để vẽ biểu đồ này. Chạy `./run.sh ml_serve`.")
    else:
        names = [HOLS.get(d, "") for d in ds]
        fig = go.Figure()
        for d, nm in zip(ds, names):
            if nm:
                x0 = pd.Timestamp(d) - pd.Timedelta(hours=12)
                fig.add_vrect(x0=x0.strftime("%Y-%m-%d %H:%M:%S"), x1=(x0 + pd.Timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
                              fillcolor="rgba(244,114,48,0.13)", line_width=0, layer="below")
        fig.add_scatter(x=ds, y=fares, mode="lines+markers", name="Cước ước tính", line=dict(color=MONEY, width=2.2), marker=dict(size=5),
                        customdata=[[nm or "Ngày thường"] for nm in names],
                        hovertemplate="%{x|%d/%m/%Y}<br>%{customdata[0]}<br>$%{y:,.2f}<extra></extra>")
        fig.update_layout(title=f"Cước ước tính của chuyến {dist:g} dặm, giờ đón {hr}h, 60 ngày tới (dải cam: ngày lễ)", hovermode="x unified")
        lo, hi = min(fares), max(fares)
        fig.update_yaxes(title="Cước (USD)", tickprefix="$", range=[max(0, lo - (hi - lo) * 0.6 - 0.5), hi + (hi - lo) * 0.6 + 0.5])
        st.plotly_chart(style(fig, 340, False), use_container_width=True)
        hol_f = [f for f, nm in zip(fares, names) if nm]
        norm_f = [f for f, nm in zip(fares, names) if not nm]
        if hol_f and norm_f:
            hm, nm_ = sum(hol_f) / len(hol_f), sum(norm_f) / len(norm_f)
            st.caption(f"Trong 60 ngày tới, cước ước tính trung bình vào ngày lễ là ${vn(hm, 2)}, ngày thường ${vn(nm_, 2)} ({vns((hm / nm_ - 1) * 100)}%). "
                       "Chênh lệch này là cái mô hình học được từ dữ liệu 2024, không phải phụ phí: cước taxi vàng tính theo đồng hồ do TLC quy định, không có phụ phí ngày lễ.")
        if tr_df_ is not None and len(tr_df_):
            tr_ = tr_df_.iloc[0]
            if bool(tr_["applied"]):
                st.caption(f"Mô hình đang áp dụng xu hướng theo thời gian: {vns(float(tr_['monthly_pct']), 2)}% mỗi tháng (khoảng tin cậy 95% của độ dốc không chứa 0).")
            else:
                st.caption("Chưa phát hiện xu hướng tăng giá đáng tin cậy trong dữ liệu: độ dốc ước lượng "
                           f"{vns(float(tr_['monthly_pct']), 2)}% mỗi tháng, nhỏ hơn ngưỡng 0,2% nên không áp dụng vào dự đoán.")

    # ---------------- ngày lễ ảnh hưởng thế nào
    st.markdown('<div class="sect">Ngày lễ ảnh hưởng thế nào</div>', unsafe_allow_html=True)
    if he_df is None or he_df.empty:
        callout("Chưa có `ml_holiday_effect`. Chạy `./run.sh ml_train` (rồi `./run.sh ml_register` cho Hive).")
    else:
        h = he_df.copy().sort_values("date")
        h["date_s"] = pd.to_datetime(h["date"]).dt.strftime("%Y-%m-%d")
        c1, c2 = st.columns([3, 2])
        with c1:
            table(h, [("date_s", "Ngày", "text"), ("holiday", "Ngày lễ", "text"), ("trips", "Số chuyến", "int"),
                      ("trips_vs_typical_pct", "Chuyến so với ngày thường (%)", "num"), ("fare_per_mile_vs_typical_pct", "Cước/dặm (%)", "num"),
                      ("avg_fare_vs_typical_pct", "Cước TB (%)", "num"), ("avg_speed_vs_typical_pct", "Tốc độ (%)", "num")])
        with c2:
            hh = h.sort_values("fare_per_mile_vs_typical_pct", ascending=False)
            fig = go.Figure(go.Bar(x=hh["fare_per_mile_vs_typical_pct"], y=hh["holiday"], orientation="h", marker_color=MONEY, marker_cornerradius=4,
                                   customdata=hh[["date_s", "trips_vs_typical_pct", "avg_speed_vs_typical_pct"]].values,
                                   hovertemplate="%{y} (%{customdata[0]})<br>Cước trên dặm %{x:+.1f}% so với ngày thường<br>Số chuyến %{customdata[1]:+.1f}%, tốc độ %{customdata[2]:+.1f}%<extra></extra>"))
            fig.update_layout(title="Cước trên dặm so với ngày thường cùng thứ (%)"); fig.update_yaxes(autorange="reversed"); fig.update_xaxes(ticksuffix="%")
            st.plotly_chart(style(fig, 420, False), use_container_width=True)
        top = h.loc[h["fare_per_mile_vs_typical_pct"].abs().idxmax()]
        n_down = int((h["fare_per_mile_vs_typical_pct"] < 0).sum())
        med_f, med_t, med_s = h["fare_per_mile_vs_typical_pct"].median(), h["trips_vs_typical_pct"].median(), h["avg_speed_vs_typical_pct"].median()
        st.markdown(
            f"Nhận xét theo số liệu 2024: ở {n_down} trong {len(h)} ngày lễ, cước trên dặm thấp hơn ngày thường cùng thứ (trung vị {vns(med_f)}%). "
            f"Chênh lệch lớn nhất là {top['holiday']} ({top['date_s']}): {vns(float(top['fare_per_mile_vs_typical_pct']))}%. "
            f"Số chuyến thay đổi mạnh hơn nhiều (trung vị {vns(med_t)}%) và tốc độ tăng (trung vị {vns(med_s)}%): đường thoáng hơn nên phần cước tính theo thời gian chờ giảm. "
            "Không thấy dấu hiệu cước tăng vào ngày lễ, và điều này hợp lý vì cước tính theo đồng hồ do TLC quy định, không có phụ phí ngày lễ. "
            "Ngày thường để so sánh là trung bình cùng thứ trong cửa sổ 3 tuần trước và sau, bỏ các ngày lễ khác. Chỉ có một năm dữ liệu nên mỗi ngày lễ chỉ có một quan sát.")

    # ---------------- chỉ số giá theo tuần
    st.markdown('<div class="sect">Chỉ số giá theo tuần</div>', unsafe_allow_html=True)
    if pi_df is None or pi_df.empty:
        callout("Chưa có `ml_price_index`. Chạy `./run.sh ml_train`.")
    else:
        p_ = pi_df.sort_values("week_start").copy()
        p_["week_start"] = pd.to_datetime(p_["week_start"])
        fig = go.Figure()
        fig.add_scatter(x=p_["week_start"], y=p_["index"], mode="lines", name="Chỉ số giá", line=dict(color=MONEY, width=2.2),
                        customdata=p_[["fare_per_mile_median", "trips", "has_holiday"]].values,
                        hovertemplate="Tuần từ %{x|%d/%m/%Y}<br>Chỉ số %{y:.1f}<br>Cước trên dặm trung vị $%{customdata[0]:.2f}<br>%{customdata[1]:,} chuyến<extra></extra>")
        hw = p_[p_["has_holiday"] == 1]
        fig.add_scatter(x=hw["week_start"], y=hw["index"], mode="markers", name="Tuần có ngày lễ", marker=dict(color=ORANGE, size=9, line=dict(color="#fff", width=1.5)),
                        hovertemplate="Tuần có ngày lễ<br>Chỉ số %{y:.1f}<extra></extra>")
        tf = p_.dropna(subset=["trend_fit"])
        if len(tf):
            fig.add_scatter(x=tf["week_start"], y=tf["trend_fit"], mode="lines", name="Đường xu hướng", line=dict(color=SLATE, width=1.5, dash="dash"),
                            hovertemplate="Xu hướng %{y:.1f}<extra></extra>")
        fig.update_layout(title="Cước trên dặm trung vị (chuyến 1 đến 20 dặm, bỏ JFK và Newark), tuần đầu năm = 100", hovermode="x unified")
        fig.update_yaxes(title="Chỉ số")
        st.plotly_chart(style(fig, 340), use_container_width=True)
        first, last = float(p_["index"].head(4).mean()), float(p_["index"].tail(4).mean())
        st.caption(f"Trung bình 4 tuần đầu năm là 100, 4 tuần cuối là {vn(last, 1)}. Một phần chênh lệch đến từ mùa vụ và giao thông (tốc độ thấp làm cước theo thời gian tăng), "
                   "không thể tách khỏi xu hướng giá thật chỉ với một năm dữ liệu. Phép kiểm tra xu hướng của mô hình đặt ở phần trên.")

    # ---------------- chất lượng ước tính
    st.markdown('<div class="sect">Chất lượng ước tính</div>', unsafe_allow_html=True)
    q1, q2 = st.columns(2)
    if fe_df is not None and not fe_df.empty:
        e = fe_df.head(3000)
        fig = go.Figure()
        fig.add_scatter(x=e["actual"], y=e["predicted"], mode="markers", name="Chuyến kiểm tra", marker=dict(color=MONEY, size=5, opacity=0.4),
                        customdata=e["trip_distance"], hovertemplate="Thực tế $%{x:,.2f}<br>Dự đoán $%{y:,.2f}<br>%{customdata:.1f} dặm<extra></extra>")
        mx = float(max(e["actual"].max(), e["predicted"].max()))
        fig.add_scatter(x=[0, mx], y=[0, mx], mode="lines", name="Dự đoán đúng (y = x)", line=dict(color=BAD, width=1.2, dash="dash"), hoverinfo="skip")
        fig.update_layout(title="Cước: dự đoán và thực tế (USD, tập kiểm tra)")
        fig.update_xaxes(title="Cước thực tế (USD)"); fig.update_yaxes(title="Cước dự đoán (USD)")
        q1.plotly_chart(style(fig, 400), use_container_width=True)
    else:
        callout("Chưa có `ml_fare_eval`. Chạy `./run.sh ml_train --task fare`.")
    if imp_df is not None and not imp_df.empty:
        TASK_VN = {"fare": "Cước", "tip": "Tip", "forecast": "Dự báo số chuyến"}
        avail = [t for t in ("fare", "tip", "forecast") if t in set(imp_df["task"])]
        tk = q2.radio("Bài toán", avail, horizontal=True, format_func=lambda t: TASK_VN.get(t, t), key="imp_task", label_visibility="collapsed")
        d = imp_df[imp_df["task"] == tk].sort_values("importance").tail(14)
        unit = {"fare": "USD", "tip": "điểm %", "forecast": "chuyến/giờ"}[tk]
        fig = go.Figure(go.Bar(x=d["importance"], y=d["feature"], orientation="h", marker_color=(BLUE if tk == "forecast" else MONEY), marker_cornerradius=4,
                               hovertemplate="%{y}<br>Sai số tăng %{x:,.2f} " + unit + " khi xáo trộn cột này<extra></extra>"))
        fig.update_layout(title=f"Độ quan trọng của đặc trưng: {TASK_VN.get(tk, tk)} (sai số tăng thêm, {unit})")
        q2.plotly_chart(style(fig, 360, False), use_container_width=True)
        q2.caption("Đo bằng cách xáo trộn từng cột trên tập kiểm tra rồi xem sai số tuyệt đối tăng bao nhiêu. Chỉ hiện 14 đặc trưng quan trọng nhất.")

    # ---------------- chuyến bất thường
    st.markdown('<div class="sect">Chuyến bất thường</div>', unsafe_allow_html=True)
    if anh_df is None and anr_df is None and an_df is None:
        callout("Chưa có kết quả bất thường. Chạy `./run.sh ml_train --task anomaly`.")
    else:
        n1, n2 = st.columns(2)
        if anh_df is not None and not anh_df.empty:
            hh_ = anh_df.sort_values("pickup_hour")
            fig = go.Figure(go.Bar(x=hh_["pickup_hour"], y=hh_["rate_pct"], marker_color=ORANGE, marker_cornerradius=3, customdata=hh_[["flagged", "rows"]].values,
                                   hovertemplate="%{x}h<br>%{y:.2f}% bị gắn cờ<br>%{customdata[0]:,} trên %{customdata[1]:,} chuyến<extra></extra>"))
            fig.update_layout(title="Tỉ lệ chuyến bị gắn cờ theo giờ đón (%)"); fig.update_xaxes(title="Giờ trong ngày", dtick=2)
            fig.update_yaxes(ticksuffix="%")
            n1.plotly_chart(style(fig, 340, False), use_container_width=True)
        if anr_df is not None and not anr_df.empty:
            r = anr_df.sort_values("flagged")
            fig = go.Figure(go.Bar(x=r["flagged"], y=r["reason"], orientation="h", marker_color=ORANGE, marker_cornerradius=4,
                                   hovertemplate="%{y}<br>%{x:,} chuyến<extra></extra>"))
            fig.update_layout(title="Lý do chính khiến chuyến bị gắn cờ (số chuyến)")
            n2.plotly_chart(style(fig, 340, False), use_container_width=True)
        if an_df is not None and not an_df.empty:
            t = an_df.sort_values("score").head(15).copy()
            zn = (lambda i: zone_label.get(int(i), f"Khu vực {int(i)}"))
            t["pu"], t["do"] = t["pu_location_id"].map(zn), t["do_location_id"].map(zn)
            t["when"] = pd.to_datetime(t["pickup_ts"]).dt.strftime("%Y-%m-%d %H:%M")
            st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
            table(t, [("when", "Giờ đón", "text"), ("pu", "Khu vực đón", "text"), ("do", "Khu vực trả", "text"), ("trip_distance", "Dặm", "num"),
                      ("trip_minutes", "Phút", "num"), ("fare_amount", "fare_amount", "money"), ("speed_mph", "Dặm/giờ", "num"), ("reason", "Lý do chính", "text")])
            st.caption("15 chuyến có điểm bất thường cao nhất trong tập kiểm tra. Không có nhãn thật nên đây là chuyến lạ so với số đông, chưa chắc là lỗi hay gian lận.")

    # ---------------- tự huấn luyện lại
    st.markdown('<div class="sect">Tự huấn luyện lại</div>', unsafe_allow_html=True)
    if rl_df is None or rl_df.empty:
        callout("Chưa có `ml_retrain_log`. Chạy `./run.sh ml_retrain --force` (và `./run.sh ml_scheduler_up` để bật lịch hàng tuần).")
    else:
        rl = rl_df.sort_values("started_at").copy()
        now_u = pd.Timestamp.now(tz="UTC").tz_localize(None)
        real = rl[rl["status"].isin(["ok", "partial"])]
        last_ok = real.iloc[-1] if len(real) else None
        dcols = ["decision_forecast", "decision_fare", "decision_tip", "decision_anomaly", "decision_estimator"]
        n_prom = int(sum((rl[c] == "promoted").sum() for c in dcols))
        n_rej = int(sum((rl[c] == "rejected").sum() for c in dcols))

        @st.cache_data(ttl=20, show_spinner=False)
        def read_state(name):
            try:
                return connect().execute(f"SELECT * FROM read_json_auto('{LAKE}/ml_state/{name}')").df().iloc[0].to_dict()
            except Exception:  # noqa: BLE001
                return None

        hb = read_state("scheduler_heartbeat.json")
        if hb:
            beat_age = (now_u - pd.Timestamp(hb["at"]).tz_convert("UTC").tz_localize(None)).total_seconds() / 60
            nxt = pd.Timestamp(hb["next_run_at"]).tz_convert("UTC").tz_localize(None)
            nxt_days = (nxt - now_u).total_seconds() / 86400
            WD = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
            nxt_item = {"label": "Lần chạy kế tiếp", "value": round(max(nxt_days, 0), 1), "decimals": 1, "unit": "ngày nữa",
                        "sub": f"{WD[int(hb['weekday'])]} {int(hb['hour']):02d}:00 giờ Việt Nam; nhịp tim {beat_age:.0f} phút trước",
                        "color": (ACCENT_TILE if beat_age < 5 else WARN)}
        else:
            nxt_item = {"label": "Lần chạy kế tiếp", "value": None, "decimals": 0, "unit": "", "sub": "Lịch chưa bật: ./run.sh ml_scheduler_up", "color": WARN}
        meter([
            {"label": "Lần huấn luyện gần nhất", "value": None if last_ok is None else round((now_u - pd.Timestamp(last_ok["started_at"])).total_seconds() / 3600, 1),
             "decimals": 1, "unit": "giờ trước", "sub": "" if last_ok is None else f"{last_ok['retrain_id']}, trạng thái {last_ok['status']}", "color": ACCENT_TILE},
            nxt_item,
            {"label": "Số lần thăng hạng mô hình", "value": n_prom, "decimals": 0, "unit": "", "sub": "Cộng trên 5 mô hình, mọi lần chạy", "color": SLATE},
            {"label": "Số lần từ chối challenger", "value": n_rej, "decimals": 0, "unit": "", "sub": "Challenger không tốt hơn champion", "color": SLATE},
        ], animate=False)
        t10 = rl.tail(10).iloc[::-1].copy()
        t10["when"] = pd.to_datetime(t10["started_at"]).dt.strftime("%Y-%m-%d %H:%M")
        t10["est"] = t10.apply(lambda r: f"{r['decision_estimator']} (v{int(r['champion_version_estimator'])})" if pd.notna(r["champion_version_estimator"]) else str(r["decision_estimator"]), axis=1)
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        table(t10, [("when", "Bắt đầu (UTC)", "text"), ("status", "Trạng thái", "text"), ("trigger", "Kích hoạt", "text"), ("new_rows", "Dòng mới", "int"),
                    ("decision_forecast", "forecast", "text"), ("decision_fare", "fare", "text"), ("decision_tip", "tip", "text"),
                    ("decision_anomaly", "anomaly", "text"), ("est", "estimator (champion)", "text")])
        st.caption("promoted: challenger tốt hơn champion nên được thăng hạng; rejected: giữ champion cũ; skipped: chưa có dữ liệu mới; initial: chưa có champion. "
                   "Nhật ký đầy đủ: ./run.sh ml_history.")
        if mt_raw is not None and "retrain_id" in mt_raw:
            mh = mt_raw[mt_raw["model"].isin(["gbm_hourly_forecaster", "gbm_fare_regressor", "gbm_tip_regressor", "isolation_forest"]) &
                        mt_raw["metric"].isin(["wape_pct", "mae", "injected_auc"])].copy()
            mh = mh[~((mh["model"] == "gbm_fare_regressor") & (mh["metric"] != "mae")) & ~((mh["model"] == "gbm_tip_regressor") & (mh["metric"] != "mae"))]
            mh = mh[~((mh["model"] == "gbm_hourly_forecaster") & (mh["metric"] != "wape_pct"))]
            mh = mh[~((mh["model"] == "isolation_forest") & (mh["metric"] != "injected_auc"))].sort_values("trained_at")
            mh["lab"] = mh["retrain_id"].str.replace("manual-", "m-").str.replace("legacy-initial", "ban đầu")
            titles = {"gbm_hourly_forecaster": "Dự báo: WAPE (%), thấp hơn là tốt", "gbm_fare_regressor": "Cước: MAE (USD), thấp hơn là tốt",
                      "gbm_tip_regressor": "Tip: MAE (điểm %), thấp hơn là tốt", "isolation_forest": "Bất thường: AUC chèn thêm, cao hơn là tốt"}
            cols2 = st.columns(2)
            for i, (mname, ttl) in enumerate(titles.items()):
                d = mh[mh["model"] == mname]
                if d.empty:
                    continue
                good = d["decision"].isin(["promoted", "initial"])
                fig = go.Figure()
                fig.add_scatter(x=d["lab"], y=d["value"], mode="lines", line=dict(color="#c9ced6", width=1.2), hoverinfo="skip", showlegend=False)
                fig.add_scatter(x=d["lab"][good], y=d["value"][good], mode="markers", name="Được thăng hạng", marker=dict(color=BLUE, size=9),
                                customdata=d[good][["decision", "trained_at"]].values, hovertemplate="%{x}<br>%{y:.3f}<br>%{customdata[0]}, %{customdata[1]}<extra></extra>")
                fig.add_scatter(x=d["lab"][~good], y=d["value"][~good], mode="markers", name="Không thăng hạng", marker=dict(color=ORANGE, size=9),
                                customdata=d[~good][["decision", "trained_at"]].values, hovertemplate="%{x}<br>%{y:.3f}<br>%{customdata[0]}, %{customdata[1]}<extra></extra>")
                fig.update_layout(title=ttl); fig.update_xaxes(type="category", tickangle=-30)
                cols2[i % 2].plotly_chart(style(fig, 300, i == 0), use_container_width=True, key=f"mh_{i}")
        if dr_df is not None and not dr_df.empty:
            last_id = dr_df.sort_values("computed_at")["retrain_id"].iloc[-1]
            dd_ = dr_df[dr_df["retrain_id"] == last_id]
            COL = {"ổn định": MONEY, "theo dõi": WARN, "cảnh báo": BAD}
            rows_html = "".join(
                f"<tr><td>{_html.escape(r.feature)}</td><td class='r'>{r.psi:.4f}</td>"
                f"<td><span style='color:{COL.get(r.level, INK)};font-weight:600'>{_html.escape(r.level)}</span></td><td>{_html.escape(str(r.baseline))}</td></tr>"
                for r in dd_.itertuples())
            st.markdown(f"<div class='sect' style='font-size:0.95rem'>Trôi dữ liệu (PSI) của lần chạy {_html.escape(last_id)}</div>"
                        f"<table class='tbl'><thead><tr><th>Đặc trưng</th><th class='r'>PSI</th><th>Mức</th><th>So với</th></tr></thead><tbody>{rows_html}</tbody></table>",
                        unsafe_allow_html=True)
            st.caption("PSI dưới 0,1: ổn định; 0,1 đến 0,25: theo dõi; trên 0,25: cảnh báo. Dữ liệu live là dữ liệu 2024 phát lại với giờ đổi thành hiện tại, nên pickup_hour có thể lệch mạnh. Cảnh báo drift không tự chặn việc thăng hạng.")

    # ---------------- quản lý mô hình
    st.markdown('<div class="sect">Quản lý mô hình</div>', unsafe_allow_html=True)
    st.markdown(
        "Mỗi lần huấn luyện, MLflow ghi lại một run gồm tham số, chỉ số, biểu đồ và chính mô hình (tracking). "
        "Các mô hình được đăng ký vào Registry: taxi-demand-forecaster, taxi-fare-regressor, taxi-tip-regressor, taxi-anomaly-detector và taxi-trip-estimator. "
        "Alias <b>champion</b> trỏ tới phiên bản đang dùng, <b>previous</b> là bản trước đó (để quay lui bằng ./run.sh ml_rollback), "
        "<b>rejected-ngày</b> đánh dấu challenger bị từ chối. Mỗi tuần hệ thống huấn luyện challenger, chấm champion và challenger trên cùng 14 ngày cuối rồi mới quyết định; "
        "dịch vụ ml-serve tự nạp phiên bản champion mới trong vòng 60 giây.<br>"
        f'<a href="{MLFLOW_URL}" target="_blank" style="color:{ACCENT};font-weight:600;text-decoration:none;">Mở giao diện MLflow</a>',
        unsafe_allow_html=True)

elif page == "Chất lượng dữ liệu":
    st.title("Chất lượng dữ liệu")
    if counts is None or dq is None:
        callout("Chưa có pipeline_counts hoặc dq_summary. Chạy `./run.sh report`."); st.stop()
    cnt = {r.table_name: int(r.rows) for r in counts.itertuples()}
    dm = {r.metric: (int(r.rows), float(r.pct_of_total)) for r in dq.itertuples()}
    total = dm.get("total_rows", (cnt.get("trips_batch", 0) + cnt.get("trips_kafka", 0), 100))[0]
    clean, rej = cnt.get("trips_clean", 0), cnt.get("trips_rejected", 0)
    meter([mi("Tổng dòng nạp (Bronze)", total, color=ACCENT_TILE),
           mi("Dòng sạch (Silver)", clean, color=MONEY, sub=f"{clean / total * 100:.2f}% tổng dòng"),
           mi("Dòng bị loại", rej, color=WARN, sub=f"{rej / total * 100:.2f}% tổng dòng"),
           {"label": "Dòng trùng đã bỏ", "value": dm.get("duplicates_removed", (0, 0))[0], "decimals": 0, "unit": "", "sub": ""}])

    left, right = st.columns(2)
    stages = ["Bronze (Kafka)", "Bronze (batch)", "Silver sạch", "Silver bị loại"]
    vals = [cnt.get("trips_kafka", 0), cnt.get("trips_batch", 0), clean, rej]
    f1 = go.Figure(go.Bar(x=vals, y=stages, orientation="h", marker_color=[BLUE, BLUE, AQUA, ORANGE], marker_cornerradius=4,
                          hovertemplate="%{y}<br>%{x:,} dòng<extra></extra>"))
    f1.update_yaxes(autorange="reversed")
    f1.update_layout(title="Số dòng qua từng lớp")
    left.plotly_chart(style(f1, 320, False), use_container_width=True)

    skip = {"total_rows", "valid_rows", "clean_rows", "rejected_rows", "duplicates_removed"}
    rs = dq[~dq["metric"].isin(skip)].sort_values("rows")
    f2 = go.Figure(go.Bar(x=rs["rows"], y=rs["metric"], orientation="h", marker_color=ORANGE, marker_cornerradius=4,
                          customdata=rs["pct_of_total"], hovertemplate="%{y}<br>%{x:,} dòng (%{customdata}%)<extra></extra>"))
    f2.update_layout(title="Lý do dòng bị loại (một dòng có thể dính nhiều lý do)")
    right.plotly_chart(style(f2, 320, False), use_container_width=True)

    st.markdown('<div class="sect">Bảng đối soát</div>', unsafe_allow_html=True)
    ok = (cnt.get("trips_batch", 0) + cnt.get("trips_kafka", 0) == total)
    dups = dm.get("duplicates_removed", (0, 0))[0]
    ok2 = (clean + rej + dups == total)
    st.markdown(
        f'<div class="chk"><span class="pill {"ok" if ok else "off"}">{"Khớp" if ok else "Lệch"}</span>'
        f'Bronze batch + Kafka = {cnt.get("trips_batch", 0):,} + {cnt.get("trips_kafka", 0):,} = {cnt.get("trips_batch", 0) + cnt.get("trips_kafka", 0):,} (tổng nguồn {total:,})</div>'
        f'<div class="chk"><span class="pill {"ok" if ok2 else "off"}">{"Khớp" if ok2 else "Lệch"}</span>'
        f'Silver sạch + bị loại + trùng = {clean:,} + {rej:,} + {dups:,} = {clean + rej + dups:,}</div>', unsafe_allow_html=True)
    cc = counts.copy()
    cc["layer"] = cc["layer"].map({"1_bronze": "Bronze", "2_silver": "Silver", "3_gold": "Gold"}).fillna(cc["layer"])
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    table(cc, [("layer", "Tầng", "text"), ("table_name", "Bảng", "text"), ("rows", "Số dòng", "int")])


# ================================================================ KHO DỮ LIỆU (MINIO)
elif page == "Kho dữ liệu (MinIO)":
    import html as _html

    st.title("Kho dữ liệu (MinIO)")
    note("Xem trực tiếp các bảng đang lưu trong MinIO: Bronze, Silver, Gold và dữ liệu gốc. Trang chỉ đọc, không sửa hay xóa dữ liệu.")
    try:
        with st.spinner("Đang đọc danh sách bảng"):
            catalog = lake_catalog()
    except duckdb.Error as e:
        callout_warn(f"Không đọc được MinIO. Kiểm tra container minio đang chạy.<br>{_html.escape(str(e))}")
        st.stop()
    if not catalog:
        callout("MinIO chưa có bảng nào. Chạy `./run.sh all` để nạp dữ liệu.")
        st.stop()

    LAYER_VN = {"bronze": "Bronze (dữ liệu thô)", "silver": "Silver (đã làm sạch)", "gold": "Gold (tổng hợp)", "data": "Dữ liệu gốc (bucket data)"}
    c1, c2, c3 = st.columns([2, 3, 1])
    layer = c1.selectbox("Tầng", list(catalog), format_func=lambda k: LAYER_VN.get(k, k), key="mn_layer")
    tname = c2.selectbox("Bảng", list(catalog[layer]), key=f"mn_table_{layer}")
    size = c3.selectbox("Số dòng mỗi trang", [50, 100, 500, 1000], index=1, key="mn_size")
    path, n_files = catalog[layer][tname]
    tkey = f"{layer}/{tname}"

    try:
        with st.spinner("Đang đọc bảng"):
            schema = table_schema(path)
            total = table_count(path)
        types = dict(zip(schema["column_name"], schema["column_type"]))
        meter([mi("Số dòng", total, color=ACCENT_TILE), mi("Số cột", len(types)), mi("Số file", n_files)], animate=False)
        st.caption(f"Đường dẫn: {path}")

        with st.expander("Cấu trúc bảng"):
            table(schema, [("column_name", "Cột", "text"), ("column_type", "Kiểu dữ liệu", "text")])

        cols = st.multiselect("Cột hiển thị (để trống là tất cả)", list(types), key=f"mn_cols_{tkey}") or list(types)
        f1, f2, f3, f4, f5 = st.columns([2, 1.3, 2, 2, 1.3])
        fcol = f1.selectbox("Lọc theo cột", [None, *types], format_func=lambda c: "Không lọc" if c is None else c, key=f"mn_fcol_{tkey}")
        op = f2.selectbox("Điều kiện", ["=", "!=", ">", ">=", "<", "<=", "chứa", "rỗng", "không rỗng"], disabled=fcol is None, key=f"mn_op_{tkey}")
        val = f3.text_input("Giá trị", disabled=fcol is None or op in ("rỗng", "không rỗng"), key=f"mn_val_{tkey}")
        scol = f4.selectbox("Sắp xếp theo", [None, *types], format_func=lambda c: "Thứ tự gốc" if c is None else c, key=f"mn_scol_{tkey}")
        sdir = f5.selectbox("Chiều", ["Tăng dần", "Giảm dần"], disabled=scol is None, key=f"mn_sdir_{tkey}")

        # tên cột lấy từ schema, giá trị người dùng nhập luôn truyền bằng tham số
        where, params = "", ()
        if fcol is not None:
            if op in ("rỗng", "không rỗng"):
                where = f"WHERE {q_ident(fcol)} IS {'NOT ' if op == 'không rỗng' else ''}NULL"
            elif val.strip() and op == "chứa":
                where, params = f"WHERE contains(lower(CAST({q_ident(fcol)} AS VARCHAR)), lower(?))", (val.strip(),)
            elif val.strip():
                if connect().execute(f"SELECT TRY_CAST(? AS {types[fcol]})", [val.strip()]).fetchone()[0] is None:
                    callout_warn(f"Giá trị không hợp lệ với cột {_html.escape(fcol)} (kiểu {_html.escape(types[fcol])}).")
                    st.stop()
                where, params = f"WHERE {q_ident(fcol)} {op} CAST(? AS {types[fcol]})", (val.strip(),)
        order = f"ORDER BY {q_ident(scol)} {'DESC' if sdir == 'Giảm dần' else 'ASC'} NULLS LAST" if scol is not None else ""

        with st.spinner("Đang truy vấn MinIO"):
            matched = table_count(path, where, params) if where else total
        if not matched:
            callout("Không có dòng nào khớp điều kiện lọc." if where else "Bảng đang rỗng.")
            st.stop()
        n_pages = (matched - 1) // size + 1
        p1, p2 = st.columns([1, 5], vertical_alignment="bottom")
        # khóa đổi theo điều kiện lọc nên số trang tự về 1 khi lọc khác đi
        pg = p1.number_input("Trang số", min_value=1, max_value=n_pages, value=1, step=1, key=f"mn_pg_{tkey}_{size}_{where}_{params}_{order}")
        start = (pg - 1) * size
        p2.caption(f"Dòng {start + 1:,} đến {min(start + size, matched):,} trong {matched:,} dòng{' khớp điều kiện' if where else ''}, {n_pages:,} trang")
        with st.spinner("Đang truy vấn MinIO"):
            rows = table_rows(path, tuple(cols), where, params, order, size, start)
        st.dataframe(rows, use_container_width=True, hide_index=True, height=520)
    except duckdb.Error as e:
        callout_warn(f"Không đọc được bảng {_html.escape(tname)}. Pipeline có thể đang ghi đè, hãy bấm Tải lại dữ liệu.<br>{_html.escape(str(e))}")

# ================================================================ TRANG 6: LIVE
else:
    st.title("Trực tiếp (Kafka)")
    note("Dữ liệu mới đi qua Kafka, Bronze, Silver (stream) rồi Gold live (tính lại định kỳ). Trang tự làm mới mỗi 10 giây.")

    def load_live(table):
        for _ in range(2):  # Gold live bị ghi đè định kỳ, thử lại một lần nếu đọc trúng lúc đang ghi
            try:
                return connect().execute(f"SELECT * FROM read_parquet('{LAKE}/gold/{table}/*.parquet')").df()
            except Exception:
                import time
                time.sleep(1)
        return None

    @st.fragment(run_every=10)
    def live_view():
        kpi, minutely, lzone = load_live("live_kpi"), load_live("live_minutely"), load_live("live_zone")
        secondly = load_live("live_secondly")
        if kpi is None or kpi.empty:
            callout("Chưa có dữ liệu live. Chạy `./run.sh live_start`, chờ khoảng 2 đến 3 phút cho vòng Gold live đầu tiên.")
            return
        k = kpi.iloc[0]
        now = pd.Timestamp.now(tz="UTC").tz_localize(None)
        TZ_VN = pd.Timedelta(hours=7)  # dữ liệu đóng dấu theo UTC; hiển thị theo giờ Việt Nam (UTC+7)
        lag = (now - pd.Timestamp(k["last_event_ts"])).total_seconds()
        age = (now - pd.Timestamp(k["updated_at"])).total_seconds()
        running = lag < 600
        st.markdown(f'<span class="pill {"ok" if running else "off"}">{"Đang nhận dữ liệu" if running else "Không có dữ liệu mới"}</span>'
                    f'<span class="state-note">{"" if running else "Producer hoặc stream có thể đã dừng. "}Gold live cập nhật {age / 60:.1f} phút trước</span>',
                    unsafe_allow_html=True)
        rate = 0.0
        if minutely is not None and len(minutely) > 1:
            m = minutely.sort_values("minute")
            full = m.iloc[:-1].tail(5)  # bỏ phút cuối vì chưa đủ
            rate = float(full["trips"].mean()) if len(full) else 0.0
        meter([mi("Chuyến đã nhận", float(k["trips"]), color=ACCENT_TILE), mi("Doanh thu", float(k["revenue"]), prefix="$", color=MONEY),
               mi("Dòng bị loại", float(k["rejected"]), color=WARN),
               {"label": "Chuyến mỗi phút", "value": round(rate, 0), "decimals": 0, "unit": "", "sub": ""},
               {"label": "Độ trễ sự kiện cuối", "value": round(lag, 0), "decimals": 0, "unit": "giây", "sub": ""}], animate=False)

        # biểu đồ mốc 10 giây (live_secondly) để chuyển động rõ; nếu chưa có thì lùi về mốc phút
        series, tcol, step, unit_lbl = (secondly, "ts", "10s", "10 giây") if (secondly is not None and not secondly.empty) \
            else (minutely, "minute", "1min", "phút")
        if series is not None and not series.empty:
            m = series.sort_values(tcol).copy()
            m[tcol] = pd.to_datetime(m[tcol])
            m = m[m[tcol] >= now - pd.Timedelta(minutes=60)]  # chỉ 60 phút gần nhất tính theo giờ hiện tại (UTC)
            if m.empty:
                st.caption("Chưa có chuyến nào trong 60 phút gần nhất (luồng live vừa khởi động hoặc đã dừng).")
            else:
                # điền đủ từng mốc để đường gãy ở chỗ thiếu dữ liệu thay vì nối thẳng qua khoảng trống
                full_idx = pd.date_range(m[tcol].min(), m[tcol].max(), freq=step)
                m = m.set_index(tcol).reindex(full_idx)
                x_vn = m.index + TZ_VN  # hiển thị theo giờ Việt Nam
                fig = go.Figure(go.Scatter(x=x_vn, y=m["trips"], mode="lines", line=dict(color=ACCENT, width=2.4),
                                           connectgaps=False,
                                           fill="tozeroy", fillcolor="rgba(37,125,224,0.12)",
                                           hovertemplate="%{x|%d/%m %H:%M:%S}<br>%{y:,} chuyến<extra></extra>"))
                fig.update_layout(title=f"Số chuyến mỗi {unit_lbl} (60 phút gần nhất, giờ Việt Nam)")
                st.plotly_chart(style(fig, 300, False), use_container_width=True, key="live_line")
        if lzone is not None and not lzone.empty:
            z = lzone.sort_values("trips", ascending=False).head(12).sort_values("trips")
            fig2 = go.Figure(go.Bar(x=z["trips"], y=z["zone"], orientation="h", marker_color=ACCENT, marker_cornerradius=4,
                                    hovertemplate="%{y}<br>%{x:,} chuyến<extra></extra>"))
            fig2.update_layout(title="Top khu vực đón khách (30 phút gần nhất)")
            st.plotly_chart(style(fig2, 380, False), use_container_width=True, key="live_zone")
        st.caption("Dữ liệu live là dữ liệu 2024 được phát lại với thời gian đổi thành hiện tại (mô phỏng luồng thật).")

    live_view()
