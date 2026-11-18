Web quản lý sinh viên bằng Streamlit.

- Tạo lịch theo học phần, ngày, giờ và phòng học.
- Mỗi buổi học có mã QR riêng; quét mã để mở trang xác nhận có mặt.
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

Để mã QR dùng được trên điện thoại hoặc thiết bị khác, đặt biến môi trường
`APP_BASE_URL` thành địa chỉ mà thiết bị đó truy cập được, ví dụ:
`http://192.168.1.10:8501`.
