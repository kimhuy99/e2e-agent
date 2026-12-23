import fs from 'node:fs';
import path from 'node:path';

// Mọi hằng số của bộ test nằm ở file này: spec không tự copy URL, tài khoản hay dữ liệu nền
// (.claude/skills/tester/rules/authoring.md Rule 5).

export const STACK_DIR = path.resolve(__dirname, '../..');
export const REPO_ROOT = path.resolve(STACK_DIR, '..');
export const STACK_NAME = path.basename(STACK_DIR); // tên stack trong câu lệnh của tools/stack
export const TOOLS = path.join(REPO_ROOT, 'tools', 'stack');

/** Mọi artifact của bộ test ghi dưới đây; thư mục này không commit. */
export const E2E_RESULTS = path.join(STACK_DIR, 'e2e-results');
export const RUN_DIR = path.join(E2E_RESULTS, 'playwright');

// Nạp `.env` của stack mà không đè biến đã có trong shell.
const envFile = path.join(STACK_DIR, '.env');
if (fs.existsSync(envFile)) {
  for (const line of fs.readFileSync(envFile, 'utf8').split('\n')) {
    const match = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$/.exec(line);
    if (match && process.env[match[1]] === undefined) {
      process.env[match[1]] = match[2].trim().replace(/^["']|["']$/g, '');
    }
  }
}

export const URLS = {
  base: process.env.E2E_BASE_URL ?? `http://localhost:${process.env.WEB_PORT ?? '5180'}`,
  home: '/',
  login: '/login',
  register: '/register',
  tasks: '/tasks',
};

/** Tài khoản seed (sample/db/02-seed.sql). Mật khẩu là dữ liệu giả của stack. */
export const PERSONAS = {
  anh: { name: 'Anh', email: 'anh@example.com', password: 'password123' },
  binh: { name: 'Bình', email: 'binh@example.com', password: 'password123' },
  /** Người dùng do case đăng ký tự tạo; email lấy từ `e2eEmail()`. */
  newUser: { name: 'E2E Mới', password: 'E2e-Fake-Pass-2026' },
};

const authDir = path.join(E2E_RESULTS, '.auth');

/** Phiên sau đăng nhập, do các setup project ghi ra. `none` là trình duyệt chưa đăng nhập. */
export const AUTH = {
  anh: path.join(authDir, 'anh.json'),
  binh: path.join(authDir, 'binh.json'),
  none: { cookies: [], origins: [] },
};

/**
 * Dữ liệu nền của `anh@example.com` theo sample/db/02-seed.sql. Hạn chót tính theo số ngày so với ngày
 * nạp seed. Chỉ các case @seed-only được đọc các số này.
 */
export const SEED = {
  anhTasks: 30,
  done: 7,
  active: 23,
  priority: { high: 9, medium: 11, low: 10 },
  doneLow: 3,
  activeLow: 7,
  overdue: [
    { title: 'Sửa lỗi đăng nhập trên mobile', dueInDays: -1 },
    { title: 'Sửa lỗi hiển thị bảng giá', dueInDays: -1 },
    { title: 'Nâng cấp máy chủ staging', dueInDays: -3 },
  ],
  dueToday: 'Review pull request #142',
  newest: 'Lên kế hoạch kỳ nghỉ',
  oldest: 'Soạn báo cáo tháng',
  withDueDate: 26,
  titlesContaining: { ng: 15, ngActive: 13 }, // tất cả; và chỉ trong số chưa hoàn thành
};
