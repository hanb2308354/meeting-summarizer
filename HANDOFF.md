# HANDOFF: tài liệu bàn giao tự đủ

Mục đích: một AI hoặc người chưa biết gì về dự án đọc file này là hiểu được dự án, trạng thái THẬT (kể cả những gì chưa được chứng minh) và biết cách làm tiếp.
Bản này phản ánh trạng thái sau commit nhóm E1 trên nhánh `nlp`; việc đang dở nằm ở mục 7. Xem `git log` để biết ngày.
Thứ tự đọc: file này → `AGENTS.md` (luật cho AI sửa code, Cline đọc mỗi phiên) → `README.md` (cài đặt, thuật ngữ; có thể lệch với nhánh `nlp`, xem mục 2).
Chỗ nào ghi "chưa xác nhận" hoặc "chưa đọc" thì đừng coi là sự thật, hãy kiểm tra bằng `git ls-files`, đọc code, hoặc hỏi chủ dự án (mục 13).

## 0. Việc đầu tiên khi nhận dự án

1. `git branch --show-current` (phải là `nlp`), `git status`, `git log --oneline -15`, `git ls-files`.
2. Chạy từ thư mục gốc repo và đối chiếu với số ở mục 6:

```
python src/nlp/kiem_thu.py
python src/nlp/kiem_cau.py
python src/nlp/do_chat_luong.py
git checkout -- outputs/
```

3. Môi trường của nhóm: Windows, PowerShell, Python 3.11 trong `venv` (thư mục `.venv` 3.14 không dùng, định xóa). Xem `requirements.txt`.

## 1. Dự án trong 10 dòng

- Hệ thống tóm tắt cuộc họp tiếng Việt, hoàn toàn rule-based: không API, không LLM, và không đề xuất FastAPI hay đổi cấu trúc thư mục.
- Luồng: ghi âm → ASR (faster-whisper) → transcript JSON → tiền xử lý → NLP (TextRank + regex).
- Đầu ra mỗi cuộc họp: nội dung chính (tóm tắt trích rút), quyết định, bảng việc cần làm (việc, người phụ trách, hạn chót), cuộc họp tiếp theo. Mục trống in "Không có". Ghi ra `outputs/<tên>.json` và `.md`.
- Chia 2 phần lớn. Phần 1: audio → transcript (Hân làm). Phần 2: transcript → tiền xử lý → NLP → tóm tắt (người phụ trách NLP, nhánh `nlp`).
- Ý tưởng chính của đợt hiện tại: sửa hết lỗi trong các transcript mẫu trước, rồi dựng tập kiểm thử độc lập.
- Điểm mạnh: nhiều kiểm thử, có vết xử lý `vet.py` để truy ngược vì sao một câu bị loại hay giữ.
- Điểm yếu cần biết ngay: luật được chỉnh theo chính tập mẫu nên số 1.00 không nói lên khả năng tổng quát; ASR chưa đo trên ghi âm thật; tóm tắt chưa có thước đo; chỉ kiểm tra trên họp có việc hoặc quyết định.

## 2. Hai dòng mã nguồn: ĐỌC KỸ, dễ nhầm

Cây file thật của nhánh `nlp` (từ `git ls-files`):

- `src/asr/`: `chuyen_giong_noi.py`, `thu_faster_whisper.py`.
- `src/nlp/`: `chay_nlp.py`, `trich_xuat.py`, `trich_viec.py`, `trich_quyet_dinh.py`, `trich_lich_hop.py`, `tom_tat.py`, `nhan_dien_ten.py`, `nhan_dien_han.py`, `tu_dien.py`, `vet.py`, `tien_xu_ly.py`, `doc_transcript.py`, `bat_bien.py`, `dap_an.py`, `kiem_thu.py`, `kiem_cau.py`, `do_chat_luong.py`.
- `data/`: `transcripts/` (9 file), `nhan_dap_an.json`, `nhan_giu_rieng/` (2 file), `audio/` (chỉ `.gitkeep`).
- `outputs/` (kết quả 4 file), `outputs_chuan_manhinh/` (8 file `.txt`, mục đích chưa xác nhận), `requirements.txt`, `README.md`, `AGENTS.md`, `HANDOFF.md`.
  Nhánh `nlp` KHÔNG có: `src/tien_xu_ly/`, `data/processed/`, `src/asr/danh_gia_wer.py`, `src/asr/kiem_thu_asr.py`, `data/dap_an/`, `kiem_thu_tien_xu_ly.py`.

