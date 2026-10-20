# HANDOFF: tài liệu bàn giao tự đủ

Mục đích: một AI hoặc người chưa biết gì về dự án đọc file này là hiểu được dự án, trạng thái THẬT (kể cả những gì chưa được chứng minh) và biết cách làm tiếp.
Bản này phản ánh trạng thái sau commit nhóm E3 (`d420ad0`, nhánh `nlp`, thêm ca 32-34; 2 file đổi: `trich_viec.py`, `kiem_cau.py`; +44 -1 dòng), trên nền commit dữ liệu chia câu (sau E1 và K0; H1 đã dừng) và nhóm A (commit 4fb1ad8); việc đang dở nằm ở mục 7. Số liệu mục 6 đo ngày 19/10/2026. Xem `git log` để biết ngày.
Thứ tự đọc: file này → `AGENTS.md` (luật cho AI sửa code, Cline đọc mỗi phiên; số mốc trong đó cần khớp mục 6) → `README.md` (cài đặt, thuật ngữ; có thể lệch với nhánh `nlp`, xem mục 2) → `PROMPT_CLINE.md` (kế hoạch và prompt giao Cline từng nhóm).
Chỗ nào ghi "chưa xác nhận" hoặc "chưa đọc" thì đừng coi là sự thật, hãy kiểm tra bằng `git ls-files`, đọc code, hoặc hỏi chủ dự án (mục 13).

## 0. Việc đầu tiên khi nhận dự án

1. `git --no-pager branch --show-current` (phải là `nlp`), `git --no-pager status`, `git --no-pager log --oneline -15`, `git ls-files`.
2. Chạy từ thư mục gốc repo và đối chiếu với số ở mục 6:

```
python src/nlp/kiem_thu.py
python src/nlp/kiem_cau.py
python src/nlp/do_chat_luong.py
git checkout -- outputs/
```

3. Môi trường của nhóm: Windows, PowerShell, Python 3.11 trong `venv` (thư mục `.venv` 3.14 không dùng, định xóa). Xem `requirements.txt`. Dùng `git --no-pager` cho mọi lệnh git và không dùng `git stash`: cả hai từng làm treo shell. Thư mục `.vscode/` đang chưa được theo dõi (untracked), không thuộc việc nào.

## 1. Dự án trong 10 dòng

- Hệ thống tóm tắt cuộc họp tiếng Việt, hoàn toàn rule-based: không API, không LLM, và không đề xuất FastAPI hay đổi cấu trúc thư mục.
- Luồng: ghi âm → ASR (faster-whisper) → transcript JSON → tiền xử lý → NLP (TextRank + regex).
- Đầu ra mỗi cuộc họp: nội dung chính (tóm tắt trích rút), quyết định, bảng việc cần làm (việc, người phụ trách, hạn chót), cuộc họp tiếp theo. Mục trống in "Không có". Ghi ra `outputs/<tên>.json` và `.md`.
- Chia 2 phần lớn. Phần 1: audio → transcript (Hân làm). Phần 2: transcript → tiền xử lý → NLP → tóm tắt (người phụ trách NLP, nhánh `nlp`).
- Ý tưởng chính của đợt hiện tại: sửa các nhóm lỗi còn lại trên dữ liệu mẫu có hình dạng giống đầu ra thật của phần 1, rồi dựng tập kiểm thử độc lập.
- Điểm mạnh: nhiều kiểm thử, có vết xử lý `vet.py` để truy ngược vì sao một câu bị loại hay giữ.
- Điểm yếu cần biết ngay: luật được chỉnh theo chính tập mẫu nên số 1.00 trên tập phát triển không nói lên khả năng tổng quát; trên tập 2 (hình dạng đầu vào thật) chỉ P=0.43, R=0.50; ASR chưa đo trên ghi âm thật; tóm tắt chưa có thước đo; chỉ kiểm tra trên họp có việc hoặc quyết định.

## 2. Hai dòng mã nguồn: ĐỌC KỸ, dễ nhầm

Cây file thật của nhánh `nlp` (từ `git ls-files`):

- `src/asr/`: `chuyen_giong_noi.py`, `thu_faster_whisper.py`.
- `src/nlp/`: `chay_nlp.py`, `trich_xuat.py`, `trich_viec.py`, `trich_quyet_dinh.py`, `trich_lich_hop.py`, `tom_tat.py`, `nhan_dien_ten.py`, `nhan_dien_han.py`, `tu_dien.py`, `vet.py`, `tien_xu_ly.py`, `doc_transcript.py`, `bat_bien.py`, `dap_an.py`, `kiem_thu.py`, `kiem_cau.py`, `do_chat_luong.py`.
- `data/`: `transcripts/` (9 file), `nhan_dap_an.json`, `nhan_giu_rieng/` (2 file), `audio/` (chỉ `.gitkeep`).
- `outputs/` (kết quả 4 file), `outputs_chuan_manhinh/` (8 file `.txt`, mục đích chưa xác nhận), `requirements.txt`, `README.md`, `AGENTS.md`, `HANDOFF.md`.
  Nhánh `nlp` KHÔNG có: `src/tien_xu_ly/`, `data/processed/`, `src/asr/danh_gia_wer.py`, `src/asr/kiem_thu_asr.py`, `data/dap_an/`, `kiem_thu_tien_xu_ly.py`.

Lúc bắt đầu đợt sửa, một bản zip của dự án (chụp ngày 10/10) có đủ các thứ trên và có `doc_van_ban_sach.py`, hàm `chay_loi_sach`, nhưng không có `src/nlp/tien_xu_ly.py`. Nhiều khả năng đó là nhánh/trạng thái khác của Hân hoặc `main` (chưa xác nhận). Hệ quả:

