# Sửa công việc

- **Phạm vi:** form "Sửa công việc" trên `/tasks`
- **Tags:** `@edit` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`); đã đăng nhập.
  Trừ `TC-EDIT-002`, các case dùng `binh@example.com`: danh sách của người này trống nên công việc của case là
  dòng duy nhất
- **Sắp xếp dữ liệu:** mỗi case tạo qua API một công việc có tiêu đề bắt đầu bằng `[E2E]-<timestamp>`, trong phiên
  đã đăng nhập của người dùng đó, rồi ghi nhận `<id>` của công việc
- **Dọn dữ liệu:** sau mỗi case, xoá qua API mọi công việc có tiêu đề bắt đầu bằng `[E2E]-` của người dùng mà case dùng

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Người dùng danh sách trống | `binh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Người dùng có dữ liệu seed | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql`; chỉ `TC-EDIT-002` dùng |
| Hôm nay | ngày của server theo giờ UTC | tránh chạy sát 07:00 giờ Việt Nam (nửa đêm UTC), khi ngày UTC và ngày địa phương còn lệch nhau |

---

### TC-EDIT-001: Lưu thay đổi thì danh sách hiện dữ liệu mới và báo Đã cập nhật công việc

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@edit @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** `binh@example.com` có một công việc tạo qua API: tiêu đề `[E2E]-<timestamp> việc sửa`, mô tả
  `[E2E] mô tả cũ`, hạn chốt hôm nay + 20 ngày, ưu tiên `low`
- **Nguồn:** Đặc tả → Sửa công việc. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Sửa [E2E]-<timestamp> việc sửa" | Form "Sửa công việc" hiện, điền sẵn đúng tiêu đề, mô tả, hạn chốt hôm nay + 20 ngày và ưu tiên Thấp |
| 2 | Sửa Tiêu đề thành `[E2E]-<timestamp> việc đã sửa`, Mô tả `[E2E] mô tả mới`, Hạn chốt hôm nay + 50 ngày, Độ ưu tiên "Cao"; bấm "Lưu" | Form đóng; thông báo "Đã cập nhật công việc" trong một phần tử `role="status"` |
| 3 | Xem dòng của công việc | Tiêu đề và mô tả là dữ liệu mới; nhãn "Cao"; "Hạn:" của hôm nay + 50 ngày |
| 4 | Gọi `GET /api/tasks/<id>` | `title`, `description` đúng dữ liệu mới; `dueDate` là `YYYY-MM-DD` của hôm nay + 50 ngày; `priority` là `high` |

**Bằng chứng:** ảnh chụp sau bước 1, 2 và 3; phản hồi của bước 4
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-EDIT-002: Lưu ở trang cuối khi sắp xếp Cũ nhất thì giữ nguyên trang và cách sắp xếp

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@edit @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Tiền điều kiện:** `anh@example.com` tạo qua API công việc `[E2E]-<timestamp> việc ở trang cuối`; danh sách của
  người này lúc đó có 31 công việc
- **Nguồn:** Đặc tả → Sửa công việc (giữ nguyên trang và bộ lọc). Đọc seed: 30 công việc của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, chọn "Sắp xếp" là "Cũ nhất", bấm "Trang sau" tới trang cuối | "Trang 4 / 4"; trang có đúng một dòng là công việc vừa tạo |
| 2 | Bấm "Sửa [E2E]-<timestamp> việc ở trang cuối", đổi Tiêu đề thành `[E2E]-<timestamp> đã sửa ở trang cuối`, bấm "Lưu" | Thông báo "Đã cập nhật công việc"; vẫn là "Trang 4 / 4"; "Sắp xếp" vẫn là "Cũ nhất"; tiêu đề của dòng là dữ liệu mới |

**Bằng chứng:** ảnh chụp sau bước 1 và 2
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-EDIT-003: Xoá hết hạn chốt rồi lưu thì công việc không còn hạn chốt

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@edit @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** `binh@example.com` có một công việc tạo qua API: tiêu đề `[E2E]-<timestamp> bỏ hạn`, hạn chốt
  hôm nay + 20 ngày
- **Nguồn:** Đặc tả → Sửa công việc. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Sửa [E2E]-<timestamp> bỏ hạn" | Form "Sửa công việc" hiện, điền sẵn hạn chốt hôm nay + 20 ngày |
| 2 | Xoá hết giá trị ở trường Hạn chốt, bấm "Lưu" | Form đóng; thông báo "Đã cập nhật công việc"; dòng của công việc không còn chữ "Hạn:" |
| 3 | Gọi `GET /api/tasks/<id>` | `dueDate` là `null` |
| 4 | Tải lại trang | Dòng vẫn không có chữ "Hạn:" |

**Bằng chứng:** ảnh chụp sau bước 1, 2 và 4; phản hồi của bước 3
**Dọn dữ liệu:** theo phần chung của suite