Lúc bắt đầu đợt sửa, một bản zip của dự án (chụp ngày 10/10) có đủ các thứ trên và có `doc_van_ban_sach.py`, hàm `chay_loi_sach`, nhưng không có `src/nlp/tien_xu_ly.py`. Nhiều khả năng đó là nhánh/trạng thái khác của Hân hoặc `main` (chưa xác nhận). Hệ quả:

- Các mô tả về phần 1 (mục 3) và về tiền xử lý đầy đủ dựa trên bản chụp đó, chưa đối chiếu với nhánh `nlp`.
- Trên nhánh `nlp`, tiền xử lý là `src/nlp/tien_xu_ly.py` (khoảng 2,8 KB, CHƯA ĐỌC) và đọc thẳng `data/transcripts/`, không có `data/processed/`.
- Nhánh `nlp` chưa tích hợp phần tách `src/tien_xu_ly` của Hân: khi hợp nhất vào `main` nên chờ xung đột import và đường dẫn (chưa xác minh), cần so sánh bằng `git diff --stat`.
- Số liệu kiểm thử NLP ở hai nơi khớp nhau (cùng 4/4, cùng 1.00), nên logic trích việc giống nhau.

## 3. Phần 1 và hợp đồng định dạng transcript

Định dạng đã thống nhất với Hân, KHÔNG được đổi. Mỗi file `data/transcripts/<tên>.json` là danh sách các mục:
`{"speaker": "SPEAKER_00", "start": <giây>, "end": <giây>, "text": "..."}`
Theo bản chụp 10/10 của `chuyen_giong_noi.py` (chưa đối chiếu với nhánh `nlp`):

- `speaker` luôn là `SPEAKER_00` (chưa tách người nói). `text` là chữ Whisper nghe được, giữ dấu câu và chữ hoa.
- Mỗi mục là một câu: cắt sau `.` `?` `!` (trừ chữ viết tắt như "TP.", và "..." khi chữ sau viết thường), khi ngừng ≥ 5 giây (hoặc ≥ 2 giây nếu câu dài ≥ 3 giây), và khi câu > 20 giây (cắt ở dấu phẩy gần giữa nhất, không có thì cắt giữa câu). Không ghi file rỗng.
- Có tiền xử lý âm thanh (lọc tiếng ù dưới khoảng 90 Hz, chuẩn hóa âm lượng, giảm tạp âm tùy chọn tắt mặc định), VAD, bộ lọc câu bịa và lặp.
- KHÔNG lưu: điểm tin cậy từng từ, các câu bị lọc, cảnh báo chất lượng ghi âm.
- Tiền xử lý đầy đủ ở bản chụp (chưa đọc bản trên `nlp`): chuẩn hóa dấu, sửa chữ nghe nhầm bằng khoảng 60 luật (chỉ lỗi đã gặp), bỏ từ đệm, tách từ PyVi, gắn cờ `xa_giao`. Nó không bù được nội dung bị sót.

## 4. Phần 2: bản đồ NLP

- Điểm vào: `chay_nlp.py`. Có thể chạy `python src/nlp/trich_xuat.py data/transcripts/<tên>.json --vet` để xem vết (đã dùng được). Cách gọi `chay_nlp.py` trên nhánh này: xem đầu file.
- `trich_viec.py` (khoảng 800 dòng): trích việc và hạn. Hàm `lay_viec` dài khoảng 240 dòng là trung tâm, nhiều nhánh phụ thuộc thứ tự, dễ vỡ. Phần khai báo hằng/regex chỉ khoảng 76 dòng, còn lại là logic. Tên mã vết hay gặp: `GAN_CHU_VIEC`, `TAO_VIEC`, `NOI_VIEC_TIEP_NOI`, `GAN_HAN_NGUOC`, `LOAI_KHONG_CHU_VIEC`, `LOAI_LIET_KE_NGUOI`, `BO_TIEN_TO_CHO_DOI` (nhóm E1).
- Khác: `trich_quyet_dinh.py`, `trich_lich_hop.py`, `tom_tat.py` (TextRank, nhận danh sách quyết định để không trùng), `nhan_dien_ten.py`, `nhan_dien_han.py`, `tu_dien.py`, `vet.py` (`bat_vet`, `ghi_vet`, `lay_vet`).
- Kiểm thử: `kiem_thu.py` (4 file mặc định), `kiem_cau.py` (ca mức câu, `DANH_SACH_CA`, cờ `dang_loi_da_biet`), `do_chat_luong.py` (độ chính xác so với đáp án).
- Chưa đọc: `bat_bien.py`, `dap_an.py`, `doc_transcript.py`, `tien_xu_ly.py`.