- Các mô tả về phần 1 (mục 3) và về tiền xử lý đầy đủ dựa trên bản chụp đó, chưa đối chiếu hết với nhánh `nlp`.
- Trên nhánh `nlp`, tiền xử lý là `src/nlp/tien_xu_ly.py` (khoảng 2,8 KB, CHƯA ĐỌC) và đọc thẳng `data/transcripts/`, không có `data/processed/`.
- Nhánh `nlp` chưa tích hợp phần tách `src/tien_xu_ly` của Hân: khi hợp nhất vào `main` nên chờ xung đột import và đường dẫn (chưa xác minh), cần so sánh bằng `git --no-pager diff --stat`.
- Số liệu kiểm thử NLP ở hai nơi khớp nhau trước khi chia câu dữ liệu (cùng 4/4, cùng 1.00), nên logic trích việc giống nhau.

## 3. Phần 1 và hợp đồng định dạng transcript

Định dạng đã thống nhất với Hân, KHÔNG được đổi. Mỗi file `data/transcripts/<tên>.json` là danh sách các mục:
`{"speaker": "SPEAKER_00", "start": <giây>, "end": <giây>, "text": "..."}`
Theo `src/asr/chuyen_giong_noi.py` (đã đọc hàm tách câu ngày 19/10): ASR cắt thành mục từng câu ở mức từ, bằng cách cắt sau mỗi từ kết thúc bằng `.` `?` `!`, không có ngoại lệ chữ viết tắt. Theo mô tả trong bản chụp 10/10 (chưa đối chiếu với nhánh `nlp`):

- `speaker` luôn là `SPEAKER_00` (chưa tách người nói). `text` là chữ Whisper nghe được, giữ dấu câu và chữ hoa.
- Ngoài dấu kết câu còn cắt khi ngừng ≥ 5 giây (hoặc ≥ 2 giây nếu câu dài ≥ 3 giây) và khi câu > 20 giây (cắt ở dấu phẩy gần giữa nhất, không có thì cắt giữa câu). Không ghi file rỗng.
- Có tiền xử lý âm thanh (lọc tiếng ù dưới khoảng 90 Hz, chuẩn hóa âm lượng, giảm tạp âm tùy chọn tắt mặc định), VAD, bộ lọc câu bịa và lặp.
- KHÔNG lưu: điểm tin cậy từng từ, các câu bị lọc, cảnh báo chất lượng ghi âm.
- Tiền xử lý đầy đủ ở bản chụp (chưa đọc bản trên `nlp`): chuẩn hóa dấu, sửa chữ nghe nhầm bằng khoảng 60 luật (chỉ lỗi đã gặp), bỏ từ đệm, tách từ PyVi, gắn cờ `xa_giao`. Nó không bù được nội dung bị sót.

## 4. Phần 2: bản đồ NLP

- Điểm vào: `chay_nlp.py`. Có thể chạy `python src/nlp/trich_xuat.py data/transcripts/<tên>.json --vet` để xem vết (đã dùng được). Cách gọi `chay_nlp.py` trên nhánh này: xem đầu file.
- `trich_viec.py` (khoảng 850 dòng, nay hơn một chút sau E3): trích việc và hạn. Hàm `lay_viec` (bắt đầu khoảng dòng 565, dài khoảng 290 dòng) là trung tâm, nhiều nhánh phụ thuộc thứ tự, dễ vỡ. Vòng chính: mỗi mục transcript (`cau`) được tách mệnh đề theo dấu phẩy, `sentence_owner` được reset cho mỗi mục (khoảng dòng 657), nên chủ ngầm không kế thừa sang mục sau. Tên mã vết hay gặp: `GAN_CHU_VIEC`, `TAO_VIEC`, `NOI_VIEC_TIEP_NOI`, `GAN_HAN_NGUOC`, `LOAI_KHONG_CHU_VIEC`, `LOAI_KHONG_DONG_TU`, `LOAI_LIET_KE_NGUOI`, `BO_TIEN_TO_CHO_DOI` (nhóm E1), `LOAI_TU_TRO` (nhóm E3, theo kế hoạch đã duyệt; tên và vị trí chính xác chưa đối chiếu với diff `d420ad0`).
- `nhan_dien_ten.py`: `tim_ten_biet` dựng danh sách tên đã biết, sắp theo (độ dài giảm dần, chữ cái) để kết quả không phụ thuộc hạt băm (nhóm K0); `lay_ten_nguoi_phan_anh` duyệt tên đã biết theo thứ tự đó rồi trả tên đầu tiên khớp luật trên cả mệnh đề.
- Khác: `trich_quyet_dinh.py`, `trich_lich_hop.py`, `tom_tat.py` (TextRank, nhận danh sách quyết định để không trùng), `nhan_dien_han.py`, `tu_dien.py` (danh sách động từ), `vet.py` (`bat_vet`, `ghi_vet`, `lay_vet`).
- Kiểm thử: `kiem_thu.py` (4 file mặc định), `kiem_cau.py` (ca mức câu, `DANH_SACH_CA`, cờ `dang_loi_da_biet`; khớp từ khóa theo chuỗi con, chủ so bằng nhau, hạn so tuyệt đối, và số việc thực tế phải bằng số việc mong đợi), `do_chat_luong.py` (độ chính xác so với đáp án).
- Chưa đọc: `bat_bien.py`, `dap_an.py`, `doc_transcript.py`, `tien_xu_ly.py`.

## 5. Dữ liệu và nguồn gốc

