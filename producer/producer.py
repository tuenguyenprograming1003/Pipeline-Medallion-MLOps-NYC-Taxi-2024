"""Phát lại (replay) dữ liệu NYC Yellow Taxi 2024 từ file Parquet vào Kafka.

Mỗi dòng của file là một message JSON (giữ nguyên giá trị gốc, kể cả dòng lỗi).
Ví dụ:  python producer.py --months 01 02 03
"""
import argparse
import json
import os
import sys
import time

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq


def sanitize(tbl: pa.Table) -> pa.Table:
    """NaN không hợp lệ trong JSON -> đổi thành null."""
    cols = []
    for i, f in enumerate(tbl.schema):
        c = tbl.column(i)
        if pa.types.is_floating(f.type):
            c = pc.if_else(pc.is_nan(c), pa.scalar(None, f.type), c)
        cols.append(c)
    return pa.table(cols, names=tbl.schema.names)


def to_payload(row: dict) -> bytes:
    return json.dumps(row, default=lambda o: o.isoformat(), separators=(",", ":")).encode("utf-8")


def iter_rows(path: str, month: str, batch_size: int = 50_000, limit: int = 0):
    pf = pq.ParquetFile(path)
    n = 0
    for batch in pf.iter_batches(batch_size=batch_size):
        tbl = sanitize(pa.Table.from_batches([batch]))
        for row in tbl.to_pylist():
            row["_src_month"] = month
            yield row
            n += 1
            if limit and n >= limit:
                return


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", nargs="+", required=True, help="vd: 01 02 03")
    ap.add_argument("--topic", default="taxi.trips.raw")
    ap.add_argument("--bootstrap", default=os.environ.get("BOOTSTRAP", "kafka:9092"))
    ap.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "/data"))
    ap.add_argument("--rate", type=int, default=0, help="số message/giây tối đa (0 = không giới hạn)")
    ap.add_argument("--limit", type=int, default=0, help="chỉ gửi N dòng đầu mỗi tháng (test nhanh)")
    ap.add_argument("--partitions", type=int, default=3)
    args = ap.parse_args()

    from confluent_kafka import Producer
    from confluent_kafka.admin import AdminClient, NewTopic

    admin = AdminClient({"bootstrap.servers": args.bootstrap})
    for t, fut in admin.create_topics([NewTopic(args.topic, args.partitions, 1)]).items():
        try:
            fut.result()
            print(f"Đã tạo topic {t}")
        except Exception as e:  # topic đã tồn tại
            print(f"Topic {t}: {e}")

    failures = {"n": 0}

    def on_delivery(err, _msg):
        if err is not None:
            failures["n"] += 1

    p = Producer({
        "bootstrap.servers": args.bootstrap,
        "compression.type": "lz4",
        "linger.ms": 50,
        "batch.size": 262144,
        "queue.buffering.max.messages": 1_000_000,
        "acks": 1,
    })

    total, t_start = 0, time.time()
    for m in args.months:
        path = os.path.join(args.data_dir, f"yellow_tripdata_2024-{m}.parquet")
        if not os.path.exists(path):
            print(f"Thiếu file {path}", file=sys.stderr)
            return 1
        t_month, sent = time.time(), 0
        for row in iter_rows(path, m, limit=args.limit):
            payload = to_payload(row)
            while True:
                try:
                    p.produce(args.topic, payload, on_delivery=on_delivery)
                    break
                except BufferError:
                    p.poll(0.5)
            sent += 1
            if sent % 10_000 == 0:
                p.poll(0)
                if args.rate:
                    ahead = sent / args.rate - (time.time() - t_month)
                    if ahead > 0:
                        time.sleep(ahead)
        p.flush()
        total += sent
        dt = time.time() - t_month
        print(f"Tháng {m}: {sent:,} dòng trong {dt:.1f}s ({sent / max(dt, 1e-9):,.0f} msg/s)", flush=True)

    dt = time.time() - t_start
    print(f"TỔNG: {total:,} message trong {dt:.1f}s ({total / max(dt, 1e-9):,.0f} msg/s), lỗi gửi: {failures['n']}")
    return 1 if failures["n"] else 0


if __name__ == "__main__":
    sys.exit(main())
