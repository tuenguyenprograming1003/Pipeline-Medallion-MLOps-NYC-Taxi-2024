import sys, json; sys.path.insert(0, "/app")
import mlstate
keys = sorted(k for k in mlstate.list_keys("checkpoints/") if k.endswith(".json"))
print("file:", keys[-1], f"(tổng {len(keys)} checkpoint)")
print(json.dumps(mlstate.get_json(keys[-1]), indent=2, ensure_ascii=False)[:3500])
