import { test as base, type APIRequestContext } from '@playwright/test';
import { deleteE2ETasks } from './tasks';

export { expect } from '@playwright/test';

type Fixtures = {
  /** `page.request`: dùng chung cookie với page. */
  api: APIRequestContext;
  /** Fixture tự chạy: dọn dữ liệu lớp C trước và sau mỗi case. */
  e2eCleanup: void;
};

/**
 * `test` của bộ sample.
 * - `api` dùng chung cookie với page: sắp xếp và kiểm qua API được mà spec không đọc hay chuyển token
 *   (.claude/skills/tester/rules/authoring.md Rule 2).
 * - Tự dọn dữ liệu lớp C: quét công việc có tiền tố [E2E]- trước và sau mỗi case (authoring.md Rule 3).
 */
export const test = base.extend<Fixtures>({
  api: async ({ page }, use) => {
    await use(page.request);
  },
  e2eCleanup: [
    async ({ api }, use) => {
      await deleteE2ETasks(api);
      await use();
      await deleteE2ETasks(api).catch(() => undefined);
    },
    { auto: true },
  ],
});
