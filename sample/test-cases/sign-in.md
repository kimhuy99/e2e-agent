# Đăng nhập, đăng xuất và phiên

- **Phạm vi:** trang `/login`, nút Đăng xuất, phiên đăng nhập, và việc chặn người chưa đăng nhập
- **Tags:** `@auth` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`); mỗi case
  bắt đầu bằng một phiên làm việc trình duyệt mới, chưa đăng nhập, trừ khi case nêu khác
- **Sắp xếp dữ liệu:** không tạo gì, trừ `TC-AUTH-006` tạo một công việc `[E2E]-<timestamp> giữ lại`
- **Dọn dữ liệu:** sau `TC-AUTH-006`, xoá qua API mọi công việc của `anh@example.com` có tiêu đề bắt đầu bằng
  `[E2E]-`

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Giao diện | `http://localhost:<WEB_PORT>`, mặc định `5180` | dòng `App:` trong `tools/stack sample status` |
| Tài khoản người dùng | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Phiên | cookie `session` do `POST /api/auth/login` cấp | trình duyệt tự giữ; test không đọc, không chuyển cookie |

---

### TC-AUTH-001: Đăng nhập đúng thì vào trang Việc cần làm với đúng người dùng

- **Ưu tiên:** P0 · **Lớp dữ liệu:** A · **Tags:** `@auth @smoke @seed-only @web`
- **Vai trò:** người dùng có công việc
- **Tiền điều kiện:** chưa đăng nhập
- **Nguồn:** Đặc tả → Đăng nhập, đăng xuất; Điều hướng và phiên đăng nhập. Đọc seed: tài khoản `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/login` | Trang đăng nhập hiện trường Email, trường Mật khẩu, nút "Đăng nhập" |
| 2 | Nhập Email `anh@example.com`, Mật khẩu `password123`, bấm "Đăng nhập" | Chuyển tới `/tasks`; tiêu đề trang "Việc cần làm"; dòng chào có dạng "Xin chào, {tên} ({email})" với tên là Anh và email là `anh@example.com` |
| 3 | Tải lại trang | Vẫn ở `/tasks`; dòng chào không đổi |

**Bằng chứng:** ảnh chụp sau bước 2 và 3; URL sau bước 2; phản hồi `POST /api/auth/login` trả 200
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-AUTH-002: Nhập email viết in hoa vẫn đăng nhập được

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@auth @seed-only @web`
- **Vai trò:** người dùng có công việc
- **Tiền điều kiện:** chưa đăng nhập
- **Nguồn:** Đặc tả → Đăng nhập, đăng xuất (email không phân biệt hoa thường). Đọc seed: tài khoản `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/login`, nhập Email `ANH@EXAMPLE.COM`, Mật khẩu `password123`, bấm "Đăng nhập" | Chuyển tới `/tasks`; dòng chào có dạng "Xin chào, {tên} ({email})" với tên là Anh và email là `anh@example.com` |

**Bằng chứng:** ảnh chụp sau bước 1; URL sau bước 1
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-AUTH-003: Sai mật khẩu thì báo Email hoặc mật khẩu không đúng và ở lại trang đăng nhập

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@auth @seed-only @web`
- **Vai trò:** người dùng có công việc
- **Tiền điều kiện:** chưa đăng nhập
- **Nguồn:** Đặc tả → Đăng nhập, đăng xuất (mật khẩu phân biệt hoa thường). Đọc seed: tài khoản `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/login`, nhập Email `anh@example.com`, Mật khẩu `Password123`, bấm "Đăng nhập" | Ở lại `/login`; đầu form hiện "Email hoặc mật khẩu không đúng" trong một phần tử `role="alert"`; dưới hai trường không có thông báo lỗi |
| 2 | Mở `/tasks` | Bị chuyển về `/login` (không tạo phiên) |

**Bằng chứng:** ảnh chụp sau bước 1; phản hồi `POST /api/auth/login` trả 401 với `error.code` là `INVALID_CREDENTIALS`
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-AUTH-004: Đăng xuất thì về trang đăng nhập và không vào lại danh sách được

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@auth @seed-only @web`
- **Vai trò:** người dùng có công việc
- **Tiền điều kiện:** đã đăng nhập bằng `anh@example.com`
- **Nguồn:** Đặc tả → Đăng nhập, đăng xuất. Đọc seed: tài khoản `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Đăng xuất" ở trang `/tasks` | Chuyển tới `/login` |
| 2 | Mở `/tasks` | Bị chuyển về `/login` |

**Bằng chứng:** ảnh chụp sau bước 1 và 2; phản hồi `POST /api/auth/logout` trả 204
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-AUTH-005: Chưa đăng nhập thì không xem được công việc dù mở trang hay gọi API

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@auth @web`
- **Vai trò:** người chưa đăng nhập
- **Tiền điều kiện:** chưa đăng nhập
- **Nguồn:** Đặc tả → Điều hướng và phiên đăng nhập; Quyền và lưu trữ; API tóm tả

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/tasks` | Bị chuyển về `/login` |
| 2 | Gọi `GET /api/tasks` không kèm cookie phiên | Trả 401 với `error.code` là `UNAUTHENTICATED` |
| 3 | Mở `/` | Bị chuyển về `/login` |

**Bằng chứng:** ảnh chụp sau bước 1 và 3; phản hồi API của bước 2
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-AUTH-006: Tắt bật lại stack thì phiên còn hiệu lực và công việc đã tạo vẫn còn

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@auth @seed-only @web`
- **Vai trò:** người dùng có công việc
- **Tiền điều kiện:** đã đăng nhập bằng `anh@example.com`
- **Nguồn:** Đặc tả → Điều hướng và phiên đăng nhập; Đánh dấu hoàn thành; Quyền và lưu trữ. Đọc seed: tài khoản `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Thêm công việc `[E2E]-<timestamp> giữ lại` với hạn chót hôm nay + 40 ngày và độ ưu tiên Cao, qua form Thêm công việc | Thông báo "Đã thêm công việc"; dòng của công việc hiện trong danh sách |
| 2 | Tắt rồi bật lại stack bằng `tools/stack sample stop` và `tools/stack sample start`; không chạy `reset` | `tools/stack sample gate` đạt; dữ liệu không bị tạo lại |
| 3 | Tải lại `/tasks` trong trình duyệt | Vẫn ở `/tasks`, không bị chuyển về `/login`; dòng chào không đổi |
| 4 | Xem dòng `[E2E]-<timestamp> giữ lại` | Vẫn hiện; đúng "Hạn: DD/MM/YYYY" của hôm nay + 40 ngày và nhãn "Cao" |

**Bằng chứng:** ảnh chụp sau bước 4; output của `tools/stack sample status` và `tools/stack sample gate` sau bước 2; phản hồi `GET /api/tasks?q=[E2E]-<timestamp> giữ lại`
**Dọn dữ liệu:** xoá công việc qua API
**Ghi chú:** bước 2 chạy lệnh của stack trên máy host, không làm được từ trong trình duyệt; khi viết spec cần một helper gọi `tools/stack`
