"""Luồng tự huấn luyện lại (champion/challenger) cho 4 mô hình + mô hình phục vụ taxi-trip-estimator.

Các bước: khóa chạy -> phát hiện dữ liệu mới -> cửa sổ so sánh (holdout 14 ngày cuối) -> huấn luyện challenger -> chấm champion
trên CÙNG holdout -> quyết định thăng hạng -> giám sát drift (PSI) -> checkpoint -> làm mới Gold -> nhả khóa.

Chạy:  python retrain.py [--force] [--include-live | --no-live] [--min-gain 0.005] [--sample 1000000] [--holdout-days 14]
Mã thoát: 0 (ok, partial, skipped), 1 (failed).
"""
import argparse
import os
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

import mlflow
import numpy as np
import pandas as pd
from mlflow import MlflowClient

import mlstate as S
import train as T

NAMES = {"forecast": "taxi-demand-forecaster", "fare": "taxi-fare-regressor", "tip": "taxi-tip-regressor",
         "anomaly": "taxi-anomaly-detector", "serving": "taxi-trip-estimator"}
LOG_COLS = ["retrain_id", "started_at", "finished_at", "status", "trigger", "data_until", "new_rows",
            "decision_forecast", "decision_fare", "decision_tip", "decision_anomaly", "decision_estimator",
            "champion_version_forecast", "champion_version_fare", "champion_version_tip", "champion_version_anomaly", "champion_version_estimator",
            "note"]
KEEP_CHECKPOINTS = 26
MIN_HOLDOUT_TRIPS = 20_000


def ts(dt=None):
    return (dt or S.now_utc()).replace(tzinfo=None)


def append_log(con, row):
    """Thêm một dòng vào Gold ml_retrain_log (giữ nguyên lịch sử)."""
    new = pd.DataFrame([{c: row.get(c) for c in LOG_COLS}])
    for c in ("started_at", "finished_at"):
        new[c] = pd.to_datetime(new[c])
    for c in LOG_COLS:
        if c.startswith("champion_version_"):
            new[c] = pd.to_numeric(new[c]).astype("Int64")
    old = T.read_gold(con, "ml_retrain_log")
    if old is not None:
        for c in LOG_COLS:
            if c not in old:
                old[c] = None
        new = pd.concat([old[LOG_COLS], new], ignore_index=True)
    T.write_gold(con, new, "ml_retrain_log")


def champion_info(client, name):
    try:
        return client.get_model_version_by_alias(name, "champion")
    except Exception:
        return None


def score_champion(task, name):
    """Nạp champion hiện tại và chấm trên cùng holdout bằng scorer của challenger. Trả về (giá trị hoặc dict, ghi chú lỗi)."""
    cand = next(c for c in T.CANDS if c["task"] == task)
    try:
        uri = f"models:/{name}@champion"
        model = mlflow.pyfunc.load_model(uri) if task == "serving" else mlflow.sklearn.load_model(uri)
        return cand["scorer"](model), None
    except Exception as e:  # noqa: BLE001
        return None, f"không chấm được champion {name}: {type(e).__name__}: {str(e)[:200]}"


