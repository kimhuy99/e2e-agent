import { expect } from '@playwright/test';
import { test } from './fixtures';
import { AUTH, URLS } from './fixtures/env';
import { createTask, e2eTitle, expectApiError } from './fixtures/tasks';
import { openTasks, taskRow } from './fixtures/ui';

test.describe('Quyền trên công việc @privacy @web', () => {
  test(
    'TC-PRIV-001: Người dùng khác không thấy và không sửa, xoá được công việc của người khác dù gọi thẳng API @privacy @seed-only @web',
    {
      annotation: {
        type: 'description',
        description: 'Công việc của anh: người dùng khác không thấy trên giao diện, và API lấy, sửa, xoá đều trả 404 trong khi công việc không đổi.',
      },
    },
    async ({ page, api, browser }) => {
      const title = e2eTitle('của Anh');
      const task = await createTask(api, { title, description: '[E2E] của Anh' });
      const path = `/api/tasks/${task.id}`;
      // Phiên của người dùng khác: một context riêng dựng từ phiên đã lưu của setup project.
      const other = await browser.newContext({ storageState: AUTH.binh, baseURL: URLS.base });

      try {
        await test.step('Đăng nhập người dùng khác rồi mở trang danh sách', async () => {
          const otherPage = await other.newPage();
          await openTasks(otherPage);
          await expect(taskRow(otherPage, title)).toHaveCount(0);
        });

        await test.step('Người dùng khác gọi API lấy công việc', async () => {
          await expectApiError(await other.request.get(path), 404, 'NOT_FOUND');
        });

        await test.step('Người dùng khác gọi API sửa công việc', async () => {
          await expectApiError(await other.request.patch(path, { data: { title: '[E2E] bị người khác sửa' } }), 404, 'NOT_FOUND');
        });

        await test.step('Người dùng khác gọi API xoá công việc', async () => {
          await expectApiError(await other.request.delete(path), 404, 'NOT_FOUND');
        });

        await test.step('Chủ sở hữu gọi API lấy công việc', async () => {
          const response = await api.get(path);
          expect(response.status()).toBe(200);
          expect((await response.json()).task.title).toBe(title);
        });

        await test.step('Chủ sở hữu mở trang danh sách', async () => {
          await openTasks(page);
          await expect(taskRow(page, title)).toContainText(title);
        });
      } finally {
        await other.close();
      }
    },
  );
});
