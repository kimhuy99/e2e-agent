# Design: thiết kế test case cho một stack

Một test case chứng minh **một** hành vi. Bộ test case của một stack chứng minh những hành vi mà
người dùng và tiêu chí chấp nhận quan tâm. Bộ test case không chứng minh rằng code đã được chạm tới.

## Rule 1: Xuất phát từ hành vi, không từ code

Lập bản đồ phạm vi trước khi viết case:

| Trục | Hỏi |
|---|---|
| Vai trò | Ai dùng? Khách, member, admin, hệ thống ngoài, anonymous |
| Lối vào | App nào, URL nào, cổng nào, API nào |
| Hành động | Mỗi vai trò làm được gì ở đó |
| Kết quả | Sau hành động, thứ gì đổi: UI, dữ liệu, bên ngoài |

Ô nào của bản đồ không có hành vi cần chứng minh thì để trống, không bịt bằng case rỗng.

## Rule 2: Chiều phủ

Với mỗi hành vi đã qua cổng, xét các chiều dưới. Chỉ sinh case ở chiều mà **rủi ro có thật**.

| Chiều | Sinh case khi |
|---|---|
| Happy path | Luôn, đó là xương sống |
| Luồng thay thế | Có từ hai cách đạt cùng kết quả (thanh toán QR và redirect, đăng nhập bằng OTP và mật khẩu) |
| Negative | Nhập sai, thiếu trường, hết hạn, không đủ điều kiện; hệ thống phải từ chối có kiểm soát |
| Biên | Có ngưỡng: số tiền tối thiểu, ngày hết hạn, giới hạn số lượng, độ dài input |
| Quyền | Có nhiều vai trò; mỗi vai trò nên có một case được và một case bị chặn |
| Trạng thái | Đối tượng có vòng đời; case chuyển hợp lệ và case chuyển không hợp lệ |
| Xuyên thành phần | Thay đổi ở nơi này phải thấy ở nơi khác |
| Side-effect ngoài | Hành động làm phát sinh mail, SMS, gọi vendor, callback |
| Không idempotent | Chạy lại cùng thao tác: bấm hai lần, request trùng, refresh giữa chừng |

## Rule 3: Ưu tiên

| Ưu tiên | Nghĩa | Số lượng |
|---|---|---|
| **P0** · smoke | Gãy thì sản phẩm không dùng được hoặc mất tiền. Chạy mỗi vòng | Ít, chốt được trong một lần chạy ngắn |
| **P1** | Nghiệp vụ chính, negative và quyền của luồng P0, side-effect ngoài | Theo rủi ro |
| **P2** | Hiếm, ít rủi ro, ca biên của trường không quan trọng | Chỉ khi đã từng xảy ra bug |

Case nào không xếp được vào P0-P2 thì chưa đủ lý do để tồn tại.

## Rule 4: Lớp dữ liệu

Lớp quyết định test case cần dữ liệu gì, được ghi gì, và đi dọn ra sao. Chọn lớp **cao nhất** mà case
chạm tới.

| Lớp | Ví dụ | Ghi | Dọn |
|---|---|---|---|
| **A** chỉ đọc | List, dashboard, chi tiết | Không | Không cần |
| **B** chỉ frontend, backend chưa có response | Màn hình trên endpoint chưa port | Không, response do test tự trả | Không cần |
| **C** master data (có DELETE) | Sản phẩm, quy tắc giá, khuyến mãi, customer, credential, link chia sẻ | Tạo với tiền tố `[E2E]-<timestamp>` | Xoá qua API sau case; quét theo tiền tố đầu vòng |
| **D** giao dịch (không có DELETE) | Đơn, thanh toán, hoá đơn, hợp đồng, hoa hồng, sổ cái | Chạy flow thật dưới một customer/trip `[E2E]-<ts>` | Không xoá từng bản ghi; tạo lại dữ liệu mỗi vòng |
| **E** side-effect ra ngoài | Email, SMS, gọi vendor, callback thanh toán | Chạy flow thật | Assert qua mailbox giả/journal của simulator; reset simulator đã dùng |

