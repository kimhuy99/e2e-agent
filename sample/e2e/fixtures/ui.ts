import { expect, type Locator, type Page } from '@playwright/test';
import { URLS } from './env';
import { trackTask, type Priority, type Task } from './tasks';

/** Chữ dùng trên giao diện, theo đặc tả của stack. */
export const TEXT = {
  heading: 'Việc cần làm',
  added: 'Đã thêm công việc',
  updated: 'Đã cập nhật công việc',
  deleted: 'Đã xoá công việc',
  emptyAll: 'Chưa có công việc nào',
  emptyFiltered: 'Không có công việc nào khớp với bộ lọc',
  overdue: 'Quá hạn',
  priority: { low: 'Thấp', medium: 'Vừa', high: 'Cao' } as Record<Priority, string>,
};

export type TaskFormInput = { title?: string; description?: string; dueDate?: string; priority?: Priority };
export type RowView = {
  title: string;
  completed: boolean;
  priority: string | null;
  overdue: boolean;
  due: string | null; // DD/MM/YYYY, hoặc null khi công việc không có hạn chót
};

export function greeting(name: string, email: string): string {
  return `Xin chào, ${name} (${email})`;
}

export async function openTasks(page: Page): Promise<void> {
  await page.goto(URLS.tasks);
  await expect(page.getByRole('heading', { name: TEXT.heading, level: 1 })).toBeVisible();
}

// Mọi cách tìm đều dựa trên role, label hoặc chữ: không theo ID, class hay hàng chép từ dữ liệu
// (.claude/skills/tester/rules/authoring.md Rule 4).
const rows = (page: Page): Locator => page.getByRole('listitem');

/** Mọi dòng công việc của trang hiện tại. */
export const taskRows = (page: Page): Locator => rows(page);

/** Dòng của một công việc, tìm qua tên truy cập của ô tick. */
export function taskRow(page: Page, title: string): Locator {
  return rows(page).filter({ has: page.getByRole('checkbox', { name: `Hoàn thành ${title}`, exact: true }) });
}

/** Tiêu đề trong một dòng: để kiểm gạch ngang. */
export function titleText(page: Page, title: string): Locator {
  return taskRow(page, title).getByText(title, { exact: true });
}

export function countText(page: Page): Locator {
  return page.getByText(/^\d+ công việc$/);
}

const pager = (page: Page): Locator => page.getByRole('navigation', { name: 'Phân trang' });
export const pageText = (page: Page): Locator => pager(page).getByText(/^Trang \d+ \/ \d+$/);
export const nextPage = (page: Page): Locator => pager(page).getByRole('button', { name: 'Trang sau' });
export const prevPage = (page: Page): Locator => pager(page).getByRole('button', { name: 'Trang trước' });

export async function expectPage(page: Page, number: number, total: number): Promise<void> {
  await expect(pageText(page)).toHaveText(`Trang ${number} / ${total}`);
}

type PagerState = { text: string; prevDisabled: boolean; nextDisabled: boolean };

/**
 * Chụp trạng thái thanh chuyển trang đang có trong DOM, không chờ: null khi danh sách chỉ có một trang.
 * Không dùng `isDisabled()` ở đây vì hàm đó chờ nút xuất hiện, mà thanh có thể vừa biến mất sau khi lọc.
 */
async function pagerState(page: Page): Promise<PagerState | null> {
  return page.evaluate(() => {
    const nav = document.querySelector('nav[aria-label="Phân trang"]');
    if (!nav) return null;
    const buttons = Array.from(nav.querySelectorAll('button'));
    return { text: nav.textContent ?? '', prevDisabled: buttons[0]?.disabled ?? true, nextDisabled: buttons[buttons.length - 1]?.disabled ?? true };
  });
}

/** Bấm một nút chuyển trang rồi chờ số trang đổi. */
async function hop(page: Page, button: Locator): Promise<void> {
  const before = await pageText(page).textContent();
  await button.click();
  await expect(pageText(page)).not.toHaveText(before ?? '');
}

export async function gotoFirstPage(page: Page): Promise<void> {
  for (let guard = 0; guard < 50; guard++) {
    const state = await pagerState(page);
    if (!state || state.prevDisabled) return;
    await hop(page, prevPage(page));
  }
}