def decide(client, task, min_gain, today):
    """Quyết định thăng hạng cho một task. Trả về (decision, champion_version_sau, dòng log)."""
    cand = next((c for c in T.CANDS if c["task"] == task), None)
    name = NAMES[task]
    if cand is None:
        return "error", None, f"{name}: không có ứng viên"
    run_metrics = client.get_run(cand["run_id"]).data.metrics
    forced = min_gain <= -1  # chế độ ÉP (chỉ để kiểm thử đường thăng hạng): challenger luôn thắng
    champ = champion_info(client, name)
    ver = cand["version"]
    if champ is None:
        client.set_registered_model_alias(name, "champion", str(ver))
        client.set_tag(cand["run_id"], "decision", "initial")
        return "initial", ver, f"{name}: chưa có champion, v{ver} lên luôn"
    if int(champ.version) == ver:
        return "kept_champion", ver, f"{name}: ứng viên trùng champion"
    cval, err = score_champion(task, name)
    if err:
        client.set_tag(cand["run_id"], "decision", "champion_unscorable")
        return "kept_champion", int(champ.version), err + " -> giữ champion"
    if task == "serving":
        new_f, new_t = run_metrics["fare_mae"], run_metrics.get("tip_mae", float("nan"))
        gain = (cval["fare_mae"] - new_f) / cval["fare_mae"]
        tip_ok = (new_t != new_t) or (cval["tip_mae"] != cval["tip_mae"]) or new_t <= cval["tip_mae"] * 1.02
        win = (gain >= min_gain and tip_ok) or forced
        detail = (f"fare_mae mới {new_f:.3f} so với champion {cval['fare_mae']:.3f} (cải thiện {gain * 100:+.2f}%); "
                  f"tip_mae mới {new_t:.3f} so với {cval['tip_mae']:.3f} ({'không tệ quá 2%' if tip_ok else 'TỆ HƠN QUÁ 2%'})"
                  f"{', CHẾ ĐỘ ÉP' if forced else ''}")
        client.log_metric(cand["run_id"], "champion_fare_mae", cval["fare_mae"])
    else:
        new = run_metrics[cand["metric"]]
        gain = (cval - new) / cval if cand["lower"] else (new - cval) / cval
        win = gain >= min_gain or forced
        detail = f"{cand['metric']} mới {new:.4f} so với champion {cval:.4f} (cải thiện {gain * 100:+.2f}%, ngưỡng {min_gain * 100:.2f}%{', CHẾ ĐỘ ÉP' if forced else ''})"
        client.log_metric(cand["run_id"], f"champion_{cand['metric']}", float(cval))
    if win:
        client.set_registered_model_alias(name, "previous", str(champ.version))
        client.set_registered_model_alias(name, "champion", str(ver))
        client.set_tag(cand["run_id"], "decision", "promoted")
        return "promoted", ver, f"{name}: THĂNG HẠNG v{ver} (champion cũ v{champ.version} -> previous). {detail}"
    client.set_registered_model_alias(name, f"rejected-{today}", str(ver))
    client.set_tag(cand["run_id"], "decision", "rejected")
    return "rejected", int(champ.version), f"{name}: TỪ CHỐI v{ver} (gắn alias rejected-{today}), giữ champion v{champ.version}. {detail}"


