"""Mô hình phục vụ: ước tính cước + tip + tổng tiền cho một chuyến vào một NGÀY cụ thể (gộp 2 mô hình con + hệ số xu hướng).
File này được MLflow lưu nguyên văn cùng mô hình ("models from code"), nên phải tự đủ, không import file khác của dự án.
Lịch ngày lễ đọc từ artifact calendar.json; xu hướng đọc từ trend.json; danh sách đặc trưng đọc từ meta.json."""
import json

import joblib
import numpy as np
import pandas as pd
from mlflow.models import set_model
from mlflow.pyfunc import PythonModel

INPUT_COLS = ["trip_distance", "pu_location_id", "do_location_id", "pickup_hour", "passenger_count", "rate_code_id", "pickup_date"]


def cal_features(dates, holidays):
    """Bản sao công thức của ml/calendar_features.py (phải giữ khớp; có test đối chiếu)."""
    h_days = np.array(sorted(np.datetime64(h["date"], "D") for h in holidays))
    h_code = {np.datetime64(h["date"], "D"): int(h["code"]) for h in holidays}
    d = pd.DatetimeIndex(pd.to_datetime(pd.Series(dates).values)).normalize()
    dd = d.values.astype("datetime64[D]")
    i_next = np.searchsorted(h_days, dd, side="left")
    i_prev = np.searchsorted(h_days, dd, side="right") - 1
    big = np.timedelta64(99, "D")
    nxt = np.where(i_next < len(h_days), h_days[np.minimum(i_next, len(h_days) - 1)] - dd, big)
    prv = np.where(i_prev >= 0, dd - h_days[np.maximum(i_prev, 0)], big)
    nxt, prv = nxt.astype("timedelta64[D]").astype(int), prv.astype("timedelta64[D]").astype(int)
    j_next = np.searchsorted(h_days, dd, side="right")
    j_prev = np.searchsorted(h_days, dd, side="left") - 1
    gap_next = np.where(j_next < len(h_days), (h_days[np.minimum(j_next, len(h_days) - 1)] - dd).astype("timedelta64[D]").astype(int), 99)
    gap_prev = np.where(j_prev >= 0, (dd - h_days[np.maximum(j_prev, 0)]).astype("timedelta64[D]").astype(int), 99)
    doy = d.dayofyear.values
    return pd.DataFrame({
        "month": d.month.values,
        "doy_sin": np.sin(2 * np.pi * doy / 366.0),
        "doy_cos": np.cos(2 * np.pi * doy / 366.0),
        "is_weekend": (d.dayofweek.values >= 5).astype(int),
        "is_holiday": (nxt == 0).astype(int),
        "holiday_code": [h_code.get(x, 0) for x in dd],
        "days_to_next_holiday": np.clip(nxt, 0, 7),
        "days_since_prev_holiday": np.clip(prv, 0, 7),
        "is_holiday_eve": (gap_next == 1).astype(int),
        "is_holiday_after": (gap_prev == 1).astype(int),
        "is_holiday_week": ((nxt <= 3) | (prv <= 3)).astype(int),
    })


class TripEstimator(PythonModel):
    def load_context(self, context):
        self.fare = joblib.load(context.artifacts["fare"])
        self.tip = joblib.load(context.artifacts["tip"])
        with open(context.artifacts["meta"], encoding="utf-8") as f:
            meta = json.load(f)
        self.extras = float(meta["extras"])
        self.fare_features, self.tip_features = meta["fare_features"], meta["tip_features"]
        with open(context.artifacts["calendar"], encoding="utf-8") as f:
            self.holidays = json.load(f)
        with open(context.artifacts["trend"], encoding="utf-8") as f:
            self.trend = json.load(f)

    def _trend_factor(self, dates):
        if not self.trend.get("applied"):
            return np.ones(len(dates))
        days = (pd.to_datetime(pd.Series(dates).values) - pd.Timestamp(self.trend["ref_date"])).days.values
        return np.clip(1.0 + float(self.trend["slope_per_day"]) * days, 0.85, 1.15)

    def predict(self, context, model_input, params=None):
        df = pd.DataFrame(model_input)[INPUT_COLS].copy()
        dates = pd.to_datetime(df["pickup_date"].astype(str))
        x = df.drop(columns=["pickup_date"]).reset_index(drop=True)
        x["pickup_dow"] = ((dates.dt.dayofweek.values + 1) % 7) + 1  # 1 = Chủ nhật ... 7 = Thứ bảy (như Silver)
        x = pd.concat([x, cal_features(dates, self.holidays)], axis=1)
        fare = np.clip(self.fare.predict(x[self.fare_features]) * self._trend_factor(dates), 3.0, None)
        xt = x.copy()
        xt["fare_amount"] = fare
        tip_pct = np.clip(self.tip.predict(xt[self.tip_features]), 0.0, 40.0)
        tip = fare * tip_pct / 100.0
        return pd.DataFrame({
            "fare_amount": fare.round(2),
            "tip_pct": tip_pct.round(2),
            "tip_amount": tip.round(2),
            "total_amount": (fare + tip + self.extras).round(2),
        })


set_model(TripEstimator())
