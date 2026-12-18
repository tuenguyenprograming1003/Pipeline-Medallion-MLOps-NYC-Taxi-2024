# Các mục thiếu hoặc khác kỳ vọng (không sửa code, chỉ ghi nhận)

1. Biểu đồ tròn "Cơ cấu doanh thu theo quận" là SVG tự viết trong iframe, không phải Plotly pie. Hover (ảnh 04c) dùng tọa độ chuột.
2. Ảnh 11 (bảng runs MLflow): cột tag `role` nằm ngoài viewport ngang, không hiện; các cột metrics đã hiện.
3. Bảng ml_retrain_log (ảnh 44b) có hàng trạng thái `error`: từ lần chạy phát triển bị lỗi sớm, là bằng chứng thật, không xóa.
4. Kafka UI: topic taxi.trips.raw hiện 0 message (hết hạn lưu giữ); taxi.trips.live có 288.800 message.
5. MinIO console (bản SILO): liên kết sâu không dùng được, ảnh được chụp bằng cách bấm thư mục.
6. Thanh tab Spark UI có chữ Environment/Executors; hai trang đó không được chụp theo yêu cầu.
7. `.env` ghi ALL_MONTHS="01 02 03", STREAM_MONTHS="01" nhưng dữ liệu thực tế đủ 12 tháng (41.169.720 dòng).
8. Ảnh 46: so sánh một chuyến đơn lẻ giữa Thứ Ba 05/01/2027 ($27,90) và Giáng sinh ($28,87) khác thứ trong tuần so với so sánh trong dashboard (Giáng sinh -9,4% so với thứ Sáu 18/12/2026); không phải mâu thuẫn.
9. Các bước đầu pipeline (up, upload, produce, bronze, silver, gold) không chạy lại; ảnh 67a-i lấy từ logs/ đã có. Đường thăng hạng/từ chối của retrain dùng log có sẵn (50b, 50c).
10. Mục I (Docker Desktop Containers/Volumes/Settings Resources, Activity Monitor): không chụp tự động được, cần chụp tay.
11. Dữ liệu live là phát lại dữ liệu 2024 với thời gian đổi thành hiện tại (mô phỏng).
