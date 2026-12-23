# `tools/` — dựng stack trên Docker cho vòng E2E

Một CLI duy nhất, `tools/stack`, điều khiển mọi stack dựng bằng Docker Compose. Muốn thêm một stack: đặt
một file manifest `e2e-stack.yml` vào thư mục gốc của stack. Không phải sửa code của tools.

## Cần gì

- Python từ 3.8 trở lên (chỉ dùng thư viện chuẩn) và Docker kèm Compose v2 (`docker compose`).
- Kiểm tra máy: `tools/stack doctor`.
- Kiểm thử của tools: `tools/test` (cần Docker; `tools/test --fast` thì không).

## Một vòng E2E

Chạy từ gốc repo. `sample` là stack mặc định: `tools/stack up` nghĩa là `tools/stack sample up`.

| Bước của vòng (`tester/rules/round.md`) | Lệnh | Làm gì |
| --- | --- | --- |
| 1 Chốt code đang chạy | `status` | Nhánh, commit; image có cũ hơn commit không; source mount từ đâu |
| 2 Định hướng | `status` (thêm `--json` để máy đọc), `info` | Service nào đang chạy, ở dữ liệu nào, variant nào đang bật |
| 3 Dữ liệu test, build | `switch <dataset> --yes`, `build` | `switch` chỉ với stack dùng chung instance; `build` lần đầu hoặc sau khi đổi compose, env, Dockerfile |
| 4 Dữ liệu mới | `reset` | Tạo lại dữ liệu test theo manifest, rồi kiểm dữ liệu nền |
| 5 Cổng | `gate` | Mỗi dòng một phép kiểm tra; `FAIL` là bị chặn (mã thoát 1) |
| 6 Worker, app, warm | `start worker`, `start app`, `warm` | Chỉ sau khi cổng đạt |
| 8 Báo cáo | `report` | Dựng báo cáo HTML của vòng từ `round.json` trong thư mục vòng; xem mục Báo cáo HTML |

`tools/stack up --yes` gói bước 3–6 thành một lệnh: build nếu cần → chuyển sang dữ liệu test → tạo lại
dữ liệu → cổng → worker → app → warm. Nó **luôn tạo lại dữ liệu**. Bị chặn ở cổng thì dừng: hạ tầng còn
bật, app tắt, chưa có worker.

```bash
tools/stack up --yes            # stack sẵn sàng để chạy test
tools/stack status              # xem lại bất cứ lúc nào
tools/stack exec db -- psql -U sample -d sample -At -c "select count(*) from tasks"
tools/stack logs api            # 150 dòng cuối, không treo terminal
```

## Toàn bộ lệnh

`tools/stack [stack] <lệnh> [tuỳ chọn]`. `<stack>` là thư mục chứa `e2e-stack.yml` (đường dẫn tính từ
thư mục hiện tại hoặc từ gốc repo), hoặc tên file trong `tools/stacks/`. `tools/stack <lệnh> --help`
liệt kê tuỳ chọn của lệnh đó.

| Lệnh | Ý nghĩa |
| --- | --- |
| `up [--build] [--yes]` | Cả bước 3–6 của một vòng (xem trên) |
| `status [--json]` | Stack đang chạy gì, trên dữ liệu nào |
| `info` | Thẻ stack: nhóm, app, dữ liệu, cổng, variant, lệnh riêng, điểm quan sát |
| `gate [--json]` | Cổng. Mã thoát 1 khi bị chặn |
| `reset [--fresh] [--yes]` | Tạo lại dữ liệu test. `--fresh`: xoá volume dữ liệu test trước (chỉ stack disposable) |
| `build [service…] [--pull] [--no-cache]` | Build image và tạo container, không bật |
| `start [nhóm\|service…]`, `stop […]` | Bật, tắt. Không truyền tên là cả stack. `start` không build lại image |
| `switch <dataset> --yes` | Stack dùng chung instance: chuyển dataset, tạo lại container, rồi kiểm lại |
| `warm [app…]` | Chờ từng app trả 2xx–4xx |
| `logs <service> [--tail N] [-f]` | Xem log; mặc định 150 dòng cuối rồi thoát |
| `exec <service> -- <lệnh>` | Chạy lệnh trong container đang chạy; mã thoát là mã của lệnh |
| `run <tên>` | Chạy một lệnh riêng khai báo trong manifest |
| `report [VÒNG] [--open]` | Dựng báo cáo HTML của một vòng E2E từ `round.json`; chép bản mới nhất vào `e2e-results/latest/` |
| `down [--volumes] [--yes]` | Tắt và gỡ container; image và volume còn nguyên |
| `doctor` | Kiểm Python, Docker, Compose, manifest, thư mục state |
| `list` | Liệt kê stack đã khai báo |

