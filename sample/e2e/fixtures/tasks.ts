import { expect, type APIRequestContext, type APIResponse, type Response } from '@playwright/test';

export type Priority = 'low' | 'medium' | 'high';
export type Task = {
  id: number;
  title: string;
  description: string;
  dueDate: string | null;
  priority: Priority;
  completed: boolean;
};
export type TaskInput = { title: string; description?: string; dueDate?: string | null; priority?: Priority };
type TaskPage = { items: Task[]; page: number; total: number; totalPages: number };

/** Tiền tố của mọi công việc do test tạo: nhìn ra là dữ liệu giả, và dọn được theo tiền tố này. */
export const E2E_PREFIX = '[E2E]-';
const STAMP = new Date().toISOString().replace(/\D/g, '').slice(0, 14);

export function e2eTitle(suffix: string): string {
  return `${E2E_PREFIX}${STAMP} ${suffix}`;
}

export function e2eEmail(): string {
  return `e2e-${STAMP}@example.com`;
}

// Id của những công việc test đã tạo trong worker này. Dọn theo id trước, để việc dọn không lệ thuộc vào
// cách danh sách hay tìm kiếm của sản phẩm: sản phẩm sai thì test vẫn không đổ dữ liệu rác sang case khác.
const created = new Set<number>();

/** Ghi nhận một công việc test vừa tạo để dọn cuối case. */
export function trackTask(task: Task): Task {
  created.add(task.id);
  return task;
}

function errorBody(response: APIResponse | Response): Promise<{ code: string; issues?: { field: string; message: string }[] }> {
  return response.json().then((body) => body.error);
}

/** Sắp xếp dữ liệu qua API trong phiên đã đăng nhập của page. */
export async function createTask(api: APIRequestContext, input: TaskInput): Promise<Task> {
  const response = await api.post('/api/tasks', { data: { description: '', priority: 'medium', ...input } });
  expect(response.status(), await response.text()).toBe(201);
  return trackTask((await response.json()).task as Task);
}

export async function getTask(api: APIRequestContext, id: number): Promise<Task> {
  const response = await api.get(`/api/tasks/${id}`);
  expect(response.status(), await response.text()).toBe(200);
  return (await response.json()).task as Task;
}

export async function listTasks(api: APIRequestContext, query: Record<string, string | number> = {}): Promise<TaskPage> {
  const response = await api.get('/api/tasks', { params: query });
  expect(response.status(), await response.text()).toBe(200);
  return (await response.json()) as TaskPage;
}

/** Mọi công việc của người dùng đang đăng nhập, đi từng trang và không dùng tìm kiếm. */
async function everyTask(api: APIRequestContext): Promise<Task[]> {
  const tasks = new Map<number, Task>();
  for (let page = 1; page < 50; page++) {
    const data = await listTasks(api, { page });
    const fresh = data.items.filter((task) => !tasks.has(task.id));
    for (const task of fresh) tasks.set(task.id, task);
    if (page >= data.totalPages || fresh.length === 0) return [...tasks.values()];
  }
  return [...tasks.values()];
}

export async function findTask(api: APIRequestContext, title: string): Promise<Task | undefined> {
  const data = await listTasks(api, { q: title });
  return data.items.find((task) => task.title === title) ?? (await everyTask(api)).find((task) => task.title === title);
}

/** Kiểm một phản hồi lỗi của API: đúng status, đúng code, và đúng các trường bị báo lỗi. */
export async function expectApiError(
  response: APIResponse | Response,
  status: number,
  code: string,
  fields?: string[],
): Promise<void> {
  expect(response.status(), await response.text()).toBe(status);
  const error = await errorBody(response);
  expect(error.code).toBe(code);
  if (fields) expect(error?.issues?.map((issue) => issue.field).sort()).toEqual([...fields].sort());
}

/**
 * Dọn dữ liệu lớp C của người dùng đang đăng nhập: trước hết xoá theo id những công việc test đã tạo
 * trong case, rồi quét theo tiền tố [E2E]- để bắt sót của một lần chạy bị kill.
 * Chạy trước và sau mỗi case.
 */
export async function deleteE2ETasks(api: APIRequestContext): Promise<number> {
  let removed = 0;
  const doomed = [...created];
  created.clear();
  for (const id of doomed) {
    if ((await api.delete(`/api/tasks/${id}`)).status() === 204) removed += 1;
  }
  const response = await api.get('/api/tasks');
  if (response.status() !== 200) return removed; // chưa đăng nhập: không có gì để dọn trong phiên này
  for (const task of await everyTask(api)) {
    if (!task.title.startsWith(E2E_PREFIX) || doomed.includes(task.id)) continue;
    if ((await api.delete(`/api/tasks/${task.id}`)).status() === 204) removed += 1;
  }
  return removed;
}
