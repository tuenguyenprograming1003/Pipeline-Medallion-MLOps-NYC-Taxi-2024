# Luồng tự huấn luyện lại hàng tuần (MLOps) và dự đoán có yếu tố thời gian

Ngày chạy: 18/12/2026. Phần này nối tiếp `ML-RUNLOG.md`. Dữ liệu thật: NYC Yellow Taxi 2024 (Silver lô 39.176.669 chuyến).

## a. Sơ đồ luồng tuần

```
  ml-scheduler (mỗi 60 giây ghi nhịp tim ml_state/scheduler_heartbeat.json)
     │  Chủ nhật 02:00 giờ Việt Nam, hoặc BÙ LỊCH nếu lần huấn luyện cuối đã quá 7 ngày
     ▼
  retrain.py ── 1. khóa chạy (ml_state/lock.json, còn mới < 3 giờ thì thoát)
     │          2. phát hiện dữ liệu mới: max(pickup_ts) và số dòng so với ml_state/last_run.json
     │             (không có dữ liệu mới và không --force: ghi "BỎ QUA", status=skipped, thoát)
     │          3. cutoff = max_ts - 14 ngày: train = trước cutoff; holdout = 14 ngày cuối (mở rộng 28 ngày nếu < 20.000 chuyến)
     │          4. huấn luyện challenger (forecast, fare, tip, anomaly + estimator), đăng ký vào Registry KHÔNG đổi alias
     │          5. chấm champion hiện tại trên CÙNG holdout bằng đúng cách tính của challenger
     │          6. quyết định: thắng nếu tốt hơn champion ít nhất MIN_GAIN (0,5% tương đối)
     │                thắng   -> previous = champion cũ, champion = challenger
     │                thua    -> gắn alias rejected-<ngày> cho challenger, giữ champion
     │          7. drift: PSI 4 đặc trưng -> ml_drift
     │          8. checkpoint ml_state/checkpoints/<UTC>.json + cập nhật last_run.json (giữ 26 checkpoint gần nhất)
     │          9. làm mới Gold ml_* (chỉ bảng của mô hình được thăng hạng), nối thêm ml_metrics và ml_retrain_log, nhả khóa
     ▼
  MLflow Registry (alias champion / previous / rejected-*)
     ▼  ml-serve kiểm tra alias mỗi 60 giây, nạp mô hình mới vào bộ nhớ rồi mới đổi con trỏ (hot reload, không restart)
  dashboard tab "Dự đoán" ── gọi POST /invocations, đọc /version
  Quay lui: ./run.sh ml_rollback <model>  (champion <-> previous), ml-serve tự nạp lại
```

Lệnh: `./run.sh ml_retrain [--force] [--include-live|--no-live] [--min-gain X]`, `ml_rollback <tên-model>`, `ml_history`, `ml_scheduler_up`, `ml_scheduler_stop`.
`--min-gain` bằng -1 hoặc nhỏ hơn là chế độ ÉP thăng hạng, chỉ dùng để kiểm thử đường thăng hạng.

## b. Khái niệm

- **Champion** là phiên bản đang phục vụ. **Challenger** là phiên bản vừa huấn luyện, phải thắng champion trên cùng holdout mới được thay.
- **Alias:** `champion` (đang dùng), `previous` (bản ngay trước, dùng để quay lui), `rejected-<yyyymmdd>` (challenger bị từ chối, giữ lại để xem).
- **Mô hình phục vụ** `taxi-trip-estimator` (gộp cước và tip) chỉ thăng hạng khi MAE cước thắng và MAE tip không tệ hơn quá 2%.
- **PSI** (Population Stability Index) đo mức lệch phân phối của một đặc trưng so với mẫu train của champion cũ (10 khoảng phân vị): dưới 0,1 ổn định, 0,1 đến 0,25 theo dõi, trên 0,25 cảnh báo. Cảnh báo chỉ ghi lại, không tự chặn thăng hạng.
- **Công bằng khi so sánh:** challenger của lần retrain chỉ học dữ liệu TRƯỚC cutoff (mô hình dự báo không refit trên toàn lịch sử nữa ở chế độ retrain). Lần đầu tôi để refit nên champion dự báo đạt WAPE 6,3% trên holdout vì đã "thấy" holdout; đã sửa (cờ `REFIT_FINAL`).

## c. Đặc trưng thời gian: kết quả trước và sau (số thật)

