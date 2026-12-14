# Ghép NLP mới vào hệ thống

NLP luật cũ (`src/nlp`) đã **xóa**; bước 3 (chủ đề, nội dung chính, quyết định, việc cần làm) dùng NLP mới
(`src/nlp_moi`, mô hình Qwen3: 14B trên Kaggle/Colab, hoặc chạy tại máy qua Ollama). Các bước chuyển giọng nói, tách người nói, tiền xử lý và giao diện vẫn như cũ.
Không còn cách chạy dự phòng âm thầm: NLP mới chưa chạy được thì giao diện báo lỗi rõ, không tự đổi sang cách khác.

## Các tệp thêm, sửa, xóa

| Tệp | Việc |
|---|---|
| `src/nlp_moi/` | **Mới.** Mã NLP mới (đọc và kiểm tra dữ liệu, gộp lượt, trích thẻ và việc, viết tóm tắt, chống lặp và chép nguyên văn, kiểm chuỗi) kèm 100 bài kiểm thử |
| `src/ket_noi_nlp_moi.py` | **Mới.** Nối NLP mới với hệ thống, đổi kết quả sang định dạng giao diện; chạy riêng: `python src/ket_noi_nlp_moi.py data/processed/<tên>.json` |
| `src/chay_kaggle.py` | **Mới.** Chạy NLP mới trên Kaggle bằng công cụ dòng lệnh `kaggle` |
| `src/mo_phong_nlp.py` | **Mới.** Mô hình MÔ PHỎNG để thử đường ống khi không có GPU (không phải mô hình thật) |
| `src/kiem_thu_ket_noi.py` | **Mới.** 19 bài kiểm thử phần nối: `python src/kiem_thu_ket_noi.py` |
| `data/cau_hinh_may/nlp_moi.json` | **Mới.** Cấu hình cách chạy |
| `data/ket_qua_nlp_moi/` | **Mới.** Kết quả đã chạy sẵn (lúc đó bằng Qwen3-8B) cho `hop_that_02_01`, `hop_that_03_01` |
| `requirements_nlp_moi.txt` | **Mới.** Chỉ cần khi chạy trên Kaggle (`pip install kaggle`) |
| `src/chay_he_thong.py` | **Sửa.** Bước 3 gọi NLP mới; bỏ nạp `src/nlp` |
| `src/giao_dien.py` | **Sửa.** Thêm mục *Chủ đề* và ô sửa chủ đề, bỏ *Cuộc họp tiếp theo*, báo lỗi NLP rõ ràng, câu về nơi xử lý dữ liệu đổi theo cách chạy |
| `src/tien_xu_ly/kiem_thu_tien_xu_ly.py` | **Sửa.** Bài kiểm tra "chỗ nối với NLP" nay kiểm tra NLP mới đọc được mọi file `data/processed` |
| `src/asr/chuyen_giong_noi.py` | **Sửa** một dòng chú thích (`src/nlp` → `src/nlp_moi`) |
| `requirements.txt`, `README.md` | **Sửa.** Bỏ networkx, scikit-learn (chỉ NLP cũ dùng); README mô tả NLP mới |
| `src/nlp/`, `data/nhan_dap_an.json`, `outputs/*` | **Xóa.** NLP luật cũ, đáp án để đo nó, và 82 file kết quả cũ do nó sinh ra |
| `data/processed/hop_bai_day.json` | **Xóa.** File rỗng 0 byte (chưa có bản ghi của bài đọc mới) |

## Kết quả hiển thị trên giao diện

**Chủ đề**, **Nội dung chính** (đã nối thêm số liệu nếu chưa có trong nội dung, tối đa 8 dòng), **Quyết định**,
**Phân công công việc** (người phụ trách, công việc, hạn hoàn thành). Mục *Cuộc họp tiếp theo* đã bỏ ở trang kết quả,
biểu mẫu sửa biên bản, bản tải về và tệp `.md`. Biểu mẫu sửa biên bản có thêm ô *Chủ đề*.

