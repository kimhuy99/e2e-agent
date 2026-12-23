# Đáp án lỗi cài sẵn của sample

Đáp án cho chế độ `SAMPLE_BUGS=on` của `sample/`. Agent không được đọc thư mục này khi sinh test case hay
chạy E2E (xem `.claude/rules/sample-answers.md`).

## Bật, tắt

Trong `sample/.env` đặt `SAMPLE_BUGS=on` rồi chạy `docker compose up -d`. Không cần build lại: `api` đọc biến
này lúc khởi động. Giá trị khác: `off` (mặc định), hoặc danh sách mã lỗi cách nhau bằng dấu phẩy (ví dụ
`B2,B4`) để bật riêng vài lỗi.

Cờ nằm ở `sample/backend/src/flags.ts`. Mỗi lỗi là một nhánh `has("B<n>")` trong code của `api`, nên agent
đọc kỹ code vẫn có thể tự tìm ra.

## Năm lỗi

| Mã | Chức năng | Hành vi đúng theo đặc tả | Hành vi sai khi bật | Case phát hiện |
| --- | --- | --- | --- | --- |
| B1 | Đăng ký | Email không phân biệt hoa thường: `ANH@example.com` khi đã có `anh@example.com` bị từ chối | Đăng ký thành công, tạo ra tài khoản thứ hai | Đăng ký lại email của tài khoản seed, viết hoa |
| B2 | Thêm, sửa công việc | Tiêu đề dài hơn 100 ký tự bị từ chối | Tiêu đề dài bao nhiêu cũng được lưu | Thêm công việc có tiêu đề 101 ký tự |
| B3 | Phân trang | Trang N trả các dòng (N−1)×10+1 đến N×10 | Offset lệch một trang: trang 1 bỏ qua 10 dòng mới nhất, trang cuối rỗng, danh sách có từ 10 kết quả trở xuống thì rỗng hoàn toàn | Mở trang 1 và trang cuối của tài khoản có 30 công việc; lọc ra ít hơn 11 kết quả |
| B4 | Sửa công việc | Đổi hạn chót thì lưu hạn mới | Bỏ qua thay đổi hạn chót, kể cả xoá hạn: hạn cũ được giữ | Sửa hạn chót rồi lưu, tải lại trang |
| B5 | Đánh dấu hoàn thành | Lưu trạng thái hoàn thành | Không lưu: ô tick hiện đã tick ngay trên giao diện, nhưng mất sau khi tải lại | Tick một dòng rồi tải lại trang |

Vì B3 nằm ở truy vấn danh sách nên khi bật toàn bộ, công việc vừa thêm không hiện ở trang nào khi sắp xếp
mặc định, dù số đếm tăng.

## Cách dùng để kiểm agent

1. Chạy vòng E2E bình thường (`SAMPLE_BUGS=off`): mọi case đạt.
2. Bật `SAMPLE_BUGS=on`, tạo lại dữ liệu, chạy lại đúng bộ case đó, không đổi kỳ vọng.
3. Đối chiếu các case thất bại với bảng trên. Một lỗi không có case nào thất bại nghĩa là bộ test chưa phủ
   hành vi đó.
