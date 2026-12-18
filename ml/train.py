"""ML trên lớp Silver (NYC Taxi): 3 bài toán, ghi MLflow (tracking + registry) và bảng Gold ml_*.

  forecast  Dự báo số chuyến theo giờ cho 7 ngày tới (so với 2 đường cơ sở "tuần trước" và "TB 4 tuần")
  fare      Ước tính cước và tip % của một chuyến vào một NGÀY cụ thể (đặc trưng lịch/ngày lễ + hệ số xu hướng theo thời gian)
  anomaly   Phát hiện chuyến bất thường bằng Isolation Forest (kiểm tra bằng bất thường chèn thêm)

Chạy độc lập:  python train.py [--task all|forecast|fare|anomaly] [--sample 1000000] [--include-live]
retrain.py (luồng tự huấn luyện lại hàng tuần) dùng lại các hàm task_* ở chế độ "challenger": PROMOTE=False (không tự đổi alias),
Gold và chỉ số được giữ lại để ghi sau khi đã quyết định thăng hạng.
Biến môi trường: LAKE_URI (s3://lake), S3_ENDPOINT, S3_KEY, S3_SECRET, MLFLOW_TRACKING_URI (http://mlflow:5000)
"""
import argparse
import json
import os
import tempfile
import time
import warnings
from datetime import datetime, timezone

import duckdb
import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mlflow  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from mlflow import MlflowClient  # noqa: E402
from mlflow.models import infer_signature  # noqa: E402
from scipy.stats import theilslopes  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor, IsolationForest  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LinearRegression  # noqa: E402
from sklearn.metrics import r2_score, roc_auc_score  # noqa: E402

import calendar_features as CAL  # noqa: E402

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
LAKE = os.environ.get("LAKE_URI", "s3://lake")
S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "minio:9000")
S3_KEY = os.environ.get("S3_KEY", "minioadmin")
S3_SECRET = os.environ.get("S3_SECRET", "minioadmin123")
TRACKING = os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000")
SILVER = f"{LAKE}/silver/trips_clean/*/*.parquet"
SILVER_LIVE = f"{LAKE}/silver/trips_live_clean/*.parquet"
SEED = 42

# Đầu vào của mô hình phục vụ (taxi-trip-estimator): ngày đón dạng chuỗi YYYY-MM-DD thay cho pickup_dow
SERVE_INPUT = ["trip_distance", "pu_location_id", "do_location_id", "pickup_hour", "passenger_count", "rate_code_id", "pickup_date"]
# Đặc trưng của GBM: cơ bản (pickup_dow suy ra từ ngày, 1 = Chủ nhật ... 7 = Thứ bảy) + đặc trưng lịch. KHÔNG có số ngày tuyệt đối
BASE_FEATS = ["trip_distance", "pu_location_id", "do_location_id", "pickup_hour", "pickup_dow", "passenger_count", "rate_code_id"]
FARE_FEATS = BASE_FEATS + CAL.CAL_COLS
TIP_FEATS = FARE_FEATS + ["fare_amount"]

# ---- trạng thái dùng chung cho chế độ challenger (retrain.py) ----
REFIT_FINAL = True      # True: mô hình dự báo đăng ký được huấn luyện lại trên TOÀN BỘ lịch sử; retrain.py đặt False để so sánh công bằng (không học holdout)
PROMOTE = True          # False: register_model nhưng KHÔNG đổi alias champion
EXTRA_TAGS = {}         # tag thêm cho mọi run (vd trigger=weekly_auto)
RESULTS = []            # (task, model, metric, value, run_id) -> ml_metrics
IMPORTANCE = []         # (task, feature, importance)
DECISIONS = {}          # task -> promoted | kept_champion (chế độ độc lập)
CANDS = []              # ứng viên vừa đăng ký: dict(task, name, version, run_id, metric, lower, scorer)
GOLD_PENDING = {}       # tên bảng Gold -> (task, DataFrame); ghi bằng write_outputs sau khi biết quyết định
REFERENCE = {}          # thống kê tham chiếu (cho PSI) của mẫu train gần nhất
GOLD_CTX = {}


# ---------------------------------------------------------------- tiện ích
def connect():
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{os.environ.get('DUCK_MEM', '3GB')}'")
    con.execute("SET threads=4")
    con.execute("SET TimeZone='UTC'")
    if LAKE.startswith("s3://"):
        con.execute("INSTALL httpfs; LOAD httpfs;")
        con.execute(f"SET s3_endpoint='{S3_ENDPOINT}'")
        con.execute(f"SET s3_access_key_id='{S3_KEY}'")
        con.execute(f"SET s3_secret_access_key='{S3_SECRET}'")
        con.execute("SET s3_url_style='path'")
        con.execute("SET s3_use_ssl=false")
    return con


def write_gold(con, df: pd.DataFrame, name: str):
    dest = f"{LAKE}/gold/{name}"
    if not LAKE.startswith("s3://"):
        os.makedirs(dest, exist_ok=True)
    df = df.copy()
    for c in df.columns:  # Spark 3.5 không đọc được timestamp nanosecond của pandas -> ép về microsecond
        if str(df[c].dtype).startswith("datetime64"):
            df[c] = df[c].astype("datetime64[us]")
    con.register("d_out", df)
    con.execute(f"COPY d_out TO '{dest}/part-0.parquet' (FORMAT PARQUET)")
    con.unregister("d_out")
    print(f"  [gold] {name}: {len(df):,} dòng")


def read_gold(con, name):
    try:
        return con.execute(f"SELECT * FROM read_parquet('{LAKE}/gold/{name}/*.parquet')").df()
    except Exception:
        return None


def merge_gold(con, df: pd.DataFrame, name: str, key="task"):
    """Ghi bảng Gold nhưng giữ kết quả của các task không chạy lần này (đọc bản cũ, thay các task vừa chạy)."""
    old = read_gold(con, name)
    if old is not None and key in old:
        old = old[~old[key].isin(df[key].unique())]
        df = pd.concat([old[df.columns], df], ignore_index=True)
    write_gold(con, df, name)


def append_metrics(con, df: pd.DataFrame):
    """ml_metrics dạng NỐI THÊM theo từng lần chạy (retrain_id, decision). Bảng cũ chưa có cột này thì chuyển đổi, không mất số liệu."""
    old = read_gold(con, "ml_metrics")
    if old is not None:
        if "retrain_id" not in old:
            old["retrain_id"] = "legacy-initial"
        if "decision" not in old:
            old["decision"] = "initial"
        df = pd.concat([old[df.columns], df], ignore_index=True)
    write_gold(con, df, "ml_metrics")


