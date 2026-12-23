import { expect, type Page } from '@playwright/test';
import { test } from './fixtures';
import { displayDate, isoDate } from './fixtures/dates';
import { AUTH, SEED } from './fixtures/env';
import { createTask, e2eTitle, getTask } from './fixtures/tasks';
import { editForm, expectPage, fillTaskForm, gotoLastPage, openTasks, saveForm, taskRow, taskRows, TEXT } from './fixtures/ui';

const ROWS_PER_PAGE = 10;
const sort = (page: Page) => page.getByLabel('Sắp xếp', { exact: true });

test.describe('Sửa công việc @edit @web', () => {
  test.describe('Người dùng danh sách trống', () => {
    test.use({ storageState: AUTH.binh });

    test(
      'TC-EDIT-001: Lưu thay đổi thì danh sách hiện dữ liệu mới và báo Đã cập nhật công việc @edit @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Form sửa điền sẵn dữ liệu hiện tại; đổi cả bốn trường rồi Lưu thì danh sách và API đều cho dữ liệu mới.',
        },
      },
      async ({ page, api }) => {
        const oldTitle = e2eTitle('việc sửa');
        const newTitle = e2eTitle('việc đã sửa');
        const task = await createTask(api, { title: oldTitle, description: '[E2E] mô tả cũ', dueDate: isoDate(20), priority: 'low' });
        const form = editForm(page);

        await test.step('Bấm Sửa trên dòng công việc', async () => {
          await openTasks(page);
          await page.getByRole('button', { name: `Sửa ${oldTitle}`, exact: true }).click();
          await expect(form).toBeVisible();
          await expect(form.getByLabel('Tiêu đề', { exact: true })).toHaveValue(oldTitle);
          await expect(form.getByLabel('Mô tả', { exact: true })).toHaveValue('[E2E] mô tả cũ');
          await expect(form.getByLabel('Hạn chót', { exact: true })).toHaveValue(isoDate(20));
          await expect(form.getByLabel('Độ ưu tiên', { exact: true })).toHaveValue('low');
        });

        await test.step('Sửa tiêu đề, mô tả, hạn chót, độ ưu tiên rồi bấm Lưu', async () => {
          await fillTaskForm(form, { title: newTitle, description: '[E2E] mô tả mới', dueDate: isoDate(50), priority: 'high' });
          await saveForm(form);
          await expect(page.getByRole('status')).toHaveText(TEXT.updated);
        });

        await test.step('Xem dòng của công việc', async () => {
          const row = taskRow(page, newTitle);
          await expect(row).toContainText(newTitle);
          await expect(row).toContainText('[E2E] mô tả mới');
          await expect(row.getByText(TEXT.priority.high, { exact: true })).toBeVisible();
          await expect(row.getByText(`Hạn: ${displayDate(50)}`, { exact: true })).toBeVisible();
        });

        await test.step('Kiểm qua API', async () => {
          expect(await getTask(api, task.id)).toEqual(
            expect.objectContaining({ title: newTitle, description: '[E2E] mô tả mới', dueDate: isoDate(50), priority: 'high' }),
          );
        });
      },
    );

    test(
      'TC-EDIT-003: Xoá hết hạn chốt rồi lưu thì công việc không còn hạn chốt @edit @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Xoá sạch ô Hạn chót rồi Lưu: dòng không còn hạn chót trên giao diện, và API trả dueDate rỗng.',
        },
      },
      async ({ page, api }) => {
        const title = e2eTitle('bỏ hạn');
        const task = await createTask(api, { title, dueDate: isoDate(20) });
        const form = editForm(page);
        const dueText = () => taskRow(page, title).getByText(/^Hạn: /);

        await test.step('Bấm Sửa trên dòng công việc', async () => {
          await openTasks(page);
          await expect(dueText()).toBeVisible();
          await page.getByRole('button', { name: `Sửa ${title}`, exact: true }).click();
          await expect(form).toBeVisible();
          await expect(form.getByLabel('Hạn chót', { exact: true })).toHaveValue(isoDate(20));
        });

        await test.step('Xoá hết giá trị ở trường Hạn chót rồi bấm Lưu', async () => {
          await fillTaskForm(form, { dueDate: '' });
          await saveForm(form);
          await expect(page.getByRole('status')).toHaveText(TEXT.updated);
          await expect(dueText()).toHaveCount(0);
        });

        await test.step('Kiểm qua API', async () => {
          expect((await getTask(api, task.id)).dueDate).toBeNull();
        });

        await test.step('Tải lại trang', async () => {
          await page.reload();
          await expect(taskRow(page, title)).toBeVisible();
          await expect(dueText()).toHaveCount(0);
        });
      },
    );
  });

  test.describe('Người dùng có dữ liệu seed', () => {
    test(
      'TC-EDIT-002: Lưu ở trang cuối khi sắp xếp Cũ nhất thì giữ nguyên trang và cách sắp xếp @edit @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Sửa công việc duy nhất của trang cuối: sau khi lưu vẫn ở trang cuối và cách sắp xếp không đổi.',
        },
      },
      async ({ page, api }) => {
        const title = e2eTitle('việc ở trang cuối');
        const newTitle = e2eTitle('đã sửa ở trang cuối');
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

        await test.step('Bấm Sửa, đổi tiêu đề rồi bấm Lưu', async () => {
          await page.getByRole('button', { name: `Sửa ${title}`, exact: true }).click();
          const form = editForm(page);
          await fillTaskForm(form, { title: newTitle });
          await saveForm(form);
          await expect(page.getByRole('status')).toHaveText(TEXT.updated);
          await expectPage(page, lastPage, lastPage);
          await expect(sort(page)).toHaveValue('oldest');
          await expect(taskRow(page, newTitle)).toBeVisible();
          await expect(taskRow(page, title)).toHaveCount(0);
        });
      },
    );
  });
});