Mã thoát: `0` đạt · `1` kiểm tra không đạt hoặc lệnh thất bại · `2` sai cách dùng, manifest sai ·
`3` thiếu tiền điều kiện (chưa build, không có Docker). Riêng `report` trả `0` khi dựng được báo cáo, bất kể
vòng đạt hay không: kết quả của vòng in ở dòng `report`.

Output không có màu khi không phải terminal. `--verbose` đặt trước stack in mọi lệnh gửi đi.

## Khai báo một stack

File `e2e-stack.yml` ở thư mục gốc của stack, một khoá gốc `x-e2e`. Mẫu đầy đủ nhất: `sample/e2e-stack.yml`
(stack dùng-xong-bỏ) và `tests/fixtures/shared/e2e-stack.yml` (stack dùng chung instance).

```yaml
x-e2e:
  name: sample
  compose:
    files: [docker-compose.yml]     # bỏ qua thì Compose tự tìm; nhiều file thì file sau thêm vào file trước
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
  db: {service: db, command: [psql, -U, sample, -d, sample, -At, -c]}
  groups:
    infra: [db]
    app: [api, web]
    worker: []
  apps:
    web: {url: "http://localhost:{port}", health: /api/health}
  gate:
    services: [infra]
    checks: []
```

**Docker Compose đọc file này**, nên manifest không cần thư viện YAML nào. Ba hệ quả:

- `$BIẾN` trong lệnh giữ nguyên, để container tự mở rộng. Không cần viết `$$`.
- Chuỗi có `: ` hoặc `#` phải đặt trong nháy; nếu quên, tools in ra đúng dòng bị lỗi.
- Anchor viết liền: `&chung`, không có khoảng trắng sau `&`.

| Khoá | Ý nghĩa |
| --- | --- |
| `name`, `description` | Tên (mặc định: tên thư mục) và mô tả một dòng |
| `dir` | Thư mục gốc của stack, tính từ thư mục chứa manifest. Dùng khi manifest nằm ngoài stack |
| `compose.files` | Compose file, tính theo thư mục stack. Dùng để thêm một file overlay mà không sửa compose file gốc |
| `compose.project`, `compose.profiles`, `compose.env_files` | Tên project (mặc định: `name:` của compose, rồi tên thư mục); profile luôn bật; env file (mặc định `.env` của stack nếu có) |
| `compose.build_on_up` | `true` nếu stack build image từ source thay vì mount code, để mỗi vòng chạy đúng code của checkout |
| `data` | Xem mục Dữ liệu test. Bắt buộc |
| `db` | `service` và `command` (list) hoặc `shell` (chuỗi): cách chạy một câu SQL. Cần khi có phép kiểm tra dạng `sql` |
| `groups` | Nhóm service. `infra` bật trước cổng; `app` và `worker` chỉ bật sau cổng. Thêm nhóm khác tuỳ ý |
| `apps` | `<service>: {url, health, expect, timeout}`. `url` bắt buộc: địa chỉ app trên máy host |
| `gate.services` | Nhóm hoặc service phải đang chạy và healthy lúc qua cổng. Mặc định `[infra]` |
| `gate.checks` | Các phép kiểm tra thêm ở cổng |
| `variants` | `<tên>: {description, env}`: chế độ chạy đặt tên sẵn. Đang bật khi biến của stack khớp `env`; công tắc nằm trong env của stack |
| `commands` | `<tên>: {description, steps}`: lệnh riêng, chạy bằng `run <tên>` |
| `hooks` | `up`, `build`, `reset` với `before` và `after`: danh sách bước chạy quanh lệnh có sẵn |
| `observe` | Điểm quan sát: `{name, url}` hoặc `{name, service, shell}` / `command` / `sql`, kèm `note` |
| `accounts` | Trỏ tới tài khoản seed, in ra ở `info` |

