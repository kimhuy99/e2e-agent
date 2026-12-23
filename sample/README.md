# Sample: Việc cần làm

App quản lý công việc cá nhân, có đăng nhập. Dùng để chạy thử agent và flow E2E: sinh test case từ
đặc tả ở mục **Đặc tả**, dựng stack bằng Docker Compose, rồi test trên stack đó.

## Stack

| Service | Thành phần | Cổng |
| --- | --- | --- |
| `web` | React 19 + Vite, bản build tĩnh serve bằng Nginx; Nginx chuyển tiếp `/api` sang `api` | `${WEB_PORT}` trên máy host, mặc định `5180` |
| `api` | Node 26 + Express 5, TypeScript chạy trực tiếp | `3000`, chỉ trong mạng nội bộ |
| `db` | PostgreSQL 18 | `5432`, chỉ trong mạng nội bộ |

Thứ tự khởi động: `db` healthy → `api` healthy → `web`.

## Lệnh

Vòng E2E dùng `tools/stack` (chạy từ gốc repo, tài liệu ở `tools/README.md`): manifest `e2e-stack.yml` trong thư mục này
khai báo cách tạo lại dữ liệu, các nhóm service và cổng của stack. Ví dụ `tools/stack sample up --yes`.

Chạy tay thì dùng Docker Compose, trong thư mục `sample/`. Cấu hình qua file `.env` (copy từ `.env.example`).

| Việc | Lệnh |
| --- | --- |
| Build image và bật stack | `docker compose up -d --build` |
| Trạng thái, health của từng service | `docker compose ps` |
| Xem log | `docker compose logs -f <service>` |
| Tắt, bật; dữ liệu giữ nguyên | `docker compose stop`, `docker compose start` |
| Tắt và gỡ container; dữ liệu vẫn còn trong volume | `docker compose down` |
| Tạo lại dữ liệu về seed | Lệnh reset ở dưới |
| Kiểm tra sức khoẻ | `curl http://localhost:<WEB_PORT>/api/health` |

Lệnh reset:

```bash
docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /docker-entrypoint-initdb.d/02-seed.sql'
```

- Dữ liệu nằm trong volume `e2e-sample_db-data`. Lần đầu (DB trống), `db/01-schema.sql` và `db/02-seed.sql` được nạp tự động.
- Reset xoá toàn bộ người dùng và công việc rồi nạp lại seed. Reset xong nên đăng nhập lại.
- Đổi file trong `backend/`, `frontend/` thì cần `docker compose up -d --build`. Đổi `.env` thì chỉ cần `docker compose up -d`.

## Cấu hình

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `WEB_PORT` | `5180` | Cổng của giao diện trên máy host |
| `SAMPLE_BUGS` | `off` | `on`: bật chế độ lỗi cài sẵn, xem mục cuối |

## Tài khoản và dữ liệu seed

Tài khoản và công việc trong seed đều là dữ liệu giả.

| Email | Mật khẩu | Tên | Số công việc |
| --- | --- | --- | --- |
| `anh@example.com` | `password123` | Anh | 30 |
| `binh@example.com` | `password123` | Bình | 0 |

Dữ liệu của Anh (nguồn sự thật là `db/02-seed.sql`):

- 30 công việc: 7 đã hoàn thành, 23 chưa hoàn thành.
- Ưu tiên: 9 cao, 11 vừa, 10 thấp.
- Hạn chót tính tương đối so với ngày nạp seed. Có 3 công việc quá hạn (chưa hoàn thành, hạn trước
  hôm nay): "Sửa lỗi đăng nhập trên mobile", "Sửa lỗi hiển thị bảng giá", "Nâng cấp máy chủ staging".
- "Lên kế hoạch kỳ nghỉ" là công việc mới nhất, "Soạn báo cáo tháng" là cũ nhất.

## Vai trò và lối vào

| Vai trò | Lối vào | Làm được gì |
| --- | --- | --- |
| Chưa đăng nhập | `/login`, `/register` | Đăng ký, đăng nhập |
| Người dùng | `/tasks` | Xem, thêm, sửa, xoá, đánh dấu hoàn thành công việc của mình |

- Giao diện: `http://localhost:<WEB_PORT>`.
- API: cùng origin với giao diện, tiền tố `/api` (tóm tắt ở cuối file).

## Đặc tả

Quy ước hiển thị thông báo lỗi: lỗi thuộc một trường hiện ngay dưới trường đó; lỗi không thuộc trường nào
hiện ở đầu form. Mỗi thông báo lỗi là một phần tử `role="alert"`; thông báo thành công là `role="status"`.
Form giữ nguyên dữ liệu người dùng đã nhập khi báo lỗi.

### Điều hướng và phiên đăng nhập

- Chưa đăng nhập mà mở `/` hoặc `/tasks` thì chuyển tới `/login`.
- Đã đăng nhập mà mở `/login` hoặc `/register` thì chuyển tới `/tasks`.
- Đường dẫn không tồn tại hiện trang "Trang không tìm thấy", có link "Về trang chủ" dẫn về `/tasks`.
- Phiên đăng nhập lưu trong cookie, hiệu lực 7 ngày, giữ nguyên khi tải lại trang và khi restart stack.

