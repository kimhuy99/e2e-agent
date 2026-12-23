import fs from 'node:fs';
import path from 'node:path';
import { expect, type Page } from '@playwright/test';
import { URLS } from './env';

type Account = { email: string; password: string };

/** Điền email và mật khẩu vào form đang mở; chưa bấm nút. */
export async function fillCredentials(page: Page, account: Account): Promise<void> {
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Mật khẩu', { exact: true }).fill(account.password);
}

/**
 * Đăng nhập qua UI như người dùng: tìm phần tử theo role và label, không theo ID
 * (.claude/skills/tester/rules/authoring.md Rule 4).
 */
export async function signIn(page: Page, account: Account): Promise<void> {
  await page.goto(URLS.login);
  await fillCredentials(page, account);
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page).toHaveURL(/\/tasks$/);
}

/** Đăng nhập rồi lưu phiên để các case dùng lại: mỗi vai trò một file (authoring.md Rule 4). */
export async function saveSession(page: Page, account: Account, file: string): Promise<void> {
  await signIn(page, account);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  await page.context().storageState({ path: file });
}
