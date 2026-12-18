"""Lịch ngày lễ tự viết (không phụ thuộc gói ngoài) cho 2024 đến 2030 và các đặc trưng thời gian.

holiday_table(years)  -> danh sách (ngày, tên, mã số): lễ liên bang Mỹ, Christmas Eve, New Year's Eve, Tết Nguyên đán.
                         Lễ cố định rơi vào cuối tuần: giữ ngày thật VÀ thêm ngày nghỉ bù (observed) theo quy định liên bang.
calendar_row(date)    -> dict đặc trưng của một ngày.
calendar_frame(dates) -> DataFrame đặc trưng cho nhiều ngày (vector hóa, cùng công thức với calendar_row).
holidays_json(...)    -> dữ liệu lưu thành artifact calendar.json để estimator.py (tự đủ) đọc lại.
"""
import datetime as dt

import numpy as np
import pandas as pd

CAL_COLS = ["month", "doy_sin", "doy_cos", "is_weekend", "is_holiday", "holiday_code", "days_to_next_holiday",
            "days_since_prev_holiday", "is_holiday_eve", "is_holiday_after", "is_holiday_week"]

# Mã số cho từng ngày lễ (0 = không phải ngày lễ)
CODES = {"New Year's Day": 1, "Martin Luther King Jr. Day": 2, "Presidents Day": 3, "Memorial Day": 4, "Juneteenth": 5,
         "Independence Day": 6, "Labor Day": 7, "Columbus Day": 8, "Veterans Day": 9, "Thanksgiving": 10, "Christmas Day": 11,
         "Christmas Eve": 12, "New Year's Eve": 13, "Lunar New Year": 14}

# Tết Nguyên đán (âm lịch không tính bằng công thức đơn giản, nên ghi sẵn)
LUNAR_NEW_YEAR = {2024: "2024-02-10", 2025: "2025-01-29", 2026: "2026-02-17", 2027: "2027-02-06",
                  2028: "2028-01-26", 2029: "2029-02-13", 2030: "2030-02-03"}


def nth_weekday(year, month, weekday, n):
    """Ngày thứ n (1, 2, ...) của một thứ (0 = Thứ Hai ... 6 = Chủ nhật) trong tháng."""
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def last_weekday(year, month, weekday):
    d = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def holiday_table(years=range(2024, 2031)):
    """[(date, name, code)] đã sắp theo ngày. Một ngày chỉ có một dòng (lễ liên bang ưu tiên hơn ngày khác)."""
    rows = {}

    def add(d, name, observed=False):
        label = name + (" (observed)" if observed else "")
        rows.setdefault(d, (label, CODES[name]))

    for y in years:
        fixed = [(dt.date(y, 1, 1), "New Year's Day"), (dt.date(y, 6, 19), "Juneteenth"), (dt.date(y, 7, 4), "Independence Day"),
                 (dt.date(y, 11, 11), "Veterans Day"), (dt.date(y, 12, 25), "Christmas Day")]
        floating = [(nth_weekday(y, 1, 0, 3), "Martin Luther King Jr. Day"), (nth_weekday(y, 2, 0, 3), "Presidents Day"),
                    (last_weekday(y, 5, 0), "Memorial Day"), (nth_weekday(y, 9, 0, 1), "Labor Day"),
                    (nth_weekday(y, 10, 0, 2), "Columbus Day"), (nth_weekday(y, 11, 3, 4), "Thanksgiving")]
        for d, name in fixed + floating:
            add(d, name)
        for d, name in fixed:  # ngày nghỉ bù: thứ Bảy nghỉ bù thứ Sáu, Chủ nhật nghỉ bù thứ Hai
            if d.weekday() == 5:
                add(d - dt.timedelta(days=1), name, observed=True)
            elif d.weekday() == 6:
                add(d + dt.timedelta(days=1), name, observed=True)
    for y in years:
        add(dt.date(y, 12, 24), "Christmas Eve")
        add(dt.date(y, 12, 31), "New Year's Eve")
        if y in LUNAR_NEW_YEAR:
            add(dt.date.fromisoformat(LUNAR_NEW_YEAR[y]), "Lunar New Year")
    return [(d, n, c) for d, (n, c) in sorted(rows.items())]


def holidays_json(years=range(2024, 2031)):
    return [{"date": d.isoformat(), "name": n, "code": c} for d, n, c in holiday_table(years)]


def calendar_frame(dates, holidays=None) -> pd.DataFrame:
    """Đặc trưng thời gian cho một dãy ngày. holidays: danh sách {date, name, code} (mặc định sinh từ holiday_table)."""
    holidays = holidays or holidays_json()
    h_days = np.array(sorted(np.datetime64(h["date"], "D") for h in holidays))
    h_code = {np.datetime64(h["date"], "D"): int(h["code"]) for h in holidays}
    d = pd.DatetimeIndex(pd.to_datetime(pd.Series(dates).values)).normalize()
    dd = d.values.astype("datetime64[D]")
    i_next = np.searchsorted(h_days, dd, side="left")                      # ngày lễ đầu tiên >= ngày này
    i_prev = np.searchsorted(h_days, dd, side="right") - 1                  # ngày lễ cuối cùng <= ngày này
    big = np.timedelta64(99, "D")
    nxt = np.where(i_next < len(h_days), h_days[np.minimum(i_next, len(h_days) - 1)] - dd, big)
    prv = np.where(i_prev >= 0, dd - h_days[np.maximum(i_prev, 0)], big)
    nxt, prv = nxt.astype("timedelta64[D]").astype(int), prv.astype("timedelta64[D]").astype(int)
    # Hôm trước / hôm sau lễ: tính theo ngày lễ KẾ TIẾP / TRƯỚC ĐÓ nghiêm ngặt (24/12 vừa là lễ vừa là hôm trước 25/12)
    j_next = np.searchsorted(h_days, dd, side="right")
    j_prev = np.searchsorted(h_days, dd, side="left") - 1
    gap_next = np.where(j_next < len(h_days), (h_days[np.minimum(j_next, len(h_days) - 1)] - dd).astype("timedelta64[D]").astype(int), 99)
    gap_prev = np.where(j_prev >= 0, (dd - h_days[np.maximum(j_prev, 0)]).astype("timedelta64[D]").astype(int), 99)
    is_h = (nxt == 0)
    doy = d.dayofyear.values
    out = pd.DataFrame({
        "month": d.month.values,
        "doy_sin": np.sin(2 * np.pi * doy / 366.0),
        "doy_cos": np.cos(2 * np.pi * doy / 366.0),
        "is_weekend": (d.dayofweek.values >= 5).astype(int),
        "is_holiday": is_h.astype(int),
        "holiday_code": [h_code.get(x, 0) for x in dd],
        "days_to_next_holiday": np.clip(nxt, 0, 7),
        "days_since_prev_holiday": np.clip(prv, 0, 7),
        "is_holiday_eve": (gap_next == 1).astype(int),
        "is_holiday_after": (gap_prev == 1).astype(int),
        "is_holiday_week": ((nxt <= 3) | (prv <= 3)).astype(int),
    })
    return out[CAL_COLS]


def calendar_row(date, holidays=None) -> dict:
    row = calendar_frame([pd.Timestamp(date)], holidays).iloc[0]
    return {k: (float(v) if k in ("doy_sin", "doy_cos") else int(v)) for k, v in row.items()}


def holiday_name(date, holidays=None):
    """Tên ngày lễ của một ngày, hoặc None."""
    iso = pd.Timestamp(date).strftime("%Y-%m-%d")
    for h in (holidays or holidays_json()):
        if h["date"] == iso:
            return h["name"]
    return None
