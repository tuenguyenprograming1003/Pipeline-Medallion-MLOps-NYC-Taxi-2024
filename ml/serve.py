"""Phục vụ taxi-trip-estimator@champion qua REST, tự nạp lại (hot reload) khi alias champion trỏ sang phiên bản mới.

  GET  /ping         200 khi đã nạp xong mô hình (503 nếu chưa)
  GET  /version      {"model", "version", "loaded_at"}
  POST /invocations  {"dataframe_split": {...}} hoặc {"dataframe_records": [...]}  ->  {"predictions": [{fare_amount, tip_pct, tip_amount, total_amount}]}
Luồng nền kiểm tra alias mỗi POLL_SECONDS giây; nạp lỗi thì giữ mô hình cũ. Chỉ dùng thư viện chuẩn + mlflow/pandas có sẵn."""
import json
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import mlflow
import pandas as pd
from mlflow import MlflowClient

MODEL = os.environ.get("SERVE_MODEL", "taxi-trip-estimator")
ALIAS = os.environ.get("SERVE_ALIAS", "champion")
POLL = int(os.environ.get("POLL_SECONDS", "60"))
PORT = int(os.environ.get("PORT", "5001"))

STATE = {"model": None, "version": None, "loaded_at": None}
LOCK = threading.Lock()


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def champion_version(client):
    return int(client.get_model_version_by_alias(MODEL, ALIAS).version)


def reload_if_changed(client, first=False):
    v = champion_version(client)
    if v == STATE["version"]:
        return False
    m = mlflow.pyfunc.load_model(f"models:/{MODEL}/{v}")  # nạp xong mới đổi con trỏ
    with LOCK:
        STATE.update(model=m, version=v, loaded_at=datetime.now(timezone.utc).isoformat())
    log(f"đã nạp {MODEL} v{v} ({ALIAS})")
    return True


def watcher():
    client = MlflowClient()
    first = True
    while True:
        try:
            reload_if_changed(client)
        except Exception as e:  # noqa: BLE001
            log(f"nạp mô hình lỗi, giữ bản hiện tại (v{STATE['version']}): {type(e).__name__}: {str(e)[:200]}")
        time.sleep(5 if STATE["model"] is None else POLL)


def to_frame(body):
    if "dataframe_split" in body:
        s = body["dataframe_split"]
        df = pd.DataFrame(s["data"], columns=s["columns"])
    elif "dataframe_records" in body:
        df = pd.DataFrame(body["dataframe_records"])
    elif "instances" in body:
        df = pd.DataFrame(body["instances"])
    else:
        raise ValueError("cần dataframe_split hoặc dataframe_records")
    if "pickup_date" in df and "pickup_dow" not in df:  # tương thích champion cũ (đầu vào pickup_dow, 1 = Chủ nhật)
        dates = pd.to_datetime(df["pickup_date"].astype(str))
        df["pickup_dow"] = ((dates.dt.dayofweek.values + 1) % 7) + 1
    return df


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj, ctype="application/json"):
        data = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/ping", "/health"):
            self._send(200 if STATE["model"] is not None else 503, b"\n", "text/plain")
        elif self.path == "/version":
            self._send(200 if STATE["model"] is not None else 503,
                       {"model": MODEL, "version": STATE["version"], "loaded_at": STATE["loaded_at"]})
        else:
            self._send(404, {"error_code": "NOT_FOUND", "message": self.path})

    def do_POST(self):
        if self.path != "/invocations":
            return self._send(404, {"error_code": "NOT_FOUND", "message": self.path})
        with LOCK:
            m = STATE["model"]
        if m is None:
            return self._send(503, {"error_code": "UNAVAILABLE", "message": "mô hình chưa nạp xong"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
            out = m.predict(to_frame(body))
            self._send(200, {"predictions": json.loads(pd.DataFrame(out).to_json(orient="records"))})
        except Exception as e:  # noqa: BLE001
            self._send(400, {"error_code": "BAD_REQUEST", "message": f"{type(e).__name__}: {str(e)[:300]}"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000"))
    threading.Thread(target=watcher, daemon=True).start()
    log(f"ml-serve lắng nghe cổng {PORT}; kiểm tra alias {MODEL}@{ALIAS} mỗi {POLL} giây")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
