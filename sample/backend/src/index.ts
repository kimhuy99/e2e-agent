import express, { type ErrorRequestHandler, type RequestHandler } from "express";
import cookieParser from "cookie-parser";
import { config } from "./config.ts";
import { pool } from "./db.ts";
import { ApiError, h } from "./http.ts";
import { authRouter } from "./routes/auth.ts";
import { tasksRouter } from "./routes/tasks.ts";

const app = express();
app.disable("x-powered-by");
app.use(express.json());
app.use(cookieParser());

const requestLog: RequestHandler = (req, res, next) => {
  const started = performance.now();
  res.on("finish", () => {
    console.log(`${req.method} ${req.originalUrl} ${res.statusCode} ${Math.round(performance.now() - started)}ms`);
  });
  next();
};
app.use("/api", requestLog);

app.get(
  "/api/health",
  h(async (_req, res) => {
    try {
      await pool.query("SELECT 1");
      res.json({ status: "ok", db: "up" });
    } catch {
      res.status(503).json({ status: "error", db: "down" });
    }
  }),
);

app.use("/api/auth", authRouter);
app.use("/api/tasks", tasksRouter);

app.use("/api", (_req, res) => {
  res.status(404).json({ error: { code: "NOT_FOUND", message: "Không tìm thấy tài nguyên" } });
});

const errorHandler: ErrorRequestHandler = (err, _req, res, next) => {
  if (res.headersSent) {
    next(err);
    return;
  }
  if (err instanceof ApiError) {
    res.status(err.status).json({
      error: { code: err.code, message: err.message, ...(err.issues ? { issues: err.issues } : {}) },
    });
    return;
  }
  if (err instanceof SyntaxError && (err as { type?: string }).type === "entity.parse.failed") {
    res.status(400).json({ error: { code: "INVALID_JSON", message: "Dữ liệu gửi lên không hợp lệ" } });
    return;
  }
  console.error(err);
  res.status(500).json({ error: { code: "INTERNAL_ERROR", message: "Đã có lỗi xảy ra" } });
};
app.use(errorHandler);

const server = app.listen(config.port, () => {
  console.log(`api listening on :${config.port} (flags: ${config.bugFlags || "off"})`);
});

const shutdown = (): void => {
  server.close(() => pool.end().finally(() => process.exit(0)));
};

process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
