import path from 'node:path';
import { defineConfig, devices, type ReporterDescription } from '@playwright/test';
import { AUTH, E2E_RESULTS, RUN_DIR, URLS } from './fixtures/env';

// Kết quả JSON đặt tên theo nhãn của lần chạy, để hai lần chạy liên tiếp không đè nhau
// (.claude/skills/tester/rules/execution.md). Mặc định dùng thời điểm bắt đầu.
const RUN_LABEL = process.env.E2E_RUN_LABEL ?? `run-${new Date().toISOString().replace(/\D/g, '').slice(0, 14)}`;

// `--list` chỉ liệt kê, không phải một lần chạy: không ghi file kết quả JSON.
const listOnly = process.argv.includes('--list');
const jsonReport: ReporterDescription = ['json', { outputFile: path.join(RUN_DIR, `${RUN_LABEL}.json`) }];

// Luật của runner: .claude/skills/tester/rules/authoring.md Rule 4.
export default defineConfig({
  testDir: '.',
  fullyParallel: false, // hai bộ test ghi không chạy song song trên cùng một stack
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 5_000 },

  reporter: [
    ['list'],
    ['html', { outputFolder: path.join(E2E_RESULTS, 'playwright-report'), open: 'never' }],
    ...(listOnly ? [] : [jsonReport]),
  ],
  outputDir: path.join(RUN_DIR, 'artifacts'),

  use: {
    baseURL: URLS.base,
    locale: 'vi-VN',
    // Server tính "hôm nay" theo ngày UTC; cho trình duyệt chạy cùng múi giờ để hai bên không lệnh ngày
    // quanh nửa đêm, và bộ test chạy được ở bất kỳ giờ nào.
    timezoneId: 'UTC',
    actionTimeout: 10_000, // thiếu phần tử thì rớt sau 10 giây, không ăn hết thời gian của case
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },

  projects: [
    // Mọi project đều đi qua cổng, kể cả khi gọi thẳng `playwright test`.
    { name: 'gate', testMatch: 'setup/gate.setup.ts', timeout: 120_000 },
    { name: 'setup-anh', testMatch: 'setup/anh.setup.ts', dependencies: ['gate'] },
    { name: 'setup-binh', testMatch: 'setup/binh.setup.ts', dependencies: ['gate'] },
    {
      name: 'web',
      testMatch: '**/*.spec.ts',
      dependencies: ['setup-anh', 'setup-binh'],
      use: { ...devices['Desktop Chrome'], storageState: AUTH.anh },
    },
  ],
});