def emit(name, df, task):
    """Giữ bảng Gold lại; chỉ ghi khi mô hình của `task` được thăng hạng (task='always': luôn ghi)."""
    GOLD_PENDING[name] = (task, df)


def write_outputs(con, retrain_id, decisions, flush_tasks):
    """Ghi ml_metrics (nối thêm), ml_importance và các bảng Gold đang chờ của những task được thăng hạng."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    if RESULTS:
        m = pd.DataFrame(RESULTS, columns=["task", "model", "metric", "value", "run_id"])
        m["trained_at"], m["retrain_id"] = now, retrain_id
        m["decision"] = m["task"].map(decisions).fillna("unknown")
        append_metrics(con, m[["task", "model", "metric", "value", "run_id", "trained_at", "retrain_id", "decision"]])
    if IMPORTANCE:
        imp = pd.DataFrame(IMPORTANCE, columns=["task", "feature", "importance"])
        imp = imp[imp["task"].isin(flush_tasks)]
        if len(imp):
            merge_gold(con, imp, "ml_importance")
    for name, (task, df) in GOLD_PENDING.items():
        if task == "always" or task in flush_tasks:
            write_gold(con, df, name)
        else:
            print(f"  [gold] {name}: giữ bản cũ (mô hình {task} chưa được thăng hạng)")


def reg_metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    err = p - y
    nz = y > 0
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "r2": float(r2_score(y, p)),
        "wape_pct": float(np.abs(err).sum() / max(y.sum(), 1e-9) * 100),
        "mape_pct": float(np.mean(np.abs(err[nz]) / y[nz]) * 100) if nz.any() else float("nan"),
    }


def log_run(task, model_name, params, metrics, model=None, artifact="model", example=None, tags=None, figs=None, extra_files=None):
    """Một run MLflow: tham số, chỉ số, mô hình (sklearn) và hình. Trả về run_id."""
    with mlflow.start_run(run_name=model_name) as run:
        mlflow.set_tags({"task": task, "dataset": "silver/trips_clean", **EXTRA_TAGS, **(tags or {})})
        mlflow.log_params({k: (str(v)[:240]) for k, v in params.items()})
        mlflow.log_metrics({k: v for k, v in metrics.items() if v == v})
        for fname, fig in (figs or {}).items():
            mlflow.log_figure(fig, fname)
            plt.close(fig)
        for p in (extra_files or []):
            mlflow.log_artifact(p)
        if model is not None:
            sig = infer_signature(example, model.predict(example)) if example is not None else None
            mlflow.sklearn.log_model(model, artifact, signature=sig, input_example=example.head(3) if example is not None else None)
        rid = run.info.run_id
    for k, v in metrics.items():
        if v == v:
            RESULTS.append((task, model_name, k, float(v), rid))
    return rid


def promote(client, name, version, run_id, metric, lower=True):
    """Gán alias 'champion' cho phiên bản mới nếu tốt hơn champion hiện tại (chế độ độc lập). Trả về True nếu thăng hạng."""
    new_val = client.get_run(run_id).data.metrics.get(metric)
    try:
        cur = client.get_model_version_by_alias(name, "champion")
        cur_val = client.get_run(cur.run_id).data.metrics.get(metric)
    except Exception:
        cur, cur_val = None, None
    better = cur_val is None or new_val is None or (new_val < cur_val if lower else new_val > cur_val)
    if better:
        if cur is not None:
            client.set_registered_model_alias(name, "previous", cur.version)
        client.set_registered_model_alias(name, "champion", version)
    print(f"  [registry] {name} v{version}: {metric}={new_val:.4g} (champion cũ: {cur_val if cur_val is None else round(cur_val, 4)}) -> "
          f"{'THĂNG HẠNG champion' if better else 'giữ champion cũ'}")
    return better


def register(client, run_id, artifact, name, metric, lower=True, task=None, scorer=None):
    mv = mlflow.register_model(f"runs:/{run_id}/{artifact}", name)
    CANDS.append(dict(task=task, name=name, version=int(mv.version), run_id=run_id, metric=metric, lower=lower, scorer=scorer))
    if PROMOTE:
        DECISIONS[task] = "promoted" if promote(client, name, mv.version, run_id, metric, lower) else "kept_champion"
    else:
        print(f"  [registry] {name} v{mv.version}: đăng ký làm challenger "
              f"({metric}={client.get_run(run_id).data.metrics.get(metric, float('nan')):.4g})")
    return int(mv.version)


# ---------------------------------------------------------------- nạp dữ liệu
COLS = ("pickup_ts::TIMESTAMP AS pickup_ts, pickup_hour, pickup_dow, passenger_count, trip_distance, rate_code_id, "
        "pu_location_id, do_location_id, payment_type, fare_amount, tip_amount, tolls_amount, total_amount, trip_minutes, tip_pct")


def live_available(con):
    try:
        return con.execute(f"SELECT count(*) FROM read_parquet('{SILVER_LIVE}')").fetchone()[0] > 0
    except Exception:
        return False


def source_sql(con, include_live):
    q = f"SELECT {COLS} FROM read_parquet('{SILVER}', hive_partitioning=true)"
    if include_live and live_available(con):
        q += f" UNION ALL SELECT {COLS} FROM read_parquet('{SILVER_LIVE}')"
    return q


def source_state(con, include_live):
    """Số dòng và dấu thời gian lớn nhất của nguồn dữ liệu đang dùng (để phát hiện dữ liệu mới)."""
    n, mx = con.execute(f"SELECT count(*), max(pickup_ts) FROM ({source_sql(con, include_live)})").fetchone()
    return {"rows": int(n), "max_ts": pd.Timestamp(mx).strftime("%Y-%m-%d %H:%M:%S"), "include_live": bool(include_live and live_available(con))}


def prep(df):
    """Ép kiểu và gắn pickup_date + đặc trưng lịch."""
    df["pickup_ts"] = pd.to_datetime(df["pickup_ts"])
    df["passenger_count"] = df["passenger_count"].fillna(1).astype(int)
    df["rate_code_id"] = df["rate_code_id"].fillna(1).astype(int)
    for c in ("pickup_hour", "pickup_dow", "pu_location_id", "do_location_id", "payment_type"):
        df[c] = df[c].fillna(0).astype(int)
    df["pickup_date"] = df["pickup_ts"].dt.strftime("%Y-%m-%d")
    uniq = pd.Series(df["pickup_date"].unique())
    cal = CAL.calendar_frame(pd.to_datetime(uniq))
    cal.index = uniq.values
    return df.join(cal, on="pickup_date")


def load_trips(con, target, include_live=False, start=None, end=None):
    """Lấy mẫu xấp xỉ `target` chuyến trong [start, end). Trả về (DataFrame đã gắn đặc trưng lịch, tổng số chuyến trong khoảng)."""
    wh = ["TRUE"]
    if start:
        wh.append(f"pickup_ts >= TIMESTAMP '{start}'")
    if end:
        wh.append(f"pickup_ts < TIMESTAMP '{end}'")
    cond = " AND ".join(wh)
    src = f"({source_sql(con, include_live)}) t"
    total = con.execute(f"SELECT count(*) FROM {src} WHERE {cond}").fetchone()[0]
    k = int(min(10000, np.ceil(10000 * target / max(total, 1))))
    print(f"  khoảng dữ liệu [{start or '...'}, {end or '...'}): {total:,} chuyến; lấy mẫu xấp xỉ {min(total, target):,} chuyến (k={k}/10000)")
    df = con.execute(f"SELECT * FROM {src} WHERE {cond} AND hash(pickup_ts, pu_location_id, do_location_id, total_amount) % 10000 < {k}").df()
    return prep(df), total


def split_by_time(df):
    """Test = các tháng cuối (khoảng 20%); nếu dưới 3 tháng thì chia ngẫu nhiên theo băm. Trả về (mask_test, mô tả)."""
    months = sorted(df["pickup_ts"].dt.to_period("M").unique())
    if len(months) >= 3:
        k = max(1, int(round(len(months) * 0.2)))
        test_m = set(months[-k:])
        mask = df["pickup_ts"].dt.to_period("M").isin(test_m).values
        return mask, f"tháng cuối: {', '.join(str(m) for m in sorted(test_m))}"
    rng = np.random.RandomState(SEED)
    return rng.rand(len(df)) < 0.2, "ngẫu nhiên 20% (dữ liệu dưới 3 tháng)"


def hgb(**kw):
    base = dict(max_iter=300, learning_rate=0.1, max_leaf_nodes=63, min_samples_leaf=40, l2_regularization=1.0,
                early_stopping=True, validation_fraction=0.1, n_iter_no_change=15, random_state=SEED)
    base.update(kw)
    return HistGradientBoostingRegressor(**base)


def importance(task, model, X, y, n=20000):
    if len(X) > n:
        idx = np.random.RandomState(SEED).choice(len(X), n, replace=False)
        X, y = X.iloc[idx], np.asarray(y)[idx]
    r = permutation_importance(model, X, y, n_repeats=3, random_state=SEED, scoring="neg_mean_absolute_error")
    for f, v in zip(X.columns, r.importances_mean):
        IMPORTANCE.append((task, f, float(v)))


# ---------------------------------------------------------------- PSI (giám sát trôi dữ liệu)
DRIFT_FEATS = ["trip_distance", "fare_amount", "pickup_hour", "trip_minutes"]


def reference_stats(df, bins=10):
    """Các khoảng (phân vị) và tỉ lệ của mẫu train, lưu cùng mô hình để lần sau tính PSI."""
    out = {}
    for f in DRIFT_FEATS:
        v = df[f].dropna().astype(float).values
        edges = np.unique(np.quantile(v, np.linspace(0, 1, bins + 1)))
        if len(edges) < 3:
            edges = np.unique(np.r_[v.min(), np.median(v), v.max() + 1e-9])
        cnt = np.histogram(np.clip(v, edges[0], edges[-1]), bins=edges)[0]
        out[f] = {"edges": [float(e) for e in edges], "props": [float(c / cnt.sum()) for c in cnt]}
    return out


def psi(ref, values, eps=1e-4):
    v = np.asarray(values, float)
    v = v[~np.isnan(v)]
    edges = np.array(ref["edges"])
    cnt = np.histogram(np.clip(v, edges[0], edges[-1]), bins=edges)[0].astype(float)
    p_new = np.clip(cnt / max(cnt.sum(), 1), eps, None)
    p_ref = np.clip(np.array(ref["props"]), eps, None)
    return float(np.sum((p_new - p_ref) * np.log(p_new / p_ref)))


# ---------------------------------------------------------------- bài 1: dự báo số chuyến theo giờ
HOUR_COLS = ["hour", "dow", "is_holiday", "lag_1w", "lag_2w", "lag_3w", "lag_4w", "mean_4w", "hol_eve", "hol_after",
             "lag1w_hol", "lag2w_hol", "lag3w_hol", "lag4w_hol",
             "days_to_next_holiday", "days_since_prev_holiday", "is_holiday_week", "is_weekend", "holiday_code"]


def hour_features(ext: pd.Series) -> pd.DataFrame:
    idx = ext.index
    f = pd.DataFrame(index=idx)
    f["hour"] = idx.hour
    f["dow"] = idx.dayofweek
    days = pd.Series(idx.normalize().unique())
    cal = CAL.calendar_frame(days)
    cal.index = days.values
    c = cal.reindex(idx.normalize())
    c.index = idx
    f["is_holiday"] = c["is_holiday"]
    f["is_weekend"], f["holiday_code"] = c["is_weekend"], c["holiday_code"]
    f["days_to_next_holiday"], f["days_since_prev_holiday"], f["is_holiday_week"] = (
        c["days_to_next_holiday"], c["days_since_prev_holiday"], c["is_holiday_week"])
    f["hol_eve"], f["hol_after"] = c["is_holiday_eve"], c["is_holiday_after"]
    for k in range(1, 5):
        f[f"lag_{k}w"] = ext.shift(168 * k)  # cùng giờ k tuần trước: luôn có sẵn cho cả tuần dự báo
    f["mean_4w"] = f[[f"lag_{k}w" for k in range(1, 5)]].mean(axis=1)
    hol_day = pd.Series(cal["is_holiday"].values, index=days.values)
    for k in range(1, 5):  # tuần lag thứ k có rơi vào ngày lễ không
        f[f"lag{k}w_hol"] = hol_day.reindex(idx.normalize() - pd.Timedelta(days=7 * k)).fillna(0).astype(int).values
    return f[HOUR_COLS]


def task_forecast(con, client, test_days=60):
    """Chuỗi số chuyến theo giờ lấy từ Silver LÔ (dữ liệu live là phát lại mô phỏng nên không dùng để dự báo nhu cầu)."""
    print("\n=== Bài 1: dự báo số chuyến theo giờ ===")
    s = con.execute(f"SELECT date_trunc('hour', pickup_ts)::TIMESTAMP AS ts, count(*) AS trips "
                    f"FROM read_parquet('{SILVER}', hive_partitioning=true) GROUP BY 1 ORDER BY 1").df()
    ser = s.set_index(pd.to_datetime(s["ts"]))["trips"].astype(float)
    print(f"  khoảng thời gian trong Silver lô: {ser.index.min()} -> {ser.index.max()}")
    ser = ser.reindex(pd.date_range(ser.index.min(), ser.index.max(), freq="h"), fill_value=0.0)
    H = 168
    fut_idx = pd.date_range(ser.index[-1] + pd.Timedelta(hours=1), periods=H, freq="h")
    ext = pd.concat([ser, pd.Series(np.nan, index=fut_idx)])
    X = hour_features(ext)
    cols = HOUR_COLS
    hist = X.loc[ser.index].dropna(subset=["lag_4w"])
    y_hist = ser.loc[hist.index]
    if len(hist) <= 24 * 7 * 10:
        test_days = min(test_days, 7)
    test_start = ser.index[-1].normalize() - pd.Timedelta(days=test_days - 1)
    tr, te = hist.index < test_start, hist.index >= test_start
    if tr.sum() < 500 or te.sum() < 24:
        print("  dữ liệu quá ngắn để dự báo theo giờ (cần tối thiểu khoảng 5 tuần), bỏ qua bài này")
        return
    print(f"  {len(ser):,} giờ lịch sử; train {tr.sum():,} giờ, test {te.sum():,} giờ (từ {test_start.date()}); dự báo {H} giờ tiếp theo")
    mlflow.set_experiment("taxi-demand-forecast")
    yt = y_hist[te].values
    near_hol = (hist.loc[te, "is_holiday"] + hist.loc[te, "hol_eve"] + hist.loc[te, "hol_after"]).values > 0

    def ex_hol(p):
        return float(np.abs(p[~near_hol] - yt[~near_hol]).sum() / yt[~near_hol].sum() * 100) if (~near_hol).any() else float("nan")

    common = {"horizon_hours": H, "test_start": str(test_start.date()), "n_train_hours": int(tr.sum()), "n_test_hours": int(te.sum())}

    for key, label in (("lag_1w", "baseline_same_hour_last_week"), ("mean_4w", "baseline_mean_same_hour_4_weeks")):
        m = reg_metrics(yt, hist.loc[te, key].values)
        m["wape_ex_holiday_pct"] = ex_hol(hist.loc[te, key].values)
        log_run("forecast", label, {**common, "rule": key}, m, tags={"role": "baseline"})
        print(f"  {label}: MAE {m['mae']:.0f}, WAPE {m['wape_pct']:.1f}%")

    gbm_params = dict(max_iter=400, learning_rate=0.05, max_leaf_nodes=24, min_samples_leaf=20, l2_regularization=1.0, early_stopping=False)
    model = hgb(**gbm_params).fit(hist.loc[tr, cols], y_hist[tr])
    pred_te = np.clip(model.predict(hist.loc[te, cols]), 0, None)
    m = reg_metrics(yt, pred_te)
    m["wape_ex_holiday_pct"] = ex_hol(pred_te)
    importance("forecast", model, hist.loc[te, cols], yt)
    # Refit trên toàn bộ lịch sử để dự báo tuần tới và đăng ký vào Registry
    final = hgb(**gbm_params).fit(hist[cols], y_hist) if REFIT_FINAL else model
    pred_fut = np.clip(final.predict(X.loc[fut_idx, cols]), 0, None)

    fig, ax = plt.subplots(figsize=(10, 3.6))
    last = hist.index[te][-14 * 24:]
    ax.plot(last, y_hist.loc[last], label="Thực tế", color="#243049", lw=1.4)
    ax.plot(last, pred_te[-len(last):], label="Mô hình", color="#257de0", lw=1.4)
    ax.plot(last, hist.loc[last, "lag_1w"], label="Tuần trước", color="#f47230", lw=1, alpha=.8)
    ax.set_title("Dự báo số chuyến theo giờ, 14 ngày cuối của tập kiểm tra"); ax.legend(); fig.tight_layout()
    rid = log_run("forecast", "gbm_hourly_forecaster", {**common, **gbm_params, "features": ",".join(cols), "refit_on_all_history": REFIT_FINAL}, m,
                  model=final, example=hist[cols].head(5), tags={"role": "candidate"}, figs={"forecast_test_tail.png": fig})
    print(f"  gbm_hourly_forecaster: MAE {m['mae']:.0f}, WAPE {m['wape_pct']:.1f}% (bỏ ngày quanh lễ: {m['wape_ex_holiday_pct']:.1f}%), R2 {m['r2']:.3f}")

    def scorer(mdl):  # chấm một mô hình sklearn bất kỳ (vd champion) trên CÙNG tập kiểm tra
        names = list(getattr(mdl, "feature_names_in_", cols))
        p = np.clip(mdl.predict(hist.loc[te, names]), 0, None)
        return reg_metrics(yt, p)["wape_pct"]

    register(client, rid, "model", "taxi-demand-forecaster", "wape_pct", task="forecast", scorer=scorer)

    out_te = pd.DataFrame({"ts": hist.index[te], "actual": yt, "predicted": pred_te, "baseline": hist.loc[te, "lag_1w"].values, "split": "test"})
    out_fu = pd.DataFrame({"ts": fut_idx, "actual": np.nan, "predicted": pred_fut, "baseline": X.loc[fut_idx, "lag_1w"].values, "split": "future"})
    emit("ml_forecast", pd.concat([out_te, out_fu], ignore_index=True), "forecast")


# ---------------------------------------------------------------- xu hướng theo thời gian
def trend_factor(dates, trend):
    """Hệ số nhân theo xu hướng: 1 + độ_dốc_mỗi_ngày × (ngày − ngày_tham_chiếu), kẹp trong [0,85; 1,15]. Không áp dụng thì bằng 1."""
    if not trend.get("applied"):
        return np.ones(len(dates))
    days = (pd.to_datetime(pd.Series(dates).values) - pd.Timestamp(trend["ref_date"])).days.values
    return np.clip(1.0 + float(trend["slope_per_day"]) * days, 0.85, 1.15)


def fit_trend(model, tr):
    """Tỉ lệ thực tế/dự đoán của GBM theo TUẦN (trung vị, bỏ tuần có ngày lễ) -> độ dốc Theil-Sen + khoảng tin cậy 95%."""
    p = np.clip(model.predict(tr[FARE_FEATS]), 1.0, None)
    day = tr["pickup_ts"].dt.normalize()
    d = pd.DataFrame({"ratio": tr["fare_amount"].values / p, "is_h": tr["is_holiday"].values, "day": day.values})
    d["week"] = d["day"].dt.to_period("W-SUN").dt.start_time
    wk = d.groupby("week").agg(ratio=("ratio", "median"), has_h=("is_h", "max"), n=("ratio", "size"))
    wk = wk[(wk["has_h"] == 0) & (wk["n"] >= 200)]
    ref = day.max()
    t = {"applied": False, "slope_per_day": 0.0, "ci_lo": None, "ci_hi": None, "monthly_pct": 0.0, "ref_date": ref.strftime("%Y-%m-%d"),
         "n_weeks": int(len(wk)), "reason": ""}
    if len(wk) < 8:
        t["reason"] = f"quá ít tuần không có lễ ({len(wk)}) để ước lượng xu hướng"
        return t
    x = ((wk.index + pd.Timedelta(days=3)) - ref).days.values.astype(float)
    slope, _, lo, hi = theilslopes(wk["ratio"].values, x, 0.95)
    t.update(slope_per_day=float(slope), ci_lo=float(lo), ci_hi=float(hi), monthly_pct=float(slope * 30 * 100))
    if lo <= 0 <= hi:
        t["reason"] = "khoảng tin cậy 95% của độ dốc chứa 0"
    elif abs(slope * 30) < 0.002:
        t["reason"] = "độ dốc theo tháng nhỏ hơn 0,2%"
    else:
        t["applied"] = True
        t["reason"] = "độ dốc khác 0 có ý nghĩa"
    return t


# ---------------------------------------------------------------- bài 2: ước tính cước và tip
def eval_estimator(m, te, n=100_000):
    """Chấm một pyfunc estimator (bản mới hoặc champion cũ) trên tập kiểm tra: MAE cước và MAE tip (thẻ tín dụng)."""
    d = te.sample(min(n, len(te)), random_state=SEED)
    x = d[SERVE_INPUT + ["pickup_dow"]].astype({"trip_distance": "float64", "pu_location_id": "int64", "do_location_id": "int64",
                                              "pickup_hour": "int64", "passenger_count": "int64", "rate_code_id": "int64", "pickup_dow": "int64"})
    out = m.predict(x)
    fare_mae = float(np.mean(np.abs(out["fare_amount"].values - d["fare_amount"].values)))
    c = ((d["payment_type"] == 1) & d["tip_pct"].between(0, 100)).values
    tip_mae = float(np.mean(np.abs(out["tip_pct"].values[c] - d["tip_pct"].values[c]))) if c.any() else float("nan")
    return {"fare_mae": fare_mae, "tip_mae": tip_mae}


def task_fare(con, client, tr_all, te_all=None):
    """tr_all/te_all: DataFrame đã qua prep(). Không có te_all thì chia theo tháng cuối."""
    print("\n=== Bài 2: ước tính cước và tip (có đặc trưng thời gian) ===")
    ok = lambda d: d[(d["fare_amount"].between(3, 200)) & (d["trip_distance"].between(0.1, 60))].copy()  # noqa: E731
    if te_all is None:
        d = ok(tr_all)
        test_mask, how = split_by_time(d)
        tr, te = d[~test_mask], d[test_mask]
    else:
        tr, te = ok(tr_all), ok(te_all)
        how = f"giai đoạn gần nhất: {te['pickup_ts'].min().date()} đến {te['pickup_ts'].max().date()}"
    print(f"  train {len(tr):,}, test {len(te):,} chuyến ({how})")
    mlflow.set_experiment("taxi-fare-tip")
    common = {"n_train": len(tr), "n_test": len(te), "test_split": how}
    REFERENCE.clear()
    REFERENCE.update(reference_stats(tr))

    # --- cước ---
    lin = LinearRegression().fit(tr[["trip_distance"]], tr["fare_amount"])
    m0 = reg_metrics(te["fare_amount"], lin.predict(te[["trip_distance"]]))
    log_run("fare", "baseline_linear_distance", {**common, "features": "trip_distance"}, m0, tags={"role": "baseline"})
    fare_model = hgb().fit(tr[FARE_FEATS], tr["fare_amount"])
    pf = fare_model.predict(te[FARE_FEATS])
    m1 = reg_metrics(te["fare_amount"], pf)
    importance("fare", fare_model, te[FARE_FEATS], te["fare_amount"].values)
    trend = fit_trend(fare_model, tr)
    print(f"  xu hướng giá: {trend['monthly_pct']:+.3f}%/tháng, CI95 độ dốc/ngày [{trend['ci_lo']}, {trend['ci_hi']}], "
          f"áp dụng={trend['applied']} ({trend['reason']})")
    fig, ax = plt.subplots(figsize=(5, 5))
    sub = te.sample(min(5000, len(te)), random_state=SEED)
    ax.scatter(sub["fare_amount"], fare_model.predict(sub[FARE_FEATS]), s=4, alpha=.35, color="#257de0")
    lim = [0, 120]; ax.plot(lim, lim, color="#c0353b", lw=1); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("Cước thực tế (USD)"); ax.set_ylabel("Cước dự đoán (USD)"); ax.set_title("Cước: dự đoán và thực tế"); fig.tight_layout()
    rid_fare = log_run("fare", "gbm_fare_regressor", {**common, "features": ",".join(FARE_FEATS), "max_iter": 300, "learning_rate": 0.1},
                       m1, model=fare_model, example=tr[FARE_FEATS].head(5), tags={"role": "candidate"}, figs={"fare_scatter.png": fig})
    print(f"  cước: baseline MAE ${m0['mae']:.2f} R2 {m0['r2']:.3f} -> GBM MAE ${m1['mae']:.2f} R2 {m1['r2']:.3f}")

    def fare_scorer(mdl):
        return reg_metrics(te["fare_amount"], mdl.predict(te[list(mdl.feature_names_in_)]))["mae"]

    register(client, rid_fare, "model", "taxi-fare-regressor", "mae", task="fare", scorer=fare_scorer)

    ev = te.sample(min(3000, len(te)), random_state=SEED)
    emit("ml_fare_eval", pd.DataFrame({
        "trip_distance": ev["trip_distance"].values, "actual": ev["fare_amount"].values,
        "predicted": fare_model.predict(ev[FARE_FEATS]) * trend_factor(ev["pickup_ts"], trend), "baseline": lin.predict(ev[["trip_distance"]]),
    }), "fare")

    # --- tip % (chỉ thẻ tín dụng: tiền mặt không ghi tip) ---
    ctr = tr[(tr["payment_type"] == 1) & tr["tip_pct"].between(0, 100)]
    cte = te[(te["payment_type"] == 1) & te["tip_pct"].between(0, 100)]
    mean_tip = float(ctr["tip_pct"].mean())
    mt0 = reg_metrics(cte["tip_pct"], np.full(len(cte), mean_tip))
    log_run("tip", "baseline_mean_tip_pct", {**common, "mean_tip_pct": round(mean_tip, 2)}, mt0, tags={"role": "baseline"})
    tip_model = hgb(max_iter=250, learning_rate=0.08, max_leaf_nodes=31).fit(ctr[TIP_FEATS], ctr["tip_pct"])
    pt = tip_model.predict(cte[TIP_FEATS])
    mt1 = reg_metrics(cte["tip_pct"], pt)
    importance("tip", tip_model, cte[TIP_FEATS], cte["tip_pct"].values)
    rid_tip = log_run("tip", "gbm_tip_regressor", {**common, "features": ",".join(TIP_FEATS), "target": "tip_pct (thẻ tín dụng)"},
                      mt1, model=tip_model, example=ctr[TIP_FEATS].head(5), tags={"role": "candidate"})
    print(f"  tip: baseline MAE {mt0['mae']:.2f} điểm %, R2 {mt0['r2']:.3f} -> GBM MAE {mt1['mae']:.2f}, R2 {mt1['r2']:.3f} "
          f"(tip khó đoán: hầu hết khách chọn mức tip mặc định)")

    def tip_scorer(mdl):
        return reg_metrics(cte["tip_pct"], mdl.predict(cte[list(mdl.feature_names_in_)]))["mae"]

    register(client, rid_tip, "model", "taxi-tip-regressor", "mae", task="tip", scorer=tip_scorer)

    # --- mô hình phục vụ: gộp cước + tip + tổng tiền + xu hướng + lịch ngày lễ ---
    extras = float((tr["total_amount"] - tr["fare_amount"] - tr["tip_amount"]).median())
    with tempfile.TemporaryDirectory() as tmp:
        paths = {k: os.path.join(tmp, f) for k, f in (("fare", "fare.joblib"), ("tip", "tip.joblib"), ("meta", "meta.json"),
                                                      ("calendar", "calendar.json"), ("trend", "trend.json"))}
        joblib.dump(fare_model, paths["fare"]); joblib.dump(tip_model, paths["tip"])
        with open(paths["meta"], "w", encoding="utf-8") as f:
            json.dump({"extras": extras, "fare_features": FARE_FEATS, "tip_features": TIP_FEATS}, f)
        with open(paths["calendar"], "w", encoding="utf-8") as f:
            json.dump(CAL.holidays_json(), f)
        with open(paths["trend"], "w", encoding="utf-8") as f:
            json.dump(trend, f)
        ex = tr[SERVE_INPUT].head(5).astype({"trip_distance": "float64", "pu_location_id": "int64", "do_location_id": "int64",
                                             "pickup_hour": "int64", "passenger_count": "int64", "rate_code_id": "int64", "pickup_date": "object"})
        out_ex = pd.DataFrame({"fare_amount": [0.0], "tip_pct": [0.0], "tip_amount": [0.0], "total_amount": [0.0]})
        with mlflow.start_run(run_name="trip_estimator_serving") as run:
            mlflow.set_tags({"task": "serving", "role": "candidate", **EXTRA_TAGS, "trend_applied": str(trend["applied"]).lower()})
            mlflow.log_params({"fare_model_run": rid_fare, "tip_model_run": rid_tip, "extras_median_usd": round(extras, 2),
                               "trend_applied": trend["applied"], "trend_reason": trend["reason"], "trend_ref_date": trend["ref_date"]})
            tm = {"trend_slope_per_day": trend["slope_per_day"], "trend_monthly_pct": trend["monthly_pct"], "trend_n_weeks": trend["n_weeks"]}
            if trend["ci_lo"] is not None:
                tm.update(trend_ci_lo=trend["ci_lo"], trend_ci_hi=trend["ci_hi"])
            mlflow.log_metrics(tm)
            mlflow.log_dict(trend, "trend.json")
            mlflow.log_dict(REFERENCE, "reference_stats.json")
            mlflow.pyfunc.log_model("estimator", python_model=os.path.join(HERE, "estimator.py"), artifacts=paths,
                                    signature=infer_signature(ex, out_ex), input_example=ex.head(2),
                                    pip_requirements=["mlflow==2.17.2", "scikit-learn==1.5.2", "pandas==2.2.3", "numpy<2", "joblib"])
            rid_est = run.info.run_id
            # Kiểm tra thật: nạp lại mô hình phục vụ từ MLflow và chấm trên tập kiểm tra (có áp dụng xu hướng nếu có)
            est = mlflow.pyfunc.load_model(f"runs:/{rid_est}/estimator")
            es = eval_estimator(est, te)
            mlflow.log_metrics({"fare_mae": es["fare_mae"], **({"tip_mae": es["tip_mae"]} if es["tip_mae"] == es["tip_mae"] else {})})
    print(f"  mô hình phục vụ (đã nạp lại từ MLflow): MAE cước ${es['fare_mae']:.2f}, MAE tip {es['tip_mae']:.2f} điểm %")
    RESULTS.append(("serving", "trip_estimator_serving", "fare_mae", es["fare_mae"], rid_est))
    RESULTS.append(("serving", "trip_estimator_serving", "tip_mae", es["tip_mae"], rid_est))
    register(client, rid_est, "estimator", "taxi-trip-estimator", "fare_mae", task="serving", scorer=lambda mdl: eval_estimator(mdl, te))
    trend_row = {**{k: trend[k] for k in ("applied", "slope_per_day", "ci_lo", "ci_hi", "monthly_pct", "ref_date", "n_weeks", "reason")},
                 "run_id": rid_est}
    emit("ml_trend", pd.DataFrame([trend_row]), "serving")
    GOLD_CTX["trend"] = trend


# ---------------------------------------------------------------- Gold: chỉ số giá và ảnh hưởng ngày lễ (dữ liệu thật, toàn bộ Silver lô)
DAILY_SQL = f"""
SELECT pickup_ts::DATE AS d, count(*) AS trips, avg(fare_amount) AS avg_fare,
       quantile_cont(fare_amount / trip_distance, 0.5) FILTER (WHERE trip_distance BETWEEN 1 AND 20 AND coalesce(rate_code_id, 1) NOT IN (2, 3)) AS fpm,
       sum(trip_distance) FILTER (WHERE trip_minutes BETWEEN 1 AND 180 AND trip_distance / (trip_minutes / 60.0) < 80)
         / (sum(trip_minutes) FILTER (WHERE trip_minutes BETWEEN 1 AND 180 AND trip_distance / (trip_minutes / 60.0) < 80) / 60.0) AS speed
