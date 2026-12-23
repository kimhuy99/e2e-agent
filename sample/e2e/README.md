# Bộ Playwright của stack sample

Chạy trong thư mục này (`sample/e2e/`). Test case ở `../test-cases/` (31 case, đủ 31 case có spec). Luật viết
spec ở `.claude/skills/tester/rules/authoring.md`.

## Chạy

| Việc | Lệnh |
| --- | --- |
| Cài lần đầu | `npm install`, rồi `npx playwright install chromium` |
| Dựng stack | `tools/stack sample up --yes`, chạy từ gốc repo |
| Liệt kê test | `npm run test:list` |
| Chạy cả bộ | `npm test` |
| Chạy hẹp | `npm test -- --grep @smoke` · `npm test -- --grep TC-AUTH-003` · `npm test -- sign-in.spec.ts` |
| Đặt tên cho lần chạy | `E2E_RUN_LABEL=run-1 npm test` |
| Mở báo cáo HTML | `npm run test:report` |
| Kiểm kiểu | `npm run typecheck` |

Mỗi lần chạy, kể cả chạy hẹp hay gọi thẳng `npx playwright test`, đều đi qua project `gate` trước: cổng của
stack phải đạt và app phải trả lời. Không đạt thì không case nào chạy; lý do in ra màn hình và lưu ở `gate.txt`.

Chạy hai lần liên tiếp trên cùng dữ liệu thì đặt `E2E_RUN_LABEL` khác nhau cho hai lần (`run-1`, `run-2`): mỗi lần
một file kết quả riêng, và không chạy `reset` giữa hai lần.

Trên bản có lỗi cài sẵn, một case rớt chậm nhất khoảng 10 giây nữa sau khi phần tử cần không xuất hiện
(`actionTimeout`), không phải chờ hết 60 giây của case.

## Mỗi lần chạy để lại gì

```text
sample/e2e-results/                 # không commit
├── .auth/anh.json, binh.json       # phiên sau đăng nhập, setup ghi lại mỗi lần chạy
├── playwright/
│   ├── gate.txt                    # output của cổng và của warm trong lần chạy cuối
│   ├── <nhãn>.json                 # kết quả JSON của mỗi lần chạy; nhãn mặc định là run-<thời điểm bắt đầu>
│   └── artifacts/                  # trace, ảnh, video của case rớt; dọn sạch trước mỗi lần chạy
└── playwright-report/index.html    # báo cáo HTML của lần chạy cuối
```

`npm run test:list` không ghi file JSON. Không chạy hai lần cùng lúc: chúng dùng chung `.auth/` và `artifacts/`.

Báo cáo của cả vòng E2E lấy các file `<nhãn>.json` này: xong mỗi lần chạy thì chép file JSON, `gate.txt` và artifact
của case rớt vào thư mục vòng của `tester` (`e2e-results/<YYYY-MM>/<DD>/round-…/`) trước khi chạy lần kế tiếp. Xem
`tools/README.md`, mục Báo cáo HTML.

## Bố cục

| File | Vai trò |
| --- | --- |
| `playwright.config.ts` | Runner: một worker, không retry, artifact ra `e2e-results/` (authoring.md Rule 4) |
| `fixtures/env.ts` | Mọi hằng số: URL, tài khoản seed, catalog seed, đường dẫn; nạp `.env` của stack mà không đè biến của shell |
| `fixtures/index.ts` | `test` của bộ sample: fixture `api` dùng chung cookie với page, và tự dọn dữ liệu lớp C quanh mỗi case |
| `fixtures/tasks.ts` | API công việc: tạo, lấy, kiểm lỗi; tiền tố `[E2E]-`; dọn theo id rồi quét theo tiền tố |
| `fixtures/ui.ts` | Cách tìm phần tử theo role và label: dòng công việc, form, hộp thoại, phân trang |
| `fixtures/session.ts`, `fixtures/stack.ts`, `fixtures/dates.ts` | Đăng nhập qua UI; chạy lệnh của `tools/stack`; ngày tính theo UTC |
| `setup/*.setup.ts` | Cổng và warm của stack; đăng nhập từng vai trò rồi lưu `storageState` |
| `<suite>.spec.ts` | Một suite test case, một file spec, cùng tên với file test case |

Spec hiện có: `sign-in`, `sign-up`, `task-list`, `task-create`, `task-edit`, `task-complete`, `task-delete`,
`task-privacy`.

## Viết một spec

Spec là bản tự động hoá của một test case (authoring.md). Tiêu đề của test là tiêu đề của case kèm tag của case,
ghi đúng từng chữ.

```ts
import { test, expect } from './fixtures';
import { AUTH } from './fixtures/env';
import { createTask, e2eTitle } from './fixtures/tasks';
import { openTasks, taskRow } from './fixtures/ui';

// Vai trò mặc định là anh, người dùng có dữ liệu seed. Case của vai trò khác: gom vào một describe con.
test.describe('Thêm công việc @create @web', () => {
  test.describe('Người dùng danh sách trống', () => {
    test.use({ storageState: AUTH.binh });

    test(
      'TC-XXX-000: <tiêu đề của case> @create @seed-only @web',
      { annotation: { type: 'description', description: 'Case chứng minh điều gì' } },
      async ({ page, api }) => {
        const title = e2eTitle('tên bịa'); // [E2E]-<thời điểm> tên bịa: nhìn ra là dữ liệu test
        await createTask(api, { title }); // sắp xếp qua API; id được ghi nhận để dọn cuối case

        await test.step('<tên bước>, đúng như trong test case', async () => {
          await openTasks(page);
          await expect(taskRow(page, title)).toBeVisible();
        });
      },
    );
  });
});
```

- Chưa đăng nhập: `test.use({ storageState: AUTH.none })`.
- `api` là `page.request`: chỉ dùng để sắp xếp và kiểm, không thay cho thao tác đang được test. Spec không đọc,
  lưu hay chuyển cookie hay token.
- Mỗi bước của test case là một `test.step`, cùng tên; kỳ vọng dùng `expect(...).toBeVisible()`, `toBeDisabled()`
  và tương tự. Không `networkidle`, không `waitForTimeout`.
- Dọn dữ liệu: công việc tạo qua `createTask` hay `createTaskViaUi` được dọn tự động sau mỗi case. Tự tạo bằng
  cách khác thì gọi `trackTask`. Case đụng tới dòng seed phải tự trả lại (xem `TC-DONE-003`).
- Tìm phần tử theo role và label. `test.use` với `devices` không đặt được trong `describe`; `storageState` thì đặt được.

## Đổi cổng và múi giờ

`WEB_PORT` đọc từ `sample/.env` (mặc định `5180`). Muốn trỏ chỗ khác thì đặt `E2E_BASE_URL`.

Trình duyệt chạy ở múi giờ UTC vì server tính "hôm nay" theo ngày UTC; nhờ vậy các case về hạn chót chạy được
ở bất kỳ giờ nào. Với người dùng ở múi giờ khác, giao diện tính "hôm nay" theo giờ trình duyệt, nên quanh nửa đêm
địa phương nhãn Quá hạn có thể lệch với server.
