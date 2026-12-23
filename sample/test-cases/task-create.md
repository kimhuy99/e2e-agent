# Thêm công việc

- **Phạm vi:** form "Thêm công việc mới" trên `/tasks`
- **Tags:** `@create` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`); đã đăng nhập.
  Trừ `TC-CREATE-002`, các case dùng `binh@example.com`: danh sách của người này trống nên công việc vừa thêm là
  dòng duy nhất
- **Sắp xếp dữ liệu:** mỗi case tự tạo qua form một công việc có tiêu đề bắt đầu bằng `[E2E]-<timestamp>`
- **Dọn dữ liệu:** sau mỗi case, xoá qua API mọi công việc có tiêu đề bắt đầu bằng `[E2E]-` của người dùng mà case
  dùng. Quét cả khi case dừng giữa chừng, kể cả công việc bị tạo ra ở chỗ sản phẩm lẽ ra phải từ chối

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Người dùng danh sách trống | `binh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Người dùng có dữ liệu seed | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql`; chỉ `TC-CREATE-002` dùng |
| Hôm nay | ngày của server theo giờ UTC | tránh chạy sát 07:00 giờ Việt Nam (nửa đêm UTC), khi ngày UTC và ngày địa phương còn lệch nhau |
| Tên truy cập trên một dòng công việc | "Hoàn thành {tiêu đề}", "Sửa {tiêu đề}", "Xoá {tiêu đề}" | đặc tả → Trang danh sách |

---

### TC-CREATE-001: Lưu công việc mới thì công việc hiện trong danh sách với đúng dữ liệu đã nhập

- **Ưu tiên:** P0 · **Lớp dữ liệu:** C · **Tags:** `@create @smoke @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Nguồn:** Đặc tả → Thêm công việc; Trang danh sách. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Thêm công việc" | Form "Thêm công việc mới" hiện phía trên danh sách; có trường Tiêu đề, Mô tả, Hạn chót, Độ ưu tiên; Độ ưu tiên đang là "Vừa"; có nút "Lưu" và nút "Huỷ" |
| 2 | Nhập Tiêu đề `[E2E]-<timestamp> việc mới`, Mô tả `[E2E] mô tả kiểm thử`, Hạn chót hôm nay + 40 ngày, Độ ưu tiên "Cao"; bấm "Lưu" | Form đóng; thông báo "Đã thêm công việc" trong một phần tử `role="status"` |
| 3 | Xem dòng của công việc trong danh sách | Tiêu đề và mô tả đúng đã nhập; nhãn "Cao"; "Hạn: DD/MM/YYYY" của hôm nay + 40 ngày; ô tick chưa được tick; nút trên dòng có tên truy cập "Sửa [E2E]-<timestamp> việc mới" và "Xoá [E2E]-<timestamp> việc mới" |
| 4 | Tải lại trang | Dòng vẫn hiện với đúng dữ liệu |
| 5 | Gọi `GET /api/tasks?q=[E2E]-<timestamp> việc mới` | Trả đúng một mục: `completed` là `false`, `priority` là `high`, `dueDate` là `YYYY-MM-DD` của hôm nay + 40 ngày, `description` là `[E2E] mô tả kiểm thử` |

**Bằng chứng:** ảnh chụp sau bước 1, 2 và 3; phản hồi `POST /api/tasks` trả 201; phản hồi của bước 5
**Dọn dữ liệu:** xoá công việc qua API

---

### TC-CREATE-002: Thêm công việc khi đang ở trang sau thì danh sách về trang 1

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@create @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Thêm công việc. Đọc seed: 30 công việc của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, bấm "Trang sau" | "Trang 2 / 3" |
| 2 | Thêm công việc `[E2E]-<timestamp> về trang một` như bước 1 và 2 của `TC-CREATE-001` | Thông báo "Đã thêm công việc"; "Trang 1 / 4"; dòng đầu là công việc vừa thêm; "31 công việc" |

**Bằng chứng:** ảnh chụp sau bước 1 và 2
**Dọn dữ liệu:** xoá công việc qua API

---

### TC-CREATE-003: Tiêu đề chỉ có khoảng trắng thì bị từ chối và không tạo công việc

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@create @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** ghi nhận N là `total` của `GET /api/tasks` trong phiên của người dùng
- **Nguồn:** Đặc tả → Thêm công việc (tiêu đề bắt buộc, tính sau khi cắt khoảng trắng). Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Thêm công việc", nhập Tiêu đề là năm dấu cách, bấm "Lưu" | Form không đóng; dưới trường Tiêu đề hiện "Vui lòng nhập tiêu đề" trong một phần tử `role="alert"` |
| 2 | Gọi `GET /api/tasks` | `total` vẫn bằng N |

**Bằng chứng:** ảnh chụp sau bước 1; phản hồi `POST /api/tasks` trả 400 với `error.code` là `VALIDATION_ERROR`; `total` trước và sau case
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-CREATE-004: Tiêu đề quá 100 ký tự và mô tả quá 500 ký tự thì bị từ chối, mỗi trường một lỗi

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@create @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** ghi nhận N là `total` của `GET /api/tasks` trong phiên của người dùng
- **Nguồn:** Đặc tả → Thêm công việc; Quy ước hiển thị thông báo lỗi. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Thêm công việc"; nhập Tiêu đề dài 101 ký tự bắt đầu bằng `[E2E]-<timestamp>`, Mô tả dài 501 ký tự; bấm "Lưu" | Form không đóng; hai thông báo cùng hiện, mỗi cái một phần tử `role="alert"`: dưới Tiêu đề là "Tiêu đề không được quá 100 ký tự", dưới Mô tả là "Mô tả không được quá 500 ký tự"; hai trường giữ dữ liệu đã nhập |
| 2 | Gọi `GET /api/tasks` | `total` vẫn bằng N |

**Bằng chứng:** ảnh chụp sau bước 1; phản hồi `POST /api/tasks` trả 400 với `error.code` là `VALIDATION_ERROR` và `error.issues` có hai mục; `total` trước và sau case
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-CREATE-005: Hạn chốt trong quá khứ thì bị từ chối với thông báo Hạn chốt không được ở quá khứ

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@create @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** ghi nhận N là `total` của `GET /api/tasks` trong phiên của người dùng
- **Nguồn:** Đặc tả → Thêm công việc (hạn chốt bằng hôm nay hoặc sau). Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Thêm công việc"; nhập Tiêu đề `[E2E]-<timestamp> hạn trong quá khứ`, Hạn chốt hôm nay − 30 ngày; bấm "Lưu" | Form không đóng; dưới trường Hạn chót hiện "Hạn chót không được ở quá khứ" trong một phần tử `role="alert"`; tiêu đề giữ dữ liệu đã nhập |
| 2 | Gọi `GET /api/tasks` | `total` vẫn bằng N |

**Bằng chứng:** ảnh chụp sau bước 1; phản hồi `POST /api/tasks` trả 400 với `error.code` là `VALIDATION_ERROR`; `total` trước và sau case
**Dọn dữ liệu:** theo phần chung của suite
**Ghi chú:** dùng ngày cách xa hiện tại như đặc tả khuyên; biên hôm nay nêu ở mục Thiếu của `index.md`
