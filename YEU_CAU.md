Web quản lý sinh viên bằng Streamlit.

- Tạo lịch theo học phần, ngày, giờ và phòng học.
- Mỗi buổi học có mã QR riêng; quét mã để mở trang xác nhận có mặt.
- Xem danh sách sinh viên đã quét QR, lọc theo ngày học, học phần và phòng.
- Chặn lịch trùng giờ trong cùng phòng.
- Mỗi sinh viên chỉ được điểm danh một lần trong một buổi học.
- Mỗi sinh viên được ghi nhận tối đa 2 buổi vắng.
- Danh sách hiển thị số buổi vắng và cảnh báo giới hạn.
- Dữ liệu sinh viên, lịch học và điểm danh được lưu trong `students.db`.

Chạy ứng dụng:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Mã QR mặc định trỏ tới ứng dụng production:
`https://djvnje7zs3m5eyabzkdbt4.streamlit.app`.

Khi chạy trên domain khác, có thể ghi đè địa chỉ QR bằng biến môi trường
`APP_BASE_URL`.