Lịch ngày lễ tự viết (`ml/calendar_features.py`, 2024 đến 2030, có Christmas Eve, New Year's Eve, Tết Nguyên đán, ngày nghỉ bù khi lễ rơi vào cuối tuần), 12 bài test đạt (`python -m unittest discover -s tests` trong container `ml`).
Mẫu 1 triệu chuyến, cùng cách chia (test = tháng 11 và 12/2024):

| Chỉ số | Trước (7 cột, pickup_dow) | Sau (thêm 11 đặc trưng lịch) |
|---|---|---|
| Cước GBM: MAE / R² | $2,438 / 0,936 | $2,488 / 0,933 (kém hơn nhẹ) |
| Mô hình phục vụ (đã nạp lại từ MLflow): MAE cước | $2,438 | $2,498 |
| Tip GBM: MAE / R² | 6,83 / 0,238 | 6,88 / 0,236 |
| Dự báo số chuyến theo giờ: WAPE (bỏ ngày quanh lễ) | 15,49% (13,0%) | 14,33% (11,5%) |
| Bất thường: AUC | 0,963 | 0,963 |

Cước kém đi nhẹ, không giấu. Ablation (cùng dữ liệu, bảng `logs/ablation_fare.log`): bản cơ sở $2,438; thêm lịch NHƯNG BỎ `month`, `doy_sin`, `doy_cos`: $2,433; bản đầy đủ: $2,488.
Kết luận: các cờ ngày lễ không hại và không giúp thêm cho cước (cước không có phụ phí lễ); `month`/`doy` làm kém đi vì tập test là tháng 11 và 12 mà dữ liệu train chỉ có tháng 1 đến 10, cây không ngoại suy sang tháng chưa thấy. Tôi vẫn giữ đủ trường của `calendar_row` theo yêu cầu; khi dữ liệu có nhiều năm thì `month`/`doy` sẽ có ích hơn. Dự báo số chuyến thì cải thiện thật vì nhu cầu thay đổi mạnh theo ngày lễ.

## d. Ngày lễ và xu hướng giá: kết luận trung thực

**Ngày lễ (bảng `ml_holiday_effect`, tính trên toàn bộ Silver lô, so với trung bình cùng thứ trong ±3 tuần, bỏ các ngày lễ khác):**

| Ngày lễ | Số chuyến | Chuyến | Cước/dặm | Cước TB | Tốc độ |
|---|---|---|---|---|---|
| Martin Luther King Jr. Day (15/1) | 73.620 | -9,1% | -3,8% | +4,0% | +15,2% |
| Lunar New Year (10/2) | 106.486 | 0,0% | -0,4% | +1,3% | +0,1% |
| Presidents Day (19/2) | 72.167 | -16,5% | -7,3% | +5,5% | +24,5% |
| Memorial Day (27/5) | 69.122 | -31,9% | -9,9% | +3,1% | +36,0% |
| Juneteenth (19/6) | 98.674 | -12,9% | -5,2% | -4,6% | +14,8% |
| Independence Day (4/7) | 58.627 | -49,8% | -14,1% | +1,0% | +43,7% |
| Labor Day (2/9) | 76.462 | -16,3% | -12,7% | +10,6% | +38,0% |
| Columbus Day (14/10) | 96.738 | -4,3% | -7,4% | -1,8% | +15,3% |
| Veterans Day (11/11) | 95.480 | -7,2% | -4,1% | +3,3% | +8,1% |
| Thanksgiving (28/11) | 73.468 | -47,0% | -16,1% | -7,1% | +42,4% |
| Christmas Eve (24/12) | 75.259 | -40,5% | -8,0% | -12,8% | +20,7% |
| Christmas Day (25/12) | 51.682 | -60,9% | -18,0% | -4,2% | +51,5% |

Không có dấu hiệu cước tăng vào ngày lễ. Cước trên dặm thấp hơn ngày thường ở cả 12 ngày lễ (trung vị -7,7%, thấp nhất Christmas Day -18,0%), trong khi số chuyến giảm mạnh hơn nhiều (trung vị -16,4%) và tốc độ tăng (trung vị +22,6%): đường thoáng nên phần cước tính theo thời gian chờ giảm. Điều này khớp với quy định: cước taxi vàng tính theo đồng hồ do TLC quy định, không có phụ phí ngày lễ. Cước trung bình mỗi chuyến dao động từ -12,8% đến +10,6% tùy ngày, không theo một chiều rõ ràng (đổi cơ cấu quãng đường). Mỗi ngày lễ chỉ có MỘT quan sát nên đây là mô tả, chưa phải kết luận thống kê.

**Xu hướng giá theo thời gian:** ước lượng Theil-Sen trên 40 tuần không có lễ (bảng `ml_trend`): độ dốc -0,051% (lần train độc lập) và -0,067% (lần baseline sạch) mỗi tháng; lần baseline có khoảng tin cậy 95% theo ngày [-4,1e-5; -4e-6]. Khoảng tin cậy không chứa 0 nhưng độ lớn nhỏ hơn ngưỡng 0,2% mỗi tháng nên `trend_applied=false`, không áp dụng vào dự đoán. Lưu ý hai điều: (1) GBM có `month`/`doy` nên đã hấp thụ phần mùa vụ; (2) chỉ số giá thô (`ml_price_index`, cước trên dặm trung vị theo tuần) có độ dốc Theil-Sen khoảng +0,5% mỗi tháng (khoảng tin cậy 95% 0,26% đến 0,68%, tuần không có lễ), nhưng không tách được khỏi mùa vụ và giao thông chỉ với một năm dữ liệu. Vì vậy dashboard ghi: chưa phát hiện xu hướng tăng giá đáng tin cậy.

## e. Kết quả các kiểm thử (số thật, 18/12/2026)

| # | Kiểm thử | Kết quả |
|---|---|---|
| 1 | `python -m unittest discover -s tests` | 12 test đạt (lịch ngày lễ và đối chiếu estimator với module lịch) |
| 2 | `./run.sh ml_train --sample 1000000` | Bảng mục c. Xu hướng: -0,051%/tháng, áp dụng=false |
| 3 | `./run.sh ml_retrain --no-live` ngay sau lần 2 | `BỎ QUA: chưa có dữ liệu mới`, `ml_retrain_log` có dòng `status=skipped`. Dùng `--no-live` vì Silver live đã có dữ liệu cũ, mặc định (bật live) sẽ coi đó là dữ liệu mới |
| 4 | `./run.sh ml_retrain --force --min-gain=-1` (rt-20261218080925) | 5 mô hình `promoted`: estimator champion v2 sang v7, `previous` = v2; checkpoint `checkpoints/20261218080925.json`; `ml_metrics` có thêm dòng theo `retrain_id` |
| 5 | `./run.sh ml_retrain --force --min-gain=0.5` (rt-20261218081429) | 5 mô hình `rejected`, champion giữ nguyên, alias `rejected-20261218` được gắn cho challenger |
| 6 | Hot reload | Vòng `curl /ping` mỗi giây trong 420 giây: 0 lỗi. `/version` từ v2 sang v7 trong vòng 60 giây sau khi alias đổi; `/invocations` vẫn trả `{"predictions":[{fare_amount,tip_pct,tip_amount,total_amount}]}` |
| 7 | `./run.sh ml_rollback taxi-trip-estimator` | champion v7 về v2, `previous` về v7; `/version` đổi theo ngay trong chu kỳ kiểm tra kế tiếp; chạy lần nữa để khôi phục v7. Model không tồn tại hoặc chưa có `previous` thì báo lỗi rõ ràng |
| 8 | Live 100 msg/s khoảng 9 phút, rồi `./run.sh ml_retrain --include-live` (rt-20261218082909) | Thêm 50.746 dòng live (Silver live 102.566 dòng). Log: "dòng mới: 50,746", holdout 102.566 chuyến toàn dữ liệu live. Challenger giống hệt champion vì dữ liệu live nằm hết trong holdout (sau cutoff) nên chưa vào tập train: `rejected`, cải thiện +0,00%. PSI ổn định |
| 9 | `scheduler.py --dry-run`; sửa tạm `last_run.json` thành 8 ngày trước rồi `--once` | Dry-run: lần kế tiếp Chủ nhật 20/12/2026 02:00 (giờ Việt Nam). `--once`: "BÙ LỊCH ... quá 7 ngày (trigger=catchup)" gọi `retrain.py`, kết quả BỎ QUA vì không có dữ liệu mới; `last_run.json` khôi phục đúng nguyên bản (đã so sánh). `ml_scheduler_up`: nhịp tim cập nhật mỗi phút, `next_run_at` = 2026-12-20T02:00+07:00 |
| 10 | `./run.sh ml_register`, Hive | `SELECT * FROM nyc.ml_retrain_log` trả 9 dòng, `nyc.ml_holiday_effect` trả 12 dòng |

Những lỗi đã gặp và sửa khi làm: (1) MLflow đòi `version` kiểu chuỗi khi gắn alias; (2) lỗi lúc quyết định không được tính vào `status` (báo ok sai); (3) champion dự báo bị rò rỉ do refit trên holdout (mục b); (4) timestamp nanosecond làm Spark không đọc được bảng Gold; (5) cổng 5000 do AirPlay chiếm nên MLflow ở 5050.

Sau các lần kiểm thử ép/từ chối ở trên, tôi chạy một lần "baseline sạch" `./run.sh ml_retrain --force --no-live --min-gain=-1` (rt-20261218084151) trên dữ liệu thật 2024 (holdout 17 đến 31/12/2024) để Gold, KPI và mô hình phục vụ phản ánh dữ liệu thật thay vì holdout live mô phỏng. Số trên holdout này: cước MAE $2,77 (đường cơ sở tuyến tính $3,85), tip MAE 6,99 (cơ sở 8,16), dự báo WAPE 23,7% (cơ sở 33,7% và 36,1%; holdout có Giáng sinh), bất thường AUC 0,966. Champion cũ đã được huấn luyện trên cả giai đoạn này nên so sánh trong lần này không có ý nghĩa (rò rỉ); đó là lý do dùng chế độ ép.

## f. Hạn chế

- Chỉ có một năm dữ liệu thật: khoảng 12 ngày lễ trong dữ liệu, mỗi ngày một quan sát; chưa có dữ liệu năm sau để kiểm chứng việc ngoại suy theo ngày.
- **Dữ liệu live là mô phỏng:** Kafka phát lại dữ liệu có sẵn với tốc độ nhanh, nên các chuyến live dồn vào cùng khoảng thời gian (pickup_hour lệch mạnh: PSI 9,0 ở lần chạy đầu). Dùng nó làm holdout cho thấy mô hình kém hơn (lần chạy ép trước đó: GBM cước MAE $4,49, tệ hơn baseline tuyến tính $2,97), điều này phản ánh sự giả lập chứ chưa chắc mô hình kém. Cờ `--include-live` mặc định BẬT theo yêu cầu, tắt bằng `--no-live`. Bảng ml_price_index, ml_holiday_effect và dự báo số chuyến chỉ dùng Silver lô.
- Đổi `--include-live` / `--no-live` giữa các lần chạy làm đổi holdout, nên champion có thể đã "thấy" holdout mới (rò rỉ); giữ một lựa chọn nhất quán.
- Với dữ liệu mới ít hơn 14 ngày, holdout trùng một phần với dữ liệu mà champion đã học (champion của lần retrain trước chỉ học trước cutoff của nó, nên chỉ rò rỉ khi mới `train.py` độc lập).
- Container tạm dừng khi Mac ngủ nên lịch có thể trễ: đã có cơ chế bù lịch sau 7 ngày.
- Cước không có phụ phí lễ, nên đừng kỳ vọng mô hình "học" được tác động của lễ lên cước từ một năm dữ liệu; phần học được chủ yếu là giao thông và quãng đường.
- Dịch vụ ml-scheduler đang chạy ngầm (chiếm RAM); khi retrain chạy trên máy master thì tranh CPU với các dịch vụ khác (lần có live mất 684 giây).

## g. Ảnh màn hình cần chụp làm bằng chứng

1. MLflow Registry `http://localhost:5050/#/models`: 5 model với alias `champion`, `previous`, `rejected-20261218`.
2. Tab "Dự đoán", phần "Tự huấn luyện lại": bảng `ml_retrain_log` và biểu đồ chỉ số theo lần huấn luyện (`docs/screens/du_doan_v2_cuon5.png`).
3. Tab "Dự đoán", biểu đồ "Cước cho cùng một chuyến theo từng ngày".
4. Tab "Dự đoán", bảng "Ngày lễ ảnh hưởng thế nào" (`docs/screens/du_doan_v2_cuon2.png`).
5. `curl -s localhost:5001/version` trước và sau thăng hạng (v2 rồi v7).
6. Log `ml_retrain`: nhánh BỎ QUA (`logs/retrain_*` hoặc `./run.sh ml_retrain --no-live`), THĂNG HẠNG (`logs/retrain_promote.log`), TỪ CHỐI (`logs/retrain_reject.log`).
7. Hive: `SELECT * FROM nyc.ml_retrain_log;` và `SELECT * FROM nyc.ml_holiday_effect;`.
8. MinIO `http://localhost:9001`, bucket `lake`, thư mục `ml_state/` (last_run.json, checkpoints/).
