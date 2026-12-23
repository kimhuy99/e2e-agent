# Xem, tìm kiếm, lọc, sắp xếp và phân trang danh sách công việc

- **Phạm vi:** trang `/tasks`: hiển thị dòng công việc, phân trang, tìm kiếm, lọc, sắp xếp
- **Tags:** `@list` `@web`
- **Tiền điều kiện chung:** đã đăng nhập; các điều khiển về mặc định (không có từ khoá, "Trạng thái" là Tất cả,
  "Ưu tiên" là Tất cả, "Sắp xếp" là Mới nhất, đang ở trang 1). Các case đọc số đếm của seed cần danh sách của
  `anh@example.com` còn đúng seed: chạy chúng khi không còn công việc `[E2E]-` nào sót lại
- **Sắp xếp dữ liệu:** chỉ `TC-LIST-003` tạo dữ liệu: hai công việc trên tài khoản `binh@example.com`, qua
  `POST /api/tasks` trong phiên đã đăng nhập của người đó
- **Dọn dữ liệu:** đầu suite và sau `TC-LIST-003`, xoá qua API mọi công việc có tiêu đề bắt đầu bằng `[E2E]-` của
  người dùng mà case dùng: lấy từng trang của `GET /api/tasks?q=[E2E]-`, rồi `DELETE /api/tasks/<id>` cho từng mục

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Giao diện | `/tasks` sau khi đăng nhập | `http://localhost:<WEB_PORT>`, mặc định `5180` |
| Người dùng có dữ liệu seed | `anh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Người dùng danh sách trống | `binh@example.com` / `password123` | seed `sample/db/02-seed.sql` |
| Hôm nay | ngày của server theo giờ UTC | tránh chạy sát 07:00 giờ Việt Nam (nửa đêm UTC), khi ngày UTC và ngày địa phương còn lệch nhau |
| Số đếm của seed | 30 công việc của `anh@example.com`: 7 đã hoàn thành, 23 chưa; ưu tiên 9 Cao, 11 Vừa, 10 Thấp; 3 quá hạn; 1 hạn hôm nay chưa hoàn thành; 26 có hạn chót, 4 không có | `sample/db/02-seed.sql`; mục Tài khoản và dữ liệu seed của README |
| Thứ tự thời gian trong seed | mới nhất là "Lên kế hoạch kỳ nghỉ", cũ nhất là "Soạn báo cáo tháng" | README |
| Điều khiển | "Tìm kiếm", "Trạng thái", "Ưu tiên", "Sắp xếp", "Trang trước", "Trang sau" | tên truy cập nêu trong đặc tả |

---

### TC-LIST-001: Công việc chưa hoàn thành có hạn chót trước hôm nay mang nhãn Quá hạn, hạn hôm nay thì không

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Trang danh sách. Đọc seed: ba công việc quá hạn và một công việc hạn hôm nay chưa hoàn thành

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, mở `/tasks` | Dưới danh sách hiện "30 công việc" |
| 2 | Xem ba dòng "Sửa lỗi đăng nhập trên mobile", "Sửa lỗi hiển thị bảng giá", "Nâng cấp máy chủ staging" | Cả ba có nhãn "Quá hạn"; hai dòng đầu hiện "Hạn: DD/MM/YYYY" của hôm nay − 1 ngày, dòng thứ ba của hôm nay − 3 ngày |
| 3 | Xem dòng "Review pull request #142" | Không có nhãn "Quá hạn"; hiện "Hạn:" của hôm nay |
| 4 | Xem hết ba trang, đếm số dòng có nhãn "Quá hạn" | Đúng 3 dòng |

**Bằng chứng:** ảnh chụp các dòng ở bước 2 và 3; ảnh từng trang ở bước 4
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-LIST-002: Danh sách 30 công việc chia thành 3 trang, mỗi trang 10 dòng, nút chuyển trang vô hiệu ở hai đầu

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: 30 công việc của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, mở `/tasks` | "Trang 1 / 3"; đúng 10 dòng; "30 công việc"; nút "Trang trước" vô hiệu; nút "Trang sau" bấm được |
| 2 | Bấm "Trang sau" | "Trang 2 / 3"; đúng 10 dòng, không trùng dòng nào của trang 1; cả hai nút bấm được |
| 3 | Bấm "Trang sau" | "Trang 3 / 3"; đúng 10 dòng, không trùng dòng của hai trang trước; nút "Trang sau" vô hiệu |
| 4 | Bấm "Trang trước" | "Trang 2 / 3" với đúng 10 dòng đã thấy ở bước 2 |

**Bằng chứng:** ảnh chụp bốn trang ở bước 1, 2, 3 và 4
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-LIST-003: Tìm kiếm khớp chuỗi con trong tiêu đề và không phân biệt hoa thường

- **Ưu tiên:** P1 · **Lớp dữ liệu:** C · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng danh sách trống
- **Tiền điều kiện:** trong phiên của `binh@example.com`, tạo qua API hai công việc: A có tiêu đề
  `[E2E]-<timestamp> Tìm KIẾM một`, B có tiêu đề `[E2E]-<timestamp> việc khác`
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: tài khoản `binh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `binh@example.com`, mở `/tasks` | Danh sách có đúng hai dòng A và B; "2 công việc" |
| 2 | Gõ vào "Tìm kiếm" chuỗi `tìm kiếm một` | Sau khi ngừng gõ, danh sách chỉ còn dòng A; "1 công việc" |
| 3 | Xoá hết từ khoá trong "Tìm kiếm" | Hai dòng A và B hiện lại; "2 công việc" |
| 4 | Gõ vào "Tìm kiếm" chuỗi `khong-co-<timestamp>` | Danh sách không có dòng nào; hiện "Không có công việc nào khớp với bộ lọc"; "0 công việc" |

