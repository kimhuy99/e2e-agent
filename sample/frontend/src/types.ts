export type User = { id: number; email: string; name: string };

export type Priority = "low" | "medium" | "high";
export type StatusFilter = "all" | "active" | "done";
export type SortKey = "newest" | "oldest" | "due" | "priority";

export type Task = {
  id: number;
  title: string;
  description: string;
  dueDate: string | null;
  priority: Priority;
  completed: boolean;
  createdAt: string;
  updatedAt: string;
};

export type TaskInput = { title: string; description: string; dueDate: string | null; priority: Priority };
export type TaskPatch = Partial<TaskInput> & { completed?: boolean };

export type TaskPage = { items: Task[]; page: number; pageSize: number; total: number; totalPages: number };

export type Issue = { field: string; message: string };