FROM read_parquet('{SILVER}', hive_partitioning=true)
GROUP BY 1 ORDER BY 1
"""


def daily_stats(con):
    d = con.execute(DAILY_SQL).df()
    d["d"] = pd.to_datetime(d["d"])
    return d.set_index("d")


def gold_price_index(con, trend=None):
    """Chỉ số giá theo tuần (cước trên dặm trung vị, chuyến 1 đến 20 dặm, bỏ mã giá 2 và 3). Chỉ lấy tuần đủ 7 ngày."""
    q = f"""
    SELECT date_trunc('week', pickup_ts)::DATE AS week_start, count(*) AS trips, avg(fare_amount) AS avg_fare,
           quantile_cont(fare_amount / trip_distance, 0.5) FILTER (WHERE trip_distance BETWEEN 1 AND 20 AND coalesce(rate_code_id, 1) NOT IN (2, 3)) AS fare_per_mile_median,
           count(DISTINCT pickup_ts::DATE) AS n_days
    FROM read_parquet('{SILVER}', hive_partitioning=true) GROUP BY 1 ORDER BY 1"""
    w = con.execute(q).df()
    w = w[w["n_days"] == 7].drop(columns="n_days").reset_index(drop=True)
    w["week_start"] = pd.to_datetime(w["week_start"])
    base = w["fare_per_mile_median"].head(4).mean()
    w["index"] = (w["fare_per_mile_median"] / base * 100).round(2)
    hol = pd.to_datetime([h["date"] for h in CAL.holidays_json()])
    w["has_holiday"] = [int(((hol >= s) & (hol < s + pd.Timedelta(days=7))).any()) for s in w["week_start"]]
    w["trend_fit"] = np.nan
    if trend and trend.get("applied"):
        mid = w["week_start"] + pd.Timedelta(days=3)
        med_t = mid.iloc[len(mid) // 2]
        w["trend_fit"] = (w["index"].median() * (1 + trend["slope_per_day"] * (mid - med_t).dt.days)).round(2)
    return w[["week_start", "trips", "fare_per_mile_median", "avg_fare", "index", "has_holiday", "trend_fit"]]


def gold_holiday_effect(con, daily=None):
    """Mỗi ngày lễ có trong dữ liệu một dòng; 'typical' = trung bình cùng thứ trong ±3 tuần, bỏ các ngày lễ khác."""
    d = daily if daily is not None else daily_stats(con)
    hols = {pd.Timestamp(h["date"]): h["name"] for h in CAL.holidays_json()}
    rows = []
    for day, name in hols.items():
        if day not in d.index:
            continue
        peers = [day + pd.Timedelta(days=7 * k) for k in range(-3, 4) if k != 0]
        peers = [p for p in peers if p in d.index and p not in hols]
        if len(peers) < 3:
            continue
        t, cur = d.loc[peers].mean(), d.loc[day]

        def pct(c):
            return float((cur[c] / t[c] - 1) * 100)

        rows.append({"date": day, "holiday": name, "trips": int(cur["trips"]), "trips_vs_typical_pct": round(pct("trips"), 2),
                     "fare_per_mile_vs_typical_pct": round(pct("fpm"), 2), "avg_fare_vs_typical_pct": round(pct("avg_fare"), 2),
                     "avg_speed_vs_typical_pct": round(pct("speed"), 2), "n_typical_days": len(peers)})
    return pd.DataFrame(rows)


def data_gold(con, trend=None):
    """Các bảng Gold tính thẳng từ Silver lô (số liệu thật, không dùng mẫu): ảnh hưởng ngày lễ và chỉ số giá tuần."""
    emit("ml_holiday_effect", gold_holiday_effect(con, daily_stats(con)), "always")
    emit("ml_price_index", gold_price_index(con, trend), "serving")


# ---------------------------------------------------------------- bài 3: phát hiện chuyến bất thường
ANOM_FEATS = ["log_dist", "log_fare", "log_min", "log_fpm", "log_speed", "log_tolls"]


def anomaly_frame(d: pd.DataFrame) -> pd.DataFrame:
    dist = d["trip_distance"].clip(lower=0.05)
    mins = d["trip_minutes"].clip(lower=0.5)
    f = pd.DataFrame(index=d.index)
    f["log_dist"] = np.log1p(dist)
    f["log_fare"] = np.log1p(d["fare_amount"].clip(lower=0))
    f["log_min"] = np.log1p(mins)
    f["log_fpm"] = np.log1p(d["fare_amount"].clip(lower=0) / dist)
    f["log_speed"] = np.log1p(dist / (mins / 60.0))
    f["log_tolls"] = np.log1p(d["tolls_amount"].clip(lower=0))
    return f


def inject_anomalies(te):
    """Chèn bất thường (nhân cước x8, rút thời gian /8, nhân quãng đường x6) với hạt giống cố định. Trả về (khung dữ liệu, nhãn)."""
    rng = np.random.RandomState(SEED)
    base = te.sample(min(20000, len(te)), random_state=SEED).copy()
    n_inj = max(30, len(base) // 20)
    inj_idx = rng.choice(len(base), n_inj, replace=False)
    kind = np.arange(n_inj) % 3
    b = base.reset_index(drop=True)
    b.loc[inj_idx[kind == 0], "fare_amount"] = b.loc[inj_idx[kind == 0], "fare_amount"] * 8
    b.loc[inj_idx[kind == 1], "trip_minutes"] = (b.loc[inj_idx[kind == 1], "trip_minutes"] / 8).clip(lower=0.5)
    b.loc[inj_idx[kind == 2], "trip_distance"] = b.loc[inj_idx[kind == 2], "trip_distance"] * 6
    label = np.zeros(len(b), dtype=int); label[inj_idx] = 1
    return b, label


def task_anomaly(con, client, tr_all, te_all=None):
    print("\n=== Bài 3: phát hiện chuyến bất thường ===")
    d = tr_all.dropna(subset=["trip_minutes"]).copy()
    if te_all is None:
        test_mask, how = split_by_time(d)
        tr, te = d[~test_mask], d[test_mask]
    else:
        tr, te = d, te_all.dropna(subset=["trip_minutes"]).copy()
        how = f"giai đoạn gần nhất: {te['pickup_ts'].min().date()} đến {te['pickup_ts'].max().date()}"
    if len(tr) > 200_000:
        tr = tr.sample(200_000, random_state=SEED)
    ftr, fte = anomaly_frame(tr), anomaly_frame(te)
    contamination = 0.01
    iso = IsolationForest(n_estimators=200, contamination=contamination, random_state=SEED, n_jobs=-1).fit(ftr)
    score = iso.decision_function(fte)  # thấp = bất thường
    flag = iso.predict(fte) == -1
    print(f"  train {len(ftr):,}, test {len(fte):,} ({how}); gắn cờ {flag.mean() * 100:.2f}% chuyến kiểm tra")

    b, label = inject_anomalies(te)
    fb = anomaly_frame(b)

    def inj_auc(mdl):
        return float(roc_auc_score(label, -mdl.decision_function(fb)))

    auc = inj_auc(iso)
    pred_b = iso.predict(fb) == -1
    recall = float(pred_b[label == 1].mean())
    fpr = float(pred_b[label == 0].mean())
    print(f"  kiểm chứng chèn {int(label.sum())} bất thường: AUC {auc:.3f}, recall {recall * 100:.1f}%, tỉ lệ cờ nhầm {fpr * 100:.2f}%")

    mlflow.set_experiment("taxi-anomaly")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.hist(score, bins=80, color="#257de0"); ax.axvline(0, color="#c0353b", lw=1)
    ax.set_title("Phân bố điểm bất thường (dưới 0 bị gắn cờ)"); ax.set_xlabel("decision_function"); fig.tight_layout()
    rid = log_run("anomaly", "isolation_forest", {"n_estimators": 200, "contamination": contamination, "features": ",".join(ANOM_FEATS),
                                                    "n_train": len(ftr), "n_test": len(fte), "test_split": how},
                  {"flag_rate_pct": float(flag.mean() * 100), "injected_auc": auc, "injected_recall": recall, "injected_false_flag_rate": fpr},
                  model=iso, example=ftr.head(5), tags={"role": "candidate"}, figs={"score_hist.png": fig})
    register(client, rid, "model", "taxi-anomaly-detector", "injected_auc", lower=False, task="anomaly", scorer=inj_auc)

    # Lý do: đặc trưng lệch nhiều nhất so với trung vị (robust z)
    med = ftr.median()
    mad = (ftr - med).abs().median() * 1.4826
    mad = mad.where(mad > 0.05, ftr.std().clip(lower=0.05))  # đặc trưng gần như hằng (vd phí cầu đường = 0 hầu hết) thì dùng độ lệch chuẩn
    z = (fte - med) / mad
    reasons = {"log_dist": ("Quãng đường quá dài", "Quãng đường quá ngắn"), "log_fare": ("Cước quá cao", "Cước quá thấp"),
               "log_min": ("Thời gian quá dài", "Thời gian quá ngắn"), "log_fpm": ("Cước trên dặm quá cao", "Cước trên dặm quá thấp"),
               "log_speed": ("Tốc độ quá cao", "Tốc độ quá thấp"), "log_tolls": ("Phí cầu đường bất thường", "Phí cầu đường bất thường")}
    zv = z.values
    pos = np.abs(zv).argmax(axis=1)
    sgn = zv[np.arange(len(zv)), pos] > 0
    names = list(z.columns)
    reason = [reasons[names[p]][0 if s else 1] for p, s in zip(pos, sgn)]
    res = te.assign(score=score, flagged=flag, reason=reason)
    res["speed_mph"] = (res["trip_distance"] / (res["trip_minutes"].clip(lower=0.5) / 60)).round(1)
    res["fare_per_mile"] = (res["fare_amount"] / res["trip_distance"].clip(lower=0.05)).round(2)
    worst = res[res["flagged"]].nsmallest(300, "score")
    emit("ml_anomalies", worst[["pickup_ts", "pu_location_id", "do_location_id", "trip_distance", "trip_minutes", "fare_amount", "total_amount",
                                "speed_mph", "fare_per_mile", "score", "reason"]].reset_index(drop=True), "anomaly")
    hourly = res.groupby("pickup_hour").agg(rows=("flagged", "size"), flagged=("flagged", "sum")).reset_index()
    hourly["rate_pct"] = (hourly["flagged"] / hourly["rows"] * 100).round(3)
    emit("ml_anomaly_hourly", hourly, "anomaly")
    zone = res.groupby("pu_location_id").agg(rows=("flagged", "size"), flagged=("flagged", "sum")).reset_index()
    zone = zone[zone["rows"] >= 200]
    zone["rate_pct"] = (zone["flagged"] / zone["rows"] * 100).round(3)
    emit("ml_anomaly_zone", zone.sort_values("rate_pct", ascending=False).head(30).reset_index(drop=True), "anomaly")
    rc = res[res["flagged"]]["reason"].value_counts().rename_axis("reason").reset_index(name="flagged")
    emit("ml_anomaly_reason", rc, "anomaly")


# ---------------------------------------------------------------- chạy độc lập
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="all", choices=["all", "forecast", "fare", "anomaly"])
    ap.add_argument("--sample", type=int, default=1_000_000, help="số chuyến lấy mẫu cho bài 2 và 3")
    ap.add_argument("--include-live", action="store_true", help="thêm Silver live (dữ liệu phát lại mô phỏng) vào mẫu huấn luyện")
    a = ap.parse_args()

    mlflow.set_tracking_uri(TRACKING)
    client = MlflowClient()
    con = connect()
    t0 = time.time()
    print(f"MLflow: {TRACKING} | Lake: {LAKE}")
    if a.task in ("all", "forecast"):
        task_forecast(con, client)
    if a.task in ("all", "fare", "anomaly"):
        smp, _ = load_trips(con, a.sample, a.include_live)
        if a.task in ("all", "fare"):
            task_fare(con, client, smp)
            data_gold(con, GOLD_CTX.get("trend"))
        if a.task in ("all", "anomaly"):
            task_anomaly(con, client, smp)

    retrain_id = "manual-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    flush = {t for t, dcs in DECISIONS.items() if dcs == "promoted"}
    write_outputs(con, retrain_id, DECISIONS, flush)
    if a.task == "all":
        import mlstate
        mlstate.put_json("last_run.json", mlstate.snapshot(client, source_state(con, a.include_live), "train.py độc lập"))
    print(f"\nXONG sau {time.time() - t0:.0f} giây. Giao diện MLflow: http://localhost:5050")


if __name__ == "__main__":
    main()