**Stack ngoài repo này.** Tạo `tools/stacks/<tên>.yml` với cùng dạng trên và `dir: /đường/dẫn/stack`.
`compose.files` có thể trỏ tuyệt đối tới một overlay đặt trong repo này.

### Placeholder

Trong `url`, `health` và mọi URL của bước hay phép kiểm tra:

| Placeholder | Thay bằng |
| --- | --- |
| `{port}`, `{port:5432}` | Cổng host của service đang nói tới (chọn theo cổng trong container nếu có) |
| `{web.port}`, `{web.port:80}` | Cổng host của service `web` |
| `{env:TEN}`, `{env:TEN:-mặc-định}` | Biến của stack |

Cổng đọc từ container đang chạy, không có thì từ compose file; viết `{port}` là không phải hardcode
cổng, đổi `WEB_PORT` trong `.env` vẫn đúng.

## Dữ liệu test

`data.mode` chọn một trong hai:

| | `disposable` | `shared` |
| --- | --- | --- |
| Stack | Chỉ có dữ liệu test, xoá cả bộ cũng được | Một instance chứa cả dữ liệu dev lẫn dữ liệu test |
| `reset` | Chạy các bước trong `data.reset` | Chỉ chạy khi stack **đang ở dữ liệu test**; ở dữ liệu dev thì từ chối (mã 1) |
| `switch` | Không có (mã 2) | Chuyển dataset, ghi state, tạo lại container, kiểm lại |
| `up` | Không cần `--yes` | Cần `--yes` khi không có terminal; tự chuyển sang dataset test nếu đang ở dev |
| `--fresh`, `down --volumes` | Được dùng | Từ chối: volume chứa cả dữ liệu dev |

Với `shared`, khai báo thêm:

- `data.current`: cách đọc dataset mà stack **đang chạy**: `{service: app, var: APP_DB}`, `{sql: …}`, hoặc `{service, shell}` / `command`.
- `data.datasets.<tên>`: `description`, `test: true|false`, `equals` hoặc `matches` (regex) để nhận diện, `env` là biến compose của dataset đó, container nhận khi chuyển sang.

Dataset đọc được từ chính container, nên ai đó bật stack tay bằng `docker compose` rồi quay lại
dữ liệu dev thì cổng vẫn bắt được.

### Các bước dùng trong `reset`, `commands` và `hooks`

Mỗi bước đúng một loại; chung các khoá `name`, `timeout` (giây), `allow_fail: true` (bước lỗi vẫn đi tiếp).

| Loại | Làm gì | Khoá kèm theo |
| --- | --- | --- |
| `exec: <service>` | Chạy trong container đang chạy; chờ service healthy trước | `shell` (chuỗi) hoặc `command` (list), `env`, `user` |
| `run: <service>` | Chạy một container một lần rồi bỏ (`compose run`) | như `exec`, thêm `no_deps` |
| `volume: tên` hoặc `["*"]` | Xoá volume dữ liệu test rồi bật lại hạ tầng. Chỉ `disposable` |
| `http: <url>` | Gọi một URL | `method`, `expect` (status), `json: {đường: giá-trị}`, `headers`, `body` |
| `host: "<lệnh>"` hoặc `[…]` | Chạy trên máy host, ở thư mục stack | Chuỗi thì đi qua shell; list thì chạy thẳng |
| `start: [nhóm…]`, `stop: […]` | Bật, tắt nhóm hoặc service | |

