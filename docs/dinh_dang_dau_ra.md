# Định dạng đầu ra của phần ASR (hợp đồng với phần tóm tắt)

Người phụ trách: Tô Tiểu Hân (ASR + tiền xử lý). Bên dùng: Lê Tuấn Anh (tóm tắt / trích xuất).

Tài liệu này chốt **file transcript JSON** mà `src/asr/chuyen_giong_noi.py` ghi ra và
`src/tien_xu_ly/doc_transcript.py` đọc vào. Hai bên chỉ cần thống nhất đúng các điều dưới;
đổi bất kỳ điều nào phải báo bên kia và sửa ca kiểm thử hợp đồng (cuối tài liệu).

## 1. Vị trí file

| | |
|---|---|
| Đầu vào | file ghi âm `.mp3 .wav .m4a .aac .ogg .flac .wma .webm .mp4` (hoặc thư mục chứa chúng) |
| Đầu ra | `data/transcripts/<tên file ghi âm, bỏ đuôi>.json` |
| Mã hóa | UTF-8, không BOM (bên đọc chấp nhận cả có BOM, vì file soạn tay bằng Notepad có BOM) |
| Không nghe được câu nào | **không tạo file** (in thông báo, file đó tính là thất bại) |

## 2. Cấu trúc

Một **danh sách không rỗng** các câu, theo thứ tự thời gian. Mỗi câu là một đối tượng có
đúng 4 trường:

| Trường | Kiểu | Ý nghĩa | Ràng buộc |
|---|---|---|---|
| `speaker` | chuỗi | người nói | `"A"`, `"B"`, `"C"`... theo thứ tự lên tiếng; không tách được người nói thì mọi câu là `"A"` (xem mục 4) |
| `start` | số thực (giây) | lúc bắt đầu câu, tính từ đầu file | làm tròn 2 chữ số; không NaN; `>= 0` |
| `end` | số thực (giây) | lúc kết thúc câu | làm tròn 2 chữ số; `end >= start` |
| `text` | chuỗi | lời nói, giữ nguyên văn model nghe (có dấu câu, chữ hoa) | không rỗng |

Ví dụ:

```json
[
  {"speaker": "A", "start": 0.0, "end": 1.95, "text": "Bạn Tuấn phụ trách frontend."},
  {"speaker": "B", "start": 2.4, "end": 6.1, "text": "Dạ, còn bạn Lan làm slide, nộp trước thứ sáu nha."}
]
```

## 3. Những gì phần ASR đã đảm bảo (bên tóm tắt không cần làm lại)

- Câu bịa của model đã bị bỏ: câu kiểu YouTube ("Cảm ơn các bạn đã theo dõi"), lặp chữ, lặp
  đoạn trước, đọc lại câu gợi ý / từ khóa, tốc độ nói bất khả thi (> 12 từ/giây), chữ nằm
  sau cuối âm thanh thật của lượt nói. Các đoạn bị bỏ được in ra màn hình với nhãn `[LOẠI - lý do]`.
- Câu được tách theo dấu câu, khoảng ngừng và **chỗ đổi người nói** (một câu chỉ thuộc một người);
  câu quá dài bị cắt ở dấu phẩy gần giữa.
- `end` không bao giờ nhỏ hơn `start` (mốc theo từ của Whisper đôi khi ngược, đã sửa khi ghi).
- Từ đệm ("ờ", "ừm"), sửa lỗi nghe nhầm, chuẩn hóa: **không** làm ở bước này mà ở bước tiền
  xử lý `src/tien_xu_ly/tien_xu_ly.py` (đầu ra `data/processed/`), cũng do Hân phụ trách.

## 4. Giới hạn đã biết

- **Người nói là nhãn ẩn danh A, B, C**, không phải tên thật: máy chỉ phân biệt giọng, không biết
  ai là ai. Muốn hiện tên thì người dùng tự đổi (vd A = Hân). Nhãn có thể sai, nhất là khi hai người
  nói chồng lên nhau, giọng giống nhau, hoặc một người chỉ nói vài chữ; độ chính xác đo được xem
  `src/asr/danh_gia_tach_nguoi.py`. Vì vậy vẫn nên lấy tên người được giao việc từ chính câu nói
  ("bạn Lan làm slide"), dùng `speaker` để biết ai nói câu đó.
- Máy chưa cài phần tách người nói (`requirements_tach_nguoi.txt`), chưa có quyền tải mô hình,
  hoặc chạy với `--khong-tach-nguoi`: mọi câu là `"A"`.
- `text` vẫn có thể sai chữ: tỷ lệ lỗi từ đo trên bộ đánh giá xem `README.md`.
- Mốc thời gian là ước lượng của model, có thể lệch vài trăm mili giây.

## 5. Bên đọc kiểm tra gì (`doc_transcript.py`)

Báo lỗi (ValueError) và dừng nếu: không phải danh sách hoặc rỗng; phần tử không phải đối
tượng; thiếu một trong 4 trường; `start`/`end` không phải số (kể cả `true/false`) hoặc là NaN;
`start > end`; `speaker` hoặc `text` không phải chuỗi. Trường thừa được bỏ qua.

## 6. Ca kiểm thử giữ hợp đồng

Trong `src/asr/kiem_thu_asr.py` (chạy tự động trên GitHub mỗi lần push, `.github/workflows/kiem_thu.yml`):

- `ghi_json_dung_format`: đúng 4 trường, đúng kiểu.
- `json_dau_ra_qua_duoc_kiem_tra_cua_phan_tom_tat`: file ASR ghi ra (có cả mốc thời gian ngược
  và câu dài) đọc được bằng chính `doc_transcript.py`, câu theo thứ tự thời gian, `text` không rỗng.
- `end_khong_nho_hon_start`, `khong_ghi_file_khi_khong_nghe_duoc_gi`.
- `chay_ca_chuong_trinh_co_tach_nguoi`, `thieu_thu_vien_tach_nguoi_van_chep_loi`: có tách người nói thì
  `speaker` là A/B, câu ngắt ở chỗ đổi người; tách người nói lỗi hay chưa cài thì vẫn ghi file, mọi câu là A.
