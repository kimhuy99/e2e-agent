import type { NextFunction, Request, RequestHandler, Response } from "express";

export type Issue = { field: string; message: string };

export class ApiError extends Error {
  status: number;
  code: string;
  issues: Issue[] | undefined;

  constructor(status: number, code: string, message: string, issues?: Issue[]) {
    super(message);
    this.status = status;
    this.code = code;
    this.issues = issues;
  }
}

type AsyncHandler = (req: Request, res: Response, next: NextFunction) => Promise<unknown>;

// Bọc handler async để lỗi (promise reject) được chuyển sang error handler.
export const h =
  (fn: AsyncHandler): RequestHandler =>
  (req, res, next) => {
    fn(req, res, next).catch(next);
  };
