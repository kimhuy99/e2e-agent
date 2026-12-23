---
name: test-case-generator
description: Sinh test case cho một stack dev. Phân tích vai trò, lối vào và hành vi của stack, cho từng ứng viên một verdict (E2E, unit, không test), thiết kế kịch bản theo rủi ro rồi ghi ra file test case chuẩn để skill tester chạy. Bắt buộc đọc trước khi sinh, viết, bổ sung, rà soát hay cập nhật test case, kịch bản kiểm thử, checklist kiểm thử cho một stack, sample, tính năng hay luồng (generate or write test cases, test scenario, test plan).
---

# Test Case Generator

Sinh test case cho một stack dev. Skill này là **mục lục luật**: luật nằm trong `rules/*.md`: đọc
file rule liên quan trước khi viết case. Skill này chỉ sinh và duyệt test case; chạy test là việc
của `tester`.

## Phạm vi

| Việc | Rule |
|---|---|
| Quyết định thứ gì đáng test, và ở tầng nào (E2E, unit, không test) | `rules/necessity.md` |
| Thiết kế một bộ test case: bản đồ phạm vi, chiều phủ, ưu tiên, lớp dữ liệu, kỳ vọng | `rules/design.md` |
| Dạng file test case, hợp đồng mà `tester` đọc | `rules/format.md` |
| Nơi đặt suite, cách thêm, sửa, gộp | `rules/structure.md` |

## Nguyên tắc

| # | Nguyên tắc | Rule |
|---|---|---|
| 1 | **Không tạo test case nếu không có lý do**: mọi ứng viên có verdict trước khi viết; không quyết được thì hỏi user để được approve; không chỉ tiêu coverage, không sinh hàng loạt | `rules/necessity.md` |
| 2 | **Một tính năng, một chỗ**: test case của một luồng nằm trong một file suite | `rules/structure.md` |
| 3 | **Mọi case phải chạy được trên stack**: có lối vào, có tài khoản, có cách chứng minh; thứ chưa có thì khai báo, không bịa | `rules/design.md` |

## Workflow

| # | Bước | Làm gì | Rule |
|---|---|---|---|
| 1 | **Chốt mục tiêu** | Xác định target (mặc định `sample/`), phạm vi (cả stack, một tính năng, một luồng, một diff), tầng (E2E hay unit) và nguồn sự thật: yêu cầu, tiêu chí chấp nhận, tài liệu, bug. Phạm vi mơ hồ thì hỏi. | không có |
| 2 | **Tìm hiểu stack** | Lập bản đồ: vai trò, lối vào (app, URL, cổng, API), hành động, kết quả. Đọc tài liệu và compose của stack để biết dữ liệu nền, tài khoản, simulator có sẵn. Tìm trong code bằng `graft ask` / `graft grep` trước khi đọc tay. Đọc `test-cases/index.md` nếu đã có. | `rules/design.md` Rule 1 |
| 3 | **Cho verdict** | Liệt kê ứng viên, chốt verdict từng cái kèm lý do một dòng: E2E, unit, kiểm chứng bằng trình duyệt, không test. Không quyết được ứng viên có cần thiết hay không thì hỏi user và chờ approve. | `rules/necessity.md` |
| 4 | **Thiết kế** | Với ứng viên được chọn: chiều phủ có rủi ro thật, ưu tiên, lớp dữ liệu, tài khoản, kỳ vọng quan sát được. Lập ma trận phủ. | `rules/design.md` |
| 5 | **Viết** | Tạo hoặc cập nhật suite và `index.md`. Tái dùng suite có sẵn, không mở file thứ hai. | `rules/format.md`, `rules/structure.md` |
| 6 | **Soát tính chạy được** | Mỗi case phải có lối vào tồn tại, tài khoản có trên stack, cách lấy bằng chứng. Case chưa chạy được thì ghi vào “Thiếu” của `index.md` kèm lý do. | `rules/design.md` Rule 5 |
| 7 | **Báo cáo** | Bảng verdict, số case theo tầng và ưu tiên, khoảng trống, câu hỏi mở, đường dẫn file. | xem dưới |

Bước 3 xong mà không ứng viên nào qua cổng: dừng, báo cáo, không ghi file. Có ứng viên chưa rõ: hỏi
trước khi sang bước 4; chưa được approve thì không viết case cho ứng viên đó.

## Cách gọi

```text
/test-case-generator audit <target>            # chỉ bước 1-3: bảng verdict, không ghi gì
/test-case-generator <target> [phạm vi]        # toàn bộ workflow, tầng E2E
/test-case-generator unit <target>             # toàn bộ workflow, tầng unit
/test-case-generator update <target>           # cập nhật suite có sẵn theo thay đổi của stack
```

`<target>` là gốc của stack, một tính năng hoặc một luồng. Bỏ trống thì hỏi; `sample/` có nhiều
stack thì hỏi chọn stack nào.

## Luật khi làm việc

- Người dùng chỉ hỏi một câu thì trả lời trong chat, không sửa file.
- Người dùng nêu đích danh một luồng thì yêu cầu là verdict; cổng nói bỏ thì nêu một dòng rồi vẫn làm.
- Không chạy test, không viết spec/code test. Khi được yêu cầu thì gọi `tester`.
- Không bịa tài khoản, cổng, URL hay dữ liệu seed. Chưa chắc thì kiểm trên stack hoặc ghi vào “Thiếu”.
- Dữ liệu trong case là dữ liệu giả và trông phải là giả; không dán token, secret hay dữ liệu người
  dùng thật.
- Tiêu đề, tên bước viết tiếng Việt có dấu; giữ danh từ kỹ thuật và tên app; tag giữ nguyên.

## Báo cáo

1. **Bảng verdict**: mọi ứng viên trong phạm vi, kèm lý do:

   | Ứng viên | Verdict | Lý do |
   |---|---|---|
   | Áp mã giảm giá ở checkout | E2E · P0 | tiền, đi qua UI và API thật |
   | Định dạng tiền trên hóa đơn | unit | logic thuần, có ca biên làm tròn |
   | Trang FAQ | không test | nội dung tĩnh |

2. **Số case đã ghi** theo suite, tầng, ưu tiên và lớp dữ liệu.
3. **Khoảng trống** của ma trận phủ và mục “Thiếu” mới thêm.
4. **Ứng viên chờ user approve**: ứng viên chưa rõ tính cần thiết, câu hỏi đã hỏi, câu trả lời nhận
   được; cùng các câu hỏi mở cần người dùng chốt.
5. **Đường dẫn file** đã tạo hoặc đã sửa, viết dạng link nhấn được.
