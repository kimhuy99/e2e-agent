import { ApiError, type Issue } from "./http.ts";
import { has } from "./flags.ts";

const PRIORITIES = ["low", "medium", "high"] as const;
export type Priority = (typeof PRIORITIES)[number];

export type TaskInput = { title: string; description: string; dueDate: string | null; priority: Priority };
export type TaskPatch = Partial<TaskInput> & { completed?: boolean };

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

const text = (value: unknown): string => (typeof value === "string" ? value : "");

const bodyOf = (raw: unknown): Record<string, unknown> =>
  raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};

function isDate(value: string): boolean {
  if (!DATE_PATTERN.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

const today = (): string => new Date().toISOString().slice(0, 10);

const invalid = (issues: Issue[]): never => {
  throw new ApiError(400, "VALIDATION_ERROR", "Dữ liệu không hợp lệ", issues);
};

export function validateRegistration(raw: unknown): { name: string; email: string; password: string } {
  const body = bodyOf(raw);
  const name = text(body.name).trim();
  const email = text(body.email).trim();
  const password = text(body.password);
  const issues: Issue[] = [];

  if (!name) issues.push({ field: "name", message: "Vui lòng nhập tên" });
  else if (name.length > 50) issues.push({ field: "name", message: "Tên không được quá 50 ký tự" });

  if (!EMAIL_PATTERN.test(email)) issues.push({ field: "email", message: "Email không hợp lệ" });

  if (password.length < 8 || password.length > 72) {
    issues.push({ field: "password", message: "Mật khẩu phải từ 8 đến 72 ký tự" });
  }

  if (issues.length) invalid(issues);
  return { name, email, password };
}

function checkTitle(value: unknown, issues: Issue[]): string {
  const title = text(value).trim();
  if (!title) issues.push({ field: "title", message: "Vui lòng nhập tiêu đề" });
  else if (!has("B2") && title.length > 100) {
    issues.push({ field: "title", message: "Tiêu đề không được quá 100 ký tự" });
  }
  return title;
}

function checkDescription(value: unknown, issues: Issue[]): string {
  const description = text(value).trim();
  if (description.length > 500) {
    issues.push({ field: "description", message: "Mô tả không được quá 500 ký tự" });
  }
  return description;
}

function checkDueDate(value: unknown, issues: Issue[]): string | null {
  const dueDate = text(value).trim();
  if (!dueDate || value === null) return null;
  if (!isDate(dueDate)) issues.push({ field: "dueDate", message: "Hạn chót không hợp lệ" });
  else if (dueDate < today()) issues.push({ field: "dueDate", message: "Hạn chót không được ở quá khứ" });
  return dueDate;
}

function checkPriority(value: unknown, issues: Issue[]): Priority {
  const priority = text(value).trim() || "medium";
  if (!(PRIORITIES as readonly string[]).includes(priority)) {
    issues.push({ field: "priority", message: "Độ ưu tiên không hợp lệ" });
  }
  return priority as Priority;
}

export function validateTaskCreate(raw: unknown): TaskInput {
  const body = bodyOf(raw);
  const issues: Issue[] = [];
  const task: TaskInput = {
    title: checkTitle(body.title, issues),
    description: checkDescription(body.description, issues),
    dueDate: checkDueDate(body.dueDate, issues),
    priority: checkPriority(body.priority, issues),
  };
  if (issues.length) invalid(issues);
  return task;
}

export function validateTaskPatch(raw: unknown): TaskPatch {
  const body = bodyOf(raw);
  const issues: Issue[] = [];
  const patch: TaskPatch = {};

  if ("title" in body) patch.title = checkTitle(body.title, issues);
  if ("description" in body) patch.description = checkDescription(body.description, issues);
  if ("dueDate" in body) patch.dueDate = checkDueDate(body.dueDate, issues);
  if ("priority" in body) patch.priority = checkPriority(body.priority, issues);
  if ("completed" in body) {
    if (typeof body.completed === "boolean") patch.completed = body.completed;
    else issues.push({ field: "completed", message: "Giá trị không hợp lệ" });
  }

  if (issues.length) invalid(issues);
  return patch;
}
