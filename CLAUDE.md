# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Mục đích

Repo này là một agent AI chuyên dụng để E2E test: build stack trên Docker bằng các tool được cung cấp, rồi tiến hành flow test E2E trên stack đó.

## Lệnh thường dùng

Chưa có lệnh build/test nào được định nghĩa (`tools/`, `sample/` và hai skill còn trống). Khi thêm tool hoặc script, ghi lệnh chạy tương ứng vào mục này.

## Cấu trúc

| Đường dẫn | Vai trò |
| --- | --- |
| `tools/` | Các tool được cung cấp để build stack trên Docker |
| `sample/` | Sample để chạy thử agent và flow E2E |
| `.claude/skills/test-case-generator/` | Skill sinh test case |
| `.claude/skills/tester/` | Skill chạy flow test E2E |
| `.claude/rules/` | Rules của Claude Code cho repo này |

## Luồng E2E

1. Sinh test case bằng skill `test-case-generator`.
2. Build stack trên Docker bằng các tool trong `tools/`.
3. Chạy flow test E2E trên stack đó bằng skill `tester`.
