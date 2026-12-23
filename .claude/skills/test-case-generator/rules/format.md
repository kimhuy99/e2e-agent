# Format: hợp đồng của file test case

`tester` đọc test case theo đúng dạng này. Đổi trường nào thì phải đổi cả `tester`.

## Nơi lưu và bố cục

Mặc định test case nằm cạnh stack mà nó kiểm thử:

```text
<target>/                          # gốc của stack, ví dụ sample/
├── test-cases/
│   ├── index.md                   # mục lục suite, ma trận phủ, tài khoản, thứ còn thiếu
│   └── <suite>.md                 # một suite = một tính năng hoặc một luồng
└── e2e-results/                   # kết quả và bằng chứng của từng vòng (không commit)
```

Người dùng chỉ nơi khác thì theo người dùng. Tên file suite viết thường, gạch ngang, theo tên luồng:
`checkout.md`, `sign-in.md`, `order-fulfilment.md`.

## File `index.md`

```markdown
# Test case: <tên stack>

- **Stack:** <đường dẫn tới gốc của stack>
- **Cập nhật:** <YYYY-MM-DD> · <lý do>
- **Nguồn sự thật:** <ticket, tài liệu, route, commit> mà bộ case dựa vào

## Suite

| Suite | File | Case | P0 | Lớp dữ liệu | Ghi chú |
|---|---|---|---|---|---|
| Thanh toán | `checkout.md` | 6 | 2 | A, D, E | |

## Tài khoản

| Vai trò | Tài khoản | Dùng cho | Nguồn |
|---|---|---|---|
| admin | `admin@example.com` | mọi suite | seed `hub-admin` |

## Ma trận phủ

| Yêu cầu / luồng | Case |
|---|---|
| AC-1 | `TC-CHECKOUT-001` |

## Thiếu

- <vai trò chưa có tài khoản, simulator chưa có, yêu cầu chưa rõ>
```

## File suite

Một suite là một tính năng hoặc một luồng. Đầu file nêu phần chung; mỗi case là một mục `###`.

```markdown
# <Tên suite>

- **Phạm vi:** <luồng nào, tính năng nào>
- **Tags:** `@<app>` `@<miền>`
- **Tiền điều kiện chung:** <trạng thái stack, dữ liệu nền cần có>
- **Sắp xếp dữ liệu:** <tạo gì, ở đâu, đặt tên ra sao>
- **Dọn dữ liệu:** <xoá gì, bằng cách nào, chạy khi nào>

## Môi trường dùng chung

| Thứ | Giá trị | Lấy ở đâu lúc chạy |
|---|---|---|
| Tài khoản shopper | `shopper@example.com` | `PERSONAS` của stack |

---

### TC-CHECKOUT-001: Áp mã giảm 10% thì tổng đơn giảm đúng 10%

- **Ưu tiên:** P0 · **Lớp dữ liệu:** D, E · **Tags:** `@checkout @money @smoke`
- **Vai trò:** shopper
- **Tiền điều kiện:** giỏ có 1 eSIM; mã giảm 10% còn hiệu lực
- **Nguồn:** AC-1

**Bước và kỳ vọng**

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Mở `/checkout` từ giỏ hàng | Trang tải, hiện đúng 1 dòng sản phẩm |
| 2 | Nhập mã giảm, bấm Áp dụng | Dòng giảm giá hiện, tổng giảm đúng 10% |
| 3 | Bấm Thanh toán, hoàn tất theo luồng QR | Trang xác nhận hiện mã đơn |
| 4 | Mở mail xác nhận trong mailbox của stack | Có mail tới `shopper@example.com`, subject chứa mã đơn |

**Bằng chứng:** ảnh chụp sau bước 2 và 3; phản hồi API tạo đơn; mail trong mailbox
**Dọn dữ liệu:** không xoá đơn (lớp D); mailbox và simulator reset đầu vòng
```

## Trường của một case

| Trường | Bắt buộc | Nội dung |
|---|---|---|
| ID và tiêu đề | ✓ | `### TC-<miền>-<số>: <tiêu đề>`, theo `design.md` Rule 7 |
| Ưu tiên | ✓ | `P0`, `P1`, `P2` |
| Lớp dữ liệu | ✓ | Một hoặc nhiều trong `A` đến `E`, theo `design.md` Rule 4 |
| Tags | ✓ | `@<app>` của mọi app case cần; tag miền; `@seed-only` nếu đọc dữ liệu seed |
| Vai trò | ✓ | Tài khoản nào thực hiện; nhiều vai trò thì ghi từng bước |
| Tiền điều kiện | không | Trạng thái và dữ liệu case này cần, ngoài phần chung của suite |
| Nguồn | không | Yêu cầu, tiêu chí chấp nhận, bug mà case bắt chước |
| Bước và kỳ vọng | ✓ | Bảng; một hành động một dòng; kỳ vọng quan sát được |
| Bằng chứng | ✓ | Artifact chứng minh case đạt, `tester` phải thu đủ |
| Dọn dữ liệu | không | Chỉ khi khác với cách dọn của suite |

Luật viết:

- Case `@seed-only` phải nêu nó đọc dữ liệu seed nào; case khác phải đạt trên mọi nguồn dữ liệu.
- Case phụ thuộc case khác thì gộp vào một case hoặc khai báo ở tiền điều kiện; không dựa vào thứ
  tự chạy.
- Phần tiếng Việt không chứa ký tự `@` và dấu nháy đơn, trừ tag.
- Case đã ngưng chuyển xuống mục `## Đã ngưng` cuối file, kèm lý do và ngày; không xoá ID.

## Từ vựng

| Thuật ngữ | Nghĩa |
|---|---|
| **target** | Stack đang kiểm thử; mặc định là đường dẫn gốc của nó |
| **vòng** (round) | Một lần chạy test trên stack: dựng dữ liệu mới → cổng → test → báo cáo |
| **cổng** (gate) | Bộ kiểm tra bắt buộc đạt trước khi chạy test ghi |
| **seed** | Dữ liệu nền giả, tạo lại từ đầu mỗi vòng |
| **simulator** | Bản giả local của một hệ thống ngoài (mail, SMS, thanh toán, vendor) |
| **P0 / P1 / P2** | Ưu tiên, theo `design.md` Rule 3 |
| **Lớp A-E** | Tác động dữ liệu, theo `design.md` Rule 4 |
| **@seed-only** | Chỉ chạy được trên nguồn dữ liệu có seed |
| **Đạt / Rớt / Bị chặn / Bỏ qua** | Kết quả của một case trong một lần chạy; do `tester` ghi, không ghi trong file test case |

## Checklist

- [ ] `index.md` có bảng suite, tài khoản, ma trận phủ và mục “Thiếu”
- [ ] Mỗi suite nằm ở một file, đầu file đủ phần chung
- [ ] Mỗi case đủ trường bắt buộc; bước và kỳ vọng xếp thành bảng
- [ ] ID không trùng, không tái dùng; tag kết thúc bằng `@<app>` của case
- [ ] Không có ID, SKU, ngày hay dòng dữ liệu hardcode trong bước và kỳ vọng
