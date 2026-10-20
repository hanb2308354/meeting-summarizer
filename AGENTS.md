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
- Thêm tên người, từ khóa hay câu cụ thể của transcript vào luật. Luật phải viết theo mẫu câu tổng quát.
- Sửa nhãn (`data/nhan_dap_an.json`, `data/nhan_giu_rieng/`) để điểm đẹp lên. Nhãn là quyết định của chủ dự án.
- Đổi `DANH_SACH_DONG_TU` trong `tu_dien.py` khi chưa đo (danh sách này dùng chung với `nhan_dien_ten.py`).
- Sửa số liệu trong README cho đẹp hơn thực tế.
- Tự commit hoặc push khi chưa được yêu cầu.
- Dùng `git stash` (từng làm treo shell). Mọi lệnh git phải có `--no-pager` (ví dụ `git --no-pager diff`).

## Về dữ liệu dùng để sửa luật

- Được dùng `giu_rieng_*` và `hop_*` (cùng mọi file trong `data/transcripts/`) để chẩn đoán và sửa luật (chủ dự án cho phép 20/10/2026).
- Hai tập này không còn đo được tính tổng quát. Tính tổng quát kiểm sau bằng ca mới viết (câu chưa từng thấy) trong `kiem_cau.py` và bằng rà code, không dựa vào điểm P/R của hai tập này.
- Tập kiểm thử độc lập (nếu tạo sau) không dùng để sửa luật.

## Quy tắc nhãn đã chốt (chủ dự án chốt 20/10/2026)

- Câu nghi thức về cách ghi biên bản ("mình sẽ cập nhật theo tình hình hiện tại", "mình rà biên bản sau") không phải việc cần làm và không phải quyết định.
- "Nhóm/mọi người sẽ + động từ" không phải giao việc.
- Chỉ tính là giao việc khi chỉ đích danh: tên người, "nhóm A", "nhóm của A", và "nhóm + danh từ" (nhóm kỹ thuật, nhóm front-end, nhóm chăm sóc khách hàng). Danh từ đi sau "nhóm" có thể xem lại trong luật hoặc từ điển.
- "Nhóm + đó/ấy/đây/kia": chưa chốt, phải xem lại từng ca, không tự quyết.
- "Nhóm + gì/nào": nghi vấn hỏi đáp, không phải việc.
- "Mọi người + mệnh lệnh trực tiếp, không có 'sẽ'" ("mọi người xem lại", "mọi người về xem", "mọi người cập nhật sổ bàn giao cuối ca"): tạm tính là giao việc.
- Chủ việc phải là người hoặc nhóm người. "demo", "mẫu A", "không", "bản sửa" không phải chủ.
- Quá khứ: dùng mốc buổi họp khác ("hôm trước", "lần trước", "tuần trước") và "rồi" để nhận câu kể. Không dùng "đã" hay "lúc nãy" làm dấu hiệu quá khứ, vì "Lúc nãy mọi người đồng ý…" và "Mình đã chốt là…" là quyết định thật.

## Quy ước của repo

- Tên hàm, biến, commit message bằng tiếng Việt.
- Import dạng phẳng giữa các file trong `src/nlp` (ví dụ `from trich_viec import ...`), không đổi thành package.
- Không đổi định dạng file transcript (đã thống nhất với Hân).
- Dữ liệu mẫu trong `data/transcripts/` phải có hình dạng như đầu ra thật của phần 1: mỗi mục `{speaker, start, end, text}` chứa MỘT câu. Không thêm file mẫu có nhiều câu trong một mục.
- Nhánh `nlp` làm sạch văn bản ở `src/nlp/tien_xu_ly.py`. Nhánh của Hân tách thành `src/tien_xu_ly` và `data/processed/`; không tự thêm hai thứ đó vào nhánh `nlp`.
- Làm việc trên nhánh `nlp`, không code trực tiếp trên `main`.
- `kiem_thu.py` ghi đè `outputs/`. Chạy xong phải chạy `git --no-pager status` và báo `outputs/` đổi những gì. Không tự `git checkout -- outputs/` (bản `outputs/` hiện tại tốt hơn bản đã commit) cho đến khi chủ dự án quyết định commit `outputs/` làm mốc.

## Quy trình mỗi lần sửa

- Một nhóm lỗi mỗi phiên. Viết ca kiểm thử trong `src/nlp/kiem_cau.py` trước: ca dương phải đỏ, ca âm bảo vệ phải đạt. Ca phải mô phỏng đúng cấu trúc câu thật (tên người phải được giới thiệu ở một đoạn trước, vì câu dạng "Tên, em ..." chỉ nhận chủ việc khi tên đã được biết). Động từ trong ca phải có trong từ điển (`src/nlp/tu_dien.py`), trừ khi chính động từ đó là lỗi cần sửa.
- Mỗi nhóm hai pha: chẩn đoán chỉ-đọc (vết `vet.py`, tìm kiếm có mục tiêu), rồi mới sửa sau khi được duyệt.
- Dán kết quả `kiem_cau.py` chạy TRƯỚC khi sửa code (ca dương đỏ đúng lý do, ca âm và ca bảo vệ đạt), và dán `git --no-pager diff` của file đã sửa sau khi sửa.
- Không sửa ca kiểm thử cho vừa với code. Nếu phải đổi ca, ghi rõ lý do và ghi lỗi vừa lộ ra ở nơi khác.
- Dùng `vet.py` xác nhận đúng chỗ cần sửa trước khi viết. Giả định sai thì dừng và báo, không tự đổi điểm sửa.
- Khi sửa code có thứ tự phụ thuộc set hoặc dict, chạy lại kiểm thử với `PYTHONHASHSEED=1` và `PYTHONHASHSEED=10`, kết quả phải giống hệt.
- Báo lại nếu số dòng thêm vượt ước lượng đã duyệt.
- Khi đã gửi kế hoạch và đang chờ duyệt, không tìm kiếm hay đọc thêm.
- Sau khi một nhóm đạt, cập nhật HANDOFF.md (đầu file, mục 6, 8, 11 nếu liên quan) và số mốc trong AGENTS.md trước khi commit tài liệu.

## Kiểm tra trước khi báo "xong"

Chạy từ thư mục gốc repo và dán kết quả:

```
python src/nlp/kiem_thu.py
python src/nlp/kiem_cau.py
python src/nlp/do_chat_luong.py
```

Số liệu mốc (đo 20/10/2026), không được tụt:

- `kiem_thu.py`: 4/4 file OK.
- `kiem_cau.py`: 32/34 ca đạt; ca 19 và ca 26 là lỗi đã biết (ca 19 viết theo hình dạng không còn giống đầu vào thật; ca 26 "Đợi X xong thì Y làm Z" chưa ra việc của Y).
- `do_chat_luong.py`: tập phát triển P=1.00, R=1.00; tập `giu_rieng_*` P=0.43, R=0.50, Rck=0.75 (GIẢ=5); `giu_rieng_02` P=0.25 (GIẢ=3).
- Mốc này lệch so với mốc cũ (P 0.40 → 0.43, `kiem_cau` 29/31 → 32/34) và chưa rõ nguyên nhân. Chưa ghi mốc riêng cho `hop_*`.

## Khi kiểm thử vẫn đỏ

Thử sửa tối đa 2 lần. Sau đó dừng, báo dòng lỗi cụ thể và nguyên nhân nghi ngờ, không vá lan sang chỗ khác.
