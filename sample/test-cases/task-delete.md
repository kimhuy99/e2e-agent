# Xoá công việc

- **Phạm vi:** hộp thoại "Xoá công việc" trên `/tasks`
- **Tags:** `@delete` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`); đã đăng nhập.
  Trừ `TC-DELETE-002`, các case dùng `binh@example.com`: danh sách của người này trống nên công việc của case là
  dòng duy nhất
- **Sắp xếp dữ liệu:** mỗi case tạo qua API một công việc có tiêu đề bắt đầu bằng `[E2E]-<timestamp>`, trong phiên đã
  đăng nhập của người dùng đó
- **Dọn dữ liệu:** sau mỗi case, xoá qua API mọi công việc còn lại có tiêu đề bắt đầu bằng `[E2E]-` của người dùng
  mà case dùng

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Người dùng danh sách trống | `binh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Người dùng có dữ liệu seed | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql`; chỉ `TC-DELETE-002` dùng |

---

### TC-DELETE-001: Xoá công việc thì dòng biến khỏi danh sách và API không còn trả công việc đó

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@delete @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** `binh@example.com` có một công việc tạo qua API với tiêu đề `[E2E]-<timestamp> việc xoá`;
  `<id>` là `id` của công việc đó
- **Nguồn:** Đặc tả → Xoá công việc. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm "Xoá [E2E]-<timestamp> việc xoá" | Hộp thoại "Xoá công việc" hiện câu hỏi "Bạn có chắc muốn xoá công việc này?" và tên công việc; có nút "Huỷ" và nút "Xoá" |
| 2 | Bấm "Xoá" trong hộp thoại | Hộp thoại đóng; thông báo "Đã xoá công việc" trong một phần tử `role="status"`; dòng biến khỏi danh sách |
| 3 | Gọi `GET /api/tasks/<id>` | Trả 404 với `error.code` là `NOT_FOUND` |
| 4 | Tải lại trang | Dòng không xuất hiện |

**Bằng chứng:** ảnh chụp sau bước 1 và 2; phản hồi API của bước 3; ảnh chụp sau bước 4
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-DELETE-002: Xoá dòng cuối của trang cuối thì danh sách về trang trước

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@delete @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Tiền điều kiện:** `anh@example.com` tạo qua API công việc `[E2E]-<timestamp> dòng cuối`; danh sách của người này
  lúc đó có 31 công việc
- **Nguồn:** Đặc tả → Xoá công việc. Đọc seed: 30 công việc của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, chọn "Sắp xếp" là "Cũ nhất", bấm "Trang sau" tới trang cuối | "Trang 4 / 4"; trang có đúng một dòng là công việc vừa tạo |
| 2 | Bấm "Xoá [E2E]-<timestamp> dòng cuối", bấm "Xoá" trong hộp thoại | Thông báo "Đã xoá công việc"; "Trang 3 / 3"; trang có đúng 10 dòng |

**Bằng chứng:** ảnh chụp sau bước 1 và 2
**Dọn dữ liệu:** theo phần chung của suite