- 9 transcript trong `data/transcripts/`: `thu_nghiem`, `thu_nghiem1`, `thu_nghiem2` (có dấu hiệu nhận dạng thật, ví dụ "Spring" thay "Sprint"), `thu_nghiem3`, `thu_nghiem4`, `thu_nghiem5`, `phat_trien`, `giu_rieng_01`, `giu_rieng_02`. File nào ra từ ghi âm thật chưa xác nhận; `giu_rieng_*` là bản tự soạn (tên giả). Audio không nằm trong repo.
- Đáp án: `data/nhan_dap_an.json` (7 file đầu), `data/nhan_giu_rieng/` (2 file `giu_rieng_*`). Đáp án gồm việc bắt buộc, việc tùy chọn, việc cấm, quyết định, lịch họp.
- **Tập phát triển** = 7 file đầu (luật đã được chỉnh theo). **Tập 2** = `giu_rieng_01`, `giu_rieng_02`: từng được giữ riêng nhưng đã bị dùng để tìm nhóm lỗi và sửa luật (kể cả E3), nên KHÔNG còn độc lập. Hiện chưa có tập kiểm thử độc lập.
- **Hình dạng đầu vào (đã sửa ngày 19/10):** `giu_rieng_01`, `giu_rieng_02` và `thu_nghiem5` ban đầu có mục chứa nhiều câu, khác đầu ra thật của phần 1. Ba file đã được chia thành từng câu (27→72, 40→112, 9→12 mục), nối text lại đúng bằng text gốc, giữ nguyên kiểu trình bày file (thụt dòng, CRLF, số thập phân). `start` và `end` của các mục mới là số chia theo tỉ lệ độ dài chữ trong khoảng gốc, KHÔNG phải giờ ASR thật; chỉ dùng để phân biệt các mục (nhiều điều kiện trong `lay_viec` dựa vào việc `start` khác nhau hay giống nhau). Bản gốc nhiều câu nằm trong lịch sử git (commit trước commit chia câu).
- Hai bản đo ngày 19/10 cho thấy tập 2 giảm từ P=R=0.67 xuống P=0.46, R=0.50 khi chia câu: số 0.67 cũ là do hình dạng đầu vào, không phải chất lượng thật. (Các sửa sau đó đưa P tập 2 về 0.40 sau nhóm A rồi 0.43 sau E3; xem mục 6.)

## 6. Cách đọc chỉ số và số mốc

- ĐÚNG: việc bắt buộc đúng người, từ khóa và hạn. SAI_HẠN: đúng việc, hạn sai hoặc thiếu. HẠN_BỊ_THAY: hạn đổi giữa chừng nhưng giữ hạn cũ. THIẾU: việc bắt buộc không được trích. CẤM: sinh việc trong danh sách cấm. TRÙNG: việc lặp. GIẢ: việc sinh ra không khớp việc bắt buộc, tùy chọn hay cấm trong đáp án (việc thật mà đáp án chưa ghi vẫn bị tính GIẢ).
- Rck là recall không tính đúng sai hạn ((ĐÚNG + SAI_HẠN + HẠN_BỊ_THAY) chia số việc bắt buộc; xác nhận trong `do_chat_luong.py`). P tính theo ĐÚNG chia (ĐÚNG + SAI_HẠN + GIẢ). QĐ x/y: quyết định đúng; "thừa" là quyết định giả. Lịch x/y: cuộc họp tiếp theo đúng.
- **Số mốc (không được tụt), sau commit E3 (`d420ad0`), đo ngày 19/10/2026:**
  - `kiem_thu.py`: 4/4 file OK.
  - `kiem_cau.py`: 32/34 ca đạt (ca 32-34 là ca E3, mới đạt); ca 19 và ca 26 là lỗi đã biết, kết luận chung ĐẠT.
  - `do_chat_luong.py`: tập phát triển P=1.00, R=1.00 (ĐÚNG=29, QĐ thừa=1 ở `thu_nghiem5`, QĐ 9/9, Lịch 7/7); tập 2 P=0.43, R=0.50, Rck=0.75 (ĐÚNG=6, SAI_HẠN=3, THIẾU=3, GIẢ=5, QĐ thừa=3, QĐ 3/3, Lịch 2/2); `giu_rieng_01` P=0.67 R=0.80 Rck=0.80 (ĐÚNG=4, THIẾU=1, GIẢ=2, QĐ thừa=3); `giu_rieng_02` P=0.25 R=0.29 Rck=0.71 (ĐÚNG=2, SAI_HẠN=3, THIẾU=2, GIẢ=3).
  - Tự kiểm số học: tập 2 có 12 việc bắt buộc = ĐÚNG 6 + SAI_HẠN 3 + THIẾU 3; `giu_rieng_02` 7 = 2 + 3 + 2; `giu_rieng_01` 5 = 4 + 1.
  - So với trước E3: GIẢ tập 2 từ 6 xuống 5 (hết "phần này giúp anh" của Bách), P tập 2 từ 0.40 lên 0.43, `giu_rieng_02` P từ 0.22 lên 0.25; các số khác không đổi.
- **Tiến độ các nhóm sửa lỗi:**

| Nhóm             | Nội dung                                                                                  | Trạng thái               |
| ---------------- | ----------------------------------------------------------------------------------------- | ------------------------ |
| D                | hạn đổi giữa chừng (lấy hạn nêu sau cùng)                                                 | xong                     |
| G                | một hạn nói một lần cho nhiều việc khác người trong cùng một câu                          | xong                     |
| C                | hạn đứng trước việc ("Hạn X là Y" rồi mới giao việc)                                      | xong                     |
| E1               | "đợi/chờ <Tên> làm xong rồi…" không giao việc cho người được chờ                          | xong (còn ca 26)         |
| K0               | `tim_ten_biet` sắp tên ổn định, không phụ thuộc hạt băm                                   | xong                     |
| Chia câu dữ liệu | 3 file mẫu chia từng câu như đầu ra phần 1                                                | xong                     |
| H1               | tách mệnh đề theo dấu kết câu trong `lay_viec`                                            | ĐÃ BỎ (mục 7)            |
| A                | câu "Tên, phần X giao cho em / anh giao em" lấy tên đầu câu làm chủ (`chuan_hoa_goi_ten`) | xong (4fb1ad8)           |
| E3               | câu giao việc mà đối tượng chỉ là từ trỏ ("phần này") không tạo việc riêng                | xong (d420ad0, ca 32-34) |
| B                | ngôi "em" khi người nói xưng "anh/chị"                                                    | chưa                     |
| Q                | quyết định thừa (4 mục)                                                                   | chưa (cần chẩn đoán)     |
| X                | chủ ngầm xuyên câu + động từ "ghi"                                                        | chưa (cần chẩn đoán)     |
| E2(d), F         | "tự anh/tự chị", tên ba chữ                                                               | chưa                     |
| K                | câu kể quá khứ, câu hỏi bị coi là việc                                                    | chưa (cần chẩn đoán)     |

