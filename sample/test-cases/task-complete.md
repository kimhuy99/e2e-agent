# Đánh dấu hoàn thành

- **Phạm vi:** đánh dấu hoàn thành trên trang `/tasks` và ảnh hưởng của nó tới danh sách
- **Tags:** `@complete` `@web`
- **Tiền điều kiện chung:** stack đã dựng và qua cổng trong vòng này (`tools/stack sample up --yes`); đã đăng nhập.
  Trừ `TC-DONE-003`, các case dùng `binh@example.com`: danh sách của người này trống nên chỉ có công việc của case
- **Sắp xếp dữ liệu:** mỗi case tạo qua API các công việc có tiêu đề bắt đầu bằng `[E2E]-<timestamp>`, trong phiên đã
  đăng nhập của người dùng đó
- **Dọn dữ liệu:** sau mỗi case, xoá qua API mọi công việc có tiêu đề bắt đầu bằng `[E2E]-`. `TC-DONE-003` đụng tới
  một dòng seed nên có cách trả dữ liệu riêng, ghi ở case đó

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Người dùng danh sách trống | `binh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Người dùng có dữ liệu seed | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql`; chỉ `TC-DONE-003` dùng |
| Tên truy cập của ô tick | "Hoàn thành {tiêu đề}" | đặc tả → Trang danh sách |

---

### TC-DONE-001: Tick một dòng thì công việc thành đã hoàn thành ngay và giữ nguyên sau khi tải lại

- **Ưu tiên:** P0 · **Lớp dữ liệu:** C · **Tags:** `@complete @smoke @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** `binh@example.com` có một công việc tạo qua API: tiêu đề `[E2E]-<timestamp> việc đánh dấu`,
  hạn chốt hôm nay + 15 ngày
- **Nguồn:** Đặc tả → Đánh dấu hoàn thành. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Bấm ô tick "Hoàn thành [E2E]-<timestamp> việc đánh dấu" | Ô được tick; tiêu đề gạch ngang; không cần tải lại trang |
| 2 | Tải lại trang | Ô vẫn được tick; tiêu đề vẫn gạch ngang |
| 3 | Gọi `GET /api/tasks/<id>` | `completed` là `true` |
| 4 | Bấm lại ô tick | Ô không còn được tick; tiêu đề không gạch ngang |
| 5 | Tải lại trang, gọi `GET /api/tasks/<id>` | Ô không được tick; `completed` là `false` |

**Bằng chứng:** ảnh chụp sau bước 1, 2 và 4; phản hồi API của bước 3 và 5
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-DONE-002: Đang lọc theo trạng thái thì tick hoặc bỏ tick làm dòng không còn khớp biến khỏi danh sách

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@complete @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** `binh@example.com` có hai công việc tạo qua API: X với tiêu đề `[E2E]-<timestamp> việc đã xong`,
  đã được đánh dấu hoàn thành qua `PATCH /api/tasks/<id>` với `completed` là `true`; Y với tiêu đề
  `[E2E]-<timestamp> việc chưa xong`, chưa hoàn thành
- **Nguồn:** Đặc tả → Đánh dấu hoàn thành. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Chọn "Trạng thái" là "Chưa hoàn thành" | Danh sách có đúng dòng Y; "1 công việc" |
| 2 | Bấm ô tick "Hoàn thành [E2E]-<timestamp> việc chưa xong" | Dòng Y biến khỏi danh sách; "0 công việc"; hiện "Không có công việc nào khớp với bộ lọc" |
| 3 | Chọn "Trạng thái" là "Đã hoàn thành" | Danh sách có đúng hai dòng X và Y; ô tick của cả hai được tick; "2 công việc" |
| 4 | Bấm ô tick của Y | Dòng Y biến khỏi danh sách; chỉ còn dòng X; "1 công việc" |

**Bằng chứng:** ảnh chụp sau mỗi bước từ 1 đến 4
**Dọn dữ liệu:** theo phần chung của suite

---

### TC-DONE-003: Công việc đã hoàn thành không mang nhãn Quá hạn dù hạn chốt trong quá khứ

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@complete @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Tiền điều kiện:** dòng "Nâng cấp máy chủ staging" của `anh@example.com` chưa hoàn thành và có nhãn "Quá hạn".
  Nếu lần chạy trước dừng giữa chừng và để dòng này ở trạng thái đã hoàn thành thì bỏ tick trước khi chạy
- **Nguồn:** Đặc tả → Trang danh sách. Đọc seed: công việc quá hạn "Nâng cấp máy chủ staging"

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, bấm ô tick "Hoàn thành Nâng cấp máy chủ staging" | Nhãn "Quá hạn" biến khỏi dòng; ô được tick; tiêu đề gạch ngang; dòng vẫn hiện "Hạn:" |
| 2 | Tải lại trang | Dòng vẫn không có nhãn "Quá hạn" |
| 3 | Bấm lại ô tick | Dòng trở lại chưa hoàn thành; nhãn "Quá hạn" hiện lại |

**Bằng chứng:** ảnh chụp sau bước 1, 2 và 3
**Dọn dữ liệu:** dòng này là dữ liệu seed. Nếu case dừng ở bước 1 hoặc 2, gọi `PATCH /api/tasks/<id>` với `completed` là `false` để trả lại trước khi chạy case khác
**Ghi chú:** đây là nửa "chưa hoàn thành" của quy tắc ở `TC-LIST-001`. Form không cho tạo hạn chốt trong quá khứ, nên cách kiểm duy nhất là tick một dòng seed rồi trả lại
