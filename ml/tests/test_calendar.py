import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import calendar_features as C  # noqa: E402


class TestCalendar(unittest.TestCase):
    def test_christmas_2024(self):
        r = C.calendar_row("2024-12-25")
        self.assertEqual(r["is_holiday"], 1)
        self.assertEqual(r["holiday_code"], C.CODES["Christmas Day"])

    def test_thanksgiving_2024(self):
        self.assertEqual(C.holiday_name("2024-11-28"), "Thanksgiving")

    def test_july4_2024(self):
        self.assertEqual(C.calendar_row("2024-07-04")["is_holiday"], 1)

    def test_christmas_eve_flag(self):
        r = C.calendar_row("2024-12-24")
        self.assertEqual(r["is_holiday_eve"], 1)
        self.assertEqual(r["is_holiday"], 1)  # 24/12 cũng là Christmas Eve

    def test_lunar_new_year_2024(self):
        self.assertEqual(C.holiday_name("2024-02-10"), "Lunar New Year")

    def test_labor_day_2024(self):
        self.assertEqual(C.holiday_name("2024-09-02"), "Labor Day")

    def test_plain_day_has_no_flags(self):
        r = C.calendar_row("2024-03-13")  # thứ Tư giữa tháng 3
        for k in ("is_holiday", "holiday_code", "is_holiday_eve", "is_holiday_after", "is_holiday_week", "is_weekend"):
            self.assertEqual(r[k], 0, k)

    def test_observed_when_weekend(self):
        # 4/7/2026 là thứ Bảy: giữ ngày thật và thêm nghỉ bù thứ Sáu 3/7
        self.assertEqual(C.holiday_name("2026-07-04"), "Independence Day")
        self.assertEqual(C.holiday_name("2026-07-03"), "Independence Day (observed)")
        # 25/12/2022 không nằm trong bảng; 1/1/2028 là thứ Bảy -> nghỉ bù thứ Sáu 31/12/2027 (trùng New Year's Eve: lễ liên bang ưu tiên)
        self.assertEqual(C.holiday_name("2027-12-31"), "New Year's Day (observed)")

    def test_floating_rules(self):
        self.assertEqual(C.nth_weekday(2024, 1, 0, 3), dt.date(2024, 1, 15))   # MLK 2024
        self.assertEqual(C.last_weekday(2024, 5, 0), dt.date(2024, 5, 27))     # Memorial Day 2024
        self.assertEqual(C.nth_weekday(2025, 11, 3, 4), dt.date(2025, 11, 27))  # Thanksgiving 2025

    def test_distance_features(self):
        r = C.calendar_row("2024-12-23")  # 2 ngày trước Christmas Eve? (24/12 là lễ, cách 1 ngày)
        self.assertEqual(r["days_to_next_holiday"], 1)
        self.assertEqual(r["is_holiday_eve"], 1)
        r = C.calendar_row("2024-12-26")
        self.assertEqual(r["days_since_prev_holiday"], 1)
        self.assertEqual(r["is_holiday_after"], 1)

    def test_row_matches_frame(self):
        f = C.calendar_frame(["2024-11-28", "2024-12-25"])
        self.assertEqual(int(f.iloc[0]["holiday_code"]), C.CODES["Thanksgiving"])
        self.assertEqual(C.calendar_row("2024-12-25")["month"], 12)


if __name__ == "__main__":
    unittest.main()


class TestEstimatorCalendar(unittest.TestCase):
    def test_estimator_matches_calendar_module(self):
        import estimator as E
        import pandas as pd
        dates = pd.date_range("2024-01-01", "2026-12-31", freq="D")
        a = C.calendar_frame(dates)
        b = E.cal_features(dates, C.holidays_json())
        pd.testing.assert_frame_equal(a.reset_index(drop=True), b[C.CAL_COLS].reset_index(drop=True))
