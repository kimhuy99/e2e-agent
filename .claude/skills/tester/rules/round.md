# Round: một vòng E2E trên stack local

**Nguyên tắc 3.** E2E chỉ chạy trên stack local dựng bằng `tools/`, trên **dữ liệu test riêng**, sau
cổng. Không bao giờ trên môi trường dùng chung (UAT, staging), không bao giờ trên dữ liệu dev.

**Dữ liệu test** là dữ liệu của stack local mà vòng được phép xoá và tạo lại: DB riêng, volume riêng,
hoặc cả stack dùng-xong-bỏ. **Dữ liệu dev** là dữ liệu lập trình viên đang dùng để phát triển.
**Môi trường dùng chung** là UAT, staging, production.

Đọc file này trước mỗi vòng. Cách chạy từng case: `execution.md`. Viết spec: `authoring.md`.

Nội dung: Hợp đồng stack · Rule 1 stack dùng chung · Rule 2 dữ liệu mới mỗi vòng · Rule 3 cổng ·
Rule 4 worker, app, warm · Rule 5 tài khoản và lối vào · Rule 6 gỡ lỗi · Rule 7 đạt, báo cáo, trả
stack · Danh sách cấm

## Hợp đồng stack

Skill này không hardcode lệnh. Đầu mỗi vòng, đọc lệnh theo thứ tự: mục **Lệnh thường dùng** của
`CLAUDE.md` → tài liệu trong `tools/` → `--help` của script, rồi lập **thẻ stack** cho vòng:

| Năng lực | Cần để | Lệnh của stack này |
|---|---|---|
| `status` | Biết stack đang chạy gì, trên dữ liệu nào | |
| `build` | Dựng image và container lần đầu, hoặc sau khi đổi compose/env | |
| `start` / `stop` | Bật, tắt theo nhóm: hạ tầng, worker, app | |
| `switch <dữ liệu>` | Chuyển stack sang dữ liệu test | |
| `reset` | Tạo lại dữ liệu test từ đầu | |
| `gate` | Cổng: stack khỏe và cô lập | |
| `logs <service>` | Xem log khi gỡ lỗi | |

Ghi thêm vào thẻ: URL và cổng của từng app, điểm quan sát (mailbox, journal của simulator, DB chỉ
đọc), lệnh chạy test, tài khoản.

- Lệnh không có trong tài liệu thì **không đoán**: hỏi người dùng. Không tự `docker compose up` tay,
  không dùng script ngoài `tools/`.
- `switch` chỉ cần khi một instance chứa cả dữ liệu dev lẫn dữ liệu test. Stack có dữ liệu riêng
  (dùng-xong-bỏ) thì bỏ qua năng lực này.
- `tools/` chưa có gì thì dừng và báo: chưa có cách dựng stack.

Thiếu năng lực thì xử lý như sau, và ghi vào báo cáo:

| Thiếu | Hệ quả |
|---|---|
| `reset` | Không có dữ liệu mới mỗi vòng: chỉ chạy case lớp A, hoặc hỏi người dùng |
| `gate` | Chạy cổng tối thiểu bên dưới bằng tay; không chứng minh được cô lập thì chỉ chạy lớp A, B |
| `status` | Đọc bằng `docker ps` và compose file của stack |

**Cổng tối thiểu**: kiểm tay, ghi kết quả từng dòng vào báo cáo:

1. Stack trỏ đúng dữ liệu test, không phải dev hay môi trường dùng chung.
2. Mọi dịch vụ case cần đang chạy và healthy.
3. Mọi hệ thống ngoài mà stack gọi tới đã được cô lập: email → mailbox local; SMS → simulator;
   thanh toán → fake; credential của vendor → host local; token của bot/chat trống. Kiểm ở env của
   container **và** ở config trong DB. Stack không gọi hệ thống ngoài thì ghi “không áp dụng”.