- **Lỗi còn lại trên bản chia câu (tập 2), khớp kết quả `do_chat_luong.py` ngày 19/10/2026:**
  - THIẾU (3): `giu_rieng_01` Đặng Mỹ Duyên ("trích dẫn", thứ Năm), nhóm F, chưa xác minh trên bản chia câu. `giu_rieng_02` Bách ("lịch ca tuần tới", thứ Năm): câu "Tạm thời gửi lịch ca tuần tới vào thứ Sáu, như mọi lần." bị `LOAI_KHONG_CHU_VIEC` (chủ ngầm không kế thừa qua mục), nhóm X. Người chủ trì ("biên lợi nhuận tuần", thứ Năm): vế "Anh tự làm biên lợi nhuận tuần" bị `LOAI_KHONG_CHU_VIEC` vì "tự anh" chưa được nhận (nhóm E2(d)).
  - GIẢ (5): `giu_rieng_01` Đạt "gửi đoạn a pi nhưng thiếu ví dụ trả về" (câu kể quá khứ, nhóm K); `giu_rieng_01` Người chủ trì "gom tình hình giao diện, rồi gửi cho cô hướng dẫn" (việc cùng ý với "báo cáo tiến độ"; cần xem lại nhãn đáp án); `giu_rieng_02` Người chủ trì "bản mới vào thứ Tư trước khi cửa hàng nhận đợt hàng tiếp theo" (nhóm B; chẩn đoán 19/10: luật dự phòng 'em + động từ → Người chủ trì' ở nhan_dien_ten.py khoảng dòng 292-293, người nói đã xưng anh); Người chủ trì "mẫu ngắn" (nhóm B; cùng chẩn đoán); Mọi người "điều gì thật sự vướng trong ca" (câu hỏi bị cắt lẻ thành việc, nhóm K). (Đã hết: Bách "phần này giúp anh", sửa bằng E3.)
  - SAI_HẠN (3): `giu_rieng_02` Mọi người "cập nhật sổ bàn giao cuối ca" (thứ Bảy → None): câu hạn có vế đầu `LOAI_KHONG_CHU_VIEC` và vế "ghi" bị `LOAI_KHONG_DONG_TU` ("ghi" thiếu trong danh sách động từ hành động), nên `GAN_HAN_NGUOC` không chạy (nhóm X). `giu_rieng_02` Mỹ Linh "Mỹ tem giá khuyến mại chỉnh lại…" (hạn None): hạn thứ Tư nằm ở câu của Người chủ trì, nhóm B; nội dung việc bị cắt tên "Mỹ Linh" thành "Mỹ", nhóm F. `giu_rieng_02` Tín "phiếu nhận hàng xem lại" (hạn None): câu hạn "Phiếu nhận hàng sửa xong trước thứ Năm Tín, vì…" bị `LOAI_KHONG_CHU_VIEC`, chưa có nhóm; nguyên nhân tên ở cuối mệnh đề là suy luận từ code, chưa kiểm bằng thử.
  - QĐ_THỪA (4): `thu_nghiem5` "hôm trước chốt là team mình dùng Vue rồi."; `giu_rieng_01` "Đặng Mỹ Duyên, bạn rà lại … xong trước thứ Năm lúc 20 giờ.", "Cái em muốn chốt hôm nay là cách chạy bản trình diễn cuối.", "Như vậy hôm bảo vệ mạng trường có chập chờn thì vẫn mở được bản mẫu, mình ghi đây là quyết định của nhóm." (nhóm Q; cần xem luật quyết định và nhãn đáp án).

## 7. Việc đang dở

Không có việc dở. K0, dữ liệu chia câu và E3 (`d420ad0`) đã commit (xem `git log`). Nhóm kế tiếp: chẩn đoán E2(d) ("tự anh", 1 THIẾU, ít lan) hoặc B (2 GIẢ, rủi ro cao hơn); chọn sau khi xem vết, theo mục 8 và `PROMPT_CLINE.md`.
Kết cục của H1 (tách mệnh đề theo dấu kết câu trong `lay_viec`), để khỏi lặp lại:

