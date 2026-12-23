import { test, expect } from './fixtures';
import { displayDate, isoDate } from './fixtures/dates';
import { AUTH, PERSONAS, URLS } from './fixtures/env';
import { fillCredentials, signIn } from './fixtures/session';
import { runTool } from './fixtures/stack';
import { e2eTitle, expectApiError, findTask } from './fixtures/tasks';
import { createTaskViaUi, greeting, openTasks, taskRow, TEXT } from './fixtures/ui';

const signedInAs = (account: { name: string; email: string }) => greeting(account.name, account.email);

test.describe('Đăng nhập, đăng xuất và phiên @auth @web', () => {
  test.describe('Người chưa đăng nhập', () => {
    test.use({ storageState: AUTH.none });

    test(
      'TC-AUTH-001: Đăng nhập đúng thì vào trang Việc cần làm với đúng người dùng @auth @smoke @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Đăng nhập bằng tài khoản seed: vào được danh sách với đúng người dùng, và phiên giữ nguyên khi tải lại trang.',
        },
      },
      async ({ page }) => {
        await test.step('Mở trang đăng nhập', async () => {
          await page.goto(URLS.login);
          await expect(page.getByLabel('Email', { exact: true })).toBeVisible();
          await expect(page.getByLabel('Mật khẩu', { exact: true })).toBeVisible();
          await expect(page.getByRole('button', { name: 'Đăng nhập', exact: true })).toBeVisible();
        });

        await test.step('Nhập đúng email và mật khẩu rồi bấm Đăng nhập', async () => {
          await fillCredentials(page, PERSONAS.anh);
          await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
          await expect(page).toHaveURL(/\/tasks$/);
          await expect(page.getByRole('heading', { name: TEXT.heading, level: 1 })).toBeVisible();
          await expect(page.getByText(signedInAs(PERSONAS.anh), { exact: true })).toBeVisible();
        });

        await test.step('Tải lại trang', async () => {
          await page.reload();
          await expect(page).toHaveURL(/\/tasks$/);
          await expect(page.getByText(signedInAs(PERSONAS.anh), { exact: true })).toBeVisible();
        });
      },
    );

    test(
      'TC-AUTH-002: Nhập email viết in hoa vẫn đăng nhập được @auth @seed-only @web',
      { annotation: { type: 'description', description: 'Email không phân biệt hoa thường: viết in hoa vẫn vào được đúng tài khoản.' } },
      async ({ page }) => {
        await test.step('Nhập email viết in hoa và mật khẩu đúng rồi bấm Đăng nhập', async () => {
          await signIn(page, { email: PERSONAS.anh.email.toUpperCase(), password: PERSONAS.anh.password });
          await expect(page.getByText(signedInAs(PERSONAS.anh), { exact: true })).toBeVisible();
        });
      },
    );

    test(
      'TC-AUTH-003: Sai mật khẩu thì báo Email hoặc mật khẩu không đúng và ở lại trang đăng nhập @auth @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Mật khẩu đúng nhưng đổi một chữ thành in hoa là sai mật khẩu: bị từ chối, lỗi hiện ở đầu form, không tạo phiên.',
        },
      },
      async ({ page }) => {
        await test.step('Nhập đúng email và một mật khẩu sai rồi bấm Đăng nhập', async () => {
          await page.goto(URLS.login);
          await fillCredentials(page, { email: PERSONAS.anh.email, password: 'Password123' });
          await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();

          const alert = page.getByRole('alert');
          const email = page.getByLabel('Email', { exact: true });
          await expect(alert).toHaveText('Email hoặc mật khẩu không đúng');
          await expect(page).toHaveURL(/\/login$/);
          const [alertBox, emailBox] = await Promise.all([alert.boundingBox(), email.boundingBox()]);
          expect(alertBox && emailBox && alertBox.y < emailBox.y, 'lỗi phải hiện ở đầu form, trên trường Email').toBe(true);
        });

        await test.step('Mở trang danh sách', async () => {
          await page.goto(URLS.tasks);
          await expect(page).toHaveURL(/\/login$/);
        });
      },
    );

    test(
      'TC-AUTH-005: Chưa đăng nhập thì không xem được công việc dù mở trang hay gọi API @auth @web',
      {
        annotation: {
          type: 'description',
          description: 'Không có phiên: mở trang danh sách hay trang gốc đều bị đưa về đăng nhập, và API trả 401.',
        },
      },
      async ({ page, request }) => {
        await test.step('Mở trang danh sách khi chưa đăng nhập', async () => {
          await page.goto(URLS.tasks);
          await expect(page).toHaveURL(/\/login$/);
        });

        await test.step('Gọi API lấy công việc mà không có cookie phiên', async () => {
          await expectApiError(await request.get('/api/tasks'), 401, 'UNAUTHENTICATED');
        });

        await test.step('Mở trang gốc', async () => {
          await page.goto(URLS.home);
          await expect(page).toHaveURL(/\/login$/);
        });
      },
    );
  });

  // Vai trò mặc định của project: người dùng có dữ liệu seed, đã đăng nhập ở setup project.
  test.describe('Người dùng có dữ liệu seed', () => {
    test(
      'TC-AUTH-004: Đăng xuất thì về trang đăng nhập và không vào lại danh sách được @auth @seed-only @web',
      { annotation: { type: 'description', description: 'Sau khi bấm Đăng xuất: về trang đăng nhập, và mở lại danh sách cũng bị đưa về đó.' } },
      async ({ page }) => {
        await test.step('Bấm Đăng xuất ở trang danh sách', async () => {
          await openTasks(page);
          await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
          await expect(page).toHaveURL(/\/login$/);
        });

        await test.step('Mở lại trang danh sách', async () => {
          await page.goto(URLS.tasks);
          await expect(page).toHaveURL(/\/login$/);
        });
      },
    );

    test(
      'TC-AUTH-006: Tắt bật lại stack thì phiên còn hiệu lực và công việc đã tạo vẫn còn @auth @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Tạo một công việc, tắt rồi bật lại stack (không tạo lại dữ liệu): vẫn đăng nhập và công việc vẫn còn nguyên.',
        },
      },
      async ({ page, api }) => {
        test.setTimeout(180_000); // tắt rồi bật lại stack mất khoảng 20 giây
        const title = e2eTitle('giữ lại');
        const dueDate = isoDate(40);

        await test.step('Thêm công việc qua form Thêm công việc', async () => {
          await openTasks(page);
          await createTaskViaUi(page, { title, dueDate, priority: 'high' });
          await expect(page.getByRole('status')).toHaveText(TEXT.added);
          await expect(taskRow(page, title)).toBeVisible();
        });

        await test.step('Tắt rồi bật lại stack, không chạy reset', async () => {
          await runTool(['stop']);
          await runTool(['start']);
          expect(await runTool(['gate'])).toMatch(/cổng\s+đạt \d+\/\d+ dòng/);
        });

        await test.step('Tải lại trang trong trình duyệt', async () => {
          await page.reload();
          await expect(page).toHaveURL(/\/tasks$/);
          await expect(page.getByText(signedInAs(PERSONAS.anh), { exact: true })).toBeVisible();
        });

        await test.step('Xem dòng của công việc vừa tạo', async () => {
          const row = taskRow(page, title);
          await expect(row).toContainText(title);
          await expect(row.getByText(`Hạn: ${displayDate(40)}`, { exact: true })).toBeVisible();
          await expect(row.getByText(TEXT.priority.high, { exact: true })).toBeVisible();
          expect((await findTask(api, title))?.dueDate).toBe(dueDate);
        });
      },
    );
  });
});