Case có thể mang nhiều lớp (một đơn D gửi một mail E): ghi tất cả, lớp cao nhất đứng đầu.

## Rule 5: Dữ liệu và tài khoản

- Dữ liệu trong test case là dữ liệu giả, và trông phải là giả: email `@example.com`, tên bịa, số điện
  thoại rõ ràng không thật. Không dùng dữ liệu người dùng thật, không dán token hay secret.
- Chọn bản ghi lúc chạy (qua API hoặc query), không hardcode ID, SKU, hash hay ngày của một bản dữ
  liệu cụ thể.
- Ngày tính tương đối với hiện tại: “hôm nay + 7 ngày”, không ghi `2026-01-15`.
- Mỗi vai trò trong bản đồ phải có ít nhất một tài khoản dùng được trên stack. Chưa có → ghi vào
  phần “Thiếu” của index, đừng bịa tài khoản.
- Giá trị kỳ vọng lấy từ nguồn sự thật của stack (dữ liệu seed, công thức, config), không đo từ màn
  hình rồi chép lại.

## Rule 6: Kỳ vọng quan sát được

Kỳ vọng phải chỉ ra **ai thấy gì ở đâu**. Không đạt chuẩn thì viết lại.

| Viết | Không viết |
|---|---|
| Trang `/orders` hiện dòng có mã đơn vừa tạo, trạng thái “Đã thanh toán” | Đơn được tạo thành công |
| Mail tới `shopper@example.com`, subject chứa mã đơn; lấy từ mailbox của stack | Hệ thống gửi mail |
| `GET /api/.../orders/<id>` trả 403 khi gọi bằng tài khoản member | Không có quyền truy cập |
| Tổng = 138.000 × 2 × 90% = 248.400 | Giá hiển thị đúng |

Mỗi bước có một hành động. Mỗi kỳ vọng gắn với bước nó kiểm.

## Rule 7: Tiêu đề, ID, tag

- **Tiêu đề**: tiếng Việt có dấu, một dòng, dạng *điều kiện → kết quả*; giữ danh từ kỹ thuật và tên
  app. Ví dụ: “Áp mã giảm 10% thì tổng đơn giảm đúng 10% và dòng giảm giá hiện trong hoá đơn”.
- **ID**: `TC-<miền>-<số>`, ví dụ `TC-CHECKOUT-003`. ID ổn định: không đổi, không cấp lại cho case
  khác khi case cũ bị gỡ.
- **Tag**: `@<app>` cho mọi app case cần đến; tag miền như `@money`, `@fulfilment`; `@seed-only`
  khi case đọc dữ liệu seed.
- Phần tiếng Việt của tiêu đề không chứa ký tự `@` và dấu nháy đơn.

## Rule 8: Ma trận phủ

Mỗi tiêu chí chấp nhận, mỗi luồng P0 của bản đồ phải ánh xạ tới ít nhất một case. Ghi ma trận vào
`index.md`:

| Yêu cầu / luồng | Case |
|---|---|
| AC-1 Thanh toán bằng số dư | `TC-CHECKOUT-001`, `TC-CHECKOUT-004` |
| AC-2 Hoàn tiền một phần | (chưa có: chưa rõ quy tắc làm tròn) |

Ô trống được khai báo kèm lý do. Khoảng trống nêu rõ thì hữu ích; khoảng trống bị che thì là lỗi.

## Checklist

- [ ] Bản đồ phạm vi (vai trò × lối vào × hành động) đã có
- [ ] Mỗi case chứng minh đúng một hành vi; không case nào trùng nhau
- [ ] Case negative, quyền, side-effect ngoài có khi rủi ro có thật, không có mặc định
- [ ] Mọi case có ưu tiên và lớp dữ liệu
- [ ] Mọi kỳ vọng quan sát được; không hardcode ID, SKU, ngày
- [ ] Mọi vai trò được dùng có tài khoản trên stack, hoặc được ghi vào “Thiếu”
- [ ] Ma trận phủ khớp với tiêu chí chấp nhận; khoảng trống được khai báo