- Bản thử sửa 2 lần đều làm tập 2 tụt (P/R 0.67 → 0.50, có việc mới cho Đạt, Bách, Mọi người) và vượt số dòng đã duyệt (23 dòng so với 15). Bản thử và 5 ca H1 (đánh số ca 28 đến 32 trong diff cũ; KHÔNG nhầm với ca 28-34 hiện có trong `kiem_cau.py`, nay là ca nhóm A và E3) được lưu ngoài repo: `h1_pha2_lan2.diff` và `h1_ca_kiem_cau.diff`, ở thư mục cha của repo; có thể xem lại ý tưởng ca, nhưng ca 32 cũ sai (xem dưới) và ca 30, 31 cũ từng đỏ sẵn vì lỗi khác.
- Lý do bỏ: đầu vào thật của phần 1 đã tách từng câu nên không còn dạng nhiều câu trong một mục. Sau khi chia câu dữ liệu, các lỗi "dính hai câu" của tập 2 phần lớn tự biến mất, nên nhóm H cũ không còn lý do.
- Điều học được: (a) ca 19 ra "Dung" vì `lay_ten_nguoi_phan_anh` duyệt tên đã biết và trả tên đầu tiên khớp trên cả mệnh đề hai câu; đầu vào thật không có dạng này, nên ca 19 chỉ còn là lỗi đã biết với hình dạng cũ. (b) Mẫu bảo vệ viết tắt `[A-ZÀ-Ỹ]` khớp cả chữ thường có dấu như "ý" vì khoảng `À-Ỹ` trong Unicode chứa cả chữ thường; mẫu dò tên trong `nhan_dien_ten.py` (khoảng dòng 199, 229, 277) cũng dùng khoảng này (chưa kiểm ảnh hưởng, xem mục 11). (c) "Rồi gửi …" cùng chủ, cùng mục theo thiết kế (`NOI_VIEC_TIEP_NOI`, `trich_viec.py` khoảng dòng 803 đến 812) ra MỘT việc ghép gồm hai bước, nên mong đợi "hai việc" của ca 32 cũ sai. (d) "soạn" không có trong `tu_dien.py`, nên câu chỉ có "soạn" không nhận được chủ.
- Ca 19 và 26 vẫn là lỗi đã biết. Ca 19 nên được viết lại theo hình dạng thật (mỗi câu một mục) rồi mới kết luận còn lỗi hay không; việc đó phải ghi rõ lý do (không phải bẻ ca cho vừa code).

## 8. Kế hoạch các nhóm còn lại

Nguyên tắc: mỗi nhóm bắt đầu bằng pha chẩn đoán (chỉ chạy `vet.py` trên bản chia câu, không sửa code); mô tả dưới đây dựa phần lớn trên bản đo ngày 19/10 và trên dữ liệu cũ, nên phải được xác nhận lại bằng vết trước khi sửa. Mỗi nhóm hiện chỉ đổi khoảng 1 đến 2 mục lỗi, nên sau vài nhóm nữa nên chuyển sang dựng tập kiểm thử độc lập thay vì tiếp tục chỉnh theo dữ liệu mẫu. Prompt cụ thể cho từng nhóm nằm trong `PROMPT_CLINE.md`.
Thứ tự đề xuất (theo số mục lỗi và rủi ro, điều chỉnh sau khi chẩn đoán):

1. **B** (2 GIẢ của Người chủ trì: "bản mới vào thứ Tư…", "mẫu ngắn"): khi người nói đã xưng "anh/chị" trong cuộc họp, "em" là người nghe, tức người vừa được gọi tên gần nhất, không phải Người chủ trì. Phần A (câu "<Tên>, phần X giao cho em/anh giao em <động từ>" lấy tên đầu câu làm chủ, X làm từ khóa) đã xong ở commit 4fb1ad8. B cần nhớ tên được gọi gần nhất xuyên mục nên liên quan nhóm X. Chỉ áp dụng khi người nói đã xưng anh/chị (tránh tụt tập phát triển). Rủi ro cao nhất vì đụng cách gán chủ. Tiêu chí dự kiến: chưa chốt: hai việc này có thể đổi chủ sang Mỹ Linh/Tín mà vẫn bị tính GIẢ (từ khóa không khớp nhãn); xác nhận cách do_chat_luong.py tính trong pha chẩn đoán B trước khi hứa số. Theo `PROMPT_CLINE.md` nên làm sau E2(d) và Q.
2. **Q** (4 QĐ thừa): chẩn đoán trước. Với từng câu, xem luật nào trích nó thành quyết định và so với nhãn đáp án: có thể là luật quá rộng (câu kể quá khứ "hôm trước chốt…", câu giao việc, câu dẫn nhập "cái em muốn chốt hôm nay…") hoặc nhãn thiếu quyết định (câu "mình ghi đây là quyết định của nhóm" có thể là câu kết của một quyết định thật).
3. **X** (1 THIẾU Bách, 1 SAI_HẠN Mọi người): chủ ngầm không kế thừa qua mục (`sentence_owner` reset mỗi mục) và "ghi" thiếu trong danh sách động từ hành động. Cần chẩn đoán, thay đổi liên quan trạng thái giữa các mục nên rủi ro hồi quy cao; không sửa từ điển để thêm từ cho một mẫu duy nhất mà không đo `giu_rieng` trước và sau.
4. **E2(d), F** (E3 đã xong, xem dòng gạch đầu tiên):
   - E3 (XONG, commit d420ad0, ca 32-34): câu giao việc mà đối tượng chỉ là từ trỏ ("phần này/việc này/cái này", không có danh từ nội dung) thì chỉ bị loại, không gộp, không đụng `han_cho`. Ca 32 là ca dương (loại việc từ trỏ, vẫn giữ việc tiếp theo); ca 33, 34 là ca âm bảo vệ (có danh từ nội dung vẫn là việc). Đã hết 1 GIẢ ("Bách: phần này giúp anh").
   - E2(d): "tự anh/tự chị/tự mình/tự tôi + động từ" là Người chủ trì tự nhận việc. KHÔNG nhận "tự em/tự tớ" (khi người nói xưng anh thì "em" là người nghe, thuộc A+B). 1 THIẾU (Người chủ trì, "biên lợi nhuận tuần").
   - F: nhận tên ba chữ đầu câu ("Đặng Mỹ Duyên, bạn rà lại…"), sửa lỗi cắt tên hai chữ trong nội dung việc ("Mỹ xem cách…"); xem lại ca 26 (E1) thuộc nhóm nào. 1 THIẾU.
