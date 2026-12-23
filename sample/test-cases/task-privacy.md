# Quyền trên công việc

- **Phạm vi:** mỗi người dùng chỉ thấy và thao tác trên công việc của mình, kể cả khi gọi thẳng API
- **Tags:** `@privacy` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`)
- **Sắp xếp dữ liệu:** trong phiên của `anh@example.com`, tạo qua API công việc `[E2E]-<timestamp> của Anh` với mô tả
  `[E2E] của Anh`; `<id>` là `id` của công việc đó
- **Dọn dữ liệu:** sau case, `anh@example.com` xoá công việc này qua API

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Chủ sở hữu công việc | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Người dùng khác | `binh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Gọi API trong phiên của một người dùng | request đi cùng cookie phiên của người đó, test không đọc và không chuyển cookie | `page.request` của runner; hoặc `fetch` chạy ngay trong trang đã đăng nhập |

---

### TC-PRIV-001: Người dùng khác không thấy và không sửa, xoá được công việc của người khác dù gọi thẳng API

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@privacy @seed-only @web`
- **Vai trò:** chủ sở hữu là `anh@example.com`; người dùng khác là `binh@example.com`
- **Nguồn:** Đặc tả → Quyền và lưu trữ; API tóm tả. Đọc seed: hai tài khoản `anh@example.com` và `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `binh@example.com`, mở `/tasks` | Không có dòng nào mang tiêu đề `[E2E]-<timestamp> của Anh` |
| 2 | Trong phiên của `binh@example.com`, gọi `GET /api/tasks/<id>` | Trả 404 với `error.code` là `NOT_FOUND` |
| 3 | Trong phiên của `binh@example.com`, gọi `PATCH /api/tasks/<id>` với `title` là `[E2E] bị người khác sửa` | Trả 404 |
| 4 | Trong phiên của `binh@example.com`, gọi `DELETE /api/tasks/<id>` | Trả 404 |
| 5 | Trong phiên của `anh@example.com`, gọi `GET /api/tasks/<id>` | Trả 200; `title` vẫn là `[E2E]-<timestamp> của Anh` |
| 6 | Đăng nhập `anh@example.com`, mở `/tasks` | Dòng `[E2E]-<timestamp> của Anh` vẫn hiện |

**Bằng chứng:** ảnh chụp sau bước 1 và 6; phản hồi API của bước 2, 3, 4 và 5
**Dọn dữ liệu:** theo phần chung của suite