4. Hàng đợi không có job đến hạn đang chờ worker.
5. Dữ liệu nền có mặt.

## Rule 1: Stack dùng chung

- Stack là tài nguyên dùng chung của máy. Yêu cầu chạy E2E coi như đã cho phép thao tác stack trong
  vòng đó: tắt → tạo lại dữ liệu → bật lại. Không hỏi lại.
- Hỏi trước khi: stack đang ở dữ liệu dev mà có app do phiên khác hoặc người khác bật; cần đổi
  nhánh hay commit mà stack đang chạy; cần tắt stack, đổi compose/env hay build lại image vì việc
  ngoài vòng. Build lần đầu, hoặc build vì compose/env vừa đổi, là một phần của vòng.
- Stack đang bật sẵn trên dữ liệu test do vòng trước để lại: không hỏi, không giữ, tạo lại dữ liệu.
- Trước bước nào chạm tới stack, chốt stack đang chạy đúng code cần test: nhánh, commit, thư mục
  source được mount vào từng service.

## Rule 2: Dữ liệu mới mỗi vòng

- **Mỗi vòng bắt đầu bằng tạo lại dữ liệu test.** Không chạy tiếp trên dữ liệu vòng trước để lại, kể
  khi stack đang bật sẵn và trông có vẻ sẵn sàng.
- Nguồn dữ liệu: **seed** (mặc định). Bản clone cô lập của môi trường thật chỉ khi người dùng yêu
  cầu; nó mang dữ liệu người dùng và secret, nên không dòng nào đi vào test case, báo cáo hay commit.
- Chạy lại một case để gỡ lỗi của vòng hiện tại thì ở lại dữ liệu của vòng đó. Vòng mới (yêu cầu
  mới, hoặc chạy lại mà kết quả sẽ được báo cáo) bắt đầu bằng tạo lại dữ liệu.

## Rule 3: Cổng

- Chạy cổng sau khi dữ liệu đã nạp và hạ tầng đã bật, **trước** khi bật worker hoặc chạy case ghi
  (lớp C, D, E).
- Exit khác 0 là bị chặn: sửa đúng dòng lỗi rồi chạy lại. Không worker, không case ghi.
- Dòng dữ liệu test chưa đạt: không chạy gì. Dòng dữ liệu đạt mà dòng khác chưa đạt: chỉ case lớp
  A, B được chạy.
- Vòng chạy bằng tay (agent điều khiển trình duyệt) không có cổng tự động chặn trước: phải chạy cổng
  tay.

## Rule 4: Worker, app, warm

- Thứ tự: dữ liệu → cổng → worker → app. App khởi động sau khi có dữ liệu; không thì nó cache trang
  rỗng.
- Warm từng app trước khi test: gửi một request, chờ tới khi trả 2xx-4xx. Dev server chậm bind cổng,
  dùng `--retry-connrefused`.
- Cold start chậm (cài dependency, migrate DB trống, compile trang lần đầu): chạy với timeout dài
  hoặc chạy nền.
- Đổi compose, env, Dockerfile của simulator rồi thì phải build lại trước vòng; `start` không tự
  build.

## Rule 5: Tài khoản và lối vào

- Lấy tài khoản từ mục **Tài khoản** của `test-cases/index.md`. Thiếu thì case đó ghi **Bị chặn**,
  và bổ sung vào “Thiếu” của index. Không bịa tài khoản.
- Tạo lại dữ liệu xong thì đăng nhập lại: session thuộc dữ liệu cũ.
- OTP và link xác nhận lấy từ mailbox của stack; không đọc thẳng DB ghi của auth.

## Rule 6: Gỡ lỗi

