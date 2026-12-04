# Phân công: phần nào khó tới đâu, công cụ nào làm, ai kiểm

File này trả lời bốn câu cho mỗi thẻ: khó mức nào, công cụ nào làm, model nào, ai kiểm. Thẻ làm gì và khi nào là xong thì xem [lộ-trình.md](lộ-trình.md). Cách làm một thẻ thì xem [quy-trình.md](quy-trình.md). Câu hỏi còn chờ Đăng chốt nằm ở [bối-cảnh.md](bối-cảnh.md), mục "Chỗ trống Đăng điền".

## 1. Tóm tắt

- **Claude Code làm phần quan trọng:** kế hoạch, hợp đồng dữ liệu (Timeline JSON, trạm, công thức), bộ dựng FFmpeg, đồng bộ tiếng và chữ, lời gọi dịch vụ tốn tiền, prompt LLM, bảo mật, credit và thanh toán.
- **Codex làm phần theo mẫu:** task ngắn đã có test viết sẵn trong kế hoạch.
- **Antigravity kiểm thử** mọi thẻ có code trước khi Đăng merge: chạy smoke, đọc `ffprobe`, xem khung hình cắt từ video; từ Giai đoạn 2 thì kiểm thêm web app trên trình duyệt.
- **Đăng** duyệt kế hoạch, duyệt merge, giữ khóa, nghe giọng đọc, dùng thử ở mốc giai đoạn. Đăng tự làm phần cần nắm chắc khi giải thích dự án (ví dụ thẻ T0.4).

## 2. Vai của từng công cụ

| Công cụ | Vai | Làm | Không làm |
| :--- | :--- | :--- | :--- |
| Claude Code | Người làm phần quan trọng | <ul><li>Viết kế hoạch mỗi giai đoạn và test mẫu</li><li>Mọi việc mức 3</li><li>Soát mọi PR</li><li>Soạn đề giao cho Codex và Antigravity để Đăng dán</li></ul> | Merge khi Đăng chưa đồng ý |
| Codex (bản miễn phí, Codex CLI trên máy) | Người làm theo mẫu | Task mức 1–2 ngắn, có test viết sẵn trong kế hoạch | <ul><li>Sửa hợp đồng Timeline JSON, giao diện trạm, định dạng công thức</li><li>Bộ dựng FFmpeg, đăng nhập, khóa, credit, thanh toán, prompt LLM</li><li>Đổi tên hàm hay kiểu dữ liệu mà task khác đang dùng</li><li>Soát PR</li></ul> |
| Antigravity | Người kiểm thử độc lập | <ul><li>Chạy kịch bản kiểm ở mục 7, chụp hoặc cắt khung hình, ghi báo cáo vào PR</li><li>Từ Giai đoạn 2: kiểm web app ở khung 1280×800 và 390×844, viết test Playwright trong `tests/e2e/`</li></ul> | Sửa code của app, push lên nhánh của thẻ, merge |
| Ứng dụng Gemini (gói Gemini Pro của Đăng) | Người phản biện kế hoạch | Đọc kế hoạch giai đoạn trước khi Đăng duyệt, chỉ ra chỗ thiếu, chỗ dễ hỏng | Đọc code, `.env`, `config.toml` hay khóa; Đăng chỉ dán tài liệu |
| Đăng | Chủ dự án | Duyệt kế hoạch, duyệt merge, tạo tài khoản, đặt khóa, nghe giọng đọc, dùng thử | |

**Vì sao người kiểm không phải người làm:** người viết code thường kiểm đúng những gì mình đã nghĩ tới, nên dễ bỏ sót đúng chỗ mình đã sai. Antigravity chạy bằng model Gemini, khác họ với Claude và Codex, nên ít khi sai giống hai công cụ kia.

## 3. Thang mức khó

