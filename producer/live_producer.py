"""Producer LIVE: phát lại dữ liệu NYC Taxi 2024 vào Kafka LIÊN TỤC, đổi thời gian thành hiện tại.

Khác producer.py (gửi một lần rồi dừng), producer này chạy mãi cho tới khi bị dừng:
  - lặp qua các file tháng, hết vòng thì quay lại từ đầu;
  - mỗi giây gửi đúng `--rate` message;
  - pickup = thời điểm gửi (UTC), dropoff = pickup + thời lượng chuyến gốc. Dòng lỗi gốc
    (thiếu giờ, dropoff trước pickup...) vẫn giữ lỗi để Silver còn có gì để lọc.
Ví dụ:  python live_producer.py --rate 300
"""
import argparse
import glob
import json
import os
import random
import signal
import sys
import time
from datetime import datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

STOP = {"flag": False}


def _stop(*_):
    STOP["flag"] = True


def sanitize(tbl: pa.Table) -> pa.Table:
    cols = []
    for i, f in enumerate(tbl.schema):
        c = tbl.column(i)
        if pa.types.is_floating(f.type):
            c = pc.if_else(pc.is_nan(c), pa.scalar(None, f.type), c)
        cols.append(c)
    return pa.table(cols, names=tbl.schema.names)


def to_live(row: dict, now: datetime) -> dict:
    """Đổi thời gian của một chuyến sang 'bây giờ', giữ nguyên thời lượng gốc (kể cả thời lượng âm)."""
    pu, do = row.get("tpep_pickup_datetime"), row.get("tpep_dropoff_datetime")
    if pu is not None and do is not None:
        delta = do - pu
        row["tpep_pickup_datetime"], row["tpep_dropoff_datetime"] = now, now + delta
    elif pu is not None:
        row["tpep_pickup_datetime"] = now
    elif do is not None:
        row["tpep_dropoff_datetime"] = now
    row["_src_month"] = "live"
    return row


def encode(row: dict) -> bytes:
    return json.dumps(row, default=lambda o: o.isoformat(), separators=(",", ":")).encode("utf-8")


def iter_forever(files, batch_size=20_000, shuffle=True):
    """Sinh dòng vô hạn: duyệt các file (xáo thứ tự mỗi vòng) rồi lặp lại."""
    while True:
        order = list(files)
        if shuffle:
            random.shuffle(order)
        for path in order:
            for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_size):
                yield from sanitize(pa.Table.from_batches([batch])).to_pylist()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default=os.environ.get("LIVE_TOPIC", "taxi.trips.live"))
    ap.add_argument("--bootstrap", default=os.environ.get("BOOTSTRAP", "kafka:9092"))
    ap.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "/data"))
    ap.add_argument("--rate", type=int, default=int(os.environ.get("LIVE_RATE", "300")), help="message/giây")
    ap.add_argument("--partitions", type=int, default=3)
    ap.add_argument("--max-seconds", type=int, default=0, help="0 = chạy mãi (dùng khi test)")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.data_dir, "yellow_tripdata_2024-*.parquet")))
    if not files:
        print(f"Không thấy file parquet trong {args.data_dir}", file=sys.stderr)
        return 1
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    from confluent_kafka import Producer
    from confluent_kafka.admin import AdminClient, NewTopic

    for t, fut in AdminClient({"bootstrap.servers": args.bootstrap}).create_topics(
            [NewTopic(args.topic, args.partitions, 1)]).items():
        try:
            fut.result(); print(f"Đã tạo topic {t}")
        except Exception as e:
            print(f"Topic {t}: {e}")

    fails = {"n": 0}
    p = Producer({"bootstrap.servers": args.bootstrap, "compression.type": "lz4", "linger.ms": 50, "acks": 1})
    rows = iter_forever(files)
    sent, t0 = 0, time.time()
    print(f"LIVE: gửi {args.rate} msg/giây vào {args.topic} từ {len(files)} file. Dừng bằng Ctrl+C hoặc ./run.sh live_stop", flush=True)

    while not STOP["flag"]:
        tick = time.time()
        for _ in range(args.rate):
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            p.produce(args.topic, encode(to_live(next(rows), now)),
                      on_delivery=lambda err, _m: fails.__setitem__("n", fails["n"] + (err is not None)))
            sent += 1
        p.poll(0)
        if sent % (args.rate * 30) == 0:
            print(f"[{datetime.now():%H:%M:%S}] đã gửi {sent:,} message, lỗi gửi {fails['n']}", flush=True)
        if args.max_seconds and time.time() - t0 >= args.max_seconds:
            break
        left = 1.0 - (time.time() - tick)
        if left > 0:
            time.sleep(left)

    p.flush(10)
    print(f"DỪNG: đã gửi {sent:,} message trong {time.time() - t0:.0f}s, lỗi gửi {fails['n']}")
    return 1 if fails["n"] else 0


if __name__ == "__main__":
    sys.exit(main())