## 5. Dữ liệu và nguồn gốc

- 9 transcript trong `data/transcripts/`: `thu_nghiem`, `thu_nghiem1`, `thu_nghiem2` (có dấu hiệu nhận dạng thật, ví dụ "Spring" thay "Sprint"), `thu_nghiem3`, `thu_nghiem4`, `thu_nghiem5`, `phat_trien`, `giu_rieng_01`, `giu_rieng_02`. File nào ra từ ghi âm thật chưa xác nhận; `giu_rieng_*` là bản tự soạn (tên giả). Audio không nằm trong repo.
- Đáp án: `data/nhan_dap_an.json` (7 file đầu), `data/nhan_giu_rieng/` (2 file `giu_rieng_*`). Đáp án gồm việc bắt buộc, việc tùy chọn, việc cấm, quyết định, lịch họp.
- **Tập phát triển** = 7 file đầu (luật đã được chỉnh theo). **Tập 2** = `giu_rieng_01`, `giu_rieng_02`: từng được giữ riêng nhưng đã bị dùng để tìm nhóm lỗi và sửa luật, nên KHÔNG còn độc lập. Hiện chưa có tập kiểm thử độc lập.
- Hình dạng đầu vào: `giu_rieng_01/02` và `thu_nghiem5` có đoạn chứa nhiều câu. Hàm tách câu thật của phần 1 (bản chụp) sẽ chẻ chúng thành 73, 116 và 12 mục. Nghĩa là đầu vào mẫu không giống đầu ra thật của phần 1.

## 6. Cách đọc chỉ số và số mốc

- ĐÚNG: việc bắt buộc đúng người, từ khóa và hạn. SAI_HẠN: đúng việc, hạn sai hoặc thiếu. HẠN_BỊ_THAY: hạn đổi giữa chừng nhưng giữ hạn cũ. THIẾU: việc bắt buộc không được trích. CẤM: sinh việc trong danh sách cấm. TRÙNG: việc lặp. GIẢ: việc sinh ra không khớp việc bắt buộc, tùy chọn hay cấm trong đáp án (việc thật mà đáp án chưa ghi vẫn bị tính GIẢ).
- Rck là recall không tính đúng sai hạn (suy ra từ số liệu: (ĐÚNG + SAI_HẠN + HẠN_BỊ_THAY) chia số việc bắt buộc; xác nhận trong `do_chat_luong.py`). QĐ x/y: quyết định đúng; "thừa" là quyết định giả. Lịch x/y: cuộc họp tiếp theo đúng.
- **Số mốc (không được tụt), sau commit nhóm E1:**
  - `kiem_thu.py`: 4/4 file OK.
  - `kiem_cau.py`: 25/27 ca đạt; ca 19 và ca 26 là lỗi đã biết.
  - `do_chat_luong.py`: tập phát triển P=1.00, R=1.00 (ĐÚNG=29); tập 2 P=0.67, R=0.67 (ĐÚNG=8, THIẾU=4, GIẢ=4; `giu_rieng_01` P=1.00 R=0.80; `giu_rieng_02` P=0.50 R=0.57).
- **Tiến độ các nhóm sửa lỗi:**

| Nhóm | Nội dung                                                          | Trạng thái                      |
| ---- | ----------------------------------------------------------------- | ------------------------------- |
| D    | hạn đổi giữa chừng (lấy hạn nêu sau cùng)                         | xong                            |
| G    | một hạn nói một lần cho nhiều việc khác người trong cùng một câu  | xong                            |
| C    | hạn đứng trước việc ("Hạn X là Y" rồi mới giao việc)              | xong                            |
| E1   | "đợi/chờ <Tên> làm xong rồi…" không giao việc cho người được chờ  | xong (còn lỗi ca 26, xem mục 7) |
| E2   | "gửi mọi người" và "tự anh/mình"                                  | chưa                            |
| E3   | đối tượng chỉ là từ trỏ ("phần này")                              | chưa                            |
| H    | nội dung việc cụt hoặc dính hai câu; tách mệnh đề                 | chưa                            |
| A+B  | ngôi "em" khi người nói xưng "anh/chị"; "Tên, phần X giao cho em" | chưa                            |
| F    | tên ba chữ; "Đợi"+tên bị ghép; cắt tên hai chữ                    | chưa                            |

