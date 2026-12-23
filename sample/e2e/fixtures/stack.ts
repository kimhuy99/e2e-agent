import { execFile } from 'node:child_process';
import { REPO_ROOT, STACK_DIR, TOOLS } from './env';

/** Chạy một lệnh của tools/stack; trả output, ném lỗi kèm output khi lệnh thất bại. */
export function runTool(args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    execFile(TOOLS, [STACK_DIR, ...args], { cwd: REPO_ROOT }, (error, stdout, stderr) => {
      const output = [stdout.trim(), stderr.trim()].filter(Boolean).join('\n');
      if (error) reject(new Error(output || error.message));
      else resolve(output);
    });
  });
}