/** Sang trang cuối; trả số của trang đó (1 khi danh sách chỉ có một trang). */
export async function gotoLastPage(page: Page): Promise<number> {
  for (let guard = 0; guard < 50; guard++) {
    const state = await pagerState(page);
    if (!state) return 1;
    if (state.nextDisabled) return Number(/Trang (\d+) \//.exec(state.text)?.[1]);
    await hop(page, nextPage(page));
  }
  throw new Error('Danh sách có quá nhiều trang');
}

/** Tiêu đề các dòng của trang hiện tại, theo thứ tự từ trên xuống. */
export async function rowTitles(page: Page): Promise<string[]> {
  const names = await rows(page).getByRole('checkbox').evaluateAll((boxes) => boxes.map((box) => box.getAttribute('aria-label') ?? ''));
  return names.map((name) => name.replace(/^Hoàn thành /, ''));
}

/** Đọc các dòng của trang hiện tại, không chuyển trang. */
export async function readRows(page: Page): Promise<RowView[]> {
  const views: RowView[] = [];
  for (const row of await rows(page).all()) views.push(await readRow(row));
  return views;
}

async function readRow(row: Locator): Promise<RowView> {
  const toggle = row.getByRole('checkbox');
  const due = (await row.getByText(/^Hạn: \d{2}\/\d{2}\/\d{4}$/).allTextContents())[0];
  return {
    title: ((await toggle.getAttribute('aria-label')) ?? '').replace(/^Hoàn thành /, ''),
    completed: await toggle.isChecked(),
    priority: (await row.getByText(/^(Thấp|Vừa|Cao)$/).allTextContents())[0] ?? null,
    overdue: (await row.getByText(TEXT.overdue, { exact: true }).count()) > 0,
    due: due === undefined ? null : due.slice('Hạn: '.length),
  };
}

/** Đọc mọi dòng của danh sách, đi từ trang 1 tới trang cuối. Giữ nguyên lọc và sắp xếp. */
export async function collectRows(page: Page): Promise<RowView[]> {
  await gotoFirstPage(page);
  const views: RowView[] = [];
  for (let guard = 0; guard < 50; guard++) {
    views.push(...(await readRows(page)));
    const state = await pagerState(page);
    if (!state || state.nextDisabled) return views;
    await hop(page, nextPage(page));
  }
  throw new Error('Danh sách có quá nhiều trang');
}

export const createForm = (page: Page): Locator => page.getByRole('form', { name: 'Thêm công việc mới' });
export const editForm = (page: Page): Locator => page.getByRole('form', { name: 'Sửa công việc' });
export const confirmDialog = (page: Page): Locator => page.getByRole('dialog', { name: 'Xoá công việc' });

export async function openCreateForm(page: Page): Promise<Locator> {
  await page.getByRole('button', { name: 'Thêm công việc', exact: true }).click();
  const form = createForm(page);
  await expect(form).toBeVisible();
  return form;
}

export async function fillTaskForm(form: Locator, input: TaskFormInput): Promise<void> {
  if (input.title !== undefined) await form.getByLabel('Tiêu đề', { exact: true }).fill(input.title);
  if (input.description !== undefined) await form.getByLabel('Mô tả', { exact: true }).fill(input.description);
  if (input.dueDate !== undefined) await form.getByLabel('Hạn chót', { exact: true }).fill(input.dueDate);
  if (input.priority !== undefined) await form.getByLabel('Độ ưu tiên', { exact: true }).selectOption(input.priority);
}

export async function saveForm(form: Locator): Promise<void> {
  await form.getByRole('button', { name: 'Lưu', exact: true }).click();
  await expect(form).toBeHidden();
}

/** Thêm công việc qua giao diện như người dùng; trả công việc đã tạo để ghi nhận id mà dọn cuối case. */
export async function createTaskViaUi(page: Page, input: TaskFormInput): Promise<Task> {
  const form = await openCreateForm(page);
  await fillTaskForm(form, input);
  const [response] = await Promise.all([
    page.waitForResponse((candidate) => candidate.request().method() === 'POST' && candidate.url().endsWith('/api/tasks')),
    form.getByRole('button', { name: 'Lưu', exact: true }).click(),
  ]);
  await expect(form).toBeHidden();
  expect(response.status()).toBe(201);
  return trackTask((await response.json()).task as Task);
}

/** Phần tử ngay dưới một trường: quy ước là lỗi của trường đó hiện ở đây. */
export function below(field: Locator): Locator {
  return field.locator('xpath=following-sibling::*[1]');
}
