import { test as setup } from '@playwright/test';
import { AUTH, PERSONAS } from '../fixtures/env';
import { saveSession } from '../fixtures/session';

// Vai trò người dùng có danh sách trống; case của vai trò này dùng `storageState: AUTH.binh`.
setup('Đăng nhập người dùng danh sách trống và lưu phiên', async ({ page }) => {
  await saveSession(page, PERSONAS.binh, AUTH.binh);
});
