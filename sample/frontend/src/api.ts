import type { Issue, SortKey, StatusFilter, Task, TaskInput, TaskPage, TaskPatch, User } from "./types";

export class ApiError extends Error {
  status: number;
  code: string;
  issues: Issue[];

  constructor(status: number, code: string, message: string, issues: Issue[] = []) {
    super(message);
    this.status = status;
    this.code = code;
    this.issues = issues;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: "same-origin",
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers ?? {}) },
  });

  if (response.status === 204) return undefined as T;

  const body = (await response.json()) as { error?: { code: string; message: string; issues?: Issue[] } };
  if (!response.ok) {
    const error = body.error ?? { code: "UNKNOWN", message: "Yêu cầu thất bại" };
    throw new ApiError(response.status, error.code, error.message, error.issues ?? []);
  }
  return body as T;
}

const post = (payload?: unknown): RequestInit => ({
  method: "POST",
  body: payload === undefined ? undefined : JSON.stringify(payload),
});

const patch = (payload: unknown): RequestInit => ({ method: "PATCH", body: JSON.stringify(payload) });

export const errorMessage = (err: unknown): string =>
  err instanceof ApiError ? err.message : "Không thể kết nối tới server. Vui lòng thử lại.";

// Lỗi theo trường đưa về form; lỗi không thuộc trường nào thì thành thông báo chung.
export const errorParts = (err: unknown): { issues: Issue[]; message: string } =>
  err instanceof ApiError
    ? { issues: err.issues, message: err.issues.length ? "" : err.message }
    : { issues: [], message: errorMessage(err) };

export const api = {
  me: (): Promise<{ user: User }> => request("/auth/me"),

  login: (email: string, password: string): Promise<{ user: User }> =>
    request("/auth/login", post({ email, password })),

  register: (name: string, email: string, password: string): Promise<{ user: User }> =>
    request("/auth/register", post({ name, email, password })),

  logout: (): Promise<void> => request("/auth/logout", { method: "POST" }),

  listTasks: (query: {
    status: StatusFilter;
    priority: string;
    q: string;
    sort: SortKey;
    page: number;
  }): Promise<TaskPage> => {
    const params = new URLSearchParams();
    if (query.status !== "all") params.set("status", query.status);
    if (query.priority !== "all") params.set("priority", query.priority);
    if (query.q) params.set("q", query.q);
    if (query.sort !== "newest") params.set("sort", query.sort);
    params.set("page", String(query.page));
    return request(`/tasks?${params.toString()}`);
  },

  createTask: (input: TaskInput): Promise<{ task: Task }> => request("/tasks", post(input)),

  updateTask: (id: number, changes: TaskPatch): Promise<{ task: Task }> =>
    request(`/tasks/${id}`, patch(changes)),

  deleteTask: (id: number): Promise<void> => request(`/tasks/${id}`, { method: "DELETE" }),
};