`reset` luôn tắt nhóm `app` và `worker` trước, bật phần còn lại lên, rồi mới chạy các bước. Xong bước
cuối, các phép kiểm tra ở `data.verify` chạy và in ra; một phép không đạt là `reset` thất bại.

Service chạy một lần rồi thoát (migrator, chuẩn bị dependency) nên đặt `profiles: [tools]` trong compose
và gọi bằng bước `run`, để nó không chặn `--wait`.

## Cổng

`gate` in mỗi phép kiểm tra một dòng. Dòng có sẵn:

| Dòng | Đạt khi |
| --- | --- |
| `data` | Stack đang ở dữ liệu test (với `shared`: đọc và nhận diện dataset) |
| `services` | Mọi service của `gate.services` đang chạy, và healthy nếu có healthcheck |
| `data.verify` | Dữ liệu nền có mặt (các phép kiểm tra khai báo ở `data.verify`) |
| `env` | Container đang chạy khớp env của stack ở biến của variant và biến của dataset (khi stack có thứ để so) |
| `variant` | Variant đang bật, tính theo giá trị hiệu lực: bản lưu cổng tự nói ra vòng chạy ở chế độ nào |

Cổng còn chạy lại **giữa vòng**: đầu mỗi lần chạy bộ Playwright, hoặc sau khi tắt bật lại stack. Lúc đó dữ liệu
do test tạo đã nằm trong DB, nên phép kiểm tra ở `data.verify` nên kiểm **sự có mặt của các dòng seed**
(theo email, theo tiêu đề, trừ tiền tố `[E2E]-`), không kiểm tổng số của cả bảng. `reset` chạy cùng các
phép này ngay sau khi nạp lại dữ liệu, khi DB chỉ còn seed.

Phép kiểm tra khai báo ở manifest: đúng một dạng, rồi phép so sánh.

| Dạng | Đọc gì từ đâu | Khoá kèm theo |
| --- | --- | --- |
| `service` + `var` | Biến môi trường của container | bắt buộc một phép so sánh |
| `sql` | Một câu SQL qua `db` | bắt buộc một phép so sánh |
| `service` + `shell` / `command` | Lệnh trong container | không có phép so sánh thì đạt khi exit 0 |
| `http` | Status và body của một URL | `expect`, `json`, `method`, `headers` |
| `host` | Lệnh trên máy host | không có phép so sánh thì đạt khi exit 0 |
| `note` | Chỉ in một dòng thông báo, không chặn | — |

Phép so sánh: `equals`, `not_equals`, `contains`, `not_contains`, `matches`, `not_matches` (regex),
`empty: true|false`, `local` (rỗng, hoặc mọi host trong giá trị là máy này hay một service của stack).
Kèm theo được: `name` (nhãn của dòng), `hint` (in ra khi không đạt), `blocking: false` (chỉ để biết),
`mask: true`, `timeout`.

**Cổng chạy trước khi bật app.** Kiểm tra tới app thì đưa vào `warm` hoặc một lệnh riêng, không đưa vào `gate`.

Công thức cô lập hệ thống ngoài:

```yaml
gate:
  checks:
    - {name: smtp, service: api, var: SMTP_URL, local: true, hint: Trỏ email về mailbox của stack}
    - {name: payment, service: api, var: PAYMENT_API_URL, local: true}
    - {name: bot token, service: api, var: TELEGRAM_BOT_TOKEN, empty: true}   # giá trị được che khi in
    - {name: vendor, sql: "SELECT count(*) FROM suppliers WHERE enabled AND host NOT LIKE '%fake'", equals: 0}
    - {name: queue, sql: "SELECT count(*) FROM jobs WHERE run_at <= now() AND done_at IS NULL", equals: 0}
    - {name: mailbox, http: "http://localhost:{mailpit.port}/api/v1/info", expect: "200"}
```

Dùng `local` cả với giá trị đọc từ DB (credential của vendor): trình duyệt không thấy được request đi từ server.

