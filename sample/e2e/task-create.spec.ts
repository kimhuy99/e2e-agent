import { type Locator, type Page, type Response } from '@playwright/test';
import { test, expect } from './fixtures';
import { displayDate, isoDate } from './fixtures/dates';
import { AUTH, SEED } from './fixtures/env';
import { e2eTitle, expectApiError, findTask, listTasks, trackTask } from './fixtures/tasks';
import {
  below,
  countText,
  createForm,
  createTaskViaUi,
  expectPage,
  fillTaskForm,
  nextPage,
  openCreateForm,
  openTasks,
  taskRow,
  taskRows,
  TEXT,
} from './fixtures/ui';

const PAGES = 3;

/** Bấm Lưu và bắt phản hồi của API tạo công việc, để kiểm cả phía server. */
async function submitCreate(page: Page, form: Locator): Promise<Response> {
  const [response] = await Promise.all([
    page.waitForResponse((candidate) => candidate.request().method() === 'POST' && candidate.url().endsWith('/api/tasks')),
    form.getByRole('button', { name: 'Lưu', exact: true }).click(),
  ]);
  return response;
}

test.describe('Thêm công việc @create @web', () => {
  test.describe('Người dùng danh sách trống', () => {
    test.use({ storageState: AUTH.binh });

    test(
      'TC-CREATE-001: Lưu công việc mới thì công việc hiện trong danh sách với đúng dữ liệu đã nhập @create @smoke @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Điền đủ bốn trường rồi Lưu: form đóng, có thông báo, dòng mới hiện đúng dữ liệu và giữ nguyên sau khi tải lại.',
        },
      },
      async ({ page, api }) => {
        const title = e2eTitle('việc mới');
        const description = '[E2E] mô tả kiểm thử';
        const dueDate = isoDate(40);
        const form = createForm(page);

        await test.step('Bấm Thêm công việc', async () => {
          await openTasks(page);
          await page.getByRole('button', { name: 'Thêm công việc', exact: true }).click();
          await expect(form).toBeVisible();
          await expect(form.getByLabel('Tiêu đề', { exact: true })).toBeVisible();
          await expect(form.getByLabel('Mô tả', { exact: true })).toBeVisible();
          await expect(form.getByLabel('Hạn chót', { exact: true })).toBeVisible();
          await expect(form.getByLabel('Độ ưu tiên', { exact: true })).toHaveValue('medium');
          await expect(form.getByRole('button', { name: 'Lưu', exact: true })).toBeVisible();
          await expect(form.getByRole('button', { name: 'Huỷ', exact: true })).toBeVisible();
          const [formBox, listBox] = await Promise.all([form.boundingBox(), countText(page).boundingBox()]);
          expect(formBox && listBox && formBox.y < listBox.y, 'form phải hiện phía trên danh sách').toBe(true);
        });

        await test.step('Điền tiêu đề, mô tả, hạn chót, độ ưu tiên Cao rồi bấm Lưu', async () => {
          await fillTaskForm(form, { title, description, dueDate, priority: 'high' });
          const response = await submitCreate(page, form);
          await expect(form).toBeHidden();
          await expect(page.getByRole('status')).toHaveText(TEXT.added);
          trackTask((await response.json()).task);
        });

        await test.step('Xem dòng của công việc trong danh sách', async () => {
          const row = taskRow(page, title);
          await expect(row).toContainText(title);
          await expect(row).toContainText(description);
          await expect(row.getByText(TEXT.priority.high, { exact: true })).toBeVisible();
          await expect(row.getByText(`Hạn: ${displayDate(40)}`, { exact: true })).toBeVisible();
          await expect(row.getByRole('checkbox')).not.toBeChecked();
          await expect(page.getByRole('button', { name: `Sửa ${title}`, exact: true })).toBeVisible();
          await expect(page.getByRole('button', { name: `Xoá ${title}`, exact: true })).toBeVisible();
        });

        await test.step('Tải lại trang', async () => {
          await page.reload();
          const row = taskRow(page, title);
          await expect(row).toContainText(description);
          await expect(row.getByText(`Hạn: ${displayDate(40)}`, { exact: true })).toBeVisible();
          await expect(row.getByText(TEXT.priority.high, { exact: true })).toBeVisible();
        });

        await test.step('Kiểm qua API', async () => {
          expect(await findTask(api, title)).toEqual(
            expect.objectContaining({ title, description, dueDate, priority: 'high', completed: false }),
          );
        });
      },
    );

    test(
      'TC-CREATE-003: Tiêu đề chỉ có khoảng trắng thì bị từ chối và không tạo công việc @create @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Tiêu đề toàn khoảng trắng bị coi là bỏ trống: form không đóng, lỗi hiện dưới trường Tiêu đề, không tạo công việc.',
        },
      },
      async ({ page, api }) => {
        const before = (await listTasks(api)).total;
        const form = createForm(page);

        await test.step('Bấm Thêm công việc, nhập Tiêu đề là năm dấu cách rồi bấm Lưu', async () => {
          await openTasks(page);
          await openCreateForm(page);
          await fillTaskForm(form, { title: '     ' });
          await expectApiError(await submitCreate(page, form), 400, 'VALIDATION_ERROR', ['title']);
          await expect(form).toBeVisible();
          const error = below(form.getByLabel('Tiêu đề', { exact: true }));
          await expect(error).toHaveRole('alert');
          await expect(error).toHaveText('Vui lòng nhập tiêu đề');
        });

        await test.step('Kiểm tổng số công việc qua API', async () => {
          expect((await listTasks(api)).total).toBe(before);
        });
      },
    );

    test(
      'TC-CREATE-004: Tiêu đề quá 100 ký tự và mô tả quá 500 ký tự thì bị từ chối, mỗi trường một lỗi @create @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Tiêu đề 101 ký tự và mô tả 501 ký tự: hai lỗi cùng hiện dưới đúng trường, form giữ dữ liệu, không tạo công việc.',
        },
      },
      async ({ page, api }) => {
        const before = (await listTasks(api)).total;
        const title = e2eTitle('a'.repeat(80));
        const description = 'b'.repeat(501);
        expect(title.length).toBe(101);
        const form = createForm(page);

        await test.step('Nhập tiêu đề 101 ký tự, mô tả 501 ký tự rồi bấm Lưu', async () => {
          await openTasks(page);
          await openCreateForm(page);
          await fillTaskForm(form, { title, description });
          await expectApiError(await submitCreate(page, form), 400, 'VALIDATION_ERROR', ['description', 'title']);
          await expect(form).toBeVisible();
          const titleField = form.getByLabel('Tiêu đề', { exact: true });
          const descriptionField = form.getByLabel('Mô tả', { exact: true });
          await expect(below(titleField)).toHaveRole('alert');
          await expect(below(titleField)).toHaveText('Tiêu đề không được quá 100 ký tự');
          await expect(below(descriptionField)).toHaveRole('alert');
          await expect(below(descriptionField)).toHaveText('Mô tả không được quá 500 ký tự');
          await expect(page.getByRole('alert')).toHaveCount(2);
          await expect(titleField).toHaveValue(title);
          await expect(descriptionField).toHaveValue(description);
        });

        await test.step('Kiểm tổng số công việc qua API', async () => {
          expect((await listTasks(api)).total).toBe(before);
        });
      },
    );

    test(
      'TC-CREATE-005: Hạn chốt trong quá khứ thì bị từ chối với thông báo Hạn chốt không được ở quá khứ @create @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Hạn chốt cách đây 30 ngày bị server từ chối; lỗi hiện dưới trường Hạn chót và không tạo công việc.',
        },
      },
      async ({ page, api }) => {
        const before = (await listTasks(api)).total;
        const title = e2eTitle('hạn trong quá khứ');
        const form = createForm(page);

        await test.step('Nhập tiêu đề và hạn chót cách đây 30 ngày rồi bấm Lưu', async () => {
          await openTasks(page);
          await openCreateForm(page);
          await fillTaskForm(form, { title, dueDate: isoDate(-30) });
          await expectApiError(await submitCreate(page, form), 400, 'VALIDATION_ERROR', ['dueDate']);
          await expect(form).toBeVisible();
          const error = below(form.getByLabel('Hạn chót', { exact: true }));
          await expect(error).toHaveRole('alert');
          await expect(error).toHaveText('Hạn chót không được ở quá khứ');
          await expect(form.getByLabel('Tiêu đề', { exact: true })).toHaveValue(title);
        });

        await test.step('Kiểm tổng số công việc qua API', async () => {
          expect((await listTasks(api)).total).toBe(before);
        });
      },
    );
  });

  test.describe('Người dùng có dữ liệu seed', () => {
    test(
      'TC-CREATE-002: Thêm công việc khi đang ở trang sau thì danh sách về trang 1 @create @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Đang ở trang 2 của danh sách seed, thêm một công việc: danh sách về trang 1 với công việc mới ở dòng đầu.',
        },
      },
      async ({ page }) => {
        const title = e2eTitle('về trang một');

        await test.step('Sang trang 2 của trang danh sách', async () => {
          await openTasks(page);
          await nextPage(page).click();
          await expectPage(page, 2, PAGES);
        });

        await test.step('Thêm công việc qua form như TC-CREATE-001', async () => {
          await createTaskViaUi(page, { title });
          await expect(page.getByRole('status')).toHaveText(TEXT.added);
          // 31 công việc chia 4 trang, 10 dòng mỗi trang.
          await expectPage(page, 1, Math.ceil((SEED.anhTasks + 1) / 10));
          await expect(taskRows(page).first()).toContainText(title);
          await expect(countText(page)).toHaveText(`${SEED.anhTasks + 1} công việc`);
        });
      },
    );
  });
});