def drift_table(con, client, tr_df, te_df, retrain_id, prior_champ):
    """PSI của 4 đặc trưng: mẫu train mới so với mẫu train của champion cũ (artifact reference_stats.json); không có thì train so với holdout."""
    ref, base = None, "train_vs_holdout"
    if prior_champ is not None:
        try:
            p = mlflow.artifacts.download_artifacts(run_id=prior_champ.run_id, artifact_path="reference_stats.json")
            import json
            ref = json.load(open(p, encoding="utf-8"))
            base = "champion_reference"
        except Exception:
            ref = None
    cur = tr_df
    if ref is None:
        ref, cur = T.reference_stats(tr_df), te_df
    rows = []
    for f in T.DRIFT_FEATS:
        v = T.psi(ref[f], cur[f].values)
        rows.append({"retrain_id": retrain_id, "computed_at": ts(), "feature": f, "psi": round(v, 4),
                     "level": "ổn định" if v < 0.1 else ("theo dõi" if v < 0.25 else "cảnh báo"), "baseline": base})
    df = pd.DataFrame(rows)
    old = T.read_gold(con, "ml_drift")
    T.write_gold(con, pd.concat([old[df.columns], df], ignore_index=True) if old is not None else df, "ml_drift")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="chạy dù chưa có dữ liệu mới")
    ap.add_argument("--include-live", dest="include_live", action="store_true", default=True)
    ap.add_argument("--no-live", dest="include_live", action="store_false", help="không dùng Silver live (phát lại mô phỏng)")
    ap.add_argument("--min-gain", type=float, default=float(os.environ.get("MIN_GAIN", "0.005")), help="mức cải thiện tương đối tối thiểu để thăng hạng")
    ap.add_argument("--sample", type=int, default=1_000_000)
    ap.add_argument("--holdout-days", type=int, default=14)
    ap.add_argument("--trigger", default=os.environ.get("RETRAIN_TRIGGER", "manual"))
    a = ap.parse_args()

    started = S.now_utc()
    retrain_id = "rt-" + started.strftime("%Y%m%d%H%M%S")
    mlflow.set_tracking_uri(T.TRACKING)
    client = MlflowClient()
    con = T.connect()
    row = {"retrain_id": retrain_id, "started_at": ts(started), "trigger": a.trigger, "status": "failed", "note": ""}
    print(f"=== {retrain_id} | trigger={a.trigger} | include_live={a.include_live} | min_gain={a.min_gain} ===")
    if not S.acquire_lock(retrain_id):
        return 0
    notes = []
    try:
        cur = T.source_state(con, a.include_live)
        last = S.get_json("last_run.json")
        new_rows = cur["rows"] - (last["rows_used"] if last else 0)
        has_new = last is None or new_rows > 0 or cur["max_ts"] > last["trained_until"]
        row.update(data_until=cur["max_ts"], new_rows=int(new_rows))
        print(f"Dữ liệu: {cur['rows']:,} dòng, mới nhất {cur['max_ts']} (include_live={cur['include_live']}); "
              f"lần trước: {('%s dòng, đến %s' % (format(last['rows_used'], ','), last['trained_until'])) if last else 'chưa có'}; dòng mới: {new_rows:,}")
        if not has_new and not a.force:
            print("BỎ QUA: chưa có dữ liệu mới")
            row.update(status="skipped", note="BỎ QUA: chưa có dữ liệu mới", finished_at=ts())
            for t in ("forecast", "fare", "tip", "anomaly", "estimator"):
                row[f"decision_{t}"] = "skipped"
            for t, k in (("forecast", "taxi-demand-forecaster"), ("fare", "taxi-fare-regressor"), ("tip", "taxi-tip-regressor"),
                         ("anomaly", "taxi-anomaly-detector"), ("estimator", "taxi-trip-estimator")):
                row[f"champion_version_{t}"] = (last or {}).get("champions", {}).get(k)
            append_log(con, row)
            return 0

        # ---- cửa sổ so sánh ----
        max_ts = pd.Timestamp(cur["max_ts"])
        days = a.holdout_days
        cutoff = max_ts - pd.Timedelta(days=days)
        n_hold = con.execute(f"SELECT count(*) FROM ({T.source_sql(con, a.include_live)}) WHERE pickup_ts >= TIMESTAMP '{cutoff}'").fetchone()[0]
        if n_hold < MIN_HOLDOUT_TRIPS:
            days = max(28, days)
            cutoff = max_ts - pd.Timedelta(days=days)
            notes.append(f"holdout 14 ngày chỉ có {n_hold:,} chuyến (dưới {MIN_HOLDOUT_TRIPS:,}) nên mở rộng thành {days} ngày")
            print("  " + notes[-1])
        cutoff_s = cutoff.strftime("%Y-%m-%d %H:%M:%S")
        print(f"Cutoff {cutoff_s}: train = dữ liệu trước cutoff, holdout = {days} ngày cuối (cùng tập cho champion và challenger)")

        # ---- challenger ----
        T.PROMOTE = False
        T.REFIT_FINAL = False  # challenger chỉ học dữ liệu trước cutoff, để chấm trên holdout không bị rò rỉ
        T.EXTRA_TAGS.update({"trigger": a.trigger, "data_until": cur["max_ts"], "rows_used": str(cur["rows"]), "retrain_id": retrain_id,
                             "include_live": str(cur["include_live"]).lower()})
        errors = {}
        prior_champ = champion_info(client, NAMES["serving"])
        try:
            T.task_forecast(con, client, test_days=days)
            if cur["include_live"]:
                notes.append("dự báo số chuyến chỉ dùng Silver lô (live là phát lại mô phỏng, không phản ánh nhu cầu thật)")
        except Exception as e:  # noqa: BLE001
            errors["forecast"] = e
            traceback.print_exc()
        tr_df = te_df = None
        try:
            tr_df, _ = T.load_trips(con, a.sample, a.include_live, end=cutoff_s)
            te_df, _ = T.load_trips(con, 200_000, a.include_live, start=cutoff_s)
        except Exception as e:  # noqa: BLE001
            errors["fare"] = errors["tip"] = errors["serving"] = errors["anomaly"] = e
            traceback.print_exc()
        if tr_df is not None:
            try:
                T.task_fare(con, client, tr_df, te_df)
            except Exception as e:  # noqa: BLE001
                errors["fare"] = errors["tip"] = errors["serving"] = e
                traceback.print_exc()
            try:
                T.task_anomaly(con, client, tr_df, te_df)
            except Exception as e:  # noqa: BLE001
                errors["anomaly"] = e
                traceback.print_exc()

        # ---- chấm champion và quyết định ----
        today = started.strftime("%Y%m%d")
        decisions, versions, details = {}, {}, {}
        for task in ("forecast", "fare", "tip", "anomaly", "serving"):
            if task in errors:
                decisions[task], versions[task], details[task] = "error", (champion_info(client, NAMES[task]) or type("v", (), {"version": None})).version, \
                    f"{NAMES[task]}: lỗi huấn luyện: {type(errors[task]).__name__}: {str(errors[task])[:200]}"
            else:
                try:
                    decisions[task], versions[task], details[task] = decide(client, task, a.min_gain, today)
                except Exception as e:  # noqa: BLE001
                    traceback.print_exc()
                    errors[task] = e
                    decisions[task], versions[task], details[task] = "error", None, f"{NAMES[task]}: lỗi khi quyết định: {e}"
            print(f"  [{decisions[task].upper()}] {details[task]}")

        # ---- drift ----
        if tr_df is not None:
            try:
                d = drift_table(con, client, tr_df, te_df, retrain_id, prior_champ)
                print("PSI: " + ", ".join(f"{r.feature}={r.psi} ({r.level})" for r in d.itertuples()))
                if (d["level"] == "cảnh báo").any():
                    notes.append("DRIFT cảnh báo: " + ", ".join(d[d["level"] == "cảnh báo"]["feature"]))
            except Exception as e:  # noqa: BLE001
                notes.append(f"không tính được drift: {e}")

        # ---- Gold (từ champion mới) ----
        try:
            if "fare" not in errors:
                T.data_gold(con, T.GOLD_CTX.get("trend"))
            flush = {t for t, d_ in decisions.items() if d_ in ("promoted", "initial")}
            T.write_outputs(con, retrain_id, decisions, flush)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            notes.append(f"lỗi khi ghi Gold: {e}")

        # ---- checkpoint ----
        status = "ok" if not errors else ("failed" if len(errors) >= 4 else "partial")
        champs = S.champions(client)
        ckpt = {"retrain_id": retrain_id, "finished_at": S.now_utc().isoformat(), "status": status, "trigger": a.trigger, "data_until": cur["max_ts"],
                "rows_used": cur["rows"], "include_live": cur["include_live"], "new_rows": int(new_rows), "cutoff": cutoff_s, "holdout_days": days,
                "min_gain": a.min_gain, "decisions": decisions, "details": details, "champions": champs,
                "runs": {c["name"]: {"version": c["version"], "run_id": c["run_id"]} for c in T.CANDS},
                "git_commit": os.environ.get("GIT_COMMIT", ""), "notes": notes}
        S.put_json(f"checkpoints/{started.strftime('%Y%m%d%H%M%S')}.json", ckpt)
        if status != "failed":
            S.put_json("last_run.json", S.snapshot(client, cur, f"{retrain_id} ({status})"))
        old_ck = [k for k in S.list_keys("checkpoints/") if k.endswith(".json")]
        for k in old_ck[:-KEEP_CHECKPOINTS]:
            S.delete(k)

        row.update(status=status, finished_at=ts(), decision_forecast=decisions["forecast"], decision_fare=decisions["fare"],
                   decision_tip=decisions["tip"], decision_anomaly=decisions["anomaly"], decision_estimator=decisions["serving"],
                   champion_version_forecast=champs.get("taxi-demand-forecaster"), champion_version_fare=champs.get("taxi-fare-regressor"),
                   champion_version_tip=champs.get("taxi-tip-regressor"), champion_version_anomaly=champs.get("taxi-anomaly-detector"),
                   champion_version_estimator=champs.get("taxi-trip-estimator"), note="; ".join(notes + [f"lỗi {k}: {type(v).__name__}" for k, v in errors.items()]))
        append_log(con, row)
        print(f"\nXONG {retrain_id}: {status}. Quyết định: " + ", ".join(f"{k}={v}" for k, v in decisions.items()) + f" | {time.time() - started.timestamp():.0f} giây")
        return 1 if status == "failed" else 0
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        row.update(status="failed", finished_at=ts(), note=f"lỗi: {type(e).__name__}: {str(e)[:300]}")
        try:
            append_log(con, row)
        except Exception:  # noqa: BLE001
            pass
        return 1
    finally:
        S.release_lock()


if __name__ == "__main__":
    sys.exit(main())
