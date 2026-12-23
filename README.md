# e2e-agent

Repo này là một agent AI chuyên dụng để kiểm thử end-to-end (E2E). Nó dựng một stack dev trên Docker
bằng bộ tools đi kèm, rồi chạy một vòng test E2E trên stack đó: sinh test case từ đặc tả, tạo dữ liệu
test mới, kiểm cô lập bằng một cổng, chạy từng case và trả về báo cáo kèm bằng chứng.

| Phần | Vai trò |
| --- | --- |
| `.claude/skills/` | Hai skill của Claude Code. `test-case-generator` quyết định thứ gì đáng test rồi ghi test case. `tester` chạy một vòng E2E trên stack và báo cáo |
| `tools/` | CLI `tools/stack`: build, tạo lại dữ liệu test, cổng, bật service đúng thứ tự. Mỗi stack tự khai báo bằng một file `e2e-stack.yml`, nên thêm stack không phải sửa tools |
| `sample/` | Stack mẫu để chạy thử: app việc cần làm có đăng nhập, kèm đặc tả, seed, test case và bộ Playwright |

Hai skill không hardcode lệnh. Đầu vòng chúng đọc lệnh từ mục **Lệnh thường dùng** của `CLAUDE.md`,
rồi từ tài liệu trong `tools/`. Vì vậy cùng một skill chạy được cho mọi stack có manifest.

## Ý tưởng

Một bộ E2E hay hỏng ở ba chỗ: test được sinh ra cho đủ số thay vì vì có rủi ro; test chạy trên môi
trường không kiểm soát được (dữ liệu vòng trước còn sót, stack gọi ra hệ thống ngoài thật); và kết quả
“đạt” không có gì chứng minh, hoặc xanh cả khi sản phẩm sai. Repo này chặn từng chỗ bằng một luật:

- **Không có verdict thì không có test case.** Mỗi ứng viên phải qua ba câu hỏi: nó có quyết định điều
  gì không, nếu sai thì có nghiêm trọng không, test có assert được hành vi thật không. Không chỉ tiêu
  coverage, không sinh case hàng loạt.
- **Test case sinh từ đặc tả**, không từ hành vi đang chạy của stack, nên test không chép lại lỗi của
  sản phẩm rồi vẫn xanh.
- **E2E chỉ trên stack local đã qua cổng.** Dữ liệu test tách khỏi dữ liệu dev, tạo lại mỗi vòng, mọi
  hệ thống ngoài bị cô lập.
- **Không bằng chứng thì không đạt.** Bộ spec phải đạt hai lần liên tiếp trên cùng dữ liệu.
- **Đối chứng.** Chạy lại trên bản có lỗi cài sẵn: test phải rớt ở đúng chỗ.

Một case chứng minh đúng một hành vi và ghi rõ bốn thứ: ưu tiên (`P0` là bộ smoke, rồi `P1`, `P2`), lớp
dữ liệu nó ghi vào (A chỉ đọc, tới E có side-effect ra ngoài), từng bước với kỳ vọng quan sát được, và
bằng chứng cần thu.

## Cần cài

| Thứ | Phiên bản | Dùng để |
| --- | --- | --- |
| Python | 3.8 trở lên, chỉ dùng thư viện chuẩn | Chạy `tools/stack` và `tools/test` |
| Docker | Docker Engine kèm Compose v2 (`docker compose`) | Dựng stack |
| Git | — | `tools/stack status` đọc nhánh và commit đang chạy |
| Node.js, npm | Node 20 trở lên | Chỉ cần cho bộ Playwright của `sample/`. App của sample build trong Docker nên stack không cần Node trên máy host |
| Claude Code | — | Chạy agent. Không cần nếu chỉ chạy tay |

Tùy chọn: `graft` (`npm i -g @nanonets/graft`), trình index code. Skill `test-case-generator` dùng
`graft ask` và `graft grep` để tìm trong code của stack trước khi đọc tay.