5. **K** (2 GIẢ): câu kể quá khứ thành việc ("Võ Thành Đạt có gửi mình đoạn …") và câu hỏi bị cắt lẻ thành việc ("điều gì thật sự vướng trong ca"). Cần chẩn đoán.
6. **Câu chữ** (không có số đo tự động): việc cụt hoặc ghép sai (`thu_nghiem3` Nam "…module người dùng và cả phần"; `thu_nghiem2` Hạnh "…Facebook và TikTok bên phòng"; `phat_trien` Mai "cập nhật mục phụ lục với viết danh mục"; `thu_nghiem1` "các API thêm sách, sửa sách với xóa sách" thiếu động từ), mất chữ "chốt" ở đầu mô tả (ca 27 cũ), hạn cũ còn sót trong mô tả ("gửi lịch ca tuần tới vào thứ Sáu" nhưng cột hạn thứ Năm; nghi `lam_sach_mo_ta` chỉ cắt cụm hạn trùng hạn hiện tại). Các mục này lấy từ bản chụp 10/10, cần xác minh lại.

- **Sau khi hết lỗi (hoặc sau vài nhóm):** (1) tạo tập kiểm thử độc lập (3 đến 5 cuộc họp, ưu tiên transcript từ ghi âm thật, gán nhãn tay, đa dạng động từ giao việc, mỗi mục một câu), đo MỘT lần và ghi cả số xấu, không dùng để sửa luật; (2) chạy `chay_nlp.py` cho cả 9 file và commit `outputs/`; (3) cập nhật README (điền "Tiến độ", ghi hạn chế, không sửa số liệu cho đẹp); (4) hợp nhất nhánh.

## 9. Quy trình làm việc với AI sửa code (Cline) và bài học đã trả giá

- Một nhóm lỗi mỗi phiên. Cline đọc `AGENTS.md`; kế hoạch (file, hàm, số dòng) phải được duyệt trước khi viết; tối đa 2 lần sửa; không tự commit; dán nguyên kết quả kiểm thử (đã thấy Cline gõ lại làm sai số, nên tự kiểm tra số học: ĐÚNG + SAI_HẠN + HẠN_BỊ_THAY + THIẾU = số việc bắt buộc).
- Ca kiểm thử trước, ca dương phải đỏ đúng lý do, ca âm bảo vệ phải đạt. Ca phải mô phỏng đúng cấu trúc câu thật, nếu không nó đạt mà lỗi thật còn nguyên (bài học nhóm D). Dùng động từ có trong từ điển (bài học H1).
- Ca âm có thể đạt trên code cũ, vẫn giữ làm ca bảo vệ; ca dương mới phải đỏ trước khi sửa (bài học nhóm A).
- Mỗi nhóm bắt đầu bằng chẩn đoán chỉ-đọc (vết, đo trên bản sao ngoài repo) rồi mới duyệt hướng sửa; không tin giải thích nguyên nhân của Cline nếu không kèm vết hoặc đầu ra chạy thật (H1: giải thích "không có tên" sai, nguyên nhân thật là "soạn" ngoài từ điển và bug regex).
- Đo trên dữ liệu có hình dạng giống đầu vào thật. Tối ưu trên dữ liệu có hình dạng khác (H1) làm mất công và che số thật.
- Câu dạng "Tên, em đối chiếu…" chỉ nhận chủ việc khi tên đã được biết trước đó, nên ca kiểm thử cần một đoạn mở đầu giới thiệu tên không sinh việc (ví dụ "Chào chị Quyên, chào cả nhà.") (bài học nhóm C).
- Xác nhận điểm sửa bằng `vet.py` trước khi viết; giả định sai thì dừng. So khớp nội dung nên chạy khi mô tả việc đã đầy đủ (sau `NOI_VIEC_TIEP_NOI`), không phải ngay lúc tạo việc.
- Không sửa ca kiểm thử cho vừa với code; nếu đổi thì ghi lý do và lỗi lộ ra vào nơi khác. Mong đợi của ca phải khớp thiết kế có sẵn (ví dụ "A, rồi B" là một việc ghép) trước khi chạy.
- Báo cáo của Cline phải có kết quả `kiem_cau.py` chạy TRƯỚC khi sửa và `git --no-pager diff` của file đã sửa; thiếu thì yêu cầu bổ sung trước khi duyệt. Kiểm cả nhãn ca (ca dương không được gọi là ca âm) và ghi chú `dang_loi_da_biet` có đúng nguyên nhân quan sát được không.
- Nếu bản chụp `kiem_cau.py` trước sửa mất, tái hiện bằng `trich_viec.py` từ `git show HEAD:...` trên bản sao (bài học nhóm A).
- Vượt số dòng đã duyệt thì Cline phải dừng trước khi làm tiếp (H1: làm tiếp rồi mới báo, lần sửa 2 đã 23 dòng so với 15).
- Kết quả phải ổn định giữa các lần chạy: kiểm tra với `PYTHONHASHSEED` từ 1 đến 10 khi code duyệt set (K0: ca 19 từng ra Khoa lúc Dung theo hạt băm; lỗi nằm ở sản phẩm, không ở bộ kiểm thử).
- So hai file dữ liệu bằng cách đọc JSON, không so byte (kết quả hash khác nhau mà nội dung giống nhau); giữ đúng kiểu trình bày của file gốc khi ghi lại để `git diff` chỉ hiện thay đổi thật.
- Hạn đứng trước và hạn đứng sau có thể nằm ở hai mục khác nhau; hạn chờ sống tối đa 2 đoạn.
- Số dòng ước lượng thường lệch (nhóm C ước 11 đến 14, thực tế khoảng 25; E3 ước khoảng 6 dòng mã, tổng commit +44 -1 gồm cả 3 ca kiểm thử): yêu cầu báo lại khi vượt.
- Số ca kiểm thử mới có thể lệch dự kiến (E3 dự kiến 2 ca mới, thực tế thêm 3 ca: 1 dương, 2 âm bảo vệ): khi cập nhật số mốc, đếm lại từ kết quả chạy thật.
- `kiem_thu.py` ghi đè `outputs/`, nên `git checkout -- outputs/` sau khi chạy. Khi chờ duyệt, Cline hay tìm kiếm lặp tốn quota: dặn "không tìm kiếm hay đọc thêm". Lệnh git phải có `--no-pager`; không dùng `git stash`.
- Người xem kế hoạch nên hỏi 6 điều: ca có đúng cấu trúc thật và có ngữ cảnh tên? ca dương đỏ đúng lý do, ca âm đạt? điểm sửa đã xác minh bằng vết? ngưỡng khớp đủ chặt (tránh "một từ trùng là đủ")? phạm vi và số dòng hợp lý? kết quả có dán nguyên và số học có khớp?
- Không chia nhỏ file lúc này (không đáng): AI đã đọc theo đoạn; vấn đề là hàm `lay_viec` quá dài. Dọn code (tách `lay_viec`) để sau cùng, không đổi hành vi, chứng minh bằng kết quả kiểm thử giống hệt. Khi dọn, nhớ khối cắt chờ-đợi (E1) có dòng `clause = clause_goc` thừa (dòng ngay sau đã gán lại `clause`), không ảnh hưởng hành vi.
- Sau mỗi nhóm đạt: commit riêng (message tiếng Việt), rồi cập nhật `AGENTS.md` (số mốc), `HANDOFF.md` (bảng tiến độ mục 6, mục 7, danh sách lỗi còn lại) và `PROMPT_CLINE.md` (đánh dấu nhóm đã xong, bỏ prompt nhóm đó) cho khớp số vừa đo.

