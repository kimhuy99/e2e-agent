# Execution: chạy test case và thu bằng chứng

**Không bằng chứng thì không đạt.** Một case chỉ được ghi Đạt khi có artifact cho thấy kỳ vọng
quan sát được. Đọc code, suy luận, hay “trông có vẻ đúng” không phải là bằng chứng.

Runbook của vòng (dựng stack, dữ liệu, cổng): `round.md`. Dạng test case:
`../../test-case-generator/rules/format.md`.

## Chuẩn bị

1. Đọc `test-cases/index.md`, chốt phạm vi theo yêu cầu: một suite, một case, bộ smoke (P0), hay tất
   cả. Chưa có test case thì gọi `test-case-generator`; người dùng chỉ muốn xem nhanh một luồng thì
   chạy như case đơn, vẫn theo mọi luật của file này.
2. Lập thẻ stack (`round.md` → Hợp đồng stack).
3. Xét từng case: lớp dữ liệu, tài khoản, điểm quan sát cần đến. Thiếu thứ gì thì case đó **Bị chặn**,
   ghi vào “Thiếu” của index.
4. Sắp thứ tự chạy: P0 trước; case tạo dữ liệu cho case khác chạy trước; một lượt chạy tại một thời
   điểm.

## Ba chế độ chạy

| Chế độ | Dùng khi | Làm |
|---|---|---|
| **Spec có sẵn** | Stack đã có bộ tự động hóa khớp test case | Chạy bằng lệnh của stack, hai lần liên tiếp |
| **Agent điều khiển trình duyệt** | Chưa có spec, hoặc cần kiểm một luồng nhanh | Chạy từng case bằng công cụ trình duyệt có trong phiên |
| **Viết spec** | Người dùng yêu cầu | Theo `authoring.md`, rồi chạy như chế độ đầu |

Công cụ trình duyệt: dùng skill, MCP hay CLI trình duyệt có sẵn; không có thì viết script Playwright
lấy từ dependency của stack. Không có gì chạy được thì báo, không mô tả kết quả giả tưởng.

## Một case: năm nhịp

| Nhịp | Làm | Luật |
|---|---|---|
| 1 Sắp xếp | Tạo dữ liệu, đăng nhập đúng vai trò | Qua API hoặc công cụ seed; tên `[E2E]-<timestamp>`; DB chỉ đọc |
| 2 Thao tác | Đi các bước như người dùng, qua UI | Không gọi API thay cho thao tác đang được test |
| 3 Kiểm | So từng kỳ vọng với thực tế | Mỗi dòng “Kỳ vọng” của case được kiểm, không bỏ dòng nào |
| 4 Chứng minh | Lưu artifact | Xem mục Bằng chứng |
| 5 Dọn | Xoá dữ liệu lớp C; reset simulator đã dùng | Viết cách dọn trước khi chạy case ghi |

Case gãy ở nhịp nào thì ghi dừng ở đó, kèm thực tế thấy được.

## Khi điều khiển trình duyệt

- Tìm phần tử theo role, label hoặc regex trên chữ, không theo ID, SKU hay hàng chép từ dữ liệu.
- Chờ đúng thứ mình assert; không `networkidle`. List không tự refresh sau khi ghi: reload như người
  dùng.
- Chờ form hydrate rồi mới nộp; nộp sớm gửi dữ liệu đi đường GET.
- Nhiều phần tử trùng tên (nút cùng nhãn ở nhiều dòng): scope theo dòng hoặc khu vực.
- Không poll đòi đúng trạng thái trung gian sống rất ngắn; nhận cả trạng thái kế tiếp.
- Dữ liệu tích luỹ qua các lần chạy: assert UI scope theo thứ case vừa tạo (mã đơn, serial).
- Chụp sau khi dialog, popover hay animation xong.
- Chặn request ghi khi chỉ được phép đọc: cho GET đi qua, abort mọi request khác.

## Bằng chứng

Mỗi case tối thiểu có:

- ảnh chụp sau bước quyết định;
- giá trị thực tế của kỳ vọng: text đọc được, phản hồi API, hàng DB, mail, bản ghi journal;
- với case rớt: ảnh và log tại thời điểm fail.

Lưu vào:

```text
<target>/e2e-results/
├── latest/report.html                          # bản mới nhất
└── <YYYY-MM>/<DD>/round-<giờ-bắt-đầu>/
    ├── report.html                             # báo cáo của vòng, dựng từ round.json
    ├── round.json                              # những gì vòng cần báo cáo: phạm vi, cổng, dữ liệu, các lần chạy, phân tích
    ├── gate.txt                                # output của cổng
    ├── run-<nhãn>.json, run-<nhãn>.log         # kết quả và log của từng lần chạy
    └── evidence/<TC-ID>/…                      # artifact theo case
```

Thời điểm lấy theo giờ local lúc bắt đầu vòng. Che token, mật khẩu, cookie, secret trước khi lưu.
`e2e-results/` không commit. Bộ spec có thể dọn artifact trước mỗi lần chạy: xong một lần chạy có case
rớt thì chép ngay kết quả và artifact vào thư mục vòng (lệnh `report` cũng chép artifact vào `evidence/`),
trước khi chạy lần kế tiếp.

## Trạng thái của một case