Kiểm máy bằng một lệnh, chạy từ gốc repo:

```bash
tools/stack doctor    # Python, Docker và Compose, manifest, thư mục state
```

## Bắt đầu nhanh

`sample` là stack mặc định nên các lệnh dưới đây bỏ tên stack được. Chạy từ gốc repo.

**Chạy tay**

```bash
tools/stack up --yes   # build nếu cần → tạo lại dữ liệu test → cổng → app → warm
```

Xong thì mở `http://localhost:5180` và đăng nhập bằng `anh@example.com` / `password123`. Lần đầu `up`
lâu hơn vì phải build image. Rồi chạy bộ Playwright có sẵn của sample:

```bash
cd sample/e2e
npm install && npx playwright install chromium
npm test                      # 31 case; mỗi lần chạy đều qua cổng của stack trước
npm test -- --grep @smoke     # chỉ 3 case P0
npm run test:report           # mở báo cáo HTML của lần chạy cuối
```

Muốn đổi cổng hay bật chế độ lỗi cài sẵn thì copy `sample/.env.example` thành `sample/.env` rồi sửa
giá trị trong đó.

**Nhờ agent**

Mở Claude Code ở gốc repo rồi gọi skill:

| Lời gọi | Làm gì |
| --- | --- |
| `/test-case-generator sample` | Sinh test case cho stack mẫu |
| `/test-case-generator audit sample` | Chỉ in bảng verdict, không ghi gì |
| `/test-case-generator update sample` | Cập nhật suite có sẵn theo thay đổi của stack |
| `/tester e2e sample` | Một vòng E2E: dữ liệu mới → cổng → test → báo cáo |
| `/tester e2e sample smoke` | Chỉ bộ P0. Thay `smoke` bằng tên suite hoặc ID case để chạy hẹp |
| `/tester unit sample` | Unit test của stack |

Chưa có test case thì `tester` gọi `test-case-generator` trước.

## Workflow E2E

```text
Đặc tả của stack (README, tiêu chí chấp nhận, ticket)
   │
   ▼
① test-case-generator     verdict thứ gì đáng test → <stack>/test-cases/*.md
   │
   ▼
② tools/stack up          build → tạo lại dữ liệu test → cổng → worker → app → warm
   │
   ▼
Stack local, đã qua cổng  cổng chặn thì dừng ở đây, chưa case nào chạy
   │
   ▼
③ tester                  chạy từng case → thu bằng chứng → báo cáo
   │
   ▼
<stack>/e2e-results/      report.html · round.json · gate.txt · evidence/<TC-ID>/
```

Sơ đồ chi tiết của cùng luồng, gồm cả các nhánh rẽ. Ba pha đọc từ trên xuống, mỗi pha đọc từ trái sang
phải:

![Luồng E2E của repo: ① sinh test case từ đặc tả; ② dựng stack bằng tools/stack up, cổng đạt rồi mới bật worker và app; ③ chạy test, bộ spec phải đạt hai lần liền trên cùng dữ liệu; cuối cùng tools/stack report dựng report.html từ round.json](docs/flow.png)

### ① Sinh test case

`test-case-generator` đi qua bảy bước: chốt mục tiêu và nguồn sự thật → lập bản đồ vai trò, lối vào,
hành động của stack → verdict từng ứng viên (E2E, unit, không test) → thiết kế chiều phủ theo rủi ro →
viết suite → soát mỗi case có chạy được trên stack không → báo cáo. Ứng viên chưa rõ có đáng test
không thì hỏi người dùng; chưa được approve thì không viết.

Kết quả là thư mục `test-cases/` cạnh stack: `index.md` (mục lục suite, tài khoản, ma trận phủ, thứ còn
thiếu) và một file cho mỗi suite. Dạng file test case là hợp đồng giữa hai skill: `tester` đọc đúng dạng
mà `test-case-generator` ghi.

### ②③ Một vòng E2E: tám bước