Thứ tự dự kiến: E2 → E3 → H → A+B → F (H trước A+B vì sửa tách mệnh đề có thể giảm một phần GIẢ, A+B rủi ro cao nhất).

- **Lỗi còn lại (đo bởi `do_chat_luong.py`):** THIẾU (4): `giu_rieng_01` Đặng Mỹ Duyên ("trích dẫn", thứ Năm); `giu_rieng_02` Mỹ Linh ("tem giá khuyến mại", thứ Tư), Tín ("phiếu nhận hàng", thứ Năm), Người chủ trì ("biên lợi nhuận tuần", thứ Năm). GIẢ (4, đều ở `giu_rieng_02`): "phần này giúp anh"; "bản mới vào thứ Tư… riêng mốc này động"; "làm mẫu ngắn"; "gửi mọi người trước thứ Năm., đối chiếu…". Quyết định và lịch họp: không có lỗi trên cả 9 file.

## 7. Việc đang dở

Không có việc dở: E1 đã commit (xem `git log`). Nhóm kế tiếp: E2 (mục 8).
E1 cắt tiền tố chờ-đợi trong `lay_viec` bằng hằng `MAU_TIEN_TO_CHO_DOI`, áp lên `clause_goc` trước `loc_cau_khong_giao_viec` và `lay_ten_nguoi_phan_anh` (không đổi chỗ gán chủ sang `clause`), ghi vết `BO_TIEN_TO_CHO_DOI`. Regex cắt đúng đoạn khớp: chủ ngữ (mình/tôi/em/anh/chị/bạn) sát trước "đợi/chờ", khoảng 1 đến 6 từ, "xong" đứng ngay trước rồi/thì/mới; giữ phần từ rồi/thì/mới trở đi. Thêm 8 dòng ở `trich_viec.py`, 25 dòng ca kiểm thử (ca 24 đến 27).
Lỗi E1 để lại, chưa xếp nhóm (ca 26 trong `kiem_cau.py`, `dang_loi_da_biet=True`): "Đợi Khang gửi xong thì Vân kiểm tra số liệu" không ra việc của Vân, vì sau khi cắt mệnh đề còn lại bắt đầu bằng "thì <Tên> …", tên không đứng đầu nên bị `LOAI_KHONG_CHU_VIEC`. Xem vết bằng `vet.py` rồi quyết định xếp vào H hay F.

## 8. Kế hoạch các nhóm còn lại