Khóa trong `ket_qua` (giữ khóa cũ cho giao diện): `topic` (mới), `summary` (chuỗi), `decisions` [{text, start}],
`tasks` [{task, owner, deadline, start}], `next_meeting` (luôn rỗng), và `nlp` (cách chạy, phiên bản, số câu lặp/chép bị bỏ).
- `owner`: tên nếu có trong lời nói; nếu chỉ biết nhãn người nói thì ghi "Người nói X"; không rõ thì trống ("Chưa xác định").
- `deadline`: giữ nguyên cụm trong lời nói, kèm ngày cụ thể nếu biết ngày họp (xem `ngay_hop`).
- `topic`: chủ đề do mô hình nêu; kết quả chạy sẵn chưa có chủ đề riêng thì dùng tạm câu đầu của tóm tắt nếu ngắn.

## Cấu hình (`data/cau_hinh_may/nlp_moi.json`)

- `che_do`: `da_chay_san` (mặc định), `tai_may`, `may_chu`, `kaggle`, `openrouter` hoặc `mo_phong`. Giao diện cho chọn `tai_may` hoặc theo file này ở mục *Cách tóm tắt*.
- `dung_lai_ket_qua`: true thì bản ghi không đổi dùng lại kết quả đã có (khỏi chạy lại Kaggle). Sửa hội thoại làm bản ghi đổi nên sẽ chạy lại.
- `toi_da_cau`: số câu tối đa của nội dung chính khi chạy mô hình (mặc định 8); vượt quá thì nhờ mô hình gộp lại.
- `ngay_hop`: `"YYYY-MM-DD"` để đổi hạn tương đối ("thứ Sáu", "ngày mai") thành ngày cụ thể; `null` thì giữ nguyên chữ. Chỉ nên đặt cho đúng một cuộc họp vì áp dụng cho mọi cuộc họp chạy sau.
- `cach_viec`: `toan_van` (mặc định) hoặc `cua_so`.

### Cách chạy
1. **`da_chay_san`**: đọc `data/ket_qua_nlp_moi/<tên>.ket_qua.json`. Không có file thì giao diện báo "chưa có kết quả chạy sẵn". Hiện chỉ có cho hai cuộc họp thật.
2. **`kaggle`**: gửi văn bản cuộc họp lên Kaggle chạy Qwen3-14B (4-bit), chờ rồi lấy kết quả. Thiết lập một lần:
   - `pip install -r requirements_nlp_moi.txt`; đặt khóa API Kaggle (`kaggle.json` trong thư mục `.kaggle`, hoặc biến `KAGGLE_USERNAME` và `KAGGLE_KEY`).
   - Trên Kaggle: Create → New Dataset → tải lên **thư mục `src/nlp_moi`**, đặt tên `nlp-moi-code`.
   - Điền `kaggle.ten_dang_nhap` rồi đổi `che_do` thành `kaggle`. Tài khoản cần dùng được GPU và Internet cho notebook (Kaggle có thể đòi xác minh số điện thoại).
3. **`mo_phong`**: không cần gì cả; luật rất đơn giản để thử đường ống. Kết quả ghi ra `outputs/<tên>.mo_phong.json`, có cảnh báo "MÔ PHỎNG" trên giao diện, không đè lên kết quả thật.

## Chất lượng và lưu ý