| # | Bước | Lệnh | Làm gì |
| --- | --- | --- | --- |
| 1 | Chốt code đang chạy | `status` | Stack phải chạy đúng code cần test: nhánh, commit, image có cũ hơn commit không |
| 2 | Định hướng | `status`, `info` | Service nào đang bật, stack đang ở dữ liệu nào |
| 3 | Chuyển sang dữ liệu test | `switch`, `build` | Chỉ với stack dùng chung instance với dữ liệu dev. Build lần đầu, hoặc sau khi đổi compose, env, Dockerfile |
| 4 | Dữ liệu mới | `reset` | Tạo lại từ seed rồi kiểm dữ liệu nền. Mỗi vòng, không ngoại lệ |
| 5 | Cổng | `gate` | Stack khỏe và cô lập. Chưa đạt thì không worker, không case ghi |
| 6 | Worker, app, warm | `start`, `warm` | Chỉ sau khi cổng đạt. App khởi động sau khi có dữ liệu |
| 7 | Chạy test | lệnh test của stack | Bộ smoke (P0) trước, rồi phần còn lại của phạm vi |
| 8 | Báo cáo | `report` | Code đang chạy, dữ liệu, kết quả cổng, số case đạt/rớt/bị chặn/bỏ qua, case rớt kèm phân loại, link báo cáo |

`tools/stack up --yes` gói bốn bước 3 tới 6 thành một lệnh và luôn tạo lại dữ liệu. Bị chặn ở cổng
thì nó dừng: hạ tầng còn bật, app tắt, chưa có worker.

### Cổng kiểm gì

Cổng chạy sau khi dữ liệu đã nạp, trước khi bật worker và app. Mỗi phép kiểm tra in một dòng; một
dòng `FAIL` là bị chặn (mã thoát 1).

- Stack đang ở **dữ liệu test**, không phải dữ liệu dev hay môi trường dùng chung.
- Mọi service cần thiết đang chạy và healthy.
- Mọi hệ thống ngoài mà stack gọi tới đã được cô lập: email trỏ về mailbox local, SMS về simulator,
  thanh toán về bản fake, credential của vendor về host local, token của bot và chat để trống.
- Hàng đợi không có job đến hạn đang chờ worker.
- Dữ liệu nền của seed có mặt.

Sample không gọi hệ thống ngoài nào và không có worker, nên cổng của nó chỉ cần kiểm service và dữ
liệu nền.

Chạy một case là năm nhịp: sắp xếp dữ liệu → thao tác qua UI → kiểm từng kỳ vọng → lưu bằng chứng →
dọn dữ liệu test đã tạo. `tester` chạy theo một trong ba chế độ: spec có sẵn, agent tự điều khiển trình
duyệt, hoặc viết spec từ test case rồi chạy như chế độ đầu.

### Khi nào được tính đạt

- **Một case đạt** khi mọi kỳ vọng khớp và có artifact chứng minh: ảnh chụp sau bước quyết định, giá
  trị thực tế đọc được. Đọc code hoặc “trông có vẻ đúng” không phải bằng chứng.
- **Một bộ spec đạt** khi đạt hai lần liên tiếp trên cùng dữ liệu; lần hai bắt đầu từ những gì lần một
  để lại.
- **Case rớt** được chạy lại một lần để tách lỗi ổn định khỏi flake, rồi xếp vào một loại: lỗi sản
  phẩm, lỗi test case, lỗi tooling, flake. Lỗi có sẵn từ trước thay đổi đang test được báo cáo tách riêng.
- `tester` không sửa code sản phẩm trong vòng test. Artifact chỉ ghi vào `e2e-results/`, không commit.

### Đối chứng: chứng minh test bắt được lỗi

Bộ test chỉ có giá trị khi rớt đúng lúc. Sample có sẵn công tắc để kiểm điều này: `SAMPLE_BUGS=on` bật
một số lỗi cài sẵn so với đặc tả.

Công tắc nằm trong env của stack: ghi `SAMPLE_BUGS=on` vào `sample/.env` rồi dựng lại vòng.

