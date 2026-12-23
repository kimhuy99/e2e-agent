---
name: tester
description: Chạy vòng kiểm thử trên stack dev dựng bằng Docker qua tools/. Chốt code đang chạy, tạo lại dữ liệu test, qua cổng cô lập, chạy test case (spec có sẵn hoặc agent điều khiển trình duyệt), thu bằng chứng rồi báo cáo kèm link. Dùng khi người dùng yêu cầu chạy test E2E, kiểm thử một luồng hay tính năng trên stack, chạy lại hoặc viết spec E2E, và cả khi sinh, thêm, dời, rà soát hay chạy unit test của stack (run e2e, test this flow locally, verify end-to-end, write an e2e spec, unit tests).
---

# Tester

Chạy flow test E2E trên stack local dựng bằng `tools/`. Skill này là **mục lục luật**: luật nằm
trong `rules/*.md`: đọc file rule liên quan trước khi chạy hay viết test.

## Phạm vi

| Việc | Rule |
|---|---|
| Một vòng E2E: dựng stack, dữ liệu test, cổng, gỡ lỗi, báo cáo | `rules/round.md` |
| Chạy từng test case, thu bằng chứng, ghi kết quả | `rules/execution.md` |
| Viết spec tự động từ test case | `rules/authoring.md` |
| Unit test của stack: verdict, viết, chạy | `rules/unit.md` |

Test case đọc theo hợp đồng của `test-case-generator`. Chưa có test case thì gọi skill đó trước.

## Nguyên tắc

| # | Nguyên tắc | Rule |
|---|---|---|
| 1 | **Không tạo test case nếu không có lý do**: không viết spec cho thứ chưa qua cổng verdict; không quyết được thì hỏi user để được approve | `../test-case-generator/rules/necessity.md` |
| 2 | **Một tính năng, một chỗ**: test của một luồng nằm ở một file spec hoặc một folder | `rules/authoring.md`, `rules/unit.md` |
| 3 | **E2E chỉ trên stack local đã qua cổng**: dữ liệu test riêng, side-effect cô lập vào simulator; không môi trường dùng chung, không dữ liệu dev | `rules/round.md` |
| 4 | **Mỗi vòng một dữ liệu mới**: tạo lại dữ liệu test trước mỗi vòng | `rules/round.md` |
| 5 | **Không bằng chứng thì không đạt** | `rules/execution.md` |

## Vòng E2E: tám bước

Skill không hardcode lệnh: đầu vòng đọc lệnh từ mục **Lệnh thường dùng** của `CLAUDE.md`, rồi tài
liệu trong `tools/`, và lập thẻ stack (`rules/round.md` → Hợp đồng stack). `tools/` chưa có gì thì
dừng và báo.

| # | Bước | Làm gì |
|---|---|---|
| 1 | **Chốt code đang chạy** | Stack phải chạy đúng code cần test. Cần đổi nhánh hay commit thì hỏi. |
| 2 | **Định hướng** | `status`: stack đang chạy gì, trên dữ liệu nào. Ở dữ liệu dev mà có app phiên này không bật → hỏi trước bước 3. |
| 3 | **Chuyển sang dữ liệu test** | Chỉ khi stack dùng chung instance với dữ liệu dev: dừng stack trước, rồi `switch`. Lần đầu trên máy, hoặc sau khi đổi compose/env/Dockerfile: `build`. |
| 4 | **Dữ liệu mới** | `reset` rồi `start` hạ tầng. Mỗi vòng, không ngoại lệ. |
| 5 | **Cổng** | `gate`. Bị chặn: sửa đúng dòng lỗi, chạy lại. Chưa đạt thì không worker, không case ghi. |
| 6 | **Worker, app, warm** | Chỉ sau cổng. Warm từng app tới khi trả 2xx-4xx. |
| 7 | **Chạy test** | `rules/execution.md`. Bộ smoke (P0) trước, rồi phần còn lại của phạm vi. |
| 8 | **Báo cáo** | Đủ 7 mục của `rules/round.md` Rule 7; kết thúc bằng link nhấn được; nêu stack đang ở đâu. |

Người dùng chỉ bảo **chạy** thì làm bước 2-8 rồi báo cáo. Chỉ viết spec khi được yêu cầu.

## Tự quyết hay phải hỏi

| Tình huống | AI |
|---|---|
| Người dùng yêu cầu chạy E2E | Tự thao tác stack cho vòng đó: tắt → tạo lại dữ liệu → bật lại |
| Stack bật sẵn trên dữ liệu test do vòng trước để lại | Tự tạo lại dữ liệu, không hỏi |
| Stack ở dữ liệu dev, có app do phiên khác hoặc người khác bật | Hỏi trước khi chuyển, tắt hay build lại |
| Cần đổi nhánh, restart service, đổi compose/env hay build lại vì việc khác | Hỏi |
| Chạy lại để gỡ lỗi của vòng hiện tại | Ở lại dữ liệu của vòng đó |
| Lỗi có sẵn từ trước thay đổi đang test | Báo cáo tách riêng; không sửa |
| Không quyết được một spec hay một unit test có cần thiết hay không | Hỏi user; chỉ viết sau khi được approve |
| Người dùng hỏi một câu | Trả lời trong chat, không sửa file |

## Unit test

`rules/unit.md`. Sáu bước: phạm vi → verdict → định vị → viết → kiểm → báo cáo. Chỉ được yêu cầu
chạy thì làm bước kiểm và báo cáo.

## Cách gọi

```text
/tester e2e <target>              # vòng E2E: dữ liệu mới → cổng → test → báo cáo
/tester e2e <target> <suite|ID>   # hẹp: một suite hoặc một case
/tester e2e <target> smoke        # chỉ bộ P0
/tester unit <target>             # unit test theo rules/unit.md
```

`<target>` là gốc của stack; mặc định là stack trong `sample/`. Nhiều stack thì hỏi chọn.

## Luật bất biến

Dù có đọc `rules/` hay chưa:

- Không chạy E2E trên môi trường dùng chung hay dữ liệu dev.
- Không chạy trên dữ liệu của vòng trước; không bỏ bước tạo lại dữ liệu.
- Không bật worker, không chạy case ghi khi cổng chưa đạt; không chứng minh được cô lập thì chỉ chạy
  case lớp A, B.
- Không chạy lệnh xoá volume hay xoá dữ liệu dev trong vòng.
- Không token, secret hay dữ liệu người dùng thật trong test case, báo cáo, commit.
- Artifact chỉ vào `e2e-results/`; không sửa code sản phẩm trong vòng test.

## Báo cáo

Vòng E2E báo cáo theo `rules/round.md` Rule 7: code đang chạy, dữ liệu test đã tạo lại, kết quả cổng,
số case đạt/rớt/bị chặn/bỏ qua, case không đạt kèm phân loại, vòng để lại gì và stack đang ở đâu.
Bộ spec chạy hai lần thì nêu trạng thái gộp (Đạt 2/2 lần, Đạt 1/2 lần, Chưa đạt, Chưa chạy). Báo cáo là
một file HTML: ghi `round.json` rồi dựng bằng lệnh `report` của stack (`rules/execution.md`). **Luôn
kết thúc bằng link nhấn được** tới `report.html` của vòng, với đường dẫn tuyệt đối viết dạng markdown
link; đường dẫn tương đối trong backtick không nhấn được.

Unit test báo cáo theo `rules/unit.md`: bảng verdict, file thêm hoặc dời, output chạy.