## 10. Những gì CHƯA được chứng minh

- **Tổng quát hóa:** số 1.00 (tập phát triển) từ luật đã chỉnh theo mẫu; số ở tập 2 (P=0.43, R=0.50) cũng đã bị dùng để tìm nhóm lỗi. Chỉ có giá trị thật khi đo trên tập mới.
- **ASR trên ghi âm thật:** README (bản chụp) ghi chưa có WER trên bản ghi thật; chỉ `thu_nghiem` có văn bản gốc, WER 2,0% trên 102 từ (quá nhỏ để kết luận). Tiền xử lý âm thanh mới thử trên âm thanh tổng hợp; model được chọn từ một file ghi âm. Hiệu quả lọc ồn trên ghi âm thật chưa biết. Phần 1 chưa xử lý nhiều người nói chồng, vang phòng, hay nhiều người dùng chung một mic.
- **Hình dạng đầu vào:** dữ liệu chia câu mô phỏng cắt theo dấu `. ? !` như hàm tách câu của phần 1, nhưng chưa có cắt theo khoảng lặng hay câu quá dài, và `start/end` là số chia tỉ lệ. Một câu thật có thể bị cắt làm hai mục; chưa đo.
- **Độ nhạy với nhiễu** (thí nghiệm làm hỏng 7 transcript tập phát triển, mô hình thô, bản chụp trước nhóm D, G, C; nền 1.00 đã được chỉnh luật nên số tụt có phần do luật mong manh): nghe sai 5% từ → P/R ≈ 0.63/0.65; 10% → ≈ 0.41; 20% → ≈ 0.18; tên người sai 50% lần nhắc → 0.65/0.71; từ chỉ hạn sai 50% → 0.34/0.37 (vẫn tìm ra việc nhưng sai hạn); mất 20% câu → R 0.75, P vẫn ≥ 0.90; gộp mỗi 2 câu thành 1 → 0.64/0.55 và quyết định tụt từ 1.00 xuống 0.22. Hệ thống không báo lỗi, chỉ cho kết quả sai một cách tự tin.
- **Tóm tắt (TextRank):** chưa có thước đo nào.
- **Loại họp khác:** mọi transcript mẫu đều là họp có việc hoặc quyết định. Thăm dò nhỏ trên 3 đoạn tự viết: họp báo cáo thuần và họp thông báo quy định ra đúng; họp brainstorm sinh 3 việc giả vì cụm gợi ý như "có thể", "cũng được", "lo là" bị coi là giao việc. Chưa đo trên dữ liệu thật.
- **Động từ ngoài từ điển:** "soạn" (đã xác nhận không có trong `tu_dien.py`), "vẽ", và "ghi" (không nằm trong danh sách động từ hành động) làm mất việc hoặc mất hạn. Chưa thống kê bao nhiêu việc THIẾU do nguyên nhân này.
- **Python:** README (bản chụp) ghi 3.12 và 3.13 lỗi thư viện, nhưng phần NLP chạy được trên 3.12 ở một môi trường thử khác; ASR chưa thử.

## 11. Hạn chế đã biết của các luật