```bash
tools/stack up --yes   # SAMPLE_BUGS=on trong sample/.env: case chạm tới hành vi bị lỗi phải rớt
tools/stack up --yes   # xong thì trả sample/.env về SAMPLE_BUGS=off rồi dựng lại vòng thường
```

Stack chưa có công tắc như vậy thì tạm đổi một kỳ vọng của spec sang giá trị sai, chạy, xác nhận spec
rớt, rồi trả lại.

Test case vẫn sinh từ đặc tả và không đổi kỳ vọng ở chế độ lỗi. Đáp án của từng lỗi nằm ở
`sample-answers/`: không mở khi sinh test case hay chạy E2E, chỉ mở khi người dùng yêu cầu đối chiếu
kết quả.

### Mỗi vòng để lại gì

```text
<stack>/e2e-results/                       # không commit
├── latest/report.html                     # báo cáo mới nhất
└── <YYYY-MM>/<DD>/round-<giờ-bắt-đầu>/
    ├── report.html                        # báo cáo của vòng, một file HTML offline
    ├── round.json                         # agent ghi lúc kết thúc vòng, rồi dựng báo cáo bằng `tools/stack report`
    ├── gate.txt                           # output của cổng
    └── evidence/<TC-ID>/                  # artifact theo case
```

Cuối vòng stack ở lại dữ liệu test. Bộ Playwright của sample ghi kết quả vào
`sample/e2e-results/playwright/` và báo cáo HTML vào `sample/e2e-results/playwright-report/`.

## Cấu trúc thư mục

| Đường dẫn | Vai trò |
| --- | --- |
| `CLAUDE.md` | Chỉ dẫn cho Claude Code: lệnh thường dùng, cấu trúc, luồng E2E |
| `.claude/rules/` | Rules của Claude Code cho repo này |
| `.claude/skills/test-case-generator/` | Skill sinh test case. Luật ở `rules/`: `necessity` (cổng verdict), `design`, `format` (dạng file test case), `structure` |
| `.claude/skills/tester/` | Skill chạy vòng E2E. Luật ở `rules/`: `round` (một vòng), `execution` (chạy case, bằng chứng), `authoring` (viết spec), `unit` |
| `tools/` | `stack` (CLI), `e2e_stack/` (mã), `README.md` (tài liệu), `tests/` |
| `sample/README.md` | Đặc tả của stack mẫu: hành vi, tài khoản seed, API |
| `sample/e2e-stack.yml` | Manifest khai báo stack cho `tools/stack` |
| `sample/backend/`, `sample/frontend/`, `sample/db/`, `sample/docker-compose.yml` | App mẫu: React 19 serve bằng Nginx, Express 5, PostgreSQL 18; schema và seed |
| `sample/test-cases/` | 8 suite, 31 case; `index.md` là mục lục |
| `sample/e2e/` | Bộ Playwright: 8 file spec cho đủ 31 case, fixture, project cổng. Có `README.md` riêng |
| `sample-answers/` | Đáp án của các lỗi cài sẵn, dùng cho đối chứng |

## Lệnh thường dùng

`tools/stack [stack] <lệnh>`; bỏ `stack` là `sample`. `tools/stack <lệnh> --help` liệt kê tuỳ chọn.

| Lệnh | Làm gì |
| --- | --- |
| `tools/stack up [--yes]` | Chuẩn bị một vòng: build nếu cần → tạo lại dữ liệu test → cổng → worker → app → warm |
| `tools/stack status [--json]` | Service nào đang chạy, code và dữ liệu nào, variant nào đang bật |
| `tools/stack info` | Thẻ stack: nhóm, app, cổng, variant, điểm quan sát |
| `tools/stack gate [--json]` | Chạy cổng. Mã thoát 1 là bị chặn |
| `tools/stack reset [--fresh]` | Tạo lại dữ liệu test rồi kiểm dữ liệu nền |
| `tools/stack start [nhóm\|service]`, `tools/stack stop [...]` | Bật, tắt theo nhóm `infra`, `worker`, `app` hoặc từng service. `start` không build lại image |
| `tools/stack build`, `switch <dataset> --yes`, `warm` | Build image; đổi dataset của stack dùng chung instance; chờ app trả lời |
| `tools/stack logs <service>`, `exec <service> -- <lệnh>` | Xem log; chạy lệnh trong container |
| `tools/stack down` | Tắt và gỡ container; image và volume còn nguyên |
| `tools/stack doctor`, `list` | Kiểm máy; liệt kê stack đã khai báo |
| `tools/test [--fast]` | Kiểm thử của bộ tools. `--fast` không cần Docker |

