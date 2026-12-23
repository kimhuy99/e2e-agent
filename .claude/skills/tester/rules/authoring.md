# Authoring: viết spec từ test case

Spec là bản tự động hoá của một test case, không phải bản thiết kế mới. Phạm vi, ưu tiên, lớp dữ
liệu và kỳ vọng đã nằm trong file test case; spec chỉ hiện thực hoá chúng. Chưa có test case thì gọi
`test-case-generator` trước.

## Rule 1: Một case, một test; một suite, một file spec

- Đặt file spec theo quy ước của stack nếu stack có sẵn bộ tự động hóa; không có thì
  `<target>/e2e/<suite>.spec.ts`, cùng tên với file suite (`checkout.md` → `checkout.spec.ts`).
- Tiêu đề test bắt đầu bằng ID của case và kết thúc bằng tag của case:

  ```ts
  test.describe('Thanh toán @checkout @money', () => {
    test('TC-CHECKOUT-001: Áp mã giảm 10% thì tổng đơn giảm đúng 10% @checkout @money @smoke', async ({ page }) => {
      await test.step('Mở trang thanh toán', async () => { /* bước 1 */ });
      await test.step('Áp mã giảm giá', async () => { /* bước 2 */ });
    });
  });
  ```

- Chia journey nhiều giai đoạn bằng `test.step`, khớp từng giai đoạn của case, để báo cáo hiện được
  timeline.
- Khai báo mô tả case qua annotation của runner nếu runner hỗ trợ.
- Thêm, đổi hay gắn lại tag của spec thì ghi vào dòng suite của `test-cases/index.md`.

## Rule 2: Qua UI; API và DB chỉ để sắp xếp và kiểm

```ts
// Sắp xếp và kiểm từ ngữ cảnh đã đăng nhập: page.request dùng chung cookie với page,
// nên spec không cần chạm token.
await page.request.post('/api/proxy/api/customers', { data: customer });
```

- Luồng đang được test đi qua UI. Không gọi API thay cho thao tác mà case muốn chứng minh.
- DB chỉ đọc. Không đọc, lưu hay chuyển token xác thực trong spec.
- Chặn request bằng `page.route()` **chỉ** cho lớp B. Mail, SMS, vendor, thanh toán đi từ server;
  trình duyệt không thấy request nào để chặn.

## Rule 3: Hiện thực hoá lớp dữ liệu

Định nghĩa lớp A-E: `../../test-case-generator/rules/design.md` → Rule 4.

| Lớp | Trong spec |
|---|---|
| A | Chọn bản ghi qua API lúc chạy; assert cấu trúc UI hoặc regex |
| B | `page.request`/`page.route` trả fixture JSON với đúng status và shape mà backend trả |
| C | Tạo `[E2E]-<timestamp>` → assert → xoá qua API trong `afterEach`; teardown cấp file quét theo tiền tố cho lần chạy bị kill. **Viết phần dọn trước khi viết assert** |
| D | Chạy flow thật dưới một customer/trip `[E2E]-<ts>`; assert trong flow; không xoá từng bản ghi |
| E | Assert qua mailbox của stack và journal của simulator; reset simulator đã dùng |

## Rule 4: Chờ, chọn phần tử, dữ liệu

- Không `networkidle`. Chờ đúng thứ test assert bằng web-first assertion
  (`await expect(locator).toHaveText(...)`), không `waitForTimeout`.
- Tìm phần tử theo role, label hoặc regex trên chữ. Không theo ID, SKU hay hàng chép từ dữ liệu.
- Ngày tính tương đối với hiện tại. Không hardcode ID, SKU, ngày, giá của một bản dữ liệu.
- Đăng nhập ở setup project, mỗi vai trò một `storageState`; case dùng đúng vai trò của nó.
- Cấu hình runner: **một worker**, không retry, giữ trace và ảnh chụp khi fail, artifact ra
  `e2e-results/`. Hai bộ test ghi không chạy song song trên cùng stack.
- Chờ form hydrate rồi mới nộp.

## Rule 5: Fixture dùng chung

- Fixture tổ chức theo bề mặt, không theo test: `test` mở rộng với `db` (chỉ đọc), `mailbox`,
  `simulators`, `api`.
- URL, persona, catalog dữ liệu nền gom ở một file env; spec không tự copy hằng số.
- Helper đặt cạnh bộ test của stack; một helper dùng từ hai suite trở lên thì mới tách ra file riêng.

## Rule 6: Kiểm trước khi báo cáo

1. Chạy riêng case mới tới khi đạt.
2. Chạy cả suite của nó.
3. Chạy hai lần liên tiếp trên cùng dữ liệu (`execution.md`).
4. Type-check spec theo cấu hình của stack.
5. Báo cáo số case đã có spec, case chưa có, và kết quả hai lần chạy.

## Checklist

- [ ] Mỗi test khớp một case theo ID; tiêu đề có đủ tag
- [ ] File spec đặt đúng nơi, một suite một file
- [ ] Lớp dữ liệu đã chọn; phần dọn viết trước assert
- [ ] Luồng đi qua UI; `page.request` và SQL chỉ đọc chỉ để sắp xếp và kiểm
- [ ] Không `networkidle`; không `waitForTimeout` thay cho assertion; không hardcode ID, SKU, ngày
- [ ] Một worker; đạt hai lần liên tiếp trên cùng dữ liệu, cổng xanh
