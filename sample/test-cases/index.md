# Test case: sample (Việc cần làm)

- **Stack:** `sample/` · dựng cho một vòng bằng `tools/stack sample up --yes`
- **Cập nhật:** 2026-12-22 · sinh bộ case đầu tiên · viết spec cho cả 31 case: sửa kỳ vọng ở `TC-CREATE-002`
  (31 công việc chia 4 trang, không phải 3), ở `TC-LIST-008` (bước 6 còn lọc Chưa hoàn thành nên là 13 công việc,
  không phải 15) và ở `TC-SIGNUP-002` (lỗi email trùng hiện ở đầu form, không dưới trường Email); ghi tên file
  spec của từng suite ở bảng Suite
- **Nguồn sự thật:** `sample/README.md` mục **Đặc tả** (mọi kỳ vọng); dữ liệu nền và tài khoản ở
  `sample/db/02-seed.sql`; hợp đồng API ở mục **API tóm tắt** của README

Mọi case thuộc tầng E2E. Kỳ vọng lấy từ đặc tả, không lấy từ hành vi đang chạy của stack: chế độ lỗi cài sẵn
(`SAMPLE_BUGS=on`) không đổi kỳ vọng của case nào.

## Suite

| Suite | File | Case | P0 | Lớp dữ liệu | Ghi chú |
|---|---|---|---|---|---|
| Đăng nhập, đăng xuất và phiên | `sign-in.md` | 6 | 1 | A, C | spec `sign-in.spec.ts`; `TC-AUTH-006` tắt bật lại stack giữa chừng |
| Đăng ký | `sign-up.md` | 3 | 0 | D | spec `sign-up.spec.ts`; tài khoản do case tạo không xoá được |
| Xem, tìm kiếm, lọc, sắp xếp, phân trang | `task-list.md` | 8 | 0 | A, C | spec `task-list.spec.ts`; 7 case đọc số đếm của seed |
| Thêm công việc | `task-create.md` | 5 | 1 | C | spec `task-create.spec.ts` |
| Sửa công việc | `task-edit.md` | 3 | 0 | C | spec `task-edit.spec.ts` |
| Đánh dấu hoàn thành | `task-complete.md` | 3 | 1 | C | spec `task-complete.spec.ts`; `TC-DONE-003` tick rồi trả lại một dòng seed |
| Xoá công việc | `task-delete.md` | 2 | 0 | C | spec `task-delete.spec.ts` |
| Quyền trên công việc | `task-privacy.md` | 1 | 0 | C | spec `task-privacy.spec.ts` |

Tổng 31 case: 3 P0 (`TC-AUTH-001`, `TC-CREATE-001`, `TC-DONE-001` là bộ smoke, mang tag `@smoke`) và 28 P1.

## Tài khoản

| Vai trò | Tài khoản | Dùng cho | Nguồn |
|---|---|---|---|
| Người dùng có dữ liệu seed | `anh@example.com` / `password123` | `sign-in.md` và các case đọc số đếm của seed | seed `sample/db/02-seed.sql` |
| Người dùng danh sách trống | `binh@example.com` / `password123` | các case tự tạo công việc, `task-privacy.md` | seed `sample/db/02-seed.sql` |
| Người dùng mới | `e2e-<timestamp>@example.com` / `E2e-Fake-Pass-2026` | `sign-up.md` | do `TC-SIGNUP-001` tạo |

## Ma trận phủ

