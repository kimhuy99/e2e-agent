import { expect, type Page } from '@playwright/test';
import { test } from './fixtures';
import { AUTH, SEED } from './fixtures/env';
import { createTask, e2eTitle, findTask, getTask } from './fixtures/tasks';
import { countText, openTasks, taskRow, taskRows, titleText } from './fixtures/ui';

const STRUCK = 'line-through';

/** Bấm ô tick của một dòng và chờ request lưu trạng thái thành công, để bước sau không chạy trước khi lưu xong. */
async function setCompleted(page: Page, title: string, completed: boolean): Promise<void> {
  const [response] = await Promise.all([
    page.waitForResponse((candidate) => candidate.request().method() === 'PATCH' && candidate.url().includes('/api/tasks/')),
    page.getByRole('checkbox', { name: `Hoàn thành ${title}`, exact: true }).setChecked(completed),
  ]);
  expect(response.status()).toBe(200);
}

const toggleOf = (page: Page, title: string) => page.getByRole('checkbox', { name: `Hoàn thành ${title}`, exact: true });

test.describe('Đánh dấu hoàn thành @complete @web', () => {
  test.describe('Người dùng danh sách trống', () => {
    test.use({ storageState: AUTH.binh });

    test(
      'TC-DONE-001: Tick một dòng thì công việc thành đã hoàn thành ngay và giữ nguyên sau khi tải lại @complete @smoke @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Tick rồi bỏ tick một công việc: giao diện đổi ngay, trạng thái lưu được và giữ nguyên sau khi tải lại trang.',
        },
      },
      async ({ page, api }) => {
        const title = e2eTitle('việc đánh dấu');
        const task = await createTask(api, { title, dueDate: undefined });
        const toggle = () => toggleOf(page, title);

        await test.step('Bấm ô tick của dòng công việc', async () => {
          await openTasks(page);
          await setCompleted(page, title, true);
          await expect(toggle()).toBeChecked();
          await expect(titleText(page, title)).toHaveCSS('text-decoration-line', STRUCK);
        });

        await test.step('Tải lại trang', async () => {
          await page.reload();
          await expect(toggle()).toBeChecked();
          await expect(titleText(page, title)).toHaveCSS('text-decoration-line', STRUCK);
        });

        await test.step('Kiểm qua API', async () => {
          expect((await getTask(api, task.id)).completed).toBe(true);
        });

        await test.step('Bấm lại ô tick', async () => {
          await setCompleted(page, title, false);
          await expect(toggle()).not.toBeChecked();
          await expect(titleText(page, title)).not.toHaveCSS('text-decoration-line', STRUCK);
        });

        await test.step('Tải lại trang rồi kiểm qua API', async () => {
          await page.reload();
          await expect(toggle()).not.toBeChecked();
          expect((await getTask(api, task.id)).completed).toBe(false);
        });
      },
    );

    test(
      'TC-DONE-002: Đang lọc theo trạng thái thì tick hoặc bỏ tick làm dòng không còn khớp biến khỏi danh sách @complete @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Đang lọc Chưa hoàn thành mà tick thì dòng biến mất; lọc Đã hoàn thành mà bỏ tick thì dòng cũng biến mất.',
        },
      },
      async ({ page, api }) => {
        const done = e2eTitle('việc đã xong');
        const active = e2eTitle('việc chưa xong');
        const doneTask = await createTask(api, { title: done });
        await createTask(api, { title: active });
        expect((await api.patch(`/api/tasks/${doneTask.id}`, { data: { completed: true } })).status()).toBe(200);
        const status = () => page.getByLabel('Trạng thái', { exact: true });

        await test.step('Chọn Trạng thái là Chưa hoàn thành', async () => {
          await openTasks(page);
          await status().selectOption('active');
          await expect(taskRows(page)).toHaveCount(1);
          await expect(taskRow(page, active)).toBeVisible();
          await expect(countText(page)).toHaveText('1 công việc');
        });

        await test.step('Bấm ô tick của dòng việc chưa xong', async () => {
          await setCompleted(page, active, true);
          await expect(taskRow(page, active)).toHaveCount(0);
          await expect(countText(page)).toHaveText('0 công việc');
        });

        await test.step('Chọn Trạng thái là Đã hoàn thành', async () => {
          await status().selectOption('done');
          await expect(taskRows(page)).toHaveCount(2);
          await expect(toggleOf(page, done)).toBeChecked();
          await expect(toggleOf(page, active)).toBeChecked();
          await expect(countText(page)).toHaveText('2 công việc');
        });

        await test.step('Bấm ô tick của dòng việc chưa xong để bỏ tick', async () => {
          await setCompleted(page, active, false);
          await expect(taskRow(page, active)).toHaveCount(0);
          await expect(taskRows(page)).toHaveCount(1);
          await expect(taskRow(page, done)).toBeVisible();
          await expect(countText(page)).toHaveText('1 công việc');
        });
      },
    );
  });

  test.describe('Người dùng có dữ liệu seed', () => {
    // Dòng seed dùng để kiểm: công việc quá hạn, chưa hoàn thành.
    const seedTask = SEED.overdue[SEED.overdue.length - 1];

    // Dòng này là dữ liệu seed: nếu case dừng giữa chừng thì trả về chưa hoàn thành trước khi chạy case khác.
    test.afterEach(async ({ api }) => {
      const seed = await findTask(api, seedTask.title);
      if (seed?.completed) await api.patch(`/api/tasks/${seed.id}`, { data: { completed: false } });
    });

    test(
      'TC-DONE-003: Công việc đã hoàn thành không mang nhãn Quá hạn dù hạn chốt trong quá khứ @complete @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Tick một công việc quá hạn thì nhãn Quá hạn biến mất; bỏ tick thì nhãn trở lại.',
        },
      },
      async ({ page }) => {
        const row = () => taskRow(page, seedTask.title);

        // Nếu lần chạy trước dừng giữa chừng và để dòng này đã hoàn thành thì bỏ tick trước.
        await openTasks(page);
        if (await toggleOf(page, seedTask.title).isChecked()) await setCompleted(page, seedTask.title, false);

        await test.step('Bấm ô tick của công việc quá hạn', async () => {
          await expect(row().getByText('Quá hạn', { exact: true })).toBeVisible();
          await setCompleted(page, seedTask.title, true);
          await expect(row().getByText('Quá hạn', { exact: true })).toHaveCount(0);
          await expect(toggleOf(page, seedTask.title)).toBeChecked();
          await expect(titleText(page, seedTask.title)).toHaveCSS('text-decoration-line', STRUCK);
          await expect(row().getByText(/^Hạn: /)).toBeVisible();
        });

        await test.step('Tải lại trang', async () => {
          await page.reload();
          await expect(row()).toBeVisible();
          await expect(row().getByText('Quá hạn', { exact: true })).toHaveCount(0);
        });

        await test.step('Bấm lại ô tick', async () => {
          await setCompleted(page, seedTask.title, false);
          await expect(toggleOf(page, seedTask.title)).not.toBeChecked();
          await expect(row().getByText('Quá hạn', { exact: true })).toBeVisible();
        });
      },
    );
  });
});