| Mức | Dấu hiệu | Ví dụ trong dự án |
| :--- | :--- | :--- |
| 1. Dễ | Làm theo mẫu có sẵn, ít file, sai thì thấy ngay | Dọn link quảng cáo; thêm một mục vào danh sách giọng; thêm từ viết tắt vào file YAML |
| 2. Vừa | Logic mới, nhưng hợp đồng đã chốt và test đã viết sẵn | Đọc số thành chữ; ngắt dòng phụ đề; bọc một nhà cung cấp TTS chuẩn OpenAI; một trạm bọc công cụ dòng lệnh |
| 3. Khó | Thuộc một trong các loại dưới đây. Sai thì lộ dữ liệu, tốn tiền, lệch tiếng và hình, hoặc phải sửa lan ra nhiều nơi | Timeline JSON; bộ dựng FFmpeg; cô lập dữ liệu giữa các shop; credit và VietQR; prompt kịch bản |

Mức 3 gồm:
- việc phải chốt hợp đồng mới: Timeline JSON, giao diện trạm, định dạng công thức YAML, `job_context`, schema database, API công khai;
- việc đụng tới bảo mật: đăng nhập, cô lập workspace, link tải có hạn, gọi FFmpeg hay công cụ dòng lệnh với dữ liệu người dùng, khóa;
- việc đụng tới tiền: credit, thanh toán, dịch vụ trả phí, thuê GPU;
- prompt LLM; đồng bộ tiếng, chữ và hình; tự bật tắt worker GPU.

Mức của một thẻ là mức của phần khó nhất trong thẻ.

## 4. Luật chọn công cụ

Xét từ trên xuống, gặp dòng nào khớp thì dừng:

1. Việc mức 3 → Claude.
2. Việc đụng khóa, lời gọi AI hoặc dịch vụ tốn tiền → Claude, dù mức thấp.
3. Lần đầu làm một kiểu việc (trạm đầu tiên, nhà cung cấp TTS đầu tiên, màn web đầu tiên) → Claude. Những lần sau làm theo mẫu đó → Codex.
4. Việc mức 1–2, có test viết sẵn trong kế hoạch, làm xong trong một phiên ngắn → Codex.
5. Phân vân → Claude, và ghi lý do vào PR.

**Thẻ ghi "Claude → Codex":** Claude làm phần mức 3 trước trên nhánh của thẻ rồi ghi bàn giao (mục 6); Codex làm tiếp phần theo mẫu trên cùng nhánh. Hai công cụ không bao giờ cùng sửa một nhánh một lúc.

**Ai soát code:**
- PR có code của Codex: Claude soát.
- PR chỉ có code của Claude: một trợ lý Claude mới (không phải phiên đã viết code) soát, theo skill `superpowers:requesting-code-review`.
- Dù ai soát, Antigravity vẫn kiểm thử và Đăng vẫn duyệt cuối.

## 5. Bảng phân công Giai đoạn 0

Đăng duyệt cách chia này ngày 05/12/2026: Claude làm phần chính, Codex làm phần phụ theo mẫu, Antigravity kiểm thử song song.

| Thẻ | Mức | Claude (phần chính) | Codex (phần phụ, có test viết sẵn) | Model của Claude · effort | Kiểm |
| :--- | :--- | :--- | :--- | :--- | :--- |
| T0.1 Repo riêng, cắt CI, test baseline | 1 | Toàn bộ (Đăng duyệt tạo repo) | — | Sonnet 5.5 · medium | Đăng tự duyệt |
| T0.2 Walking skeleton | 2 | Script smoke và bộ mẫu (lần đầu) | — | Sonnet 5.5 · high | Antigravity · Medium |
| T0.3 Đổi tên, dọn link | 1 | Soát PR | **Toàn bộ** (hết lượt thì Sonnet 5.5) | — | Antigravity · Low; Đăng tự duyệt |
| T0.4 Bản đồ mã nguồn | 2 | Soát lại | — | Haiku 5.5 tra cứu, Sonnet 5.5 soát | **Đăng** tự lần luồng |
| T0.5 Chuẩn hóa tiếng Việt cho giọng đọc | 3 (đụng đồng bộ tiếng và chữ) | Module đọc số; nối vào `generate_audio`; ghép mốc phụ đề | Thêm từ viết tắt vào `doc_chu.yaml`; chuyển bảng ca của Đăng thành test | Sonnet 5.5 · high; Opus 5.5 · high | Antigravity · High; Đăng nghe |
| T0.6 Ngắt dòng phụ đề | 2 | Hàm ngắt dòng, nối vào `subtitle_shaping` (lần đầu) | Bộ dữ liệu test (30 câu bán hàng, 20 từ ghép) theo khung Claude viết sẵn | Sonnet 5.5 · high | Antigravity · Medium |
| T0.7 Giọng VieNeu-TTS | 2 | Nhà cung cấp `vieneu:` (lần đầu bọc TTS) | Danh sách giọng trong cấu hình mẫu; mục VieNeu trong README | Sonnet 5.5 · high | Antigravity · Medium; Đăng nghe |
| T0.8 Giọng FPT.AI và dự phòng | 2, đụng khóa và dịch vụ trả phí | Toàn bộ | — | Opus 5.5 · medium | Antigravity · Medium (chỉ giả lập) |
| T0.9 Docker Compose, nghiệm thu | 2 | `docker-compose`, smoke nghiệm thu | Mục hướng dẫn chạy Docker trong README | Sonnet 5.5 · medium | Antigravity · High (nghiệm thu cả giai đoạn) |