| Trạng thái | Khi |
|---|---|
| **Đạt** | Mọi kỳ vọng khớp, đủ bằng chứng |
| **Rớt** | Có kỳ vọng không khớp |
| **Bị chặn** | Không chạy được: thiếu tài khoản, simulator, lối vào, hoặc cổng |
| **Bỏ qua** | Người dùng yêu cầu bỏ, hoặc case đã ngưng |

## Chạy lại và chạy hai lần

- **Case rớt:** chạy lại một lần trên dữ liệu của vòng, để tách lỗi ổn định khỏi flake. Không tạo lại
  dữ liệu giữa hai lần. Báo cáo nêu cả hai.
- **Bộ spec:** hai lần liên tiếp trên cùng dữ liệu. Trạng thái gộp: **Đạt 2/2 lần**, **Đạt 1/2 lần**
  (vòng chưa đạt), **Chưa đạt**, **Chưa chạy**.
- **Lỗi của agent** (bấm nhầm, chọn sai phần tử, đợi thiếu) không phải lỗi của sản phẩm: chạy lại
  và ghi chú trong báo cáo.

## Phân loại một case rớt

| Loại | Dấu hiệu | Xử lý |
|---|---|---|
| Lỗi sản phẩm | Lặp lại ổn định, cùng bước | Báo cáo: bước, kỳ vọng, thực tế; không sửa code sản phẩm |
| Lỗi test case | Sản phẩm đúng, kỳ vọng viết sai | Báo cáo; sửa test case qua `test-case-generator` khi được đồng ý |
| Lỗi tooling | Stack, seed, simulator | Theo `round.md` Rule 6; sửa rồi chạy lại từ cổng |
| Flake | Đạt lần này, rớt lần kia, cùng dữ liệu | Chạy ba lần; báo cáo là không ổn định, không tính đạt |

## Đối chứng: chứng minh test bắt được lỗi

Bộ test chỉ có giá trị khi rớt đúng lúc. Chạy đối chứng khi bộ case mới sinh, khi spec mới viết,
hoặc khi người dùng yêu cầu:

- Stack có công tắc bật lỗi cài sẵn (ví dụ một biến env của compose): chạy lại phạm vi với công tắc
  bật. Case chạm tới hành vi bị lỗi phải **rớt**. Bật công tắc là đổi env của stack (sửa file env rồi
  `up`: tools chỉ đọc biến, không có cờ ghi đè), nên hỏi người dùng
  trước (`round.md` Rule 1), trừ khi họ chính là người yêu cầu đối chứng.
- Spec mới, không có công tắc: tạm đổi một kỳ vọng sang giá trị sai, chạy, xác nhận spec rớt, rồi
  trả lại. Spec vẫn đạt thì assertion của nó chưa đủ mạnh.
- Case vẫn đạt khi hành vi bị lỗi: test không bắt được lỗi. Viết lại kỳ vọng cho quan sát được, hoặc
  bổ sung bước, không để nguyên.
- Xong đối chứng thì trả công tắc về mặc định, tạo lại dữ liệu, chạy lại vòng bình thường trước khi
  báo cáo.

## Báo cáo

Báo cáo của vòng là **một file HTML** dựng bằng lệnh `report` của stack (mục **Lệnh thường dùng** của
`CLAUDE.md`): gộp mọi lần chạy, lưu ở `report.html` của thư mục vòng và ở `latest/report.html`. Cuối vòng,
ghi `round.json` vào thư mục vòng rồi chạy lệnh đó; lấy đường dẫn tuyệt đối in ở dòng
`[e2e-html-report] kept:` làm link cuối báo cáo.

Nội dung đủ 7 mục của `round.md` Rule 7, ghi vào `round.json` như sau:

| Mục | Nơi ghi |
|---|---|
| 1. Code đang chạy | `code`; thêm `status` (file JSON của `status`) để tools tự điền stack, nhánh, commit, dữ liệu, variant, dịch vụ, app |
| 2. Dữ liệu test | `data`: `source`, `recreated` |
| 3. Kết quả cổng | `gate`: `passed`; `file` là JSON của cổng, `again` là các lần chạy cổng khác |
| 4. Số case chạy, đạt, rớt, bị chặn, bỏ qua; lỗi có sẵn | tools tính từ `runs`; case không chạy ghi ở `not_run`, lỗi có sẵn ở `preexisting` và `analysis` |
| 5. Case không đạt: bước fail, kỳ vọng, thực tế | `analysis` theo ID: `stopped_at`, `expected`, `actual`, `kind`, `preexisting` |
| 6. Vòng để lại gì; stack đang ở đâu | `residue`, `stack_after` |
| 7. Link nhấn được | tools in đường dẫn tuyệt đối của `report.html` |

`runs` ghi từng lần chạy (`label`) và các lượt chạy bên trong (`parts`): file kết quả của runner, lệnh, log.
Với Playwright, `scenarios` chỉ ra project chứa test case; project khác (cổng, đăng nhập) hiện ở bước chuẩn bị.
Với vòng agent tự điều khiển trình duyệt, `format` là `manual` và agent tự ghi danh sách kết quả từng case.
Tag của case giải nghĩa ở `badges`: tag nào thiếu chú thích thì lệnh cảnh báo. Hợp đồng đầy đủ của
`round.json`: `tools/README.md`, mục Báo cáo HTML.
