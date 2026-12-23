# Đăng ký

- **Phạm vi:** trang `/register`
- **Tags:** `@signup` `@auth` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`); mỗi case
  bắt đầu bằng một phiên làm việc trình duyệt mới, chưa đăng nhập
- **Sắp xếp dữ liệu:** không tạo gì trước; `TC-SIGNUP-001` tự đăng ký một tài khoản mới
- **Dọn dữ liệu:** không dọn được (lớp D): stack không có API xoá người dùng. Tài khoản `e2e-<timestamp>@example.com`
  tích luỹ trong dữ liệu test và biến mất khi tạo lại dữ liệu mỗi vòng

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Giao diện | `http://localhost:<WEB_PORT>`, mặc định `5180` | dòng `App:` trong `tools/stack sample status` |
| Email đã có người dùng khác dùng | `anh@example.com` | seed `sample/db/02-seed.sql` |
| Tài khoản do case tạo | `e2e-<timestamp>@example.com` / `E2e-Fake-Pass-2026` | tự đăng ký trong `TC-SIGNUP-001` |

---

### TC-SIGNUP-001: Đăng ký với dữ liệu hợp lệ thì tạo tài khoản, đăng nhập luôn và mở danh sách trống

- **Ưu tiên:** P1 · **Lớp dữ liệu:** D · **Tags:** `@signup @web`
- **Vai trò:** người dùng mới
- **Nguồn:** Đặc tả → Đăng ký; Tìm kiếm, lọc, sắp xếp, phân trang (thông báo khi không có công việc)

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/register` | Form hiện trường Tên, Email, Mật khẩu, nút "Đăng ký", link "Đăng nhập" |
| 2 | Nhập Tên `E2E Mới`, Email `e2e-<timestamp>@example.com`, Mật khẩu `E2e-Fake-Pass-2026`, bấm "Đăng ký" | Chuyển tới `/tasks`; dòng chào có dạng "Xin chào, {tên} ({email})" với tên là E2E Mới và email vừa đăng ký; danh sách hiện "Chưa có công việc nào" |
| 3 | Tải lại trang | Vẫn ở `/tasks` (đã đăng nhập luôn) |

**Bằng chứng:** ảnh chụp sau bước 2 và 3; phản hồi `POST /api/auth/register` trả 201
**Dọn dữ liệu:** không xoá được tài khoản (lớp D)

---

### TC-SIGNUP-002: Đăng ký với email đã có người dùng khác dùng thì bị từ chối dù khác cách viết hoa thường

- **Ưu tiên:** P1 · **Lớp dữ liệu:** D · **Tags:** `@signup @seed-only @web`
- **Vai trò:** người dùng mới
- **Nguồn:** Đặc tả → Đăng ký (email không trùng, không phân biệt hoa thường). Đọc seed: email đã dùng `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/register`, nhập Tên `E2E Trùng`, Email `ANH@EXAMPLE.COM`, Mật khẩu `E2e-Fake-Pass-2026`, bấm "Đăng ký" | Ở lại `/register`; form hiện "Email này đã được sử dụng" trong một phần tử `role="alert"`; ba trường giữ dữ liệu đã nhập |
| 2 | Mở `/tasks` | Bị chuyển về `/login` (không tạo tài khoản, không đăng nhập) |

**Bằng chứng:** ảnh chụp sau bước 1; phản hồi `POST /api/auth/register` trả 409 với `error.code` là `EMAIL_TAKEN`
**Dọn dữ liệu:** không cần khi sản phẩm đúng; nếu tài khoản vẫn bị tạo thì không xoá được (lớp D)

---

### TC-SIGNUP-003: Gửi đăng ký với ba trường cùng sai thì mỗi trường hiện đúng lỗi và giữ dữ liệu đã nhập

- **Ưu tiên:** P1 · **Lớp dữ liệu:** D · **Tags:** `@signup @web`
- **Vai trò:** người dùng mới
- **Nguồn:** Đặc tả → Quy ước hiển thị thông báo lỗi; Đăng ký

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/register`, để trống Tên, nhập Email `khong-phai-email`, Mật khẩu `ngan`, bấm "Đăng ký" | Ở lại `/register`; ba thông báo cùng hiện, mỗi cái một phần tử `role="alert"`: dưới Tên là "Vui lòng nhập tên", dưới Email là "Email không hợp lệ", dưới Mật khẩu là "Mật khẩu phải từ 8 đến 72 ký tự"; trường Email và Mật khẩu giữ dữ liệu đã nhập |
| 2 | Mở `/tasks` | Bị chuyển về `/login` (không tạo tài khoản) |

**Bằng chứng:** ảnh chụp sau bước 1; phản hồi `POST /api/auth/register` trả 400 với `error.code` là `VALIDATION_ERROR` và `error.issues` có ba mục
**Dọn dữ liệu:** không cần khi sản phẩm đúng; nếu tài khoản vẫn bị tạo thì không xoá được (lớp D)