**Nhịp chạy:** Claude làm thẻ N rồi mở PR. Trong lúc Antigravity kiểm thẻ N, Codex làm phần phụ (ví dụ T0.3 chạy trong lúc Antigravity kiểm T0.2). Claude soát phần của Codex. Đăng duyệt merge. Mỗi lúc chỉ một công cụ viết code (mục 8).

## 6. Một thẻ đi qua ba công cụ thế nào

1. **Kế hoạch.** Claude viết kế hoạch giai đoạn, ghi "Làm: Claude" hoặc "Làm: Codex" ở mỗi task. Đăng duyệt.
2. **Nhánh.** Công cụ làm task đầu tiên của thẻ tạo nhánh `feat/<mã-thẻ>-<tên-ngắn>` từ `main` mới nhất, rồi mở PR nháp.
3. **Phần của Claude** (nếu có): làm từng task theo vòng test đỏ → code → test xanh → commit. Xong thì push và ghi bàn giao vào PR.
4. **Phần của Codex:** `git pull` trước; làm từng task theo vòng test đỏ → code → test xanh → commit; xong thì chạy toàn bộ test và lint, dán kết quả vào PR, rồi push một lần.
5. **Soát code** theo mục 4. Claude tự sửa chỗ nhỏ; chỗ lớn thì ghi yêu cầu để Codex sửa (nếu Codex còn lượt).
6. **CI xanh.**
7. **Kiểm thử.** Claude soạn đề giao, Đăng dán vào Antigravity (Antigravity không tự chạy theo lệnh từ công cụ khác). Có lỗi thì công cụ đã làm phần đó sửa; Antigravity kiểm lại đúng những dòng lỗi.
8. **Merge.** Đăng đọc báo cáo, duyệt rồi merge bằng Squash and merge.
9. **Cập nhật.** Claude cập nhật [lộ-trình.md](lộ-trình.md).

**Mẫu bàn giao** (ghi vào PR mỗi khi đổi công cụ):

```markdown
## Bàn giao: <Claude | Codex> → <Codex | Claude | Antigravity>
- Đã xong: Task <số>, commit <7 ký tự đầu>
- Hợp đồng dùng tiếp: <tên hàm, kiểu dữ liệu, file>
- Việc tiếp: Task <số>
- Lưu ý: <chỗ dễ sai>
```

**Đề giao mẫu cho Codex** (Đăng dán vào Codex CLI):

```text
Làm thẻ <mã> theo <đường dẫn kế hoạch>, Task <số>.
Đọc AGENTS.md và docs/xvai/phân-công.md mục 2, 4, 6 trước.
Làm trên nhánh <tên nhánh>, chạy git pull trước khi bắt đầu.
Chỉ sửa các file ghi trong mục Files của từng task; cần sửa file khác thì dừng lại và báo.
Mỗi task: viết test, chạy thấy đỏ, viết code, chạy thấy xanh, rồi commit.
Xong thì chạy uv run pytest -q test và uv run ruff check app cli.py main.py webui test, dán kết quả vào PR, push một lần. Không merge.
```

