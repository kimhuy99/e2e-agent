# Unit: unit test của stack

Unit test chứng minh logic của **một unit**; E2E chứng minh một **luồng**. Không trộn hai tầng:
luồng có API thật là E2E, không phải unit test; logic của riêng một trang là unit, không kéo cả stack
lên để kiểm. Cổng verdict dùng chung với test case:
`../../test-case-generator/rules/necessity.md`: đọc trước.

## Workflow

| # | Bước | Làm gì |
|---|---|---|
| 1 | **Phạm vi** | Liệt kê ứng viên: export của page/tính năng, hoặc của diff. Bỏ trống thì hỏi. |
| 2 | **Verdict** | Từng unit: `test` hoặc `bỏ`, kèm lý do một dòng. Không quyết được thì hỏi user; chưa approve thì chưa viết. |
| 3 | **Định vị** | Tìm runner và nơi stack đặt unit test (mục **Lệnh thường dùng** của `CLAUDE.md`, `package.json`, file config). Mọi test của một page/tính năng nằm ở **một file hoặc một folder**: tái dùng chỗ có sẵn, không mở chỗ thứ hai. Stack chưa có runner test thì hỏi trước khi thêm, không tự chọn framework. |
| 4 | **Viết** | Theo Rule 1-4 dưới. |
| 5 | **Kiểm** | Chạy file vừa đụng, rồi cả suite của app/package; so với baseline. |
| 6 | **Báo cáo** | Bảng verdict, file thêm hoặc dời, output test. |

Chỉ được yêu cầu **chạy** thì làm bước 5 và báo cáo, không tự viết test.

## Rule 1: Mock chỉ ở biên

Mock cái unit gọi ra ngoài. Chạy unit dưới test và dependency thật của nó.

| Biên | Cách |
|---|---|
| Mạng | Mock hàm API mà hook gọi. Không mock `fetch` toàn cục, không đụng proxy hay cookie |
| DB, storage, clock | Fake timer, storage giả; khôi phục trong `finally` |
| Router | Mock `useRouter`, `usePathname` của framework |
| i18n | Mock resolving theo catalog thật (Rule 3) |
| UI primitive, toast bên ngoài | Mock trả element thuần |

- Không mock unit dưới test. Không mock nội bộ của nó.
- Không viết lại helper của package trong mock: package chạy thật. Cần đổi một hàm thì spread
  module thật:

  ```ts
  vi.mock('@acme/business', async (importOriginal) => ({
    ...(await importOriginal<typeof import('@acme/business')>()),
    formatNation: (code: string) => code,
  }));
  ```

## Rule 2: Pattern

- **Logic thuần**: import trực tiếp, không mock; ca biên bằng `it.each`.
- **Hook**: `renderHook`; client query mới cho mỗi lần render, `retry: false`; hàm API mock; hook
  thật và query library chạy thật. Assert hành vi mà hook thêm: không gọi khi thiếu input, lỗi được
  đưa ra, cache key cách biệt, polling qua fake timer.
- **Component**: `render` + `screen`; assert một trạng thái render ra gì và một tương tác kích
  hoạt gì; ma trận trạng thái bằng `it.each`.
- Tên case: hành vi dưới điều kiện, ví dụ “đưa lỗi tải ra ngoài để cờ đọc fail closed”.
- Một test một lý do fail: sắp xếp, thao tác, kiểm.

## Rule 3: i18n, chứng minh key chứ không chứng minh câu chữ

Resolve `t()` với catalog thật để thiếu key thì test rớt. Query theo role hoặc key; khi text là cách
duy nhất thì dùng regex thay vì copy chính xác, vì đổi câu chữ không được làm vỡ test.

## Rule 4: Assert hành vi

- Không dùng snapshot làm assertion. Không test rỗng: render không ném lỗi, hằng số bằng chính nó,
  mock được gọi với giá trị test vừa đưa.
- Thời gian do test kiểm soát: input ISO cố định, fake clock cho “hiện tại”.
- Cover nhánh quan trọng, không phải từng dòng.
- Mọi bug fix không tầm thường có một regression test rớt khi chưa có fix.

## Rule 5: Kiểm trước khi báo cáo

- Lệnh chạy lấy từ mục **Lệnh thường dùng** của `CLAUDE.md`; chưa có thì đọc `package.json`/config,
  không đoán.
- **Baseline trước.** Lỗi có sẵn từ trước thay đổi không phải của mình: báo cáo tách riêng, không
  sửa ở đây. File mình đụng tới thì lỗi trong đó là của mình.
- Đổi source của package dùng chung thì build lại package trước khi test app, nếu app đọc bản build.
- Filter của runner thường là regex: `(protected)`, `[id]` là ký tự đặc biệt, nên escape hoặc dùng
  chuỗi con không chứa chúng, nếu không runner báo 0 match.

## Báo cáo

Verdict của mọi unit trong phạm vi: một dòng cho một unit, bảng cho nhiều:

| Unit | Verdict | Lý do |
|---|---|---|
| `checkout/build-order-items.ts` | test | dựng payload gửi sang thanh toán (tiền) |
| `checkout/components/checkout-faq.tsx` | bỏ | danh sách FAQ tĩnh, không có logic |

Rồi liệt kê file thêm, file dời (từ → tới), và output của lần chạy.

## Checklist

- [ ] Mọi unit trong phạm vi có verdict và lý do
- [ ] Test nằm ở nơi stack quy định; mỗi page/tính năng một file hoặc một folder
- [ ] Mock chỉ ở biên; không mock unit dưới test, không viết lại helper của package
- [ ] Case assert hành vi; không snapshot, không assertion rỗng
- [ ] File vừa đụng và cả suite đạt, hoặc lỗi có sẵn được báo cáo tách riêng
