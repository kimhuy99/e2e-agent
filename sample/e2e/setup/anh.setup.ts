import { test as setup } from '@playwright/test';
import { AUTH, PERSONAS } from '../fixtures/env';
import { saveSession } from '../fixtures/session';

// Vai trò người dùng có dữ liệu seed; case của vai trò này dùng `storageState: AUTH.anh`.
setup('Đăng nhập người dùng có dữ liệu seed và lưu phiên', async ({ page }) => {
  await saveSession(page, PERSONAS.anh, AUTH.anh);
});