## 7. Antigravity kiểm thử thế nào

Luật riêng cho Antigravity nằm ở `.agents/rules/kiem-thu.md`, Antigravity tự nạp.

**Kịch bản** gồm:
- từng dòng "Xong khi" của thẻ trong kế hoạch giai đoạn;
- mục "chỗ cần soát kỹ" của kế hoạch;
- với video ra: chạy smoke, đọc `ffprobe` (độ phân giải, fps, luồng âm thanh, thời lượng), cắt khung hình ở vài mốc thời gian bằng `ffmpeg -ss <giây> -i <video> -frames:v 1 <ảnh>` vào thư mục tạm ngoài repo, rồi xem: dấu tiếng Việt đủ và sắc, chữ không tràn khung 1080×1920, phụ đề nằm trong vùng an toàn;
- từ Giai đoạn 2: thử web app ở khung 1280×800 và 390×844.

Antigravity không tự thêm hay bỏ dòng nào; thấy kịch bản thiếu thì ghi vào báo cáo. Antigravity không nghe được âm thanh: dòng nào cần nghe thì ghi "Chưa kiểm được, cần Đăng nghe".

**Chạy ở đâu:** dùng API và Docker đang chạy sẵn trên máy (Đăng hoặc công cụ vừa làm đã bật). Antigravity không tự bật, tắt hay xóa container, không xóa `storage/`.

**Khóa:** không nhập khóa thật. Thẻ cần dịch vụ trả phí thì dùng chế độ giả lập, hoặc ghi "Chưa kiểm được".

**Model:** chọn model Gemini trong Antigravity, không chọn Claude, để việc kiểm độc lập với người làm. Gói Free dùng Gemini 4 Hydrogen; mức suy nghĩ theo mục 9.

**Mẫu báo cáo** (ghi bằng `gh pr comment <số PR> --body-file <file>`):

```markdown
## Kiểm thử: <mã thẻ>
- Commit đã kiểm: <7 ký tự đầu>
- Chạy ở: máy của Đăng (API http://127.0.0.1:8080). Model: <tên>

| # | Kịch bản | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | <dòng trong "Xong khi"> | Đạt / Không đạt / Chưa kiểm được | <ảnh khung hình, lệnh đã chạy> |

- Lỗi: <các bước làm lại được; thấy gì; lẽ ra phải thấy gì>
- Chưa kiểm được: <dòng nào, vì sao>
```

**Đề giao mẫu cho Antigravity** (Đăng dán vào Antigravity):

```text
Kiểm thử thẻ <mã> ở PR #<số>, commit <7 ký tự đầu>.
Đọc AGENTS.md, docs/xvai/phân-công.md mục 7, và thẻ <mã> trong <đường dẫn kế hoạch>.
API đang chạy ở http://127.0.0.1:8080. Lệnh smoke: <lệnh>.
Không sửa code, không bật tắt container. Ghi báo cáo theo mẫu ở mục 7 vào PR.
```

## 8. Giới hạn của máy và hạn mức

- **Mỗi lúc tối đa 2 công cụ trên máy:** một công cụ đang code và Antigravity đang kiểm thử. Không để Claude và Codex cùng code một lúc, vì máy chỉ có 14 GB RAM.
- **Không chạy song song với studyroom:** Docker của Xưởng (API, Redis, VieNeu chạy CPU) cộng Supabase của studyroom dễ làm đầy RAM. Làm dự án nào thì tắt Docker của dự án kia.
- **Không có GPU:** việc cần GPU (NVENC, Whisper lớn, tách nền, lip-sync) thử trên máy thuê, hỏi Đăng trước vì tốn tiền.
- **Đổi công cụ:** công cụ trước commit và push xong; công cụ sau chạy `git pull` rồi mới làm.
- **Phút CI:** repo riêng tư dùng hạn mức phút miễn phí của GitHub. Chỉ push khi test đã xanh trên máy, gộp nhiều sửa nhỏ vào một lần push.
- **Hết lượt:**
  - Codex hết lượt giữa chừng: Claude làm tiếp task còn lại (Sonnet 5.5), ghi lý do vào PR.
  - Antigravity hết lượt: Claude tự kiểm theo mục 7 và ghi rõ "không độc lập" trong báo cáo; Đăng tự xem video. Thẻ mức 3 thì chờ hạn mức làm mới.

