# Quy tắc cho AI làm việc trong repo này

## Dự án

Hệ thống tóm tắt cuộc họp tiếng Việt, hoàn toàn rule-based: ASR (faster-whisper) → tiền xử lý (trên nhánh `nlp` là `src/nlp/tien_xu_ly.py`) → NLP bằng TextRank + regex (`src/nlp`).
Không có API hay LLM. Không đề xuất FastAPI, OpenRouter hay đổi cấu trúc thư mục.

## Nguyên tắc làm việc

1. Nghĩ trước khi code: yêu cầu chưa rõ thì hỏi một câu, không tự đoán.
2. Đơn giản trước: viết ít code nhất giải quyết được việc, không thêm tính năng chưa được yêu cầu.
3. Sửa đúng chỗ: chỉ đụng vào dòng cần sửa.
4. Có tiêu chí xong: nêu lệnh kiểm tra trước khi sửa, chạy và báo kết quả sau khi sửa.
5. Giải thích nguyên nhân phải kèm bằng chứng (vết `vet.py` hoặc đầu ra lệnh chạy thật), không suy đoán từ tên hàm hay mô tả.

## Trước khi viết code

Liệt kê: file nào, hàm nào, khoảng bao nhiêu dòng sẽ đổi. Chờ người dùng đồng ý rồi mới viết.
Nếu trong lúc viết thấy sẽ vượt số dòng đã duyệt thì DỪNG trước khi làm tiếp và hỏi, không làm xong rồi mới báo.

## Không được làm

- Đổi tên hàm hoặc biến có sẵn, di chuyển hoặc đổi tên file.
- Thêm thư viện vào `requirements.txt`, hoặc thêm tham số cho hàm đang chạy.
- Sửa file ngoài file được nêu trong yêu cầu.
- Viết lại cả hàm khi chỉ cần sửa vài dòng.
- Đọc cả file lớn khi chỉ cần một đoạn. `src/nlp/trich_viec.py` dài khoảng 800 dòng toàn regex: dùng tìm kiếm rồi xem đoạn liên quan.
- Thêm tên người, từ khóa hay câu cụ thể của transcript vào luật. Mọi `data/transcripts/*` (kể cả `giu_rieng_*`) là tập phát triển: được dùng để tìm nhóm lỗi, nhưng luật phải viết theo mẫu câu tổng quát. Tập kiểm thử độc lập sẽ tạo sau, không dùng để sửa luật.
- Sửa số liệu trong README cho đẹp hơn thực tế.
- Tự commit hoặc push khi chưa được yêu cầu.
- Dùng `git stash` (từng làm treo shell). Mọi lệnh git phải có `--no-pager` (ví dụ `git --no-pager diff`).

## Quy ước của repo

- Tên hàm, biến, commit message bằng tiếng Việt.
- Import dạng phẳng giữa các file trong `src/nlp` (ví dụ `from trich_viec import ...`), không đổi thành package.
- Không đổi định dạng file transcript (đã thống nhất với Hân).
- Dữ liệu mẫu trong `data/transcripts/` phải có hình dạng như đầu ra thật của phần 1: mỗi mục `{speaker, start, end, text}` chứa MỘT câu. Không thêm file mẫu có nhiều câu trong một mục.
- Nhánh `nlp` làm sạch văn bản ở `src/nlp/tien_xu_ly.py`. Nhánh của Hân tách thành `src/tien_xu_ly` và `data/processed/`; không tự thêm hai thứ đó vào nhánh `nlp`.
- Làm việc trên nhánh `nlp`, không code trực tiếp trên `main`.

## Quy trình mỗi lần sửa

- Một nhóm lỗi mỗi phiên. Viết ca kiểm thử trong `src/nlp/kiem_cau.py` trước: ca dương phải đỏ, ca âm bảo vệ phải đạt. Ca phải mô phỏng đúng cấu trúc câu thật (tên người phải được giới thiệu ở một đoạn trước, vì câu dạng "Tên, em ..." chỉ nhận chủ việc khi tên đã được biết). Động từ trong ca phải có trong từ điển (`src/nlp/tu_dien.py`), trừ khi chính động từ đó là lỗi cần sửa.
- Dán kết quả `kiem_cau.py` chạy TRƯỚC khi sửa code (ca dương đỏ đúng lý do, ca âm và ca bảo vệ đạt), và dán `git --no-pager diff` của file đã sửa sau khi sửa.
- Không sửa ca kiểm thử cho vừa với code. Nếu phải đổi ca, ghi rõ lý do và ghi lỗi vừa lộ ra ở nơi khác.
- Dùng `vet.py` xác nhận đúng chỗ cần sửa trước khi viết. Giả định sai thì dừng và báo, không tự đổi điểm sửa.
- Khi sửa code có thứ tự phụ thuộc set hoặc dict, chạy lại kiểm thử với `PYTHONHASHSEED=1` và `PYTHONHASHSEED=10`, kết quả phải giống hệt.
- Báo lại nếu số dòng thêm vượt ước lượng đã duyệt.
- Chạy kiểm thử xong thì `git checkout -- outputs/` (kiem_thu.py ghi đè outputs/).
- Khi đã gửi kế hoạch và đang chờ duyệt, không tìm kiếm hay đọc thêm.
- Sau khi một nhóm đạt, cập nhật HANDOFF.md (đầu file, mục 6, 8, 11 nếu liên quan) và số mốc trong AGENTS.md trước khi commit tài liệu.

## Kiểm tra trước khi báo "xong"

Chạy từ thư mục gốc repo và dán kết quả:

```
python src/nlp/kiem_thu.py
python src/nlp/kiem_cau.py
python src/nlp/do_chat_luong.py
```

Số liệu mốc (đo sau nhóm D, G, C, E1, K0, A và chia câu `giu_rieng_01`, `giu_rieng_02`, `thu_nghiem5`), không được tụt:

- `kiem_thu.py`: 4/4 file OK.
- `kiem_cau.py`: 29/31 ca đạt (ca 28-31 mới đạt); ca 19 và ca 26 là lỗi đã biết (ca 19 viết theo hình dạng không còn giống đầu vào thật; ca 26 "Đợi X xong thì Y làm Z" chưa ra việc của Y).
- `do_chat_luong.py`: tập phát triển P=1.00, R=1.00 (ĐÚNG=29, QĐ thừa=1 ở `thu_nghiem5`); tập `giu_rieng_*` P=0.40, R=0.50, Rck=0.75 (ĐÚNG=6, SAI_HẠN=3, THIẾU=3, GIẢ=6, QĐ thừa=3); `giu_rieng_01` P=0.67 R=0.80; `giu_rieng_02` P=0.22 R=0.29 Rck=0.71 (ĐÚNG=2, SAI_HẠN=3, THIẾU=2, GIẢ=4).
- P tụt từ 0.46 xuống 0.40 vì hai việc đúng chủ chuyển từ THIẾU sang SAI_HẠN (Rck tăng 0.58 → 0.75), đã chấp nhận.

## Khi kiểm thử vẫn đỏ

Thử sửa tối đa 2 lần. Sau đó dừng, báo dòng lỗi cụ thể và nguyên nhân nghi ngờ, không vá lan sang chỗ khác.