### Đăng ký

Trang `/register`: các trường Tên, Email, Mật khẩu; nút "Đăng ký"; link "Đăng nhập". Việc kiểm tra dữ liệu
do server thực hiện, trình duyệt không chặn trước.

| Trường | Quy tắc | Thông báo khi sai |
| --- | --- | --- |
| Tên | Bắt buộc, tối đa 50 ký tự | "Vui lòng nhập tên", "Tên không được quá 50 ký tự" |
| Email | Bắt buộc, dạng email hợp lệ, không phân biệt hoa thường | "Email không hợp lệ" |
| Email đã có người dùng khác dùng | Không trùng | "Email này đã được sử dụng" |
| Mật khẩu | Từ 8 đến 72 ký tự | "Mật khẩu phải từ 8 đến 72 ký tự" |

- Gửi form khi nhiều trường cùng sai thì hiện đủ các lỗi.
- Đăng ký thành công: tài khoản được tạo, đăng nhập luôn, chuyển tới `/tasks`, danh sách trống.

### Đăng nhập, đăng xuất

Trang `/login`: các trường Email, Mật khẩu; nút "Đăng nhập"; link "Đăng ký".

- Email không phân biệt hoa thường; mật khẩu phân biệt hoa thường.
- Sai email hoặc mật khẩu: hiện "Email hoặc mật khẩu không đúng", ở lại `/login`.
- Đúng: chuyển tới `/tasks`.
- Nút "Đăng xuất" ở trang danh sách: kết thúc phiên, chuyển tới `/login`. Mở `/tasks` sau đó bị chuyển về `/login`.

### Trang danh sách

- Tiêu đề trang: "Việc cần làm". Dòng chào: "Xin chào, {tên} ({email})".
- Mỗi dòng có: ô tick, tiêu đề, nhãn ưu tiên (Thấp, Vừa, Cao), "Hạn: DD/MM/YYYY" nếu có hạn chót, mô tả nếu có,
  nút "Sửa", nút "Xoá".
- Công việc chưa hoàn thành có hạn chót trước hôm nay mang thêm nhãn "Quá hạn".
- Công việc đã hoàn thành hiện ô tick được tick và tiêu đề gạch ngang.
- Tên truy cập (accessible name) của các nút trên mỗi dòng: "Hoàn thành {tiêu đề}" (ô tick), "Sửa {tiêu đề}", "Xoá {tiêu đề}".

### Tìm kiếm, lọc, sắp xếp, phân trang

| Điều khiển | Tên | Giá trị |
| --- | --- | --- |
| Ô tìm kiếm | "Tìm kiếm" | Từ khoá khớp tiêu đề |
| Trạng thái | "Trạng thái" | Tất cả, Chưa hoàn thành, Đã hoàn thành |
| Ưu tiên | "Ưu tiên" | Tất cả, Thấp, Vừa, Cao |
| Sắp xếp | "Sắp xếp" | Mới nhất, Cũ nhất, Hạn chót, Ưu tiên |

- Tìm kiếm theo tiêu đề, chứa chuỗi con, không phân biệt hoa thường; áp dụng sau khi ngừng gõ khoảng 0,3 giây.
- Các điều kiện lọc kết hợp với nhau.
- Sắp xếp: "Mới nhất" là mặc định; "Hạn chót" đưa hạn gần nhất lên trước, công việc không có hạn xuống cuối;
  "Ưu tiên" theo Cao, Vừa, Thấp.
- Đổi tìm kiếm, lọc, sắp xếp thì về trang 1.
- 10 dòng mỗi trang. Khi có hơn 1 trang: dòng "Trang X / Y" và hai nút "Trang trước", "Trang sau"; nút vô hiệu
  ở trang đầu, trang cuối.
- Dưới danh sách là "{tổng số} công việc", tính sau khi lọc.
- Không có công việc nào và không đang lọc: "Chưa có công việc nào". Đang lọc hoặc tìm mà không có kết quả:
  "Không có công việc nào khớp với bộ lọc".

### Thêm công việc

Nút "Thêm công việc" mở form "Thêm công việc mới" phía trên danh sách. Các trường: Tiêu đề, Mô tả, Hạn chót,
Độ ưu tiên (mặc định Vừa). Hai nút: "Lưu", "Huỷ".

| Trường | Quy tắc | Thông báo khi sai |
| --- | --- | --- |
| Tiêu đề | Bắt buộc, tối đa 100 ký tự sau khi cắt khoảng trắng đầu và cuối | "Vui lòng nhập tiêu đề", "Tiêu đề không được quá 100 ký tự" |
| Mô tả | Không bắt buộc, tối đa 500 ký tự | "Mô tả không được quá 500 ký tự" |
| Hạn chót | Không bắt buộc; phải là ngày hợp lệ, bằng hôm nay hoặc sau | "Hạn chót không hợp lệ", "Hạn chót không được ở quá khứ" |

