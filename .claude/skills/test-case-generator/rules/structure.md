# Structure: một tính năng, một chỗ

**Nguyên tắc 2.** Toàn bộ test case của một tính năng hoặc một luồng nằm trong **một file suite**.
Không rải theo màn hình, theo tầng (UI / API / mail), hay theo lần sinh.

## Rule 1: Xác định chủ sở hữu của hành vi

Hành vi thuộc về luồng mà người dùng trải qua, không thuộc về file code chứa nó.

| Hành vi | Suite của nó |
|---|---|
| Chỉ chạm một app, một luồng | `test-cases/<luồng>.md` |
| Đi qua nhiều app | Một suite riêng đặt theo journey: `hub-pricing-to-storefront.md` |
| Chỉ gọi API, không đi qua UI | `test-cases/api-<tên>.md` |
| Chỉ cần kiểm bằng unit | Không vào `test-cases/`, đi theo `../../tester/rules/unit.md` |

Một hành vi được kiểm từ nhiều phía (UI, API thẳng, mail) vẫn là một case trong cùng suite: gạch
chọn nhiều kỳ vọng, không tách thành ba case.

## Rule 2: Tái dùng, tạo, hoặc gộp

1. **Đã có suite của luồng đó** → thêm case vào file đó. Không mở file thứ hai bên cạnh.
2. **Chưa có** → tạo `<luồng>.md` từ mẫu ở `format.md`, rồi thêm một dòng vào bảng suite của `index.md`.
3. **Case của một luồng đang nằm rải rác** ở nhiều file → khi đã đụng vào luồng đó thì gộp về một
   file, và nêu việc gộp trong báo cáo. Không di chuyển case của luồng mà mình không đụng tới.

## Rule 3: Cập nhật suite có sẵn

- Hành vi đổi → sửa case tương ứng; không thêm case mới bên cạnh case cũ rồi để cả hai.
- Case không còn đúng với sản phẩm → chuyển xuống `## Đã ngưng`, ghi lý do và ngày. Không xoá.
- Case trùng với case khác → giữ một, ngưng case kia, ghi ID case giữ lại trong lý do.
- Đổi tiêu đề hay bước của case đã chạy được thì ghi vào phần “Cập nhật” của `index.md` để người đọc
  biết kết quả các vòng trước không so sánh được với vòng sau.

## Rule 4: Trong file

- Sắp case theo thứ tự người dùng đi: happy path trước, negative và quyền sau, ca biên cuối cùng.
- Trong cùng mức ưu tiên, case P0 đứng đầu để `tester` chạy smoke trước.
- Case dài hơn khoảng mười bước thì tách theo giai đoạn (`test.step` của `tester` sẽ khớp từng
  giai đoạn), hoặc tách thành hai case nếu hai nửa chứng minh hai hành vi.

## Checklist

- [ ] Mỗi luồng có đúng một file suite
- [ ] Case mới của luồng cũ nằm trong file cũ
- [ ] `index.md` đã cập nhật: bảng suite, ma trận phủ, “Thiếu”
- [ ] Case bị ngưng có lý do, có ngày, ID không bị tái dùng