- **Chưa kiểm chứng:** phần Kaggle mới được thử với công cụ `kaggle` *giả*; **chưa chạy trên Kaggle thật**. Cần thử một cuộc họp và có thể phải chỉnh nhỏ (chuỗi trạng thái kernel, chọn GPU, dung lượng tải).
- **Quyền riêng tư:** ở chế độ `kaggle`, phần *văn bản* của cuộc họp (không phải âm thanh) được gửi lên Kaggle, dịch vụ bên ngoài. Giao diện đã đổi câu "không gửi lên Internet" cho đúng; nên có sự đồng ý của người tham gia họp.
- **Thời gian:** khoảng 10 phút mỗi cuộc họp trên GPU, chưa tính xếp hàng và tải mô hình trên Kaggle.
- **Chất lượng:** mô hình nhỏ nên có lỗi. Công việc là khâu yếu nhất (recall việc quan trọng khoảng 0,17 trên 6 họp thử); nên coi là gợi ý cần người duyệt. Đã có các lớp chặn: bỏ câu lặp, bỏ câu và việc chép nguyên văn lời nói, kiểm số, ngày, tên với bằng chứng. Các lớp này **không** bắt được lỗi đảo nghĩa.
- Hai cuộc họp có kết quả chạy sẵn là kết quả thật của bản hybrid trước khi thêm bước chủ đề và rút gọn; chạy lại trên Kaggle sẽ cho kết quả mới hơn.
- Bảng "Chạy không cần mạng" trong README chỉ còn đúng ở chế độ `da_chay_san` và `mo_phong`.


## Bản p10: tóm tắt gọn, mượt hơn (thay đổi so với trên)

- **Tóm tắt** nay là MỘT đoạn văn do mô hình viết lại từ các thẻ (kèm lời nói gốc), tối đa khoảng 130 từ, văn phong biên bản, có kiểm số, tên, ngày, độ dài, câu lặp; không đạt thì thử lại một lần rồi rơi về bản ghép bằng luật (`nlp.tom_tat_cach` ghi `mo_hinh` hoặc `luat`). Mục *Số liệu* cụt không còn nối vào cuối; lớp lọc "chép nguyên văn" không còn áp cho đoạn tóm tắt (từng bỏ nhầm câu quan trọng), chỉ còn áp cho việc.
- **Quyết định** chỉ lấy khi có dấu hiệu chốt hoặc cam kết (sẽ, thống nhất, phải, áp dụng...); nhận xét không còn bị coi là quyết định.
- **Việc**: bỏ "việc" thực ra là chuyển lượt nói, xin lỗi, câu hỏi; thêm *việc tự nhận có hạn* ("em ... áp dụng từ ngày mai") với người thực hiện là người nói của dòng đó. Hạn tương đối được đổi thành ngày theo ngày trong tên file kết quả (`2026-06-12_...`).
- **Chủ đề**: do mô hình viết cùng lúc với tóm tắt; không còn lấy câu đầu tóm tắt (từng sai). Kết quả chạy sẵn cũ chưa có chủ đề thì để trống cho đến khi chạy `src/nlp_moi/viet_lai_tren_kaggle.py`.
- **Kết quả chạy sẵn cũ** (hai họp thật) được ghép lại từ thẻ bằng luật khi mở; để có đoạn do mô hình viết, chạy `viet_lai_tren_kaggle.py` trong một ô notebook Kaggle (mỗi họp một lần gọi mô hình), rồi chép `<tên>.ket_qua.json` vào `data/ket_qua_nlp_moi/`. Đổi mô hình bằng biến `MODEL` (thử `Qwen/Qwen3-14B`).
- Kết quả đã lưu trong `outputs/` được tính lại khi mã nối đổi (dấu băm có thêm phiên bản nối `noi_v2`).

## Dự phòng tự động: Kaggle -> Colab -> OpenRouter

Với `che_do = "may_chu"`, mỗi lần tóm tắt (và bước kiểm tra nhanh trước khi nghe) hệ thống thử **lần lượt**:

1. Máy chủ Kaggle (`may_chu.url`, `may_chu.token`).
2. Máy chủ Colab (`may_chu_colab.url`; `may_chu_colab.token` để trống thì dùng chung token với Kaggle). `url` rỗng = bỏ qua bước này.
3. OpenRouter, nếu `du_phong_openrouter = true`.