## Biến và variant

Thứ tự ưu tiên: biến của dataset đang chọn (stack dùng chung instance) > biến export trong shell > `.env`
của stack (`compose.env_files`) > mặc định trong compose.

Tools **chỉ đọc biến, không ghi đè**: không có lệnh hay cờ nào thêm biến vào stack. Muốn đổi cấu hình thì
sửa env của stack, rồi chạy `up` hoặc `start`: container chỉ nhận cấu hình mới ở lệnh kế tiếp. Đổi env
rồi chỉ chạy `gate` thì dòng `env` của cổng FAIL và nhắc tạo lại container.

State ở `tools/.state/<project>.env` (không commit) chỉ ghi dataset đang chọn của stack dùng chung instance.

`variants` trong manifest đặt tên cho từng chế độ chạy. Variant đang bật khi mọi biến của nó khớp giá trị
hiệu lực của stack. `status`, `gate` và tóm tắt của `up` đều nêu variant đang bật, để bản lưu cổng và báo
cáo tự nói ra vòng chạy ở chế độ nào. Với sample:

```bash
# 1. đối chứng: ghi SAMPLE_BUGS=on vào sample/.env rồi dựng lại vòng; cổng và báo cáo nêu `bugs-on`
tools/stack up --yes
# 2. xong đối chứng: trả sample/.env về SAMPLE_BUGS=off rồi dựng lại vòng thường
tools/stack up --yes
```

## Báo cáo HTML của một vòng

`tools/stack <stack> report [VÒNG]` dựng báo cáo của một vòng E2E: **một file HTML offline**, gộp mọi lần chạy của
vòng. Đầu trang là KPI và kết quả từng lần chạy, cạnh đó là hồ sơ vòng (stack, code, dữ liệu, variant, cổng); tiếp theo
là chuỗi cổng và các bước chuẩn bị, danh sách kịch bản theo nhóm với chip `Lần 1 / Lần 2`, và card từng kịch bản
(timeline `test.step`, lỗi, ảnh chụp). Không tải CSS/JS từ mạng; mở được bằng `file://`.

```text
<stack>/e2e-results/
├── latest/report.html                     # luôn là báo cáo mới nhất
└── <YYYY-MM>/<DD>/round-<giờ-bắt-đầu>/
    ├── round.json                         # agent ghi lúc kết thúc vòng
    ├── report.html                        # bản lưu của vòng
    ├── gate.txt, run-1.json, run-1.log …  # artifact của vòng
    └── evidence/<kịch bản>/<lần>/…        # ảnh chụp, trace, video của case rớt
```

- `VÒNG` là thư mục vòng, hoặc tên vòng (`round-0138`) dưới `e2e-results/`. Bỏ trống: vòng mới nhất có `round.json`.
- Lệnh in đường dẫn tuyệt đối của bản lưu ở dòng `[e2e-html-report] kept:`; `--open` mở bằng trình duyệt mặc định.
- Báo cáo cũ không sửa tại chỗ được: đổi `round.json` hay đổi code thì chạy lại lệnh.

### `round.json`

```jsonc
{
  "scope": "toàn bộ 31 case của test-cases/index.md · hai lần liên tiếp trên cùng dữ liệu",
  "gate": { "passed": true, "file": "gate.json", "again": ["gate-run-1.txt", "gate-run-2.txt"] },
  "data": { "source": "seed", "recreated": true },
  "status": "status-after.json",
  "badges": { "@smoke": "Bộ smoke, 3 case P0", "@seed-only": "Đọc số đếm của dữ liệu seed" },
  "runs": [
    { "label": "Lần 1", "parts": [{ "label": "run-1", "file": "run-1.json", "scenarios": "web", "command": "npm test", "log": "run-1.log" }] },
    { "label": "Lần 2", "parts": [{ "label": "run-2", "file": "run-2.json", "scenarios": "web" }] }
  ],
  "analysis": { "TC-CHECKOUT-003": { "stopped_at": "bước 3", "expected": "…", "actual": "…", "kind": "lỗi sản phẩm", "preexisting": false } },
  "residue": ["2 đơn `E2E-…` chưa dọn"], "stack_after": { "where": "stack còn bật trên dữ liệu test", "return": "tools/stack sample down" }
}
```