- **E2:** (c) "gửi mọi người …": "mọi người" là người nhận, không phải người phụ trách; (d) "tự anh/tự chị/tự mình/tự tôi + động từ" là Người chủ trì tự nhận. KHÔNG nhận "tự em/tớ" (người nói xưng anh thì "em" là người nghe, thuộc nhóm A+B). Câu thật: "Anh muốn xem biên lợi nhuận tuần, tự anh tổng hợp… và gửi mọi người trước thứ Năm." Từ khóa "biên lợi nhuận tuần" nằm ở mệnh đề đầu, nên THIẾU có thể vẫn không khớp từ khóa: báo lại, đừng chỉnh luật theo từ khóa. Mục tiêu: việc giả "gửi mọi người trước thứ Năm…" biến mất (GIẢ 4→3).
- **E3:** câu giao việc mà đối tượng chỉ là từ trỏ ("phần này/việc này/cái này", không có danh từ nội dung) thì không tạo việc riêng. Chỉ loại, không gộp, không đụng `han_cho` (nhóm C). Việc thật cùng người đã được sinh ở câu sau.
- **H:** gốc: `lay_viec` tách mệnh đề chỉ theo dấu phẩy nên dấu kết câu lọt vào giữa mệnh đề và hai câu khác chủ bị gộp thành một việc. Ca đỏ có sẵn: ca 19 ("Anh Khoa viết dàn ý. Chị Dung gửi sơ đồ, hạn là thứ 5." trong một đoạn, hiện ra một việc "viết dàn ý. gửi sơ đồ"); bỏ cờ lỗi đã biết khi sửa xong. Các lỗi câu chữ khác bộ đo không thấy: việc cụt hoặc ghép sai (`thu_nghiem3` Nam "…module người dùng và cả phần"; `thu_nghiem2` Hạnh "…Facebook và TikTok bên phòng"; `phat_trien` Mai "cập nhật mục phụ lục với viết danh mục"; `thu_nghiem1` "các API thêm sách, sửa sách với xóa sách" thiếu động từ; `giu_rieng_01` Thư dính hai câu), mất chữ "chốt" ở đầu mô tả (ca 27), và hạn cũ còn sót trong mô tả ("gửi lịch ca tuần tới vào thứ Sáu" nhưng cột hạn thứ Năm; nghi `lam_sach_mo_ta` chỉ cắt cụm hạn trùng hạn hiện tại). Các mục này lấy từ bản chụp 10/10, cần xác minh lại trên nhánh `nlp`. Rủi ro hồi quy cao, chạy lại toàn bộ kiểm thử.
- **A+B:** khi người nói đã xưng "anh/chị" trong cuộc họp, "em" là người nghe, tức người vừa được gọi tên gần nhất, không phải Người chủ trì; câu "<Tên>, phần X giao cho em/anh giao em <động từ>" lấy tên đầu câu làm chủ, X làm từ khóa. Chỉ áp dụng khi người nói đã xưng anh/chị (tránh tụt tập phát triển). Phải đo trước và sau khi có nhóm H. Là nhóm rủi ro cao nhất. Nhắm tới: 2 THIẾU (Mỹ Linh, Tín) và 2 GIẢ ("bản mới vào thứ Tư…", "làm mẫu ngắn").
- **F:** nhận tên ba chữ đầu câu ("Đặng Mỹ Duyên, bạn rà lại…"), sửa lỗi cắt tên hai chữ trong nội dung việc ("Mỹ xem cách…" thay vì bỏ tên), và "Đợi"+tên đầu câu bị ghép thành tên hai chữ. Ca 26 (E1) không còn lỗi ghép này; xem vết ca 26 trước khi quyết định nó thuộc F hay H.
- **Sau khi hết lỗi:** (1) tạo tập kiểm thử độc lập (3 đến 5 cuộc họp, ưu tiên transcript từ ghi âm thật, gán nhãn tay, đa dạng động từ giao việc), đo MỘT lần và ghi cả số xấu, không dùng để sửa luật; (2) chạy `chay_nlp.py` cho cả 9 file và commit `outputs/`; (3) cập nhật README (điền "Tiến độ", ghi hạn chế, không sửa số liệu cho đẹp); (4) hợp nhất nhánh.

## 9. Quy trình làm việc với AI sửa code (Cline) và bài học đã trả giá

- Một nhóm lỗi mỗi phiên. Cline đọc `AGENTS.md`; kế hoạch (file, hàm, số dòng) phải được duyệt trước khi viết; tối đa 2 lần sửa; không tự commit; dán nguyên kết quả kiểm thử (đã thấy Cline gõ lại làm sai số, nên tự kiểm tra số học: ĐÚNG + SAI_HẠN + HẠN_BỊ_THAY + THIẾU = số việc bắt buộc).
- Ca kiểm thử trước, ca dương phải đỏ đúng lý do, ca âm bảo vệ phải đạt. Ca phải mô phỏng đúng cấu trúc câu thật, nếu không nó đạt mà lỗi thật còn nguyên (bài học nhóm D).
- Câu dạng "Tên, em đối chiếu…" chỉ nhận chủ việc khi tên đã được biết trước đó, nên ca kiểm thử cần một đoạn mở đầu giới thiệu tên không sinh việc (ví dụ "Chào chị Quyên, chào cả nhà.") (bài học nhóm C).
- Xác nhận điểm sửa bằng `vet.py` trước khi viết; giả định sai thì dừng. So khớp nội dung nên chạy khi mô tả việc đã đầy đủ (sau `NOI_VIEC_TIEP_NOI`), không phải ngay lúc tạo việc.
- Không sửa ca kiểm thử cho vừa với code; nếu đổi thì ghi lỗi lộ ra vào nơi khác (ví dụ ca 27, ca 26).
- Báo cáo của Cline phải có kết quả `kiem_cau.py` chạy TRƯỚC khi sửa và `git diff` của file đã sửa; thiếu thì yêu cầu bổ sung trước khi duyệt (bài học E1). Kiểm cả nhãn ca (ca dương không được gọi là ca âm) và ghi chú `dang_loi_da_biet` có đúng nguyên nhân quan sát được không.
- Hạn đứng trước và hạn đứng sau có thể nằm ở hai mục khác nhau (phần 1 cắt câu theo dấu chấm); hạn chờ sống tối đa 2 đoạn.
- Số dòng ước lượng thường lệch (nhóm C ước 11 đến 14, thực tế khoảng 25): yêu cầu báo lại khi vượt.
- `kiem_thu.py` ghi đè `outputs/`, nên `git checkout -- outputs/` sau khi chạy. Khi chờ duyệt, Cline hay tìm kiếm lặp tốn quota: dặn "không tìm kiếm hay đọc thêm".
- Người xem kế hoạch nên hỏi 6 điều: ca có đúng cấu trúc thật và có ngữ cảnh tên? ca dương đỏ đúng lý do, ca âm đạt? điểm sửa đã xác minh bằng vết? ngưỡng khớp đủ chặt (tránh "một từ trùng là đủ")? phạm vi và số dòng hợp lý? kết quả có dán nguyên và số học có khớp?
- Không chia nhỏ file lúc này (không đáng): AI đã đọc theo đoạn; vấn đề là hàm `lay_viec` quá dài. Dọn code (tách `lay_viec`) để sau cùng, không đổi hành vi, chứng minh bằng kết quả kiểm thử giống hệt. Khi dọn, nhớ khối cắt chờ-đợi (E1) có dòng `clause = clause_goc` thừa (dòng ngay sau đã gán lại `clause`), không ảnh hưởng hành vi.

