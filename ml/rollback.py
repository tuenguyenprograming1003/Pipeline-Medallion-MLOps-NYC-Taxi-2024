"""Quay lui: đặt champion về phiên bản đang giữ alias 'previous' (và previous về champion hiện tại). Dùng: python rollback.py <tên-model>"""
import os
import sys

import mlflow
from mlflow import MlflowClient

mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000"))
c = MlflowClient()
if len(sys.argv) != 2:
    sys.exit("Dùng: ./run.sh ml_rollback <tên-model>   (vd taxi-trip-estimator)")
name = sys.argv[1]
try:
    c.get_registered_model(name)
except Exception:
    sys.exit(f"LỖI: không có model '{name}' trong Registry")
try:
    prev = c.get_model_version_by_alias(name, "previous")
except Exception:
    sys.exit(f"LỖI: {name} chưa có alias 'previous' nên không có bản để quay lui (chỉ có sau lần thăng hạng đầu tiên)")
try:
    cur = c.get_model_version_by_alias(name, "champion")
except Exception:
    cur = None
if cur is not None and cur.version == prev.version:
    sys.exit(f"LỖI: champion và previous cùng là v{prev.version}")
if cur is not None:
    c.set_registered_model_alias(name, "previous", cur.version)
c.set_registered_model_alias(name, "champion", prev.version)
print(f"Đã quay lui {name}: champion v{cur.version if cur else '?'} -> v{prev.version}; previous -> v{cur.version if cur else '?'}")