## 9. Chọn model

**Đề xuất ngày 05/12/2026, chờ Đăng chốt** ([bối-cảnh.md](bối-cảnh.md), "Chỗ trống Đăng điền", dòng 9). Nguyên tắc: dùng model rẻ nhất mà vẫn đủ chất lượng, tính theo cả việc làm xong chứ không theo từng lượt gọi (*model routing*).

### Model của từng công cụ

| Công cụ | Gói | Model dùng được |
| :--- | :--- | :--- |
| Claude Code | gói của Đăng | Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5 |
| Ứng dụng Gemini | Gemini Pro | Model mạnh nhất của gói |
| Antigravity | Free | Gemini 4 Hydrogen (mức Low, Medium, High, Extra), hạn mức làm mới mỗi tuần |
| Codex | Bản miễn phí | Mặc định của Codex CLI |

Đổi model trong Claude Code: gõ `/model` (chọn cả effort ở đó). Subagent có sẵn trên máy: `tra-cuu` và `viec-vat` (Haiku), `lam-theo-mau` và `soat-code` (Sonnet).

### Luật chọn

1. Việc mức 3, hoặc đụng khóa, tiền, prompt LLM: Claude **ít nhất Opus 5.5**.
2. Fable 5.2 chỉ dùng để **viết kế hoạch** ở chỗ khó nhất: Giai đoạn 1 (kiến trúc trạm, Timeline JSON, bộ dựng) và phần M12 của Giai đoạn 2 (thanh toán, cô lập dữ liệu). Code vẫn do Opus 5.5 viết.
3. Việc mức 1–2 Claude nhận về: Sonnet 5.5.
4. Tìm file, đọc tài liệu, cập nhật [lộ-trình.md](lộ-trình.md), sửa lint: Haiku 5.5 (subagent `tra-cuu`, `viec-vat`).
5. Trong Antigravity không chọn model Claude, để kiểm thử độc lập.
6. Ứng dụng Gemini phản biện mọi kế hoạch giai đoạn trước khi Đăng duyệt.

### Mức suy nghĩ của Antigravity

| Loại việc kiểm | Mức |
| :--- | :--- |
| Cô lập dữ liệu giữa shop, thanh toán, credit | Extra |
| Đồng bộ tiếng và chữ, bộ dựng, nghiệm thu giai đoạn | High |
| Trạm bọc công cụ, logic đã có test | Medium |
| Kiểm lại vài dòng lỗi sau khi sửa | Low |

### Theo giai đoạn

| Giai đoạn | Claude viết kế hoạch | Claude viết code | Antigravity kiểm |
| :--- | :--- | :--- | :--- |
| 0 Dọn nền | Opus 5.5 · high (đã viết) | Theo bảng ở mục 5 | Medium; T0.5, T0.9: High |
| 1 Trạm và bộ dựng | Fable 5.2 · high | Opus 5.5 · high cho khung trạm, Timeline JSON, bộ dựng; Sonnet 5.5 cho trạm bọc công cụ có test sẵn | High |
| 2 Web app, MVP | Opus 5.5 · xhigh; Fable 5.2 cho M12 | Opus 5.5 · high cho đăng nhập, cô lập, credit, VietQR; Sonnet 5.5 cho giao diện theo mẫu | Extra cho M12; High còn lại |
| 3 AI nâng cao | Opus 5.5 · high | Opus 5.5 cho worker GPU, chi phí; Sonnet 5.5 cho trạm bọc model có test | High |

Soát PR: Opus 5.5 · high nếu PR có phần mức 3, còn lại Sonnet 5.5 (subagent `soat-code`).

Danh sách model đổi thường xuyên; kiểm lại khi mở mỗi giai đoạn.