Đường dẫn tính từ thư mục vòng. Kịch bản và kết quả của từng lần lấy từ file của runner; agent chỉ ghi những gì
runner không biết.

| Khoá | Ý nghĩa |
| --- | --- |
| `scope` | **Bắt buộc.** Phạm vi của vòng |
| `started`, `ended` | Giờ local bắt đầu và kết thúc vòng, `YYYY-MM-DD HH:MM`. Mặc định: đọc từ tên thư mục `round-<giờ><phút>`, kết thúc ở cuối lần chạy cuối |
| `command` | Lệnh chính của vòng, hiện ở đầu báo cáo |
| `gate` | **Bắt buộc** `passed`. `file`: output của `gate --json` → bảng từng dòng. `again`: output của những lần chạy cổng khác trong vòng |
| `data` | **Bắt buộc** `source`, `recreated` (đã tạo lại dữ liệu trong vòng) |
| `status` | File JSON của `status` → stack, nhánh và commit, dữ liệu, variant đang bật, dịch vụ, app đi thẳng vào hồ sơ vòng |
| `code` | `branch`, `commit`, `detail`: code đang chạy |
| `dossier` | Các nhóm dòng do agent viết: `[{title, rows: [[nhãn, giá trị], …]}]` |
| `pipeline` | Chuỗi bước của vòng: `[{name, ok, detail, file}]`. Mặc định: cổng rồi từng lần chạy |
| `runs` | **Bắt buộc** khi cổng đạt: `[{label, parts}]`; xem bảng dưới |
| `not_run` | Case không chạy: `[{id, title, status: "blocked" hoặc "skipped", reason, run}]`. `run` bỏ trống: không chạy ở mọi lần |
| `analysis` | Theo ID case, cho case không đạt: `{stopped_at, expected, actual, kind, preexisting}` |
| `preexisting` | Lỗi có sẵn từ trước thay đổi đang test |
| `badges` | Tag → chú thích. Tag nào thiếu chú thích thì lệnh cảnh báo |
| `evidence` | Theo ID case: file bằng chứng thêm. File nằm ngoài thư mục vòng được chép vào `evidence/<kịch bản>/` |
| `residue` | Vòng để lại gì trong dữ liệu test |
| `stack_after` | `where`: stack đang ở đâu; `return`: lệnh trả lại |
| `notes` | `[{title, text}]` |
| `redact` | Chuỗi cần che trong báo cáo |

Trong chữ do agent ghi, `**đậm**` và `` `code` `` được định dạng; dòng `- ` thành gạch đầu dòng.

| `runs[].parts[]` | Ý nghĩa |
| --- | --- |
| `file` | **Bắt buộc.** File kết quả của lượt chạy |
| `format` | `playwright` (mặc định) hoặc `manual` |
| `scenarios` | Với Playwright: project chứa test case. Test của project khác (cổng, đăng nhập) hiện ở mục bước chuẩn bị. Bỏ trống: mọi test đều là kịch bản |
| `label`, `command`, `log` | Tên lượt chạy, lệnh đã chạy và file log, hiện ở bảng các lần chạy |

`format: "manual"` cho vòng agent tự điều khiển trình duyệt: `file` là một danh sách JSON, mỗi phần tử một kịch bản.

```json
[
  { "id": "TC-AUTH-001", "title": "Đăng nhập đúng", "suite": "sign-in", "suite_title": "Đăng nhập, đăng xuất và phiên", "tags": ["@auth"],
    "status": "pass", "duration_ms": 3200, "description": "Case chứng minh điều gì",
    "steps": [{ "title": "Mở trang đăng nhập", "ok": true, "duration_ms": 400 }],
    "evidence": ["evidence/TC-AUTH-001/sau-dang-nhap.png"] },
  { "id": "TC-AUTH-003", "title": "Sai mật khẩu", "status": "fail", "error": "vẫn vào được /tasks",
    "steps": [{ "title": "Bấm Đăng nhập", "ok": false, "error": "đã vào /tasks" }] }
]
```

