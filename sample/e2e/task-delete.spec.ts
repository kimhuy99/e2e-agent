import { expect, type Page } from '@playwright/test';
import { test } from './fixtures';
import { AUTH, SEED } from './fixtures/env';
import { createTask, e2eTitle, expectApiError } from './fixtures/tasks';
import { confirmDialog, expectPage, gotoLastPage, openTasks, taskRow, taskRows, TEXT } from './fixtures/ui';

const ROWS_PER_PAGE = 10;
const sort = (page: Page) => page.getByLabel('Sắp xếp', { exact: true });
const dialogButton = (page: Page, name: string) => confirmDialog(page).getByRole('button', { name, exact: true });

test.describe('Xoá công việc @delete @web', () => {
  test.describe('Người dùng danh sách trống', () => {
    test.use({ storageState: AUTH.binh });

    test(
      'TC-DELETE-001: Xoá công việc thì dòng biến khỏi danh sách và API không còn trả công việc đó @delete @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Bấm Xoá: hộp thoại hỏi lại đúng công việc; bấm Xoá trong hộp thoại thì dòng biến mất và API trả 404.',
        },
      },
      async ({ page, api }) => {
        const title = e2eTitle('việc xoá');
        const task = await createTask(api, { title });

        await test.step('Bấm Xoá trên dòng công việc', async () => {
          await openTasks(page);
          await page.getByRole('button', { name: `Xoá ${title}`, exact: true }).click();
          const dialog = confirmDialog(page);
          await expect(dialog).toBeVisible();
          await expect(dialog).toContainText('Bạn có chắc muốn xoá công việc này?');
          await expect(dialog).toContainText(title);
          await expect(dialogButton(page, 'Huỷ')).toBeVisible();
          await expect(dialogButton(page, 'Xoá')).toBeVisible();
        });

        await test.step('Bấm Xoá trong hộp thoại', async () => {
          await dialogButton(page, 'Xoá').click();
          await expect(confirmDialog(page)).toBeHidden();
          await expect(page.getByRole('status')).toHaveText(TEXT.deleted);
          await expect(taskRow(page, title)).toHaveCount(0);
        });

        await test.step('Kiểm qua API', async () => {
          await expectApiError(await api.get(`/api/tasks/${task.id}`), 404, 'NOT_FOUND');
        });

        await test.step('Tải lại trang', async () => {
          await page.reload();
          await expect(taskRow(page, title)).toHaveCount(0);
        });
      },
    );
  });

  test.describe('Người dùng có dữ liệu seed', () => {
    test(
      'TC-DELETE-002: Xoá dòng cuối của trang cuối thì danh sách về trang trước @delete @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Trang cuối chỉ còn một dòng: xoá dòng đó thì danh sách lùi về trang trước.',
        },
      },
      async ({ page, api }) => {
        const title = e2eTitle('dòng cuối');
        // Seed có 30 công việc, cộng công việc của case: trang cuối là trang thứ 4 với đúng một dòng.
        const lastPage = Math.ceil((SEED.anhTasks + 1) / ROWS_PER_PAGE);
        await createTask(api, { title });

        await test.step('Chọn Sắp xếp là Cũ nhất rồi bấm Trang sau tới trang cuối', async () => {
          await openTasks(page);
          await sort(page).selectOption('oldest');
          await expect(taskRows(page).first()).toContainText(SEED.oldest);
          expect(await gotoLastPage(page)).toBe(lastPage);
          await expect(taskRows(page)).toHaveCount(1);
          await expect(taskRow(page, title)).toBeVisible();
        });

        await test.step('Bấm Xoá trên dòng đó rồi bấm Xoá trong hộp thoại', async () => {
          await page.getByRole('button', { name: `Xoá ${title}`, exact: true }).click();
          await dialogButton(page, 'Xoá').click();
          await expect(page.getByRole('status')).toHaveText(TEXT.deleted);
          await expectPage(page, lastPage - 1, lastPage - 1);
          await expect(taskRows(page)).toHaveCount(ROWS_PER_PAGE);
        });
      },
    );
  });
});
