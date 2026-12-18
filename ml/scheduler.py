"""Lịch huấn luyện lại hàng tuần (không dùng thư viện lập lịch ngoài).

Vòng lặp mỗi 60 giây: ghi nhịp tim vào ml_state/scheduler_heartbeat.json; đến lần chạy kế tiếp (mặc định Chủ nhật 02:00 giờ Việt Nam)
hoặc khi đã quá RETRAIN_CATCHUP_DAYS ngày kể từ lần chạy cuối (bù lịch: máy Mac ngủ làm container tạm dừng) thì gọi retrain.py.
  --dry-run  chỉ in lần chạy kế tiếp và lý do        --once  kiểm tra đến hạn thì chạy rồi thoát
Biến: TZ, RETRAIN_WEEKDAY (0 = Thứ Hai ... 6 = Chủ nhật), RETRAIN_HOUR, RETRAIN_CATCHUP_DAYS."""
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import mlstate as S

TZN = os.environ.get("TZ", "Asia/Ho_Chi_Minh")
TZ = ZoneInfo(TZN)
WEEKDAY = int(os.environ.get("RETRAIN_WEEKDAY", "6"))
HOUR = int(os.environ.get("RETRAIN_HOUR", "2"))
CATCHUP_DAYS = float(os.environ.get("RETRAIN_CATCHUP_DAYS", "7"))
MIN_RETRY_HOURS = 6   # không thử bù lịch dồn dập
WEEKDAY_VN = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


def slot_on_or_before(now):
    """Mốc lịch gần nhất không muộn hơn now."""
    d = now.replace(hour=HOUR, minute=0, second=0, microsecond=0)
    d -= timedelta(days=(d.weekday() - WEEKDAY) % 7)
    return d if d <= now else d - timedelta(days=7)


def next_slot(now):
    s = slot_on_or_before(now)
    return s + timedelta(days=7)


def parse(ts):
    if not ts:
        return None
    d = datetime.fromisoformat(ts.replace("Z", "+00:00")) if "T" in ts else datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def evaluate(now, state, last_run):
    """Trả về (đến hạn?, lý do, trigger)."""
    slot = slot_on_or_before(now)
    last_attempt = parse(state.get("last_attempt_at")) or state.get("_started")
    if last_attempt.astimezone(TZ) < slot:
        return True, f"đã qua mốc lịch {slot:%Y-%m-%d %H:%M} ({WEEKDAY_VN[slot.weekday()]}) mà chưa chạy", "weekly_auto"
    lr = parse((last_run or {}).get("saved_at"))
    if lr is not None and (now - lr.astimezone(TZ)) > timedelta(days=CATCHUP_DAYS):
        since_attempt = (now - parse(state["last_attempt_at"]).astimezone(TZ)) if state.get("last_attempt_at") else timedelta(days=999)
        if since_attempt > timedelta(hours=MIN_RETRY_HOURS):
            return True, f"BÙ LỊCH: lần huấn luyện cuối {lr.astimezone(TZ):%Y-%m-%d %H:%M} đã quá {CATCHUP_DAYS:g} ngày", "catchup"
    return False, "chưa đến hạn", None


def describe(now, state, last_run):
    due, why, trig = evaluate(now, state, last_run)
    nxt = next_slot(now)
    lr = parse((last_run or {}).get("saved_at"))
    print(f"Múi giờ {TZN}; bây giờ {now:%Y-%m-%d %H:%M}")
    print(f"Lần chạy lịch kế tiếp: {nxt:%Y-%m-%d %H:%M} ({WEEKDAY_VN[nxt.weekday()]} {HOUR:02d}:00)")
    print(f"Lần huấn luyện cuối (last_run.json): {lr.astimezone(TZ):%Y-%m-%d %H:%M}" if lr else "Chưa có last_run.json")
    print(f"Bù lịch sau: {CATCHUP_DAYS:g} ngày kể từ lần cuối. Hiện tại: {'ĐẾN HẠN, ' + why + f' (trigger={trig})' if due else why}")
    return due, why, trig


def heartbeat(now, state, status, nxt):
    S.put_json("scheduler_heartbeat.json", {"at": datetime.now(timezone.utc).isoformat(), "status": status, "tz": TZN,
                                            "next_run_at": nxt.isoformat(), "weekday": WEEKDAY, "hour": HOUR, "catchup_days": CATCHUP_DAYS,
                                            "last_attempt_at": state.get("last_attempt_at"), "last_trigger": state.get("last_trigger")})


def run_retrain(state, trig):
    state["last_attempt_at"] = datetime.now(timezone.utc).isoformat()
    state["last_trigger"] = trig
    S.put_json("scheduler_state.json", {k: v for k, v in state.items() if not k.startswith("_")})
    os.makedirs("/app/logs", exist_ok=True)
    log = f"/app/logs/retrain-{datetime.now(timezone.utc):%Y%m%d%H%M%S}.log"
    print(f"Chạy retrain.py (trigger={trig}); log: {log}", flush=True)
    with open(log, "w", encoding="utf-8") as f:
        r = subprocess.run([sys.executable, "retrain.py"], stdout=f, stderr=subprocess.STDOUT, env={**os.environ, "RETRAIN_TRIGGER": trig})
    print(f"retrain.py kết thúc, mã thoát {r.returncode}", flush=True)
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    state = S.get_json("scheduler_state.json") or {}
    state["_started"] = datetime.now(timezone.utc)
    now = datetime.now(TZ)
    if a.dry_run:
        describe(now, state, S.get_json("last_run.json"))
        return 0
    if a.once:
        due, why, trig = describe(now, state, S.get_json("last_run.json"))
        if due:
            return run_retrain(state, trig)
        return 0
    print(f"ml-scheduler chạy: mỗi tuần {WEEKDAY_VN[WEEKDAY]} {HOUR:02d}:00 ({TZN}), bù lịch sau {CATCHUP_DAYS:g} ngày", flush=True)
    while True:
        now = datetime.now(TZ)
        try:
            state = {**(S.get_json("scheduler_state.json") or {}), "_started": state["_started"]}
            lr = S.get_json("last_run.json")
            due, why, trig = evaluate(now, state, lr)
            heartbeat(now, state, "running" if due else "idle", next_slot(now))
            if due:
                run_retrain(state, trig)
                heartbeat(datetime.now(TZ), state, "idle", next_slot(datetime.now(TZ)))
        except Exception as e:  # noqa: BLE001
            print(f"lỗi vòng lặp: {type(e).__name__}: {e}", flush=True)
        time.sleep(60)


if __name__ == "__main__":
    sys.exit(main())