- Hạn nói một lần chỉ lan sang việc người khác khi cùng đoạn (cùng `start`) và đoạn không có dấu kết câu ở bất kỳ đâu (an toàn, có thể bỏ sót).
- Hạn đứng trước chỉ gắn khi cụm hạn nằm cuối mệnh đề "Hạn X là Y"; sau hạn còn chữ khác thì bị bỏ sót.
- Câu "Hạn X là Y" đứng sau một việc chưa có hạn vẫn có thể bị gắn ngược cho việc đó dù nội dung không khớp (chưa gặp trong dữ liệu).
- Chủ ngầm không kế thừa qua các mục transcript (`sentence_owner` reset mỗi mục): câu như "Tạm thời gửi … như mọi lần." ở mục sau mất chủ của mục trước (nhóm X).
- Luật quyết định có từ khóa phụ riêng của một cuộc họp mẫu ("kpi", "miễn phí vận chuyển"): nguy cơ chỉnh theo mẫu. Trên bản chia câu có 4 quyết định thừa (nhóm Q).
- Tiền xử lý không bù được nội dung bị sót.
- "Đợi X xong thì Y làm Z" chưa ra việc của Y (ca 26, sau khi cắt tiền tố mệnh đề còn lại bắt đầu bằng "thì <Tên> …").
- Tiền tố chờ-đợi: đại từ chủ ngữ (anh/em/chị…) không có ranh giới từ đứng trước, nên tên kết thúc bằng các chữ đó đứng ngay trước "đợi/chờ" có thể bị cắt mất vài chữ cuối (xử lý ở nhóm F).
- Tiền tố chờ-đợi: khoảng 1 đến 6 từ giữa "đợi/chờ" và "xong" có thể bắc qua dấu `;`, nên việc thật nằm sau `;` trong khoảng đó có thể bị cắt (chưa gặp trong dữ liệu).
- Các mẫu `[A-ZÀ-Ỹ]` trong `nhan_dien_ten.py` (dò tên) có thể khớp cả chữ thường có dấu (ví dụ "đ", "ý"). Chưa kiểm ảnh hưởng thật; kiểm bằng `python -c "import re; print(bool(re.match('[A-Z\u00c0-\u1ef8]','\u0111')), bool(re.match('[A-Z\u00c0-\u1ef8]','\u00fd')))"`: `True True` nghĩa là mẫu khớp chữ thường.
- Câu kể quá khứ ("Võ Thành Đạt có gửi mình …") và câu hỏi ("điều gì thật sự vướng …") có thể thành việc giả (nhóm K).
- Động từ ngoài từ điển ("soạn", "vẽ", "ghi") không nhận được chủ hoặc việc.
- "Rồi gửi …" cùng chủ, cùng mục ra một việc ghép gồm hai bước (thiết kế, không phải lỗi).
- `cat_viec` cắt từ khóa "bảng giá" khỏi "giao cho Hà sửa lại cho gọn" (lỗi cắt từ khóa, chưa có nhóm).
- Câu hạn có tên người ở cuối mệnh đề không gắn được hạn cho việc đã giao (chưa có nhóm).
- Luật E3 (từ trỏ) chỉ loại việc mà phần nội dung sau khi cắt tên hoàn toàn là từ trỏ ("phần/việc/cái/mục" + "này/đó/kia/nọ"); không gộp với việc khác, không đụng `han_cho`. Từ trỏ dạng khác, hoặc nội dung thật nằm ở câu trước, chưa được xử lý. Điều kiện chính xác theo mẫu regex trong diff commit `d420ad0` (chưa đối chiếu, cần đọc diff trước khi dựa vào).

## 12. Ý tưởng để sau (chưa làm, không ưu tiên)

- Mở rộng cho loại họp khác (báo cáo: số liệu, nguyên nhân, vấn đề; quyết định: phương án, lý do, chưa chốt; brainstorm: ý kiến không phải việc). Nguyên tắc: mỗi loại 3 đến 5 transcript riêng với đáp án gán tay, tập độc lập không dùng để sửa luật.
- `src/nlp/llm_ho_tro.py` (tùy chọn): chỉ xử lý câu luật không chắc, tắt mặc định, đầu ra phải qua kiểm tra bám sát câu gốc (tên có trong danh sách, hạn do `tim_han_chot` tìm thấy ngay trong câu, mô tả trích từ câu đó), lưu lại câu trả lời để kiểm thử lặp lại được. Xung đột với quy tắc "không có LLM": cần sửa `AGENTS.md` và README trước khi làm.
- Cải thiện phần 1 (đo trước khi viết lọc nhiễu mới): đo WER trên 3 kiểu ghi âm (yên tĩnh, ồn đều, nói chồng) × 3 cấu hình tiền xử lý; truyền tên thành viên vào từ khóa gợi ý của Whisper; lưu độ tin cậy và cảnh báo ra file phụ (không đổi định dạng transcript).
- Mô phỏng chia câu sát hơn đầu ra thật (thêm cắt theo khoảng lặng và câu quá dài) để đo độ nhạy.

## 13. Cần chủ dự án xác nhận

1. Bản zip lúc đầu lấy từ nhánh nào (của Hân, `main`, hay thư mục khác)?
2. File nào trong `data/transcripts/` thật sự ra từ ghi âm, file nào soạn tay?
3. `outputs_chuan_manhinh/` dùng để làm gì? `bat_bien.py` và `dap_an.py` làm gì?
4. Tên nhánh của Hân và kế hoạch hợp nhất vào `main`.
5. Python chính thức là 3.11 (`venv`) hay phiên bản khác?
6. Hân có dùng `giu_rieng_01`, `giu_rieng_02`, `thu_nghiem5` ở nhánh của bạn ấy không (ba file này đã đổi nội dung, giữ nguyên định dạng)?
7. `AGENTS.md` đã được cập nhật số mốc sau E3 chưa (32/34 ca, tập 2 P=0.43)? File này em chưa thấy nên chưa xác nhận.

## 14. Câu hỏi nên đặt khi đánh giá

1. Bộ đo hiện tại có đo đúng thứ cần đo không, và tập kiểm thử độc lập nên thiết kế thế nào?
2. Với đầu ra thật của phần 1 (câu theo dấu chấm, không tách người nói, có lỗi nghe), phần 2 chịu nhiễu tới đâu?
3. Rule-based có đủ để làm tiếp, hay lớp hỗ trợ nào đáng thêm trước?
4. Rủi ro nào lớn nhất cho buổi bảo vệ: số liệu, phạm vi, hay thiếu đo trên ghi âm thật?