Bộ Playwright của sample, chạy trong `sample/e2e/`: `npm test`, `npm test -- --grep @smoke`,
`npm run test:list`, `npm run test:report`, `npm run typecheck`.

Mã thoát của `tools/stack`: `0` đạt · `1` kiểm tra không đạt hoặc lệnh thất bại · `2` sai cách dùng
hoặc manifest sai · `3` thiếu tiền điều kiện.

## Đưa stack của bạn vào

Thêm `e2e-stack.yml` vào thư mục gốc của stack rồi gọi `tools/stack <thư-mục> <lệnh>`. Stack nằm
ngoài repo này thì đặt manifest ở `tools/stacks/<tên>.yml` và trỏ `dir:` tới stack.

```yaml
x-e2e:
  name: my-stack
  compose:
    files: [docker-compose.yml]
    build_on_up: true               # mỗi `up` build lại image từ source
  data:
    mode: disposable                # disposable | shared
    source: seed
    volumes: [db-data]
    reset:
      - name: nạp lại seed
        exec: db
        shell: psql -U "$POSTGRES_USER" -f /docker-entrypoint-initdb.d/02-seed.sql
    verify:
      - {name: users, sql: "SELECT count(*) FROM users", equals: 2}
  db: {service: db, command: [psql, -U, app, -d, app, -At, -c]}
  groups:
    infra: [db]                     # bật trước cổng
    worker: []
    app: [api, web]                 # chỉ bật sau cổng
  apps:
    web: {url: "http://localhost:{port}", health: /api/health}
  gate:
    services: [infra]
    checks: []
```

- `data.mode`: `disposable` là stack chỉ có dữ liệu test, tạo lại cả bộ được. `shared` là một instance
  chứa cả dữ liệu dev lẫn test: `reset` chỉ chạy khi đang ở dữ liệu test, `switch` đổi dataset, và cổng
  đọc dataset từ chính container nên bật stack tay rồi quay lại dev thì vẫn bắt được.
- `gate.checks` là nơi khai báo phép kiểm tra cô lập riêng của stack: biến môi trường, câu SQL, lệnh
  trong container, HTTP. Sample không cần gì thêm.
- Biến của stack theo thứ tự ưu tiên: biến export trong shell > `.env` của stack > mặc định trong compose.
  Tools chỉ đọc, không ghi đè: đổi env của stack xong thì chạy `up` hoặc `start` để container nhận cấu hình mới.

Rồi gọi skill với `<target>` là thư mục stack: `/test-case-generator <target>`,
`/tester e2e <target>`. Toàn bộ khoá của manifest và các loại phép kiểm tra ở `tools/README.md`.

Thêm tool hoặc script nào thì ghi lệnh chạy của nó vào mục **Lệnh thường dùng** của `CLAUDE.md`: skill
đọc lệnh từ đó.

## Tài liệu

- `tools/README.md`: toàn bộ lệnh của `tools/stack`, cách khai báo một stack, dữ liệu test, cổng, variant.
- `sample/README.md`: đặc tả của stack mẫu.
- `sample/test-cases/index.md`: bộ test case của sample.
- `sample/e2e/README.md`: bộ Playwright của sample và cách viết một spec.
- `.claude/rules/sample-answers.md`: khi nào được mở `sample-answers/`.
