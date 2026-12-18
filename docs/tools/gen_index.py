import os, glob, datetime, re
R='screens/report'
D='http://localhost:8501'
def src(n):
    p=n.split('_')[0]
    if re.match(r'0[1-8]',p): return D+' (tab tương ứng)'
    if p.startswith('1') and 'kafkaui' in n: return 'http://localhost:8080 (Kafka UI, bật tạm)'
    if p.startswith('1'): return 'http://localhost:5050 (MLflow)'
    if p.startswith('2'): return 'http://localhost:9001 (MinIO console)'
    if p in('30','31'): return D+' (trang Trực tiếp)'
    if p in('32','32b','32c','33'): return 'Spark UI cổng 4040 (Jobs/Stages/SQL/Streaming)'
    if p.startswith('4') or p=='50' or p.startswith('50') or p.startswith('51') or p.startswith('52'): return 'lệnh terminal (xem text/%s.txt)'%os.path.splitext(n)[0]
    if p.startswith('6') and (p[:2] in('61','62','68')): return 'mã nguồn trong repo (có số dòng)'
    if p.startswith('67'): return 'logs/ của lần chạy pipeline (text/)'
    if p.startswith('8'): return 'sơ đồ tự vẽ (docs/tools/gen_diagrams.py)'
    return 'lệnh terminal / file cấu hình (text/)'
sec=[('0','A. Dashboard (Streamlit)'),('1','B. MLflow và Kafka UI'),('2','C. MinIO console'),('3','Live và Spark UI'),('4','Đầu ra lệnh'),('5','Đầu ra lệnh (log)'),('6','F. Các bước đầu và mã nguồn'),('8','G. Sơ đồ')]
files=sorted(os.path.basename(f) for f in glob.glob(R+'/*.png'))
def key(f):
    m=re.match(r'(\d+)([a-z]?)',f); return (int(m.group(1)),m.group(2),f)
files.sort(key=key)
# thứ tự báo cáo: F (60-69) -> A -> ... ; ở đây sắp theo nhóm báo cáo
order={'6':0,'0':1,'1':2,'2':3,'3':4,'4':5,'5':5,'8':6}
files.sort(key=lambda f:(order[str(int(re.match(r'\d+',f).group())//10)],key(f)))
desc={}
exec(open('tools/_desc.py',encoding='utf-8').read())
out=['Ngày giờ chụp: 2026-12-18, từ 14:24 đến khoảng 18:00 (giờ Việt Nam)',
'Số ảnh: %d ảnh PNG, %d file văn bản gốc trong text/'%(len(files),len(glob.glob(R+'/text/*.txt'))),
'Dịch vụ đã chạy: dashboard, kafka, minio, ml-scheduler, ml-serve, mlflow, mlflow-postgres, spark-master, spark-thrift; bật tạm: live (đã dừng), kafka-ui (đã xóa)','',
'| STT | Tên file | Nội dung ảnh | Nguồn (URL/lệnh) | Mục báo cáo gợi ý | Thời điểm chụp (giờ VN) |','|---|---|---|---|---|---|']
for i,f in enumerate(files,1):
    k=os.path.splitext(f)[0]
    t=datetime.datetime.fromtimestamp(os.path.getmtime(R+'/'+f)).strftime('%Y-%m-%d %H:%M')
    d,m=desc.get(k,(k.split('_',1)[1].replace('-',' '),'Kết quả'))
    out.append('| %d | %s | %s | %s | %s | %s |'%(i,f,d,src(f),m,t))
out+=['','Ghi chú quan trọng:',
'- Ảnh 30 "Chuyến đã nhận" = 315,9 nghìn; ảnh 31 (sau khoảng 40 giây) = 321,7 nghìn. Cả hai đều nhãn "Đang nhận dữ liệu". Dữ liệu live là phát lại dữ liệu 2024 với thời gian đổi thành hiện tại (mô phỏng).',
'- Ảnh 61b (compose Spark) đã che tham số master và mật khẩu mặc định; ảnh code 68x ghi kèm số dòng trong tiêu đề ảnh.',
'- Ảnh 14a/14b có hai nhóm trùng tiền tố: 14a_kafkaui-* (Kafka UI) và 14a_mlflow-* (artifact MLflow).',
'- Kafka UI: taxi.trips.raw hiện 0 message (đã hết hạn lưu giữ), taxi.trips.live 288.800 message, khoảng 20 MB.',
'',
'Phần cần chụp tay (mục I, không tự động được): Docker Desktop > Containers; Docker Desktop > Volumes; Docker Desktop > Settings > Resources; Activity Monitor (CPU/bộ nhớ khi chạy pipeline).']
open(R+'/INDEX.md','w',encoding='utf-8').write('\n'.join(out)+'\n')
print(len(files))
