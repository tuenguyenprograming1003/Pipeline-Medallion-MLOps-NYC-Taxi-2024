# Bảng Registry: model, phiên bản, alias, chỉ số chính của run nguồn (chỉ đọc)
import mlflow
from mlflow.tracking import MlflowClient
c = MlflowClient()
print(f"{'model':26s}{'ver':>4}  {'alias':36s}{'chỉ số chính của run nguồn'}")
for m in sorted(c.search_registered_models(), key=lambda m: m.name):
    al = {}
    for a, v in (m.aliases or {}).items(): al.setdefault(str(v), []).append(a)
    for v in sorted(c.search_model_versions(f"name='{m.name}'"), key=lambda v: int(v.version)):
        try:
            r = c.get_run(v.run_id); mt = {k: round(x, 4) for k, x in r.data.metrics.items() if k.split('_')[0] in ('mae','wape','r2','auc','test') or k in ('mae','wape','r2','auc')}
            ms = ", ".join(f"{k}={x}" for k, x in list(mt.items())[:4]) or ", ".join(f"{k}={round(x,4)}" for k, x in list(r.data.metrics.items())[:3])
        except Exception as e: ms = "(không đọc được run)"
        print(f"{m.name:26s}{v.version:>4}  {','.join(al.get(str(v.version), [])) or '-':36s}{ms}")
