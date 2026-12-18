"""Chạy tuần tự toàn bộ công cụ chụp bằng chứng (chỉ đọc). Chạy từ thư mục pipeline-minio:
   /tmp/shotenv/bin/python docs/tools/capture_all.py
Cần: dịch vụ đang chạy; nhóm live/kafkaui phải bật tạm và dừng thủ công (./run.sh live_stop)."""
import subprocess, sys
T='docs/tools/'
for cmd in (['capture_text.py'],['capture_extra.py'],
            ['capture_web.py','dash','dash2','dash3','form','hover2','mlflow','mlflow2','mlflow3','minio','minio2','spark'],
            ['gen_diagrams.py'],['gen_summary.py'],['gen_index.py']):
    print('>>',cmd); subprocess.run([sys.executable,T+cmd[0]]+cmd[1:],check=False)