## 10. Những gì CHƯA được chứng minh

- **Tổng quát hóa:** số 1.00 (tập phát triển) và số ở tập 2 đều từ luật đã chỉnh theo mẫu. Chỉ có giá trị thật khi đo trên tập mới.
- **ASR trên ghi âm thật:** README (bản chụp) ghi chưa có WER trên bản ghi thật; chỉ `thu_nghiem` có văn bản gốc, WER 2,0% trên 102 từ (quá nhỏ để kết luận). Tiền xử lý âm thanh mới thử trên âm thanh tổng hợp; model được chọn từ một file ghi âm. Hiệu quả lọc ồn trên ghi âm thật chưa biết. Phần 1 chưa xử lý nhiều người nói chồng, vang phòng, hay nhiều người dùng chung một mic.
- **Hình dạng đầu vào:** khi chẻ `giu_rieng_*` đúng như hàm tách câu của phần 1 rồi chạy lại (thử trên bản chụp trước các nhóm D, G, C) thì `giu_rieng_01` xuống P=0.60 R=0.60 và `giu_rieng_02` P=0.18 R=0.29. Điểm yếu thật là gắn hạn khi hạn và việc nằm ở các mục khác nhau.
- **Độ nhạy với nhiễu** (thí nghiệm làm hỏng 7 transcript tập phát triển, mô hình thô, bản chụp trước nhóm D, G, C; nền 1.00 đã được chỉnh luật nên số tụt có phần do luật mong manh): nghe sai 5% từ → P/R ≈ 0.63/0.65; 10% → ≈ 0.41; 20% → ≈ 0.18; tên người sai 50% lần nhắc → 0.65/0.71; từ chỉ hạn sai 50% → 0.34/0.37 (vẫn tìm ra việc nhưng sai hạn); mất 20% câu → R 0.75, P vẫn ≥ 0.90; gộp mỗi 2 câu thành 1 → 0.64/0.55 và quyết định tụt từ 1.00 xuống 0.22. Hệ thống không báo lỗi, chỉ cho kết quả sai một cách tự tin.
- **Tóm tắt (TextRank):** chưa có thước đo nào.
- **Loại họp khác:** mọi transcript mẫu đều là họp có việc hoặc quyết định. Thăm dò nhỏ trên 3 đoạn tự viết: họp báo cáo thuần và họp thông báo quy định ra đúng; họp brainstorm sinh 3 việc giả vì cụm gợi ý như "có thể", "cũng được", "lo là" bị coi là giao việc. Chưa đo trên dữ liệu thật.
- **Động từ ngoài từ điển:** ví dụ "soạn", "vẽ" không có trong `tu_dien.py` của bản chụp; có trường hợp làm mất việc. Chưa thống kê.
- **Python:** README (bản chụp) ghi 3.12 và 3.13 lỗi thư viện, nhưng phần NLP chạy được trên 3.12 ở một môi trường thử khác; ASR chưa thử.

