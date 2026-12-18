"""Nhóm F (môi trường, dữ liệu, pipeline) + ảnh code. Chỉ đọc. Dùng: python capture_extra.py [tiền tố ...]"""
import sys, subprocess
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import capture_text as C
from render_code import code_png, mask
from playwright.sync_api import sync_playwright
ROOT, OUT, TXT = C.ROOT, C.OUT, C.TXT
BL, D, AWS = C.BL, C.D, C.AWS
QUIET = "grep -v -E 'Container|Creating|Created|Running|Waiting|Healthy|Started'"
ITEMS = [
 ("60_cau-truc-thu-muc", "find . -maxdepth 2 (loại logs, docs/screens, __pycache__)",
  "find . -maxdepth 2 -not -path '*/__pycache__*' -not -path './logs/*' -not -path './docs/screens/*' -not -path './.git*' | sort"),
 ("63_bien-cau-hinh", "grep -E '^(DATA_DIR|MINIO_DIR|TOTAL_CORES|EXECUTOR_MEMORY|STREAM_MONTHS|ALL_MONTHS)=' .env",
  "grep -E '^(DATA_DIR|MINIO_DIR|TOTAL_CORES|EXECUTOR_MEMORY|STREAM_MONTHS|ALL_MONTHS)=' .env"),
 ("64_docker-images-volumes", "docker images / volume ls / network ls / ps",
  "echo '$ docker images'; docker images --format 'table {{.Repository}}\\t{{.Tag}}\\t{{.Size}}' | grep -E 'REPOSITORY|nyc-taxi|kafka|minio|postgres'; echo; echo '$ docker volume ls'; docker volume ls | grep -E 'DRIVER|nyc-taxi'; echo; echo '$ docker network ls'; docker network ls | grep -E 'NAME|nyc-taxi'; echo; echo '$ docker ps'; docker ps --format 'table {{.Names}}\\t{{.Status}}\\t{{.Ports}}'"),
 ("65_du-lieu-nguon", "ls -lh ../data ; du -sh ../data", "ls -lh ../data; du -sh ../data"),
 ("66_ho-so-du-lieu-duckdb", "docker compose run --rm ml python profile_source.py", D + "/tools/profile_source.py 2>&1 | " + QUIET),
 ("69_kafka-hive-cau-hinh", "kafka-topics.sh --describe ; SHOW DATABASES ; DESCRIBE FORMATTED nyc.daily_summary",
  "docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe 2>&1 | grep 'Topic:.*PartitionCount'; echo; " + BL + " -e 'SHOW DATABASES; DESCRIBE FORMATTED nyc.daily_summary;' 2>&1 | head -60"),
]
STEPS = [("67a_log-01-up","logs/01_up.log"),("67b_log-02-upload","logs/02_upload_data.log"),("67c_log-03-produce","logs/03_produce.log"),
 ("67d_log-04-bronze-stream","logs/04_bronze_stream.log"),("67e_log-05-bronze-batch","logs/05_bronze_batch.log"),("67f_log-06-silver","logs/06_silver.log"),
 ("67g_log-07-gold","logs/07_gold.log"),("67h_log-08-report","logs/08_report.log"),("67i_log-09-register-hive","logs/09_register_hive.log")]
CODE = [
 ("61a_compose-minio-kafka","docker-compose.yml",14,94),("61b_compose-spark","docker-compose.yml",120,179),("61c_compose-dashboard","docker-compose.yml",180,194),
 ("61d_compose-ml-1","docker-compose.yml",195,260),("61e_compose-ml-2","docker-compose.yml",261,318),
 ("62a_dockerfile-spark","spark/Dockerfile",1,40),("62b_dockerfile-dashboard","dashboard/Dockerfile",1,40),("62c_dockerfile-producer","producer/Dockerfile",1,40),
 ("62d_dockerfile-ml","ml/Dockerfile",1,40),("62e_dashboard-requirements","dashboard/requirements.txt",1,40),
 ("68a_code-producer","producer/producer.py",1,60),("68b_code-bronze-stream","jobs/bronze_stream.py",1,60),("68c_code-silver-dq","jobs/silver.py",84,143),
 ("68d_code-gold","jobs/gold.py",1,60),("68e_code-live-stream","jobs/live_stream.py",1,60),("68f_code-register-gold-sql","sql/register_gold.sql",1,50),
 ("68g_code-train-fare","ml/train.py",476,535),("68h_code-train-registry","ml/train.py",190,250),("68i_code-retrain-decide","ml/retrain.py",73,130),("68j_code-serve-reload","ml/serve.py",30,85)]
def main():
    only = sys.argv[1:]; sel = lambda n: not only or any(n.startswith(o) for o in only)
    Path(ROOT/"docs/tools/profile_source.py").exists()
    with sync_playwright() as p:
        b = C.sync_playwright  # noqa
        br = p.chromium.launch(channel="chrome"); pg = br.new_context(device_scale_factor=1.5, viewport={"width":1400,"height":200}).new_page()
        for name, shown, sh in ITEMS:
            if not sel(name): continue
            r = subprocess.run(sh, shell=True, cwd=ROOT, capture_output=True, text=True, executable="/bin/bash")
            out = C.scrub(r.stdout + (("\n"+r.stderr) if r.returncode and r.stderr else ""))
            (TXT/f"{name}.txt").write_text(out, encoding="utf-8"); C.render(shown, TXT/f"{name}.txt", str(OUT/f"{name}.png"), 45, pg); print(name, r.returncode, len(out.splitlines()), flush=True)
        for name, path in STEPS:
            if not sel(name): continue
            f = ROOT/path
            if not f.exists(): print("THIẾU", path); open(OUT/"MISSING.md","a").write(f"- {name}: không có {path}\n"); continue
            t = C.scrub(f.read_text(errors="replace")); (TXT/f"{name}.txt").write_text(t, encoding="utf-8")
            L = t.splitlines()
            key = [l for l in L if any(k in l for k in ("[SILVER]","[GOLD]","dòng","rows","Data Quality","hợp lệ","loại","XONG","tổng"))]
            sel_t = "\n".join(L[:14] + (["...","(các dòng thống kê chính)"] + key[:22] if len(L) > 14 else []))
            tmp = TXT/f".{name}.tmp"; tmp.write_text(sel_t, encoding="utf-8"); C.render(f"cat {path}  (rút gọn)", tmp, str(OUT/f"{name}.png"), 60, pg); tmp.unlink(); print(name, "ok", flush=True)
        for name, path, a, e in CODE:
            if not sel(name): continue
            n = len((ROOT/path).read_text(errors="replace").splitlines()); code_png(path, a, min(e, n), str(OUT/f"{name}.png"), pg); 
            (TXT/f"{name}.txt").write_text(mask("\n".join((ROOT/path).read_text(errors='replace').splitlines()[a-1:min(e,n)])), encoding="utf-8"); print(name, path, a, min(e,n), flush=True)
        br.close()
if __name__ == "__main__": main()
