import fs from 'node:fs';
import path from 'node:path';
import { test as setup, expect } from '@playwright/test';
import { RUN_DIR, STACK_NAME } from '../fixtures/env';
import { runTool } from '../fixtures/stack';

// Cổng của stack và app phải sẵn sàng trước mọi case: bị chặn thì các project phụ thuộc vào `gate`
// không chạy (.claude/skills/tester/rules/round.md Rule 3 và Rule 4). Chạy thẳng `playwright test`
// mà không qua tools/stack cũng đi qua đây.
setup('Cổng của stack đạt và app trả lời trước khi chạy test', async ({}, testInfo) => {
  const chunks: string[] = [];
  let failure = '';

  await setup.step('Chạy cổng của stack', async () => {
    try {
      chunks.push(await runTool(['gate']));
    } catch (error) {
      failure = (error as Error).message;
    }
  });

  if (!failure) {
    await setup.step('Chờ app của stack trả lời', async () => {
      try {
        chunks.push(await runTool(['warm', '--timeout', '30']));
      } catch (error) {
        failure = (error as Error).message;
      }
    });
  }

  fs.mkdirSync(RUN_DIR, { recursive: true });
  const gateFile = path.join(RUN_DIR, 'gate.txt');
  fs.writeFileSync(gateFile, chunks.concat(failure ? [failure] : []).join('\n') + '\n');
  await testInfo.attach('gate.txt', { path: gateFile, contentType: 'text/plain' });
  expect(failure, `Stack chưa sẵn sàng. Xem \`tools/stack ${STACK_NAME} status\`, hoặc dựng lại bằng \`tools/stack ${STACK_NAME} up --yes\`.\n${failure}`).toBe('');
});