- "Huỷ" đóng form, không lưu.
- "Lưu" thành công: đóng form, hiện "Đã thêm công việc", danh sách làm mới và về trang 1. Công việc mới ở
  trạng thái chưa hoàn thành.
- "Hôm nay" tính theo ngày của server (giờ UTC). Test nên dùng ngày cách xa hiện tại.

### Sửa công việc

- Nút "Sửa {tiêu đề}" mở form "Sửa công việc" điền sẵn dữ liệu hiện tại. Quy tắc kiểm tra như khi thêm.
- "Lưu" thành công: đóng form, hiện "Đã cập nhật công việc", danh sách làm mới, giữ nguyên trang và bộ lọc.
- Xoá hết hạn chót rồi lưu thì công việc không còn hạn chót.
- "Huỷ" đóng form, không đổi gì.

### Đánh dấu hoàn thành

- Tick hoặc bỏ tick một dòng thì trạng thái được lưu ngay.
- Trạng thái giữ nguyên sau khi tải lại trang và sau khi restart stack.
- Đang lọc "Chưa hoàn thành" hoặc "Đã hoàn thành" thì sau khi lưu, dòng không còn khớp bộ lọc biến khỏi danh sách.

### Xoá công việc

- Nút "Xoá {tiêu đề}" mở hộp thoại "Xoá công việc": câu hỏi "Bạn có chắc muốn xoá công việc này?" và tên công việc.
- "Huỷ" đóng hộp thoại, không xoá.
- "Xoá" xoá công việc, đóng hộp thoại, hiện "Đã xoá công việc", danh sách làm mới. Nếu xoá dòng cuối của
  trang cuối thì về trang trước.

### Thông báo thành công

"Đã thêm công việc", "Đã cập nhật công việc", "Đã xoá công việc" hiện cho tới khi mở form hoặc hộp thoại tiếp theo.

### Quyền và lưu trữ

- Mỗi người dùng chỉ thấy và thao tác trên công việc của mình. Qua API, công việc của người khác trả về 404.
- Dữ liệu lưu trong PostgreSQL và giữ nguyên khi tắt bật lại stack. Chỉ mất khi reset hoặc xoá volume.

## Kiểm tra sức khoẻ và dữ liệu nền

```bash
docker compose ps                                                  # db, api, web đều (healthy)
curl -s http://localhost:<WEB_PORT>/api/health                     # {"status":"ok","db":"up"}
docker compose exec -T db psql -U sample -d sample -At \
  -c "SELECT count(*) FROM users" -c "SELECT count(*) FROM tasks"  # in 2 rồi 30
```

- Stack không gọi hệ thống ngoài nào (không mail, SMS, thanh toán), không có worker, không có hàng đợi.
- Stack chỉ có một bộ dữ liệu dùng-xong-bỏ, không có dữ liệu dev.

## API tóm tắt

| Method | Đường dẫn | Quyền | Kết quả |
| --- | --- | --- | --- |
| GET | `/api/health` | Không | 200 `{"status":"ok","db":"up"}`, 503 khi không nối được DB |
| POST | `/api/auth/register` | Không | 201 `{user}` |
| POST | `/api/auth/login` | Không | 200 `{user}`; 401 khi sai |
| POST | `/api/auth/logout` | Không | 204 |
| GET | `/api/auth/me` | Đăng nhập | 200 `{user}` |
| GET | `/api/tasks` | Đăng nhập | 200 `{items, page, pageSize, total, totalPages}` |
| POST | `/api/tasks` | Đăng nhập | 201 `{task}` |
| GET, PATCH, DELETE | `/api/tasks/:id` | Đăng nhập, chủ sở hữu | GET 200 `{task}`, PATCH 200 `{task}`, DELETE 204 |

- Đăng ký và đăng nhập trả cookie `session`; gửi kèm cookie này trong các request sau.
- `GET /api/tasks` nhận query: `status=active|done`, `priority=low|medium|high`, `q`, `sort=newest|oldest|due|priority`,
  `page` (mặc định 1).
- `task` có dạng: `id`, `title`, `description`, `dueDate` (`"YYYY-MM-DD"` hoặc `null`), `priority`, `completed`,
  `createdAt`, `updatedAt`.
- Lỗi trả `{ "error": { "code", "message", "issues": [{ "field", "message" }] } }`. `issues` chỉ có ở lỗi 400
  `VALIDATION_ERROR`. Các code: `VALIDATION_ERROR` (400), `EMAIL_TAKEN` (409), `INVALID_CREDENTIALS` (401),
  `UNAUTHENTICATED` (401), `NOT_FOUND` (404), `INVALID_JSON` (400), `INTERNAL_ERROR` (500).

## Chế độ lỗi cài sẵn

`SAMPLE_BUGS=on` làm bản đang chạy có một số lỗi so với đặc tả ở trên. Test case vẫn sinh từ đặc tả và không
đổi kỳ vọng; chạy trên chế độ này thì một số case phải thất bại. Đổi giá trị trong `.env` rồi `docker compose up -d`.
