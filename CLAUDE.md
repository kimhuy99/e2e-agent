# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Mục đích

Repo này là một agent AI chuyên dụng để E2E test: build stack trên Docker bằng các tool được cung cấp, rồi tiến hành flow test E2E trên stack đó.

## Lệnh thường dùng

`tools/stack` dựng và điều khiển stack trên Docker. Chạy từ gốc repo; `sample` là stack mặc định nên có thể bỏ tên. Tài liệu đầy đủ và cách khai báo stack khác: `tools/README.md`.

- `tools/stack up [--yes]`: chuẩn bị một vòng E2E: build nếu cần → tạo lại dữ liệu test → cổng → worker → app → warm.
- `tools/stack status [--json]`: service nào đang chạy, code và dữ liệu nào, variant nào đang bật.
- `tools/stack gate [--json]`: cổng; mã thoát 1 là bị chặn.
- `tools/stack reset [--fresh]`: tạo lại dữ liệu test rồi kiểm dữ liệu nền.
- `tools/stack start [infra|worker|app|<service>]`, `tools/stack stop [...]`: bật, tắt theo nhóm; `start` không build lại image.
- `tools/stack build`, `tools/stack switch <dataset> --yes` (stack dùng chung instance), `tools/stack warm`, `tools/stack down`.
- `tools/stack logs <service>`, `tools/stack exec <service> -- <lệnh>`: xem log, chạy lệnh trong container.
- `tools/stack info`: thẻ stack (nhóm, app, cổng, variant, điểm quan sát).
- `tools/stack report [VÒNG] [--open]`: dựng báo cáo HTML của một vòng E2E từ `round.json` trong thư mục vòng; bản mới nhất ở `e2e-results/latest/report.html`.
- Biến của stack chỉ đọc từ env của stack (`sample/.env`), tools không ghi đè. Đổi env xong thì chạy `up` hoặc `start` để container nhận cấu hình mới.
- Đối chứng trên sample với chế độ lỗi cài sẵn: ghi `SAMPLE_BUGS=on` vào `sample/.env` rồi `tools/stack up --yes`; xong thì trả về `off` và `up` lại.
- `tools/test`: kiểm thử của bộ tools.
- Bộ Playwright của sample, chạy trong `sample/e2e/`: `npm test` (cả bộ), `npm test -- --grep @smoke` (hẹp theo tag hoặc ID case), `npm run test:list`, `npm run test:report`, `npm run typecheck`. Mỗi lần chạy đều qua cổng của stack trước; xem `sample/e2e/README.md`.

Stack khác: thêm `e2e-stack.yml` vào thư mục gốc của stack rồi gọi `tools/stack <thư-mục> <lệnh>`.

Khi thêm tool hoặc script, ghi lệnh chạy tương ứng vào mục này.

## Cấu trúc

| Đường dẫn | Vai trò |
| --- | --- |
| `tools/` | Bộ tools dựng stack: `stack` (CLI), `e2e_stack/` (mã), `README.md` (tài liệu, cách khai báo một stack), `tests/` |
| `sample/` | Sample để chạy thử agent và flow E2E; test case ở `sample/test-cases/`, bộ Playwright ở `sample/e2e/` |
| `sample-answers/` | Đáp án của các lỗi cài sẵn trong sample; agent không đọc khi sinh test case hay chạy E2E |
| `.claude/skills/test-case-generator/` | Skill sinh test case |
| `.claude/skills/tester/` | Skill chạy flow test E2E |
| `.claude/rules/` | Rules của Claude Code cho repo này |

## Luồng E2E

1. Sinh test case bằng skill `test-case-generator`.
2. Build stack trên Docker bằng `tools/stack up` (skill `tester` đọc lệnh chi tiết ở mục Lệnh thường dùng).
3. Chạy flow test E2E trên stack đó bằng skill `tester`.