`status` của một lượt: `pass`, `fail`, `flake` (đạt sau khi thử lại), `skip`, `blocked`.

### Trạng thái gộp

Lần sau bắt đầu từ những gì lần trước để lại. Mỗi kịch bản có chip cho từng lần và một trạng thái gộp; vòng chỉ đạt
khi mọi kịch bản đạt cả các lần.

| Các lần | Trạng thái trong báo cáo |
| --- | --- |
| đạt mọi lần | Đạt 2/2 lần |
| đạt lần này, rớt lần kia | Đạt 1/2 lần: vòng chưa đạt |
| rớt mọi lần đã chạy | Chưa đạt |
| không chạy đủ, không lần nào rớt | Chưa chạy (bị chặn hoặc bỏ qua) |

### Che secret và ảnh nhúng

- Trước khi vào báo cáo, mọi chữ đi qua lớp che: `Bearer …`, JWT, credential trong URL (`postgres://user:…@`),
  `password=…`, `token=…`, `api_key=…`, cookie, giá trị gõ vào ô mật khẩu trong call log của runner, và các chuỗi
  ở `redact`.
- Artifact của case rớt (ảnh chụp, trace, video) được chép vào `evidence/<kịch bản>/<lần>/`. Ảnh nhỏ hơn 400 KB thì
  nhúng vào file, tối đa 20 ảnh và 5 MB; quá ngân sách thì báo cáo chỉ đưa link.

## Bẫy

| Bẫy | Xử lý |
| --- | --- |
| Chuỗi trong manifest có `: ` mà không có nháy | Tools in dòng bị lỗi; đặt chuỗi trong nháy |
| Viết `& ten` có khoảng trắng | Viết liền `&ten` |
| `reset` làm app tắt | Đúng thiết kế: dữ liệu mới thì app phải khởi động lại sau cổng (`start app`) |
| Tắt hạ tầng rồi bật lại, app chết theo | Lỗi của app (vd api của sample thoát khi mất DB). Bật lại bằng `start app` hoặc `up` |
| Service không có healthcheck | Compose coi `running` là đủ. Thêm healthcheck bằng một file overlay ở `compose.files` |
| Chạy không có terminal mà quên `--yes` | Tools dừng với mã 2 và nêu cần `--yes` |
| Đọc mã thoát sau dấu `\|` | `$?` là của lệnh cuối trong chuỗi; zsh dùng `${pipestatus[1]}` |
| Đổi env của stack rồi chỉ chạy `gate` | Container chưa tạo lại (cổng báo ở dòng `env`); chạy `up` hoặc `start` |
| Image cũ hơn commit (`status` báo) | `up --build`, hoặc bật `compose.build_on_up` |
| Hai stack cùng một compose project | State và container là chung; đổi `compose.project` |

## Mã nguồn

`tools/stack` là điểm vào. Gói `tools/e2e_stack/`:

| File | Vai trò |
| --- | --- |
| `cli.py` | Lệnh, tuỳ chọn, mã thoát |
| `manifest.py`, `schema.py` | Tìm, đọc và kiểm manifest; gắn model compose |
| `lifecycle.py` | Container, build, start, stop, down |
| `steps.py` | Chạy danh sách bước (reset, lệnh riêng, hook) |
| `checks.py` | Cổng và các phép so sánh |
| `actions.py` | `up`, `reset`, `gate`, `switch`, `warm`, `status`, `info` |
| `report.py`, `report_html.py` | Báo cáo HTML của một vòng: đọc `round.json` và kết quả runner, gộp trạng thái, che secret, đổ HTML |
| `docker.py`, `netutil.py`, `state.py`, `ui.py` | Docker và Compose, HTTP và placeholder, state, in ra terminal |