| Yêu cầu / luồng | Case |
|---|---|
| Điều hướng: chưa đăng nhập mở `/` hoặc `/tasks` thì tới `/login` | `TC-AUTH-005` |
| Điều hướng: đã đăng nhập mở `/login` hoặc `/register` thì tới `/tasks` | (chưa có: sai cũng không mất dữ liệu hay quyền) |
| Điều hướng: đường dẫn không tồn tại hiện Trang không tìm thấy, có link Về trang chủ | (kiểm chứng bằng trình duyệt, không thành case) |
| Phiên giữ nguyên khi tải lại trang và khi tắt bật stack | `TC-AUTH-001`, `TC-AUTH-006` |
| Phiên có hiệu lực 7 ngày | (chưa có: cần cách dịch chuyển thời gian) |
| Đăng ký thành công: tạo tài khoản, đăng nhập luôn, danh sách trống | `TC-SIGNUP-001` |
| Đăng ký: email đã có người dùng khác dùng, không phân biệt hoa thường | `TC-SIGNUP-002` |
| Đăng ký: trường bắt buộc và đúng dạng; nhiều trường sai hiện đủ lỗi; giữ dữ liệu đã nhập | `TC-SIGNUP-003` |
| Đăng ký: giới hạn độ dài tên (50) và mật khẩu (8 đến 72) | (chưa có: ca biên, chưa từng có bug) |
| Đăng nhập đúng thì tới `/tasks` | `TC-AUTH-001` |
| Đăng nhập: sai email hoặc mật khẩu | `TC-AUTH-003` |
| Đăng nhập: email không phân biệt hoa thường | `TC-AUTH-002` |
| Đăng nhập: mật khẩu phân biệt hoa thường | `TC-AUTH-003` |
| Đăng xuất | `TC-AUTH-004` |
| Danh sách: tiêu đề trang, dòng chào | `TC-AUTH-001` |
| Danh sách: thành phần của một dòng (nhãn ưu tiên, hạn chót, mô tả, tên truy cập của nút) | `TC-CREATE-001` |
| Danh sách: nhãn Quá hạn | `TC-LIST-001`, `TC-DONE-003` |
| Danh sách: công việc đã hoàn thành có ô tick và tiêu đề gạch ngang | `TC-DONE-001` |
| Tìm kiếm theo tiêu đề | `TC-LIST-003` |
| Lọc kết hợp nhiều điều kiện; số công việc tính sau khi lọc | `TC-LIST-004` |
| Bốn cách sắp xếp | `TC-LIST-005`, `TC-LIST-006`, `TC-LIST-007` |
| Đổi tìm kiếm, lọc, sắp xếp thì về trang 1 | `TC-LIST-008` |
| Phân trang: 10 dòng mỗi trang, dòng Trang X / Y, nút chuyển trang | `TC-LIST-002` |
| Hai thông báo khi danh sách trống | `TC-SIGNUP-001`, `TC-LIST-003` |
| Thêm công việc: mở form, các trường, ưu tiên mặc định | `TC-CREATE-001` |
| Thêm công việc: tiêu đề bắt buộc, tính sau khi cắt khoảng trắng | `TC-CREATE-003` |
| Thêm công việc: giới hạn độ dài tiêu đề và mô tả | `TC-CREATE-004` |
| Thêm công việc: hạn chốt từ hôm nay trở đi | `TC-CREATE-005` |
| Thêm công việc: lưu thành công và về trang 1 | `TC-CREATE-001`, `TC-CREATE-002` |
| Sửa công việc: form điền sẵn, lưu thành công | `TC-EDIT-001` |
| Sửa công việc: giữ nguyên trang và bộ lọc sau khi lưu | `TC-EDIT-002` |
| Sửa công việc: xoá hạn chốt | `TC-EDIT-003` |
| Đánh dấu hoàn thành: lưu ngay, giữ sau khi tải lại và sau khi tắt bật stack | `TC-DONE-001`, `TC-AUTH-006` |
| Đánh dấu hoàn thành: đang lọc thì dòng không còn khớp biến khỏi danh sách | `TC-DONE-002` |
| Xoá công việc: hộp thoại xác nhận, xoá thành công | `TC-DELETE-001` |
| Xoá công việc: dòng cuối của trang cuối thì về trang trước | `TC-DELETE-002` |
| Quyền: chỉ thấy và thao tác trên công việc của mình, kể cả qua API | `TC-PRIV-001` |
| Lưu trữ: dữ liệu giữ nguyên khi tắt bật lại stack | `TC-AUTH-006` |
| API: chưa đăng nhập thì trả 401 | `TC-AUTH-005` |

## Thiếu

- Nút "Huỷ" của ba form và của hộp thoại xoá, và thông báo thành công hiện tới lần mở form tiếp theo: chưa qua cổng
  câu 2 (sai cũng không mất dữ liệu hay quyền) nên chưa có case.
- Hạn chót không phải ngày hợp lệ (ví dụ 30 tháng 2): chưa có case E2E vì ô nhập ngày của trình duyệt thường chặn
  trước; thuộc tầng unit, chưa viết.
- Biên hôm nay của hạn chốt (hôm nay được nhận, hôm qua bị từ chối): chưa có. Server tính hôm nay theo UTC nên kết
  quả phụ thuộc giờ chạy, và đặc tả khuyên test dùng ngày cách xa hiện tại.
- Chưa kiểm trên stack ô Hạn chốt có nhận ngày trong quá khứ hay không. Nếu trình duyệt chặn trước thì lỗi
  "Hạn chốt không được ở quá khứ" ở `TC-CREATE-005` không quan sát được qua giao diện, và case đó Bị chặn.
- Form Sửa không có case kiểm tra dữ liệu riêng: giả định dùng chung luật với form Thêm (`TC-CREATE-003`,
  `TC-CREATE-004`, `TC-CREATE-005`).
- Hiệu lực phiên 7 ngày: chưa có, cần cách dịch chuyển thời gian của stack.
- Sau đăng xuất, cookie phiên cũ có còn được server chấp nhận không: chưa có. Cần giữ lại cookie để gọi API, mà
  luật của tester cấm đọc và chuyển token xác thực trong spec.
- Tài khoản: hai vai trò đã có trong seed. Người dùng mới do case tự đăng ký; stack không có API xoá người dùng.
- Hệ thống ngoài: stack không gọi mail, SMS, thanh toán hay vendor, nên không có case lớp E và không cần simulator.