## 11. Hạn chế đã biết của các luật

- Hạn nói một lần chỉ lan sang việc người khác khi cùng đoạn và đoạn không có dấu kết câu ở bất kỳ đâu (an toàn, có thể bỏ sót).
- Hạn đứng trước chỉ gắn khi cụm hạn nằm cuối mệnh đề "Hạn X là Y"; sau hạn còn chữ khác thì bị bỏ sót.
- Câu "Hạn X là Y" đứng sau một việc chưa có hạn vẫn có thể bị gắn ngược cho việc đó dù nội dung không khớp (chưa gặp trong dữ liệu).
- Hai câu độc lập trong một đoạn có thể bị gộp thành một việc (ca 19, nhóm H).
- Luật quyết định có từ khóa phụ riêng của một cuộc họp mẫu ("kpi", "miễn phí vận chuyển"): nguy cơ chỉnh theo mẫu.
- Tiền xử lý không bù được nội dung bị sót.
- "Đợi X xong thì Y làm Z" chưa ra việc của Y (ca 26, sau khi cắt tiền tố mệnh đề còn lại bắt đầu bằng "thì <Tên> …").
- Tiền tố chờ-đợi: đại từ chủ ngữ (anh/em/chị…) không có ranh giới từ đứng trước, nên tên kết thúc bằng các chữ đó đứng ngay trước "đợi/chờ" có thể bị cắt mất vài chữ cuối (xử lý ở nhóm F).
- Tiền tố chờ-đợi: khoảng 1 đến 6 từ giữa "đợi/chờ" và "xong" có thể bắc qua dấu `;`, nên việc thật nằm sau `;` trong khoảng đó có thể bị cắt (chưa gặp trong dữ liệu).

## 12. Ý tưởng để sau (chưa làm, không ưu tiên)

- Mở rộng cho loại họp khác (báo cáo: số liệu, nguyên nhân, vấn đề; quyết định: phương án, lý do, chưa chốt; brainstorm: ý kiến không phải việc). Nguyên tắc: mỗi loại 3 đến 5 transcript riêng với đáp án gán tay, tập độc lập không dùng để sửa luật.
- `src/nlp/llm_ho_tro.py` (tùy chọn): chỉ xử lý câu luật không chắc, tắt mặc định, đầu ra phải qua kiểm tra bám sát câu gốc (tên có trong danh sách, hạn do `tim_han_chot` tìm thấy ngay trong câu, mô tả trích từ câu đó), lưu lại câu trả lời để kiểm thử lặp lại được. Xung đột với quy tắc "không có LLM": cần sửa `AGENTS.md` và README trước khi làm.
- Cải thiện phần 1 (đo trước khi viết lọc nhiễu mới): đo WER trên 3 kiểu ghi âm (yên tĩnh, ồn đều, nói chồng) × 3 cấu hình tiền xử lý; truyền tên thành viên vào từ khóa gợi ý của Whisper; lưu độ tin cậy và cảnh báo ra file phụ (không đổi định dạng transcript).

## 13. Cần chủ dự án xác nhận

1. Bản zip lúc đầu lấy từ nhánh nào (của Hân, `main`, hay thư mục khác)?
2. File nào trong `data/transcripts/` thật sự ra từ ghi âm, file nào soạn tay?
3. `outputs_chuan_manhinh/` dùng để làm gì? `bat_bien.py` và `dap_an.py` làm gì?
4. Tên nhánh của Hân và kế hoạch hợp nhất vào `main`.
5. Python chính thức là 3.11 (`venv`) hay phiên bản khác?

## 14. Câu hỏi nên đặt khi đánh giá

1. Bộ đo hiện tại có đo đúng thứ cần đo không, và tập kiểm thử độc lập nên thiết kế thế nào?
2. Với đầu ra thật của phần 1 (câu theo dấu chấm, không tách người nói, có lỗi nghe), phần 2 chịu nhiễu tới đâu?
3. Rule-based có đủ để làm tiếp, hay lớp hỗ trợ nào đáng thêm trước?
4. Rủi ro nào lớn nhất cho buổi bảo vệ: số liệu, phạm vi, hay thiếu đo trên ghi âm thật?