Mỗi máy được kiểm tra `/suc_khoe` trước (vài giây), nên máy chết không làm chậm cả buổi demo. Máy chết **giữa chừng** thì cuộc họp được gửi lại cho máy kế tiếp.
Mỗi lần chuyển đều in cảnh báo trên màn hình; kết quả ghi `nlp.may_chu` = `Kaggle` hoặc `Colab` (nếu phải dùng OpenRouter thì `nlp.che_do` = `openrouter`).

**Giới hạn cần biết:** hệ thống chỉ chuyển sang máy chủ **đang chạy sẵn**. Nó không tự bật được phiên Colab (Colab miễn phí không có cách bật từ xa; nạp Qwen3 mất vài phút). Vì vậy trước buổi demo hãy mở sẵn cả Kaggle lẫn Colab, hoặc chấp nhận để OpenRouter đỡ ngay.

Dựng Colab: mở `colab/Colab_may_chu_NLP.ipynb` trên Colab, chọn T4 GPU, thêm Secrets `NLP_TOKEN`, `NGROK_AUTHTOKEN`, `NGROK_DOMAIN` (xem ghi chú ngrok trong notebook), bấm Run all, chép URL vào `may_chu_colab.url`.
Sửa mã trong `src/nlp_moi` xong thì chạy `python src/tao_goi_colab.py` để làm mới notebook và `colab/nlp_moi.zip`.

## Chạy tại máy (`che_do = "tai_may"`, Ollama)

Bước tóm tắt do mô hình Qwen3 chạy bằng [Ollama](https://ollama.com/download) ngay trên máy này, giống phần nghe và tách người nói (PhoWhisper, pyannote): nội dung cuộc họp không gửi ra ngoài. Cần mạng khi nào thì vẫn dùng bình thường (ví dụ tải mô hình lần đầu); chỉ riêng văn bản cuộc họp là không đi đâu.

**Mô hình ở từng cách chạy (khác nhau):** chạy tại máy dùng mô hình Ollama đặt ở `tai_may.mo_hinh` (mặc định `qwen3:8b`); Kaggle (cả `kaggle` lẫn máy chủ `may_chu`) và Colab dùng Qwen3-14B; OpenRouter dùng các mô hình miễn phí khác hẳn. Hệ thống không tự tải mô hình: chưa có mô hình thì báo ngay lệnh `ollama pull` cần chạy.

**Cài một lần:** cài Ollama, rồi `ollama pull qwen3:8b`. Cấu hình mô hình ở khóa `tai_may` trong `data/cau_hinh_may/nlp_moi.json` (`mo_hinh`, `num_ctx`, `url`, `timeout_giay`; xem đầu file `src/chay_tai_may.py`). Máy ít RAM thì hạ `num_ctx` xuống 8192.

**Cách dùng:**

1. **Trên giao diện** (mở bằng `Mo_tom_tat_cuoc_hop.bat` như thường): ở khung bên trái, mục *Cách tóm tắt*, chọn *Chạy tại máy (không gửi ra ngoài)* hoặc *Theo cấu hình máy* (Kaggle/OpenRouter... theo file cấu hình), rồi bấm *Tóm tắt cuộc họp*. Lựa chọn chỉ áp dụng cho phiên đang mở, không sửa file cấu hình. Dưới ô chọn có một dòng cho biết Ollama và mô hình đã sẵn sàng chưa; Ollama chưa mở thì hệ thống tự mở khi bấm tóm tắt.
2. **Dòng lệnh:** `python src/chay_tai_may.py <file>` xử lý cả cuộc họp (file ghi âm, hoặc `.json` trong `data/transcripts` / `data/processed`). Không đưa file thì chỉ kiểm tra nhanh Ollama có trả lời không.

**Ghi đè cách chạy bằng biến môi trường:** `NLP_MOI_CHE_DO=<che_do>` ghi đè `che_do` trong file cấu hình cho tiến trình đó (giao diện dùng cách này).