| Triệu chứng | Việc làm |
|---|---|
| Mọi lời gọi API trả 401 | Session thuộc dữ liệu cũ: đăng nhập lại |
| Dữ liệu cũ sau khi ghi | Hard reload; list không tự refresh |
| Bước nền không xảy ra (mail, kích hoạt, kết quả thanh toán) | Worker có lên không (`status`), rồi đọc log worker |
| Lỗi backend phía sau bước đang fail | `logs <service>`, giới hạn bằng `timeout` |
| Simulator thiếu call hoặc call fail | Đọc journal của simulator, rồi log của nó |
| Container báo cũ hơn compose | Build lại |
| Đạt khi chạy riêng, rớt khi chạy cả bộ | Chạy lại case đó 3 lần liên tiếp; so với kết quả các case chạy trước |
| Cold start hoặc Mac ngủ giữa chừng | Timeout dài, `caffeinate -i` khi chạy nền |

## Rule 7: Đạt, báo cáo, trả stack

**Đạt** = cổng xanh, rồi mọi case trong phạm vi đạt. Bộ tự động hóa phải đạt **hai lần liên tiếp trên
cùng dữ liệu**; lần hai bắt đầu từ những gì lần một để lại. Một case đạt một trong hai lần là vòng
chưa đạt.

**Baseline trước.** Lỗi có sẵn từ trước thay đổi đang test không phải của mình: báo cáo tách riêng,
không sửa trong vòng này.

**Báo cáo** gồm:

1. Stack: code nào đang chạy (nhánh, commit); lệnh của thẻ stack nếu có gì thiếu.
2. Dữ liệu test đã được tạo lại trong vòng: nguồn, dữ liệu nền đã nạp.
3. Kết quả cổng.
4. Số case chạy, đạt, rớt, bị chặn, bỏ qua; lỗi có sẵn tách riêng.
5. Case không đạt: bước fail, kỳ vọng, thực tế.
6. Vòng để lại gì trong dữ liệu test; stack đang ở đâu.
7. **Link nhấn được** tới file báo cáo, với đường dẫn tuyệt đối viết dạng markdown link.

**Trả stack.** Cuối vòng stack ở lại dữ liệu test; nêu rõ điều đó trong báo cáo kèm lệnh trả lại dữ
liệu dev.

## Danh sách cấm

- Chạy E2E trên môi trường dùng chung hoặc dữ liệu dev.
- Chạy trên dữ liệu của vòng trước, hoặc bỏ qua bước tạo lại dữ liệu.
- Bật worker, chạy case ghi khi cổng chưa đạt.
- Lệnh xoá volume hoặc xoá cả dữ liệu dev trong vòng.
- Chạy hai bộ test ghi cùng lúc lên một stack; nhiều test ghi thì chạy tuần tự.
- Đưa token, secret, dữ liệu người dùng thật vào test case, báo cáo, commit.
- Ghi artifact (ảnh chụp, trace, video, log) vào repo; mọi artifact nằm trong `e2e-results/`.
- Đọc hay chuyển token xác thực trong spec; gọi thẳng API backend từ trình duyệt.
- Chặn request bằng `page.route()` cho thứ gì ngoài lớp B: mail, SMS, vendor, thanh toán đi từ
  server, trình duyệt không thấy.
- `networkidle`; hardcode ID, SKU, ngày, dòng dữ liệu của một bản cụ thể.
- Sửa lỗi có sẵn, sửa code sản phẩm, hay viết spec khi chỉ được yêu cầu chạy.

## Checklist

- [ ] Đã đọc `status` trước khi chạm stack; đã hỏi khi stack ở dữ liệu dev với app phiên này không bật
- [ ] Stack chạy đúng code cần test
- [ ] Dữ liệu test đã tạo lại trong vòng này
- [ ] Cổng đạt trước khi bật worker hoặc chạy case ghi
- [ ] Baseline lấy trước; lỗi chia thành “của thay đổi này” và “có sẵn”
- [ ] Không token, secret, dữ liệu thật trong báo cáo
- [ ] Báo cáo đủ 7 mục; kết thúc bằng link nhấn được; nêu stack đang ở đâu
