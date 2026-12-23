import { createHmac, timingSafeEqual } from "node:crypto";
import type { CookieOptions, Response } from "express";
import { config } from "./config.ts";

const COOKIE_NAME = "session";

const sign = (payload: string): string =>
  createHmac("sha256", config.sessionSecret).update(payload).digest("base64url");

// Session là một cookie chứa payload + chữ ký HMAC, không lưu trạng thái trên server.
export function signSession(userId: number): string {
  const payload = Buffer.from(
    JSON.stringify({ uid: userId, exp: Math.floor(Date.now() / 1000) + config.sessionTtlSeconds }),
  ).toString("base64url");
  return `${payload}.${sign(payload)}`;
}

export function verifySession(token: string | undefined): number | null {
  if (!token) return null;
  const dot = token.indexOf(".");
  if (dot < 0) return null;
  const payload = token.slice(0, dot);
  const given = Buffer.from(token.slice(dot + 1));
  const expected = Buffer.from(sign(payload));
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return null;
  try {
    const data = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    if (typeof data?.uid !== "number" || typeof data?.exp !== "number") return null;
    if (data.exp <= Math.floor(Date.now() / 1000)) return null;
    return data.uid;
  } catch {
    return null;
  }
}

const cookieOptions: CookieOptions = {
  httpOnly: true,
  sameSite: "lax",
  path: "/",
  maxAge: config.sessionTtlSeconds * 1000,
};

export const setSessionCookie = (res: Response, token: string): void => {
  res.cookie(COOKIE_NAME, token, cookieOptions);
};

export const clearSessionCookie = (res: Response): void => {
  res.clearCookie(COOKIE_NAME, { ...cookieOptions, maxAge: undefined });
};
