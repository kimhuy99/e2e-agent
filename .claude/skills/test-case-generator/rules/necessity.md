# Necessity: không tạo test case nếu không có lý do

**Nguyên tắc 1.** Không sinh test case hàng loạt. Mọi ứng viên phải có verdict trước khi một dòng
nào được viết. “Chưa có test cho chỗ này” không bao giờ là lý do. Không trả lời được thì hỏi user:
chưa approve thì chưa viết.

## Cổng: ba câu hỏi

Hỏi theo thứ tự; câu trả lời “không” đầu tiên chốt verdict.

| # | Câu hỏi | Không → |
|---|---|---|
| 1 | **Nó có quyết định điều gì không?** Nhánh, tính toán, ánh xạ dữ liệu, validation, chuyển trạng thái, side-effect có điều kiện. | bỏ |
| 2 | **Nếu nó sai thì có nghiêm trọng không?** Tiền, quyền truy cập, dữ liệu, một luồng gãy, tiêu chí chấp nhận của yêu cầu, hoặc bug đã từng xảy ra ở chỗ này. | bỏ |
| 3 | **Test có assert được hành vi thật không?** Một kết quả quan sát được, đổi khi logic đổi, chứ không phải kiểm lại thư viện, framework, compiler hay mock. | bỏ; hoặc tách logic ra hàm thuần rồi test hàm đó |

Ba câu “có” → **test**.

## Trả lời không rõ thì hỏi

Cổng chỉ ra verdict khi cả ba câu đều trả lời được dứt khoát. Không đoán, và không mặc định là “có”
cho an toàn.

| Tình huống | Làm |
|---|---|
| Không trả lời được câu nào trong ba câu (thiếu ngữ cảnh nghiệp vụ, chưa rõ tiêu chí chấp nhận, chưa rõ hành vi dự kiến) | Đưa ứng viên vào danh sách **chờ user approve**; hỏi user; chỉ viết sau khi được approve |
| Biết là đáng test nhưng không xếp được tầng (E2E hay unit) | Cũng hỏi, kèm đề xuất và lý do |
| Chưa nhận được trả lời | Không viết case cho ứng viên đó; ứng viên đã rõ vẫn làm bình thường |

Cách hỏi:

- Gộp mọi ứng viên chưa rõ vào một lần hỏi, không hỏi rải rác.
- Mỗi ứng viên nêu: thứ đang phân vân, câu hỏi user cần trả lời, verdict đề xuất kèm lý do.
- User trả lời “làm” là approve. User nói “tuỳ bạn” thì làm theo verdict đề xuất đã nêu và ghi rõ
  trong báo cáo. Không trả lời thì coi như chưa approve.

## Xếp tầng sau cổng

Qua cổng rồi thì chọn tầng. Hỏi từ trên xuống, dừng ở câu “có” đầu tiên.

| Câu hỏi | Tầng |
|---|---|
| Cần hai thành phần thật trở lên phối hợp (auth, proxy, API, DB, worker, hàng đợi, bên ngoài đã cô lập), hoặc đi qua nhiều route/nhiều app? | **E2E** |
| Bug nằm ở ranh giới mà test đơn vị không tá hiện được (middleware, route handler, cookie, header, chuyển hướng)? | **E2E** |
| Chỉ nằm trong một unit, chạy được không cần mạng, DB hay trình duyệt thật? | **Unit** |
| Chỉ cần xem UI đúng hình dạng một lần, không cần lưu bằng chứng? | **Kiểm chứng bằng trình duyệt** (không thành test case) |
| Trang tĩnh, copy, hành vi thư viện, file wiring? | **Không test** |

Unit và E2E tách bạch: luồng có API thật là E2E, không nhét vào unit test; logic của riêng một trang
là unit, không kéo cả stack lên để kiểm.

## Thường đáng có test case E2E

Cổng quyết; đây là kết quả thường gặp.

- Luồng mà gãy thì người dùng không dùng được sản phẩm: đăng nhập, mua, thanh toán, nhận kết quả.
- Tiền: giá, tổng, giảm giá, hoàn tiền, hoá đơn, số dư, hoa hồng.
- Fulfilment: thứ đã mua phải tới tay người dùng (kích hoạt, giao hàng, cấp quyền).
- Truy cập: một vai trò làm được, vai trò khác bị chặn, kể cả khi gọi thẳng API.
- Đổi ở app/nhánh này thì bên kia thấy ngay.
- Side-effect đi ra ngoài hệ thống: mail, SMS, gọi vendor, callback thanh toán.
- Bug đã vượt ranh giới và đã từng xảy ra.

## Thường thuộc unit

- Logic thuần có ca biên: formatter, parser, tính giá, builder payload.
- Hook có hành vi riêng: cache key, polling, optimistic update, invalidation.
- Component quyết định thứ gì: nhánh render theo trạng thái/quyền, form có validate.
- Mọi bug fix không tầm thường: một regression test rớt khi chưa có fix.

## Mặc định bỏ qua

- Component tĩnh, section layout, khối FAQ, tra nhãn đơn giản.
- Shell: `page.tsx`, `layout.tsx`, `loading.tsx`, `not-found.tsx`, barrel `index.ts`.
- Pass-through: hook chỉ bọc một lời gọi query, hàm API chỉ bọc HTTP client.
- Khai báo: type, hằng số, enum, map nhãn, trừ bất biến mà dữ liệu phải thoả.
- Hành vi của thư viện: validate của form library, focus trap, cache của query library.
- Copy và wording.
- Thứ mà một test khác đã assert rồi.

## Yêu cầu rõ ràng và yêu cầu rộng

- **Người dùng nêu đích danh** (“test luồng X”): yêu cầu là verdict, làm. Nếu cổng nói bỏ, nêu trong
  một dòng để họ rút lại, rồi vẫn đưa ra test case có ý nghĩa nhất.
- **Yêu cầu rộng** (“sinh test case cho tính năng Y”): để cổng lọc; mọi ứng viên bị bỏ đều được nêu
  kèm lý do trong báo cáo.
- **Không bao giờ**: chỉ tiêu coverage, “test hết thư mục này”, quét snapshot, sinh case cho những
  chỗ bị bỏ chỉ để nhìn có vẻ đầy đủ.

## Test rỗng

Test rỗng là test đạt bất kể logic đúng sai. Không viết, không mở rộng một test rỗng sẵn có:

- chỉ assert render không ném lỗi, hoặc một phần tử tĩnh tồn tại;
- assert một hằng số bằng chính bản sao của nó;
- assert mock được gọi với đúng giá trị test vừa đưa vào mock;
- kiểm lại hành vi thư viện;
- kỳ vọng viết kiểu “hệ thống hoạt động đúng”, “hiển thị đúng”, không có gì để quan sát.

## Checklist

- [ ] Mọi ứng viên có verdict và lý do một dòng
- [ ] Ứng viên chưa rõ đã được hỏi user; chưa approve thì chưa viết case
- [ ] Không có test case cho ứng viên trả lời “không” ở câu hỏi nào của cổng
- [ ] Tầng đã chọn (E2E / unit) khớp với bản chất của thứ cần chứng minh
- [ ] Không có kỳ vọng rỗng
- [ ] Ứng viên bị bỏ được liệt kê kèm lý do trong báo cáo