**Bằng chứng:** ảnh chụp sau bước 1, 2 và 4
**Dọn dữ liệu:** xoá A và B qua API

---

### TC-LIST-004: Lọc theo trạng thái và ưu tiên kết hợp với nhau, số công việc tính sau khi lọc

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: số công việc của `anh@example.com` theo trạng thái và ưu tiên

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, chọn "Trạng thái" là "Chưa hoàn thành" | "23 công việc"; không dòng nào có ô tick được tick |
| 2 | Chọn thêm "Ưu tiên" là "Thấp" | "7 công việc"; mọi dòng có nhãn "Thấp" |
| 3 | Chọn "Trạng thái" là "Đã hoàn thành", giữ "Ưu tiên" là "Thấp" | "3 công việc"; mọi dòng có ô tick được tick và tiêu đề gạch ngang |
| 4 | Chọn "Ưu tiên" là "Cao", giữ "Trạng thái" là "Đã hoàn thành" | "0 công việc"; hiện "Không có công việc nào khớp với bộ lọc" |
| 5 | Chọn "Ưu tiên" là "Tất cả", giữ "Trạng thái" là "Đã hoàn thành" | "7 công việc" |

**Bằng chứng:** ảnh chụp sau mỗi bước từ 1 đến 5
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-LIST-005: Sắp xếp Mới nhất đưa công việc mới nhất lên đầu và Cũ nhất đưa công việc cũ nhất lên đầu

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: công việc mới nhất và cũ nhất của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, mở `/tasks` | "Sắp xếp" đang là "Mới nhất"; dòng đầu là "Lên kế hoạch kỳ nghỉ" |
| 2 | Bấm "Trang sau" hai lần | Dòng cuối của trang 3 là "Soạn báo cáo tháng" |
| 3 | Về trang 1, chọn "Sắp xếp" là "Cũ nhất" | Dòng đầu là "Soạn báo cáo tháng" |
| 4 | Bấm "Trang sau" hai lần | Dòng cuối của trang 3 là "Lên kế hoạch kỳ nghỉ" |

**Bằng chứng:** ảnh chụp sau bước 1, 2, 3 và 4
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-LIST-006: Sắp xếp Hạn chót đưa hạn gần nhất lên trước và công việc không có hạn xuống cuối

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: hạn chót của 30 công việc của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, chọn "Sắp xếp" là "Hạn chót" | Về trang 1; dòng đầu là "Nâng cấp máy chủ staging"; hai dòng kế tiếp là "Sửa lỗi đăng nhập trên mobile" và "Sửa lỗi hiển thị bảng giá" |
| 2 | Xem "Hạn:" của các dòng trên cả ba trang | Trong các dòng có "Hạn:", ngày tăng dần từ trên xuống; có tất cả 26 dòng có "Hạn:" |
| 3 | Xem trang 3 | Sáu dòng đầu có "Hạn:"; bốn dòng cuối không có "Hạn:" |

**Bằng chứng:** ảnh chụp ba trang
**Dọn dữ liệu:** không cần (lớp A)
**Ghi chú:** các dòng cùng hạn chót không xét thứ tự giữa chúng

---

### TC-LIST-007: Sắp xếp Ưu tiên xếp Cao, rồi Vừa, rồi Thấp

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: số công việc theo ưu tiên của `anh@example.com`

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, chọn "Sắp xếp" là "Ưu tiên" | Về trang 1; chín dòng đầu có nhãn "Cao"; dòng thứ mười có nhãn "Vừa" |
| 2 | Bấm "Trang sau" | Mười dòng của trang 2 đều có nhãn "Vừa" |
| 3 | Bấm "Trang sau" | Mười dòng của trang 3 đều có nhãn "Thấp" |

**Bằng chứng:** ảnh chụp ba trang
**Dọn dữ liệu:** không cần (lớp A)

---

### TC-LIST-008: Đang ở trang sau thì đổi lọc, sắp xếp hay tìm kiếm thì danh sách về trang 1

- **Ưu tiên:** P1 · **Lớp dữ liệu:** A · **Tags:** `@list @seed-only @web`
- **Vai trò:** người dùng có dữ liệu seed
- **Nguồn:** Đặc tả → Tìm kiếm, lọc, sắp xếp, phân trang. Đọc seed: 30 công việc của `anh@example.com`, trong đó 15 có chữ `ng` trong tiêu đề và 13 trong số đó chưa hoàn thành

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập `anh@example.com`, bấm "Trang sau" hai lần | "Trang 3 / 3" |
| 2 | Chọn "Trạng thái" là "Chưa hoàn thành" | "Trang 1 / 3" |
| 3 | Bấm "Trang sau" hai lần | "Trang 3 / 3" |
| 4 | Chọn "Sắp xếp" là "Cũ nhất" | "Trang 1 / 3" |
| 5 | Bấm "Trang sau" | "Trang 2 / 3" |
| 6 | Gõ vào "Tìm kiếm" chuỗi `ng`, bộ lọc Chưa hoàn thành của bước 2 vẫn đang bật | "Trang 1 / 2"; "13 công việc" |

**Bằng chứng:** ảnh chụp sau bước 1, 2, 3, 4, 5 và 6
**Dọn dữ liệu:** không cần (lớp A)
