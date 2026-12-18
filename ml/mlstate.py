"""Trạng thái của luồng huấn luyện lại, lưu trên MinIO: s3://lake/ml_state/ (last_run.json, lock.json, checkpoints/, scheduler_heartbeat.json)."""
import json
import os
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

BUCKET = os.environ.get("STATE_BUCKET", "lake")
PREFIX = "ml_state/"
MODELS = ["taxi-demand-forecaster", "taxi-fare-regressor", "taxi-tip-regressor", "taxi-anomaly-detector", "taxi-trip-estimator"]


def s3():
    return boto3.client("s3", endpoint_url="http://" + os.environ.get("S3_ENDPOINT", "minio:9000"),
                        aws_access_key_id=os.environ.get("S3_KEY", "minioadmin"), aws_secret_access_key=os.environ.get("S3_SECRET", "minioadmin123"),
                        region_name="us-east-1")


def now_utc():
    return datetime.now(timezone.utc)


def get_json(name):
    try:
        return json.loads(s3().get_object(Bucket=BUCKET, Key=PREFIX + name)["Body"].read().decode("utf-8"))
    except ClientError as e:
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise


def put_json(name, obj):
    s3().put_object(Bucket=BUCKET, Key=PREFIX + name, Body=json.dumps(obj, ensure_ascii=False, indent=2, default=str).encode("utf-8"),
                    ContentType="application/json")


def delete(name):
    s3().delete_object(Bucket=BUCKET, Key=PREFIX + name)


def list_keys(prefix):
    out, tok = [], None
    while True:
        kw = dict(Bucket=BUCKET, Prefix=PREFIX + prefix)
        if tok:
            kw["ContinuationToken"] = tok
        r = s3().list_objects_v2(**kw)
        out += [o["Key"][len(PREFIX):] for o in r.get("Contents", [])]
        if not r.get("IsTruncated"):
            return sorted(out)
        tok = r["NextContinuationToken"]


def champions(client):
    out = {}
    for m in MODELS:
        try:
            out[m] = int(client.get_model_version_by_alias(m, "champion").version)
        except Exception:
            out[m] = None
    return out


def snapshot(client, state, note=""):
    """Ảnh chụp trạng thái sau một lần huấn luyện: dữ liệu đến đâu, bao nhiêu dòng, champion là phiên bản nào."""
    return {"trained_until": state["max_ts"], "rows_used": state["rows"], "include_live": state["include_live"],
            "champions": champions(client), "saved_at": now_utc().strftime("%Y-%m-%d %H:%M:%S"), "note": note}


# ---- khóa chạy ----
LOCK_TTL_HOURS = 3


def acquire_lock(who):
    """True nếu lấy được khóa. Khóa còn mới (dưới 3 giờ) thì False; khóa cũ hơn bị ghi đè kèm cảnh báo."""
    lock = get_json("lock.json")
    if lock:
        age = (now_utc() - datetime.fromisoformat(lock["started_at"])).total_seconds() / 3600
        if age < LOCK_TTL_HOURS:
            print(f"  Khóa còn mới ({age:.1f} giờ, {lock.get('who')}): đang có lần chạy khác, thoát.")
            return False
        print(f"  CẢNH BÁO: khóa cũ {age:.1f} giờ (lần chạy trước có thể bị treo), ghi đè.")
    put_json("lock.json", {"who": who, "started_at": now_utc().isoformat(), "pid": os.getpid()})
    return True


def release_lock():
    try:
        delete("lock.json")
    except Exception:
        pass
