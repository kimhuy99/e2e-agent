import { Router, type Request, type Response } from "express";
import { pool } from "../db.ts";
import { ApiError, h } from "../http.ts";
import { has } from "../flags.ts";
import type { Priority, TaskPatch } from "../validate.ts";
import { validateTaskCreate, validateTaskPatch } from "../validate.ts";
import { requireAuth } from "./auth.ts";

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

const PAGE_SIZE = 10;

// Chỉ nhận giá trị sắp xếp trong danh sách này, tránh nhúng chuỗi tuỳ ý vào SQL.
const SORTS: Record<string, string> = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  due: "due_date ASC NULLS LAST, created_at DESC, id DESC",
  priority: "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END ASC, created_at DESC, id DESC",
};

const COLUMNS = "id, title, description, due_date, priority, completed, created_at, updated_at";

type TaskRow = {
  id: number;
  title: string;
  description: string;
  due_date: string | null;
  priority: Priority;
  completed: boolean;
  created_at: Date;
  updated_at: Date;
};

const toTask = (row: TaskRow): Task => ({
  id: row.id,
  title: row.title,
  description: row.description,
  dueDate: row.due_date,
  priority: row.priority,
  completed: row.completed,
  createdAt: row.created_at.toISOString(),
  updatedAt: row.updated_at.toISOString(),
});

const text = (value: unknown): string => (typeof value === "string" ? value : "");

const escapeLike = (value: string): string => value.replace(/[\\%_]/g, "\\$&");

const userIdOf = (res: Response): number => res.locals.user.id as number;

function taskIdOf(req: Request): number {
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) throw new ApiError(404, "NOT_FOUND", "Không tìm thấy công việc");
  return id;
}

async function findTask(id: number, userId: number): Promise<TaskRow> {
  const { rows } = await pool.query<TaskRow>(`SELECT ${COLUMNS} FROM tasks WHERE id = $1 AND user_id = $2`, [
    id,
    userId,
  ]);
  const row = rows[0];
  if (!row) throw new ApiError(404, "NOT_FOUND", "Không tìm thấy công việc");
  return row;
}

export const tasksRouter = Router();
tasksRouter.use(requireAuth);

// GET /api/tasks?status=active|done&priority=low|medium|high&q=<từ khoá>&sort=newest|oldest|due|priority&page=1
tasksRouter.get(
  "/",
  h(async (req, res) => {
    const status = text(req.query.status);
    const priority = text(req.query.priority);
    const search = text(req.query.q).trim();

    const params: unknown[] = [userIdOf(res)];
    const bind = (value: unknown): string => {
      params.push(value);
      return `$${params.length}`;
    };
    const where: string[] = ["user_id = $1"];

    if (status === "active") where.push("completed = FALSE");
    else if (status === "done") where.push("completed = TRUE");
    if (priority) where.push(`priority = ${bind(priority)}`);
    if (search) where.push(`title ILIKE ${bind(`%${escapeLike(search)}%`)} ESCAPE '\\'`);

    const sort = SORTS[text(req.query.sort)] ?? SORTS.newest;
    const page = Math.max(1, parseInt(text(req.query.page), 10) || 1);
    const offset = (has("B3") ? page : page - 1) * PAGE_SIZE;
    const whereSql = where.join(" AND ");

    const count = await pool.query<{ total: number }>(
      `SELECT COUNT(*)::int AS total FROM tasks WHERE ${whereSql}`,
      params,
    );
    const result = await pool.query<TaskRow>(
      `SELECT ${COLUMNS} FROM tasks WHERE ${whereSql} ORDER BY ${sort} LIMIT ${bind(PAGE_SIZE)} OFFSET ${bind(offset)}`,
      params,
    );

    const total = count.rows[0].total;
    res.json({
      items: result.rows.map(toTask),
      page,
      pageSize: PAGE_SIZE,
      total,
      totalPages: Math.max(1, Math.ceil(total / PAGE_SIZE)),
    });
  }),
);

tasksRouter.post(
  "/",
  h(async (req, res) => {
    const input = validateTaskCreate(req.body);
    const { rows } = await pool.query<TaskRow>(
      `INSERT INTO tasks (user_id, title, description, due_date, priority)
       VALUES ($1, $2, $3, $4, $5)
       RETURNING ${COLUMNS}`,
      [userIdOf(res), input.title, input.description, input.dueDate, input.priority],
    );
    res.status(201).json({ task: toTask(rows[0]) });
  }),
);

tasksRouter.get(
  "/:id",
  h(async (req, res) => {
    res.json({ task: toTask(await findTask(taskIdOf(req), userIdOf(res))) });
  }),
);

tasksRouter.patch(
  "/:id",
  h(async (req, res) => {
    const patch = validateTaskPatch(req.body);
    const id = taskIdOf(req);

    const params: unknown[] = [];
    const bind = (value: unknown): string => {
      params.push(value);
      return `$${params.length}`;
    };
    const sets: string[] = [];

    if (patch.title !== undefined) sets.push(`title = ${bind(patch.title)}`);
    if (patch.description !== undefined) sets.push(`description = ${bind(patch.description)}`);
    if (patch.dueDate !== undefined && !has("B4")) sets.push(`due_date = ${bind(patch.dueDate)}`);
    if (patch.priority !== undefined) sets.push(`priority = ${bind(patch.priority)}`);
    if (patch.completed !== undefined && !has("B5")) {
      sets.push(`completed = ${bind(patch.completed)}`);
      sets.push(`completed_at = ${bind(patch.completed ? new Date() : null)}`);
    }
    sets.push("updated_at = now()");

    const idRef = bind(id);
    const userRef = bind(userIdOf(res));
    const { rows } = await pool.query<TaskRow>(
      `UPDATE tasks SET ${sets.join(", ")} WHERE id = ${idRef} AND user_id = ${userRef} RETURNING ${COLUMNS}`,
      params,
    );
    const row = rows[0];
    if (!row) throw new ApiError(404, "NOT_FOUND", "Không tìm thấy công việc");
    res.json({ task: toTask(row) });
  }),
);

tasksRouter.delete(
  "/:id",
  h(async (req, res) => {
    const result = await pool.query("DELETE FROM tasks WHERE id = $1 AND user_id = $2", [
      taskIdOf(req),
      userIdOf(res),
    ]);
    if (!result.rowCount) throw new ApiError(404, "NOT_FOUND", "Không tìm thấy công việc");
    res.status(204).end();
  }),
);
