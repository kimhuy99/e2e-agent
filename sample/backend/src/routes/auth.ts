import { Router, type RequestHandler } from "express";
import bcrypt from "bcryptjs";
import { pool } from "../db.ts";
import { config } from "../config.ts";
import { ApiError, h } from "../http.ts";
import { has } from "../flags.ts";
import { clearSessionCookie, setSessionCookie, signSession, verifySession } from "../session.ts";
import { validateRegistration } from "../validate.ts";

export type User = { id: number; email: string; name: string };

const publicUser = (row: User): User => ({ id: row.id, email: row.email, name: row.name });

const normalizeEmail = (email: string): string => (has("B1") ? email : email.toLowerCase());

export const requireAuth: RequestHandler = (req, res, next) => {
  const userId = verifySession(req.cookies?.session);
  if (!userId) {
    next(new ApiError(401, "UNAUTHENTICATED", "Bạn cần đăng nhập"));
    return;
  }
  pool
    .query("SELECT id, email, name FROM users WHERE id = $1", [userId])
    .then(({ rows }) => {
      if (!rows[0]) {
        next(new ApiError(401, "UNAUTHENTICATED", "Bạn cần đăng nhập"));
        return;
      }
      res.locals.user = rows[0] as User;
      next();
    })
    .catch(next);
};

export const authRouter = Router();

authRouter.post(
  "/register",
  h(async (req, res) => {
    const input = validateRegistration(req.body);
    const email = normalizeEmail(input.email);
    const passwordHash = await bcrypt.hash(input.password, 10);

    let row: User;
    try {
      const result = await pool.query(
        "INSERT INTO users (email, password_hash, name) VALUES ($1, $2, $3) RETURNING id, email, name",
        [email, passwordHash, input.name],
      );
      row = result.rows[0] as User;
    } catch (err) {
      const dbError = err as { code?: string; constraint?: string };
      // 23505 = unique_violation. Chỉ rơi vào constraint email mới tính là trùng email.
      if (dbError.code === "23505" && dbError.constraint === "users_email_key") {
        throw new ApiError(409, "EMAIL_TAKEN", "Email này đã được sử dụng");
      }
      throw err;
    }

    setSessionCookie(res, signSession(row.id));
    res.status(201).json({ user: publicUser(row) });
  }),
);

authRouter.post(
  "/login",
  h(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const email = normalizeEmail(typeof body.email === "string" ? body.email.trim() : "");
    const password = typeof body.password === "string" ? body.password : "";

    const { rows } = await pool.query("SELECT id, email, name, password_hash FROM users WHERE email = $1", [
      email,
    ]);
    const user = rows[0] as (User & { password_hash: string }) | undefined;
    const ok = user ? await bcrypt.compare(password, user.password_hash) : false;
    if (!user || !ok) {
      throw new ApiError(401, "INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng");
    }

    setSessionCookie(res, signSession(user.id));
    res.json({ user: publicUser(user) });
  }),
);

authRouter.post("/logout", (_req, res) => {
  clearSessionCookie(res);
  res.status(204).end();
});

authRouter.get("/me", requireAuth, (req, res) => {
  res.json({ user: publicUser(res.locals.user) });
});
