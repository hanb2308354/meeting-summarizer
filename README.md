# Hệ thống tóm tắt cuộc họp từ bản ghi âm

Đồ án nhóm: nhận file ghi âm cuộc họp tiếng Việt (có trộn từ tiếng Anh), tự động xuất ra:

- Bản tóm tắt nội dung chính
- Danh sách thông tin có cấu trúc: chủ đề, quyết định, việc cần làm, người phụ trách, hạn hoàn thành

## Thành viên và phân công

| Thành viên  | MSSV     | Phụ trách                                                                            |
| ----------- | -------- | ------------------------------------------------------------------------------------ |
| Tô Tiểu Hân | B2308354 | Nhận dạng giọng nói và tách người nói (`src/asr`), tiền xử lý văn bản (`src/tien_xu_ly`), ghép nối hệ thống, giao diện; đánh giá phần nhận dạng giọng nói và tách người nói |
| Lê Tuấn Anh | B2308345 | Xử lý văn bản (phần luật cũ `src/nlp` đã được thay bằng `src/nlp_moi`, xem `docs/ghep_nlp_moi.md`): chuẩn hóa, tách từ, tóm tắt, trích xuất thông tin; đánh giá kết quả đầu ra của hệ thống (chủ đề, bản tóm tắt, quyết định, phân công công việc) |

## Luồng xử lý

```
File ghi âm (.mp3)
   → [src/asr] faster-whisper: chuyển giọng nói thành văn bản; pyannote: tách người nói (A, B, C...)
   → File JSON trong data/transcripts/
   → [src/tien_xu_ly] sửa lỗi nghe nhầm, bỏ từ đệm, đánh dấu câu xã giao, tách từ PyVi   (Hân)
   → File văn bản sạch trong data/processed/   ← ranh giới giữa hai phần
   → [src/nlp_moi] đọc văn bản sạch → trích thẻ thông tin, công việc → tóm tắt → kiểm chuỗi (mô hình Qwen3: 14B trên máy chủ Kaggle/Colab, hoặc chạy ngay trên máy qua Ollama)
   → Chủ đề + nội dung chính + danh sách việc cần làm và hạn
```

## Cấu trúc thư mục

| Thư mục                 | Nội dung                                                                          |
| ----------------------- | --------------------------------------------------------------------------------- |
| `data/audio/`           | File ghi âm (không đưa lên GitHub vì nặng)                                        |
| `data/transcripts/`     | File JSON do phần ASR xuất ra, là **đầu vào của phần NLP**                        |
| `data/processed/`       | Văn bản sạch do `src/tien_xu_ly` ghi ra, là **đầu vào của phần NLP**                |
| `data/dap_an/`          | Văn bản gốc của từng file ghi âm, dùng để đánh giá                                |
| `data/ket_qua_nlp_moi/` | Kết quả NLP mới đã chạy sẵn trên Kaggle (dùng khi `che_do` = `da_chay_san`)         |
| `src/asr/`              | Code nhận dạng giọng nói                                                          |
| `src/tien_xu_ly/`       | Code làm sạch văn bản (transcript → văn bản sạch)                                 |
| `src/nlp_moi/`          | Code NLP mới: trích thẻ, tóm tắt, trích việc, kiểm chuỗi (nối vào hệ thống qua `src/ket_noi_nlp_moi.py`, `src/chay_kaggle.py`, `src/chay_tai_may.py`; xem `docs/ghep_nlp_moi.md`) |
| `outputs/`              | Kết quả cuối cùng (`.json` và `.md` cho từng transcript)                          |

## Cài đặt

Yêu cầu: Cài mới **Python 3.11** (bản 3.12, 3.13 lỗi thư viện).

```powershell
git clone https://github.com/hanb2308354/meeting-summarizer.git
cd meeting-summarizer
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Tách người nói** (cài thêm, nặng hơn vì cần torch):

```powershell
pip install -r requirements_tach_nguoi.txt
hf auth login        # dán token Hugging Face (loại Read) khi được hỏi
```

Mô hình `pyannote/speaker-diarization-community-1` yêu cầu đăng nhập huggingface.co, mở
[trang mô hình](https://huggingface.co/pyannote/speaker-diarization-community-1) và bấm đồng ý điều khoản một lần.
Chưa cài hoặc chưa có quyền thì chương trình vẫn chép lời, mọi câu gán người `A`.
Tải về một lần là đủ: các lần sau mô hình được tải từ bản đã lưu trên máy, **không cần mạng**.

**Giao diện demo** (cài thêm):

```powershell
pip install -r requirements_giao_dien.txt
```

**Tóm tắt chạy tại máy** (tùy chọn): cài [Ollama](https://ollama.com/download) rồi tải mô hình một lần:

```powershell
ollama pull qwen3:8b
```

Hệ thống không tự tải mô hình: chưa có mô hình thì báo ngay lệnh `ollama pull` cần chạy. Máy ít RAM thì hạ `tai_may.num_ctx` xuống 8192 trong `data/cau_hinh_may/nlp_moi.json`.

Nếu PowerShell báo `running scripts is disabled`, chạy lệnh sau một lần rồi kích hoạt lại venv:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Định dạng file transcript (đã thống nhất, không tự ý đổi)

Mỗi file trong `data/transcripts/` là một danh sách các câu:

```json
[
  {
    "speaker": "A",
    "start": 0.0,
    "end": 2.14,
    "text": "Ok, mình bắt đầu meeting nha."
  }
]
```

| Trường         | Ý nghĩa                                                      |
| -------------- | ------------------------------------------------------------ |
| `speaker`      | Người nói: `A`, `B`, `C`... theo thứ tự lên tiếng (nhãn ẩn danh, không phải tên thật). Không tách được người nói thì mọi câu là `A` |
| `start`, `end` | Thời điểm bắt đầu / kết thúc câu (giây)                      |
| `text`         | Nội dung câu                                                 |

Một số file mẫu của phần tóm tắt trong `data/transcripts/` được lưu sẵn ở dạng đã làm sạch (8 trường như
`data/processed/`); bước làm sạch nhận cả hai dạng: gặp file 8 trường thì giữ nguyên. Phần nghe luôn ghi 4 trường như trên.

Lưu ý: Whisper tự đặt dấu chấm nên đôi khi một câu chứa nhiều ý, hoặc thông tin của một việc bị tách sang câu sau. Phần NLP nên tách thêm theo dấu phẩy khi trích xuất.

## Định dạng kết quả đầu ra

Mỗi transcript sinh ra hai file trong `outputs/`: `ten_file.json` (cho phần ghép nối) và `ten_file.md` (bản đọc được). File `.md` gồm: Chủ đề, Nội dung chính, Quyết định, Phân công công việc.

| Phần                                | Trường                                                                                        |
| ----------------------------------- | --------------------------------------------------------------------------------------------- |
| Việc cần làm (`tasks`)              | `task` (mô tả việc), `owner` (người phụ trách), `deadline` (hạn, có thể rỗng), `start` (giây) |
| Quyết định (`decisions`)            | `text`, `start`                                                                               |
| Chủ đề (`topic`)                    | Chuỗi; rỗng nếu chưa xác định được. Nội dung chính (`summary`) là một chuỗi, đã nối thêm số liệu nếu cần |

Quy ước: `owner` là tên nếu có trong lời nói; nếu chỉ biết nhãn người nói thì ghi `Người nói X`; không rõ thì để trống. `next_meeting` luôn rỗng (đã bỏ phần cuộc họp tiếp theo).

## Cách chạy

**Giao diện** (giao diện hoàn chỉnh của đồ án: tải file ghi âm lên, xem bản tóm tắt, lời thoại có người nói, tải về):

```powershell
streamlit run src/giao_dien.py
```

Hoặc nhấp đúp `Mo_tom_tat_cuoc_hop.bat` ở thư mục gốc, không cần gõ lệnh. Muốn có lối tắt ngoài Desktop thì chuột phải vào file,
chọn Send to → Desktop (create shortcut). Trình duyệt tự mở `http://localhost:8501`. Giữ cửa sổ đen mở trong lúc dùng:
đóng cửa sổ đó là tắt giao diện.

- "Cuộc họp đã xử lý" mở bản ghi hội thoại có sẵn trong `data/transcripts/`, chỉ chạy lại bước tóm tắt (dùng lại kết quả nếu bản ghi không đổi; chạy mới mất vài phút đến khoảng 15 phút tùy cách tóm tắt).
  Hợp với cuộc họp dài đã xử lý từ trước.
- Mục **Cách tóm tắt** (khung bên trái): *Theo cấu hình máy* dùng cách ghi trong `data/cau_hinh_may/nlp_moi.json`; *Chạy tại máy (không gửi ra ngoài)* cho mô hình Ollama trên máy này tóm tắt, văn bản cuộc họp không gửi đi đâu (giống phần nghe). Chọn ở đây chỉ áp dụng cho phiên đang mở, không sửa file cấu hình. Dưới ô chọn có dòng cho biết Ollama và mô hình đã sẵn sàng chưa; Ollama chưa mở thì tự mở khi bấm Tóm tắt.
- Hệ thống tự nhận diện số người nói. Mục "Đặt tên và điều chỉnh người nói" (đóng sẵn, dưới trình phát):
  thay Người nói A, B bằng tên thật (tự lưu, áp dụng cho hội thoại và tệp tải xuống); nếu số người chưa đúng thì
  nhập số thực tế, hệ thống chỉ nhận diện lại người nói (khoảng 1 lần độ dài tệp), không chuyển giọng nói lại.
- Tab Hội thoại có dải "Diễn biến phát biểu" (mỗi màu một người) phía trên hội thoại.
- Nhấn mốc thời gian (cạnh công việc, quyết định, đoạn hội thoại) để nghe lại đúng đoạn đó.
- Tab Hội thoại: nhấn biểu tượng bút cạnh một đoạn để nghe lại và sửa chữ nhận dạng sai, rồi nhấn "Cập nhật bản
  tóm tắt" để tạo lại bản tóm tắt từ nội dung đã sửa (vài giây). Bản sửa lưu riêng trong `data/tam/hoi_thoai_sua/`,
  bản gốc trong `data/transcripts/` giữ nguyên, khôi phục được. Nhận diện lại người nói sẽ bỏ các chỉnh sửa này.
- Tab Tóm tắt: nút "Xem nguyên văn" dưới mỗi công việc, quyết định mở đúng đoạn hội thoại gốc ngay tại chỗ (kèm phát
  lại) để sửa chữ nghe sai mà không phải đọc cả hội thoại.
- Bật "Sửa bản tóm tắt" để sửa nội dung, thêm hoặc xoá công việc, quyết định trước khi tải xuống. Bản sửa và tên người
  nói lưu trong `data/tam/ban_sua/` (không đưa lên git); bản gốc vẫn giữ nguyên, khôi phục được.
- Trong lúc xử lý, giao diện hiện các giai đoạn, thời gian còn lại (ước tính lại theo tốc độ thực tế của máy) và
  đổi tiêu đề thẻ trình duyệt theo tiến độ, nên có thể chuyển sang việc khác rồi quay lại khi thẻ báo hoàn tất.

Tab **Tóm tắt** hiện thẳng kết quả của phần NLP (`src/ket_noi_nlp_moi.py`), nên đổi NLP thì giao diện tự đổi theo,
không cần sửa `src/giao_dien.py`. Giao diện đọc các trường sau, giữ nguyên tên trường là đủ:

| Trường | Hiện ở |
|---|---|
| `topic` | Chủ đề |
| `summary` | Nội dung chính |
| `decisions[]`: `text`, `start` | Quyết định (kèm phút được nhắc tới) |
| `tasks[]`: `task`, `owner`, `deadline`, `start` | Phân công công việc (trống thì hiện "Chưa xác định người phụ trách", "Chưa có thời hạn") |

**Cả hệ thống bằng một lệnh** (file ghi âm → bản chép lời → văn bản sạch → tóm tắt), giống hệt giao diện:

```powershell
python src/chay_he_thong.py data/audio/ten_file.mp3 --so-nguoi 3
python src/chay_he_thong.py data/transcripts/ten_file.json      # đã có bản chép lời: bỏ bước nghe
python src/chay_he_thong.py data/audio/ten_file.mp3 --tach-lai-nguoi --so-nguoi 5   # chỉ tách lại người nói, không nghe lại
```

**Chỉ tóm tắt bằng mô hình trên máy** (Ollama; cần cài Ollama và `ollama pull qwen3:8b` một lần):

```powershell
python src/chay_tai_may.py                              # kiểm tra nhanh Ollama + mô hình có trả lời không
python src/chay_tai_may.py data/audio/ten_file.mp3      # xử lý CẢ cuộc họp trên máy: nghe -> làm sạch -> tóm tắt
python src/chay_tai_may.py data/processed/ten_file.json # đã làm sạch: chỉ tóm tắt
```

**Tốc độ tách người nói trên máy mình** (đo một lần, cần bộ `hop_that`, xem `tao_bo_hop_that.py`):

```powershell
python src/asr/danh_gia_tach_nguoi.py toc_do
```

Lệnh này so vài cấu hình tốc độ, chọn cấu hình nhanh nhất mà vẫn đủ chính xác theo luật đặt trước, rồi ghi vào
`data/cau_hinh_may/toc_do_tach_nguoi.json` (riêng từng máy, không đưa lên git). Mọi lần chạy sau tự dùng.

**Nhận dạng giọng nói** (file ghi âm → JSON):

```powershell
python src/asr/chuyen_giong_noi.py data/audio/ten_file.mp3
python src/asr/chuyen_giong_noi.py data/audio/ten_file.mp3 --so-nguoi 3   # biết số người: tách người nói chuẩn hơn
```

Kết quả được lưu vào `data/transcripts/ten_file.json`.

**Xử lý văn bản** (JSON → chủ đề, nội dung chính, việc cần làm):

```powershell
python src/tien_xu_ly/tien_xu_ly.py data/transcripts/thu_nghiem2.json   # làm sạch trước
python src/ket_noi_nlp_moi.py data/processed/thu_nghiem2.json           # NLP mới theo cấu hình data/cau_hinh_may/nlp_moi.json
```

Kết quả được ghi vào `outputs/ten_file.json` và `outputs/ten_file.md` (chế độ `mo_phong` ghi ra `ten_file.mo_phong.*`).

**Kiểm thử phần nối NLP mới** (không cần GPU, Internet hay Kaggle):

```powershell
python src/kiem_thu_ket_noi.py
python src/kiem_thu_tai_may.py        # phần chạy tại máy, dùng Ollama giả
cd src/nlp_moi; python -m unittest discover -s tests -t .
```

**Thử độ ổn định** (chạy liền nhiều file trong một tiến trình như giao diện, theo dõi thời gian và bộ nhớ):

```powershell
python src/thu_chay_lien_tiep.py data/bo_danh_gia/hop_va_dien_thoai_dai/audio/*.wav
```

**Kiểm thử nối cả hệ thống và giao diện** (không cần mô hình nghe, vài giây):

```powershell
python src/kiem_thu_he_thong.py
```

## Các file trong src/asr

| File                    | Vai trò                                                      |
| ----------------------- | ------------------------------------------------------------ |
| `chuyen_giong_noi.py`   | **Code chính**: file ghi âm → JSON                           |
| `danh_gia_wer.py`       | Đo tỷ lệ lỗi từ (WER) so với văn bản gốc trong `data/dap_an/` |
| `chuyen_doi_model.py`   | Tạo model PhoWhisper (medium / small) cho faster-whisper, chạy một lần |
| `tai_bo_danh_gia.py`    | Tải mẫu các bộ giọng nói tiếng Việt có lời gốc (họp / gọi điện, LSVSC; tạo bộ kiểm tra giữ riêng) |
| `danh_gia_bo.py`        | Chạy ASR trên các bộ đã tải, đo WER và phân tích lỗi         |
| `ghep_file_dai.py`      | Ghép đoạn ngắn thành file dài giống cuộc họp để thử ASR      |
| `tao_bo_hop_that.py`    | Tạo bộ chấm điểm từ bản ghi họp thật của nhóm + lời gốc gõ tay (cắt đúng khúc đã gõ) |
| `kiem_thu_asr.py`       | Kiểm thử tự động (không cần tải model); tự chạy trên GitHub mỗi lần push (`.github/workflows/kiem_thu.yml`) |
| `tach_nguoi_noi.py`     | Tách người nói (pyannote community-1) và gán người A, B... cho từng chữ |
| `danh_gia_tach_nguoi.py`| Chấm tách người nói: hội thoại giả từ ViMD (DER) và họp thật có ghi tên người nói (tỉ lệ chữ gán đúng người) |

Định dạng file JSON đầu ra (hợp đồng với phần tóm tắt): xem `docs/dinh_dang_dau_ra.md`.

**Hai chế độ** (`--che-do`), số chính thức trên bộ kiểm tra giữ riêng 100 + 100 đoạn (WER tính theo âm tiết, tốc độ trên máy 2 nhân, tính bằng số lần độ dài ghi âm):

| Chế độ | Model | Họp / gọi điện | Giọng các miền | Tốc độ |
|---|---|---|---|---|
| `chinh_xac` (mặc định) | PhoWhisper-medium (VinAI) | **17,8%** | **6,7%** | 3,3x / 5,1x |
| `nhanh` | PhoWhisper-small | 22,0% | 8,3% | **1,3x / 1,8x** |
| (để so) Whisper medium, mặc định cũ | | 23,3% | 10,1% | 3,5x / 5,1x |

Cả hai chế độ đệm im lặng mỗi lượt nói, gộp các lượt nói liền nhau thành nhóm tối đa 20 giây và không dùng câu gợi ý. `nhanh_nhat` là tên cũ, giờ chạy như `nhanh`. Model PhoWhisper phải chuyển đổi một lần (`pip install torch transformers`, rồi `python src/asr/chuyen_doi_model.py` cho chế độ chính xác và `python src/asr/chuyen_doi_model.py vinai/PhoWhisper-small` cho chế độ nhanh); chưa có thì chương trình tự dùng Whisper (medium / small, lỗi nhiều hơn) và báo cách tạo.

Lần đầu chạy cần **internet** để tải model `medium` (khoảng 1,5 GB); các lần sau dùng bản đã lưu trên máy.

```powershell
python src/asr/chuyen_giong_noi.py data/audio/ten_file.mp3      # một file
python src/asr/chuyen_giong_noi.py data/audio/                  # cả thư mục
python src/asr/danh_gia_wer.py thu_nghiem hop_01 hop_02         # đo WER, nhiều file thì ra WER gộp
python src/asr/kiem_thu_asr.py                                  # kiểm thử
```

**Tiền xử lý âm thanh đang BẬT mặc định** (lọc tiếng ù dưới 90 Hz + chuẩn hóa âm lượng); giảm tạp âm (`--loc-nhieu`) thì TẮT mặc định. Hai lựa chọn này mới chỉ kiểm tra trên âm thanh tổng hợp, **chưa có số đo WER trên bản ghi thật**. Cách so sánh trên một file có đáp án trong `data/dap_an/`:

```powershell
python src/asr/chuyen_giong_noi.py data/audio/hop_01.mp3 --khong-tien-xu-ly   # tắt tiền xử lý
python src/asr/danh_gia_wer.py hop_01                                         # ghi lại WER
python src/asr/chuyen_giong_noi.py data/audio/hop_01.mp3                      # mặc định
python src/asr/danh_gia_wer.py hop_01
python src/asr/chuyen_giong_noi.py data/audio/hop_01.mp3 --loc-nhieu          # thêm giảm tạp âm
python src/asr/danh_gia_wer.py hop_01
```

Mỗi lần chạy ghi đè `data/transcripts/hop_01.json`, nên đo WER ngay sau từng lần. Các dòng `[LOẠI - ...]` in ra khi chạy là đoạn bị bỏ vì nghi Whisper "bịa chữ"; nên đọc lại để đếm câu thật bị loại oan.

### Đánh giá ASR trên nhiều giọng, nhiều kiểu nói

Vài file tự thu chưa đủ để biết ASR sai ở đâu. Hai lệnh dưới lấy ngẫu nhiên các đoạn từ bộ dữ liệu công khai có lời gốc, chạy ASR rồi phân tích lỗi:

| Bộ (tên trong lệnh)  | Nguồn trên Hugging Face                  | Có gì                                         | Tải về       |
| -------------------- | ---------------------------------------- | --------------------------------------------- | ------------ |
| `hop_va_dien_thoai`  | DataStudio/Vietnamese_ASR_TestingData    | 200 đoạn họp trực tuyến, gọi điện, nói tự nhiên | ~83 MB       |
| `phuong_ngu`         | doof-ferb/LSVSC (CC BY 4.0)              | Nhãn phương ngữ, chủ đề, giới tính, độ tuổi   | ~390 MB      |
| `tu_nhien`           | thanhnew2001/VietSuperSpeech             | Trò chuyện, vlog YouTube (lời gốc có thể do máy tạo) | vài MB |
| `vimd` (không mặc định) | nguyendv02/ViMD_Dataset (CC BY-NC-ND 4.0) | Giọng 63 tỉnh                               | ~1,3 GB      |

```powershell
pip install -r requirements.txt                   # cần pyarrow để đọc file .parquet
python src/asr/tai_bo_danh_gia.py --so-mau 30     # 30 đoạn mỗi bộ vào data/bo_danh_gia/ (không lên git)
python src/asr/danh_gia_bo.py                     # nhận dạng (cấu hình như chuyen_giong_noi.py) + báo cáo
python src/asr/danh_gia_bo.py --goi-y khong       # so sánh cách gợi ý: day_du | tu_khoa | cau_mo_dau | khong
python src/asr/danh_gia_bo.py --thu-lai day_du    # so sánh: thử lại tới nhiệt độ 1.0 như faster-whisper gốc
python src/asr/danh_gia_bo.py --khong-tien-xu-ly  # so sánh: tắt tiền xử lý âm thanh
python src/asr/danh_gia_bo.py hop_va_dien_thoai --so-sanh medium medium_chi_cau_mo_dau_gioi_han_thu_lai
                                                  # không chạy ASR: so các cấu hình đã chạy, kèm khoảng tin cậy 95%
                                                  # (khoảng chứa 0 = chênh lệch có thể chỉ do ngẫu nhiên, chưa đủ để đổi mặc định)
python src/asr/danh_gia_bo.py --kiem-sua-loi      # không chạy ASR: bảng sửa lỗi của src/tien_xu_ly sửa đúng hay sai
python src/asr/danh_gia_bo.py hop_va_dien_thoai --loc-lai medium_chi_cau_mo_dau_gioi_han_thu_lai_tung_luot
                                                  # không chạy ASR: chấm lại kết quả cũ với bộ lọc mới (ước tính nhanh)
python src/asr/danh_gia_bo.py hop_va_dien_thoai --chi-doan hop_va_dien_thoai_0000186
python src/asr/danh_gia_bo.py hop_va_dien_thoai --thong-ke-token CAU_HINH   # không chạy ASR: token lời thật mỗi lượt, giới hạn token sát nhất
python src/asr/danh_gia_bo.py hop_va_dien_thoai --token-moi-giay 12 --token-cong-them 10 --so-luong 8   # đo tốc độ
                                                  # chạy lại 1 đoạn: lỗi theo vị trí, các lượt VAD, chỉ số từng đoạn model trả về
```

- Thử model khác (cùng bộ đánh giá, so bằng `--so-sanh`):
  `--model large-v3-turbo` (faster-whisper tự tải), hoặc PhoWhisper của VinAI sau khi chuyển đổi 1 lần
  bằng `python src/asr/chuyen_doi_model.py` rồi `--model models/phowhisper-medium-ct2`.
  Chế độ từng lượt là mặc định; `--ca-file` để so với cách nhận dạng cả file như trước.
- Mẫu được chia đều theo nhóm (loại nội dung, phương ngữ, kênh) và giới hạn số đoạn cùng người nói / cùng video. Cùng `--hat-giong` thì lần nào cũng ra cùng tập đoạn, nên kết quả các lần so được với nhau.
- Chạy lại với `--so-mau` lớn hơn chỉ tải bù; file gốc đã tải giữ trong `data/bo_danh_gia/<bộ>/_tai_ve/` nên không tải lại.
- Hugging Face giới hạn số lần tải khi không đăng nhập (lỗi 429). Code tự chờ rồi thử lại; nếu vẫn hay bị, tạo token loại Read trên huggingface.co rồi chạy `$env:HF_TOKEN="hf_..."` trước lệnh tải (không đưa token lên git).
- `danh_gia_bo.py` lưu kết quả sau từng đoạn: ngắt giữa chừng rồi chạy lại sẽ làm tiếp.
- Báo cáo gồm: WER từng bộ và từng nhóm, các cặp từ hay nghe nhầm (để thêm luật sửa lỗi), từ hay bị sót / bị thêm, đoạn bị bộ lọc `[LOẠI]` cắt (để chỉnh ngưỡng), 15 đoạn sai nhiều nhất, đoạn xử lý lâu bất thường (model bị kẹt).
- Số được đưa về cùng cách viết trước khi so ("20" và "hai mươi" là một), nên WER chỉ tính lỗi nghe sai.
- Các bộ này không phải cuộc họp nhóm có chia việc, deadline: vẫn cần vài cuộc họp tự thu để đo trọn luồng đến phần tóm tắt.

**Kết quả đã đo** (model medium, CPU; 30 đoạn mỗi bộ, cùng tập đoạn cho mọi cấu hình):

| Cấu hình (`hop_va_dien_thoai`)                   | WER    | Xử lý / độ dài | Đoạn bị kẹt |
| ------------------------------------------------ | ------ | -------------- | ----------- |
| Câu mở đầu + từ khóa gợi ý (cấu hình cũ)         | 28,2%  | 5,4x           | 1           |
| Chỉ từ khóa gợi ý                                | 35,8%  | 5,6x           | 2           |
| Không gợi ý                                      | 25,8%  | 4,0x           | 0           |
| **Chỉ câu mở đầu** (mặc định mới)                | **25,6%** | 4,2x        | 1           |

| **Chỉ câu mở đầu + thử lại tới nhiệt độ 0.4** (mặc định mới) | **25,6%** | **4,0x** | **0** |

| Bộ `phuong_ngu` (30 đoạn) | Tổng | Bắc  | Trung | Nam   | Tây Nguyên | Xử lý / độ dài |
| ------------------------- | ---- | ---- | ----- | ----- | ---------- | -------------- |
| Cấu hình cũ               | 8,3% | 3,0% | 5,6%  | 11,0% | 13,9%      | 6,2x           |
| Mặc định mới              | 8,2% | 3,0% | 4,1%  | 13,2% | 13,9%      | 5,4x           |

**Mặc định mới trên 100 đoạn mỗi bộ** (7.150 từ, số liệu dùng cho báo cáo):

| Bộ                  | Từ    | WER       | Chi tiết                                                                       |
| ------------------- | ----- | --------- | ------------------------------------------------------------------------------ |
| `hop_va_dien_thoai` | 4.294 | **25,6%** | Tranh luận 8,8%, hội nghị 12,9%, thuyết trình 16,3%, họp trực tuyến 24,4%, gọi điện 58,1% |
| `phuong_ngu`        | 2.856 | **10,2%** | Bắc 8,4%, Trung 10,4%, Nam 12,6%, Tây Nguyên 12,6%                              |

Từ khóa gợi ý làm model rút câu thành dạng liệt kê ("check customer, check staff, check row"), bịa câu kiểu YouTube và bị kẹt hàng trăm giây, nên đã bỏ. Mặc định mới giữ câu mở đầu (tốt nhất cho đoạn họp trực tuyến: 23,2%) và chỉ thử lại tới nhiệt độ 0.4 (các đoạn kẹt đều ra chữ bịa hoặc trống): WER họp/gọi điện giảm 28,2% → 25,6%, chạy nhanh hơn khoảng 25%, bộ phương ngữ giữ nguyên (chênh lệch giữa các miền chỉ vài từ, trong mức dao động của 30 đoạn).

Điểm còn yếu (để cải tiến tiếp): gọi điện thoại (~58%, âm thanh băng hẹp, model bịa câu xã giao, đã có bộ lọc chặn phần lớn), giọng Nam / Tây Nguyên ("bả" → "bà", "luật" → "lục"), từ tiếng Anh chen giữa câu ("certificate" → "thiên tế"), câu nói hoàn toàn bằng tiếng Anh bị model DỊCH sang tiếng Việt (do cố định language="vi"), đôi khi mất vài từ đầu đoạn; tốc độ khoảng 4-5 lần độ dài ghi âm trên CPU.

**Thử file dài như cuộc họp** (không cần thu âm): ghép các đoạn ngắn thành file 5 phút, xen khoảng lặng ngắn/dài và tiếng ồn nền nhẹ. Lời gốc là lời các đoạn nối lại, nên vẫn đo WER chính xác; báo cáo so luôn với WER khi nghe từng đoạn ngắn.

```powershell
python src/asr/ghep_file_dai.py hop_va_dien_thoai            # 4 file x 5 phút -> bộ hop_va_dien_thoai_dai
python src/asr/danh_gia_bo.py hop_va_dien_thoai_dai
```

Kết quả lần đầu (4 file x 5 phút, cấu hình mặc định): **file dài WER 36,4%, nghe từng đoạn ngắn 27,0%** trên cùng lời. Lỗi tăng chủ yếu do **mất chữ** (841 từ bị sót so với 494 từ nghe nhầm): khi trượt cửa sổ 30 giây trên cả file, model bỏ qua cả khúc lời. Tốc độ trên file dài tốt hơn đoạn ngắn: 1,8 lần độ dài ghi âm.

| Cách nhận dạng file dài                                   | File dài WER | Mất chữ | 30 đoạn ngắn |
| --------------------------------------------------------- | ------------ | ------- | ------------ |
| Trượt cửa sổ 30 giây trên cả file (mặc định)              | 36,4%        | 841 từ  | 25,5%        |
| `--theo-khuc`: theo lô của faster-whisper                 | 47,0% (tệ hơn) | 1.486 từ | 26,8%      |
| `--tung-luot` (lần 1, tắt VAD trong từng lượt)            | **30,5%** (tốc độ 2,9x) | 568 từ | 27,7%: bằng mặc định, trừ 1 đoạn thuyết trình bị bịa câu ở đầu |
| `--tung-luot` (lần 2, bật VAD lần nữa trong từng lượt)     | 31,8% (2,9x) | 649 từ  | 29,3%: tệ hơn lần 1 ở cả hai bộ, đã bỏ |
| `--tung-luot` (lần 3, lượt ra quá ít chữ thì nhận dạng lại) | **29,9%** (3,0x) | 507 từ | **25,4%**: bằng mặc định (25,5%), đoạn bịa câu 88% -> 42% |

(Đã thử gộp các lượt nói dưới 2 giây: kết quả không đổi 30,4% / 27,8%, nên bỏ.)

### Kết quả cuối phần nghe và tách người nói

Cấu hình chốt: PhoWhisper-medium, nghe từng lượt nói (gộp tối đa 20 giây), đệm im lặng, không gợi ý, beam 5;
tách người nói bằng pyannote community-1, mặc định để máy tự đoán số người (tham số gom giọng Fb x0,5).

| Phép đo | Kết quả |
|---|---|
| Lỗi nghe, bộ kiểm tra giữ riêng: họp / hội nghị / gọi điện (100 đoạn) | **17,8%** |
| Lỗi nghe, bộ kiểm tra giữ riêng: giọng các miền (100 đoạn) | **6,7%** |
| Lỗi nghe, họp thật `hop_that` (5,4 phút, 6 người, ghi âm khó nghe; đã dùng để chỉnh) | **27,6%** (người nói rõ nhất 18,7%) |
| Lỗi nghe, họp thật mới `hop_that_02` (19,5 phút, 6 người, họp trong phòng; chưa dùng để chỉnh) | **30,4%** |
| Lỗi nghe, họp thật mới `hop_that_03` (14,1 phút, 12 người, họp trực tuyến; chưa dùng để chỉnh) | **10,8%** |
| Tách người nói, máy tự đoán số người (Fb x0,5), 3 họp thật | **98,9% / 96,9% / 96,6%** chữ gán đúng người |
| Tách người nói, 9 hội thoại ghép từ ViMD | DER **7,4%**, đoán đúng số người 8/9 khi không nhập |
| Thời gian cả hệ thống (laptop 2 nhân, 3 họp thật 5–20 phút, máy tự đoán số người) | **khoảng 5 lần độ dài** (nghe 2,5–3,2 lần, tách người 1,8–2,3 lần) |
| Chạy không cần mạng | Đạt (mô hình tải từ bản đã lưu trên máy) |

Các cách đã thử trên họp thật mà **không** giữ (đều tệ hơn 27,6%): chuẩn hóa âm lượng từng lượt (30,7%), VAD nhạy hơn
(28,7%), cắt lượt theo người nói (33,2%), tách lượt ở khoảng ngừng 0,5 giây (34,3%), tắt tiền xử lý âm thanh (34,2%),
giảm tạp âm (30,8%), beam 3 / 2 / 1 để chạy nhanh hơn (29,2% / 30,8% / 32,5%; chỉ nhanh hơn khoảng 1,2 lần).
Kết luận: phần lỗi còn lại trên họp thật nằm ở chất lượng lời nói đầu vào, không ở cách xử lý: họp trực tuyến (mỗi
người một micro, người nói phát âm rõ) chỉ sai 10,8%; họp trong phòng thu một micro, có người ngồi xa, nói nhỏ, nói
luyến sai 27–30%, đúng những chỗ người chép lời cũng phải nghe lại nhiều lần. Hai yếu tố (cách thu âm, cách nói)
trùng nhau trên các bản ghi hiện có nên chưa tách được phần của từng yếu tố.

Tách người nói khi không biết số người: Fb gốc của mô hình làm máy đếm thiếu (hop_that 6 -> 4 người, 82,4%). Hệ số
Fb x0,5 chọn trên hop_that (98,9%) rồi xác nhận trên 2 họp thật mới theo luật định trước (92,6% -> 96,9%, 90,4% ->
96,6%) nên thành mặc định; trung bình 3 họp thật 97,5%, họp 12 người tìm ra 11 người (người sót chỉ nói một câu).
Ép đúng số người lại kém hơn trên 2 họp mới (61,8%, 81,0%; trung bình 80,5%). Đã đo tách nguyên nhân: đổi bước trượt
không thay đổi gì (80,5% cả hai), nên nguyên nhân là ép số người khi có người chỉ nói một hai câu (máy tách đôi người
nói nhiều cho đủ số). Vì vậy giao diện để máy tự đoán, ô số người chỉ ở mục nâng cao; đoán sai thì dùng "Tách lại
người nói".

## Văn bản sạch: src/tien_xu_ly (Hân)

Làm sạch transcript do ASR xuất ra: sửa chữ máy nghe nhầm (vd "bích link" → deadline), bỏ từ đệm (ừm, à, nhé...), dọn dấu câu, tách từ bằng PyVi, đánh dấu câu chào hỏi/cảm ơn. Giữ nguyên từ tiếng Anh, không dịch.

```powershell
python src/tien_xu_ly/tien_xu_ly.py data/transcripts/ten_file.json   # một file
python src/tien_xu_ly/tien_xu_ly.py data/transcripts/                # cả thư mục
python src/tien_xu_ly/kiem_thu_tien_xu_ly.py                         # kiểm thử
```

Kết quả nằm trong `data/processed/<tên>.json`, mỗi câu gồm:

| Trường    | Ý nghĩa                                                                  |
| --------- | ------------------------------------------------------------------------ |
| `stt`     | Số thứ tự câu, đánh liên tục (câu chỉ có từ đệm như "Ừm." đã bị bỏ)      |
| `speaker`, `start`, `end` | Giữ nguyên từ transcript                                  |
| `goc`     | Nguyên văn ASR                                                           |
| `sach`    | Đã sửa lỗi nghe nhầm, bỏ từ đệm, dọn dấu câu                             |
| `tach_tu` | Bản `sach` đã tách từ bằng PyVi (vd `hạn_chót`, `phụ_trách`)             |
| `xa_giao` | `true` nếu câu ngắn chỉ là chào hỏi, cảm ơn, hỏi ý kiến, chào kết thúc. `false` nếu có vế giao việc, kể cả khi Whisper bỏ dấu phẩy làm câu chào dính vào câu giao việc ("Hello team bạn Tuấn sẽ làm phần API"), có động từ giao việc (sẽ, làm, nhận, gửi...) hoặc có mốc thời gian |

Phần NLP **chỉ đọc** các file này (qua `src/nlp_moi/m0_dau_vao.py`), không tự làm sạch văn bản nữa. Sửa cách làm sạch thì sửa ở `src/tien_xu_ly`, rồi chạy lại lệnh trên cho cả thư mục và commit `data/processed/`; nếu quên, kiểm thử sẽ báo file đã cũ.

| File                     | Vai trò                                                                       |
| ------------------------ | ----------------------------------------------------------------------------- |
| `lam_sach.py`            | **Code chính**: hàm `tien_xu_ly()` làm sạch danh sách câu (không đọc/ghi file) |
| `tien_xu_ly.py`          | Chạy từ dòng lệnh: transcript → `data/processed/<tên>.json`                   |
| `doc_transcript.py`      | Đọc và kiểm tra file transcript JSON (đọc được file có BOM)                   |
| `tu_dien_tien_xu_ly.py`  | Bảng sửa lỗi nghe nhầm, từ đệm, mẫu câu xã giao, cụm từ cần nối khi tách từ   |
| `kiem_thu_tien_xu_ly.py` | Kiểm thử: câu làm sạch, câu đúng không được đổi, tách từ, đọc/ghi file, phần NLP đọc được mọi file `data/processed`, `data/processed` khớp với code |

**Tên dễ nhầm:** thư mục `src/tien_xu_ly/` là toàn bộ phần làm sạch của Hân; trong đó `lam_sach.py` chứa code làm sạch, còn `tien_xu_ly.py` là lệnh chạy để ghi ra `data/processed/`.

Bảng sửa lỗi nghe nhầm hiện được viết theo các lỗi gặp khi chạy thử, chưa thống kê trên nhiều bản ghi thật; luật nào có thể đụng tên người hoặc từ có thật thì chỉ áp dụng khi có ngữ cảnh (xem ghi chú trong `tu_dien_tien_xu_ly.py`).

## Các cách chạy bước tóm tắt

Chọn ngay trên giao diện (mục **Cách tóm tắt**) hoặc đặt `che_do` trong `data/cau_hinh_may/nlp_moi.json`. Chi tiết và cách thiết lập: `docs/ghep_nlp_moi.md`.

| `che_do`      | Chạy ở đâu                                                                 | Mô hình                                                        | Văn bản cuộc họp gửi ra ngoài? |
| ------------- | -------------------------------------------------------------------------- | -------------------------------------------------------------- | ------------------------------ |
| `tai_may`     | Ngay trên máy này, qua Ollama                                              | Đặt ở `tai_may.mo_hinh`, mặc định `qwen3:8b`                   | Không                          |
| `may_chu`     | Máy chủ Kaggle, hỏng thì Colab, hỏng nữa thì OpenRouter nếu bật `du_phong_openrouter` | Qwen3-14B (4-bit) trên Kaggle/Colab; OpenRouter là mô hình khác | Có                             |
| `kaggle`      | Đẩy kernel lên Kaggle bằng công cụ dòng lệnh `kaggle`                      | Qwen3-14B (4-bit)                                              | Có                             |
| `openrouter`  | Đường ống chạy tại máy, mỗi lần gọi mô hình đi qua OpenRouter              | Các mô hình miễn phí của OpenRouter (không phải Qwen3)         | Có                             |
| `da_chay_san` | Đọc kết quả đã lưu ở `data/ket_qua_nlp_moi/`                               | Kết quả chạy trước đó (Qwen3-8B)                               | Không                          |
| `mo_phong`    | Luật đơn giản, chỉ để thử đường ống                                        | Không có mô hình thật                                          | Không                          |

Âm thanh luôn được nghe và tách người nói trên máy này, bất kể chọn cách nào ở trên.


## Các file trong src/nlp_moi

| Nhóm       | File                                  | Vai trò                                                                              |
| ---------- | ------------------------------------- | ------------------------------------------------------------------------------------ |
| Đầu vào    | `m0_dau_vao.py`                       | Đọc, kiểm tra và chuẩn hóa file văn bản sạch trong `data/processed/` (hợp đồng đầu vào) |
| Chuẩn hóa  | `so_doc_chu.py`                       | Đổi số đọc bằng chữ sang chữ số ("hai chấm năm phần trăm" → 2.5%)                     |
| Chuẩn hóa  | `tinh_ngay.py`                        | Tính ngày từ cụm thời gian ("thứ Sáu tuần sau") theo ngày họp; không chắc thì để chưa giải |
| Gộp lượt   | `m2_luot_noi.py`                      | Gộp các khối ASR thành lượt nói, chia cửa sổ                                          |
| Chạy       | `chay_pipeline.py`                    | **Code chính**: trích thẻ thông tin, trích việc, viết tóm tắt, rút gọn, chủ đề, kiểm chuỗi |
| Chạy       | `prompts.py`, `prompts_pipeline.py`   | Prompt tiếng Việt cho mô hình                                                         |
| Chạy       | `phan_tich_dau_ra.py`                 | Đọc JSON mô hình trả về, cứu phần JSON bị cắt giữa chừng                              |
| Kiểm chứng | `kiem_chuoi.py`                       | Số, ngày, tên trong kết quả phải có trong các dòng làm bằng chứng                     |
| Đánh giá   | `danh_gia.py`, `chay_baseline.py`     | Chấm điểm theo nhãn; baseline một lần gọi                                             |
| Kiểm thử   | `tests/`                              | 92 bài kiểm thử (dùng mô hình giả, không cần GPU)                                      |

Ngoài `src/nlp_moi`: `src/ket_noi_nlp_moi.py` (nối vào hệ thống, đổi định dạng cho giao diện, chọn cách chạy), `src/chay_tai_may.py` (chạy bằng Ollama trên máy), `src/chay_may_chu.py` (máy chủ Kaggle/Colab), `src/chay_openrouter.py` (OpenRouter), `src/chay_kaggle.py` (chạy kernel trên Kaggle), `src/mo_phong_nlp.py` (mô hình mô phỏng để thử đường ống).

## Đánh giá và hạn chế

Kết quả thử NLP mới (đo bằng Qwen3-8B 4-bit trên Kaggle) trên 6 cuộc họp (2 họp thật, 4 kịch bản AI), nhãn do AI soạn chưa người duyệt, một lần chạy mỗi phương pháp. Chi tiết và cách đo xem báo cáo:

| Chỉ số (trung bình 6 họp)                | Một lần gọi + kiểm chuỗi (A+) | Nhiều bước (P5) | Hybrid (P6, đang dùng) |
| ---------------------------------------- | ----------------------------- | --------------- | ---------------------- |
| Độ phủ điểm chính bắt buộc (chặt)        | 0,59                          | 0,73            | 0,73                   |
| Giữ đúng số liệu                         | 0,67                          | 0,76            | 0,69                   |
| Công việc: precision / recall việc quan trọng | 0,28 / 0,17              | 0,09 / 0,17     | 0,37 / 0,17            |
| Thời gian mỗi họp                        | 197 giây                      | 648 giây        | 586 giây               |

Lưu ý: bảng trên đo khi mô hình là Qwen3-8B. Máy chủ Kaggle/Colab nay dùng Qwen3-14B, chạy tại máy dùng mô hình đặt ở `tai_may.mo_hinh` (mặc định `qwen3:8b`), OpenRouter dùng mô hình khác hẳn; các số liệu chưa đo lại cho những cách này.

Hạn chế đã biết:

- Trích công việc vẫn yếu (recall việc quan trọng khoảng 0,17): mô hình hay coi câu đệm là việc, gộp việc, hoặc gán nhãn người nói thay vì tên người. Nên coi công việc là gợi ý cần người duyệt.
- Lỗi đảo nghĩa (ý kiến cá nhân thành sự thật, điều kiện bị đảo) không bị kiểm chuỗi bắt được; cần đọc tay mẫu.
- Mới có 2 cuộc họp thật; 30 file `hop_*` là kịch bản AI nên điểm trên chúng cao hơn thực tế.
- Tên người viết thường nên khó nhận diện; ngày họp phải lấy từ tên file hoặc cấu hình `ngay_hop` mới đổi được hạn tương đối thành ngày.
- Kaggle, Colab và OpenRouter gửi văn bản cuộc họp (không phải âm thanh) ra ngoài; chạy tại máy thì không. Kaggle/Colab mất vài phút mỗi cuộc họp, chế độ `kaggle` khoảng 10 đến 15 phút. Chế độ `kaggle` chưa được thử trên Kaggle thật; chế độ chạy tại máy chưa được thử với Ollama thật.


## Quy ước làm việc với Git

- Không code trực tiếp trên `main`. Hân code trên nhánh `han-asr-tien-xu-ly`, Anh code trên nhánh `nlp`.
- Xong một phần chạy được thì mới gộp vào `main`.
- Commit message ghi tiếng Việt, nói rõ đã làm gì.

## Tiến độ

- [x] Chọn công cụ nhận dạng giọng nói: faster-whisper, model `medium`, int8
- [x] Code chuyển ghi âm thành JSON
- [x] Tách người nói (pyannote community-1), nhãn A, B, C; đã đo trên 3 cuộc họp thật
- [x] Xử lý văn bản (`src/nlp_moi`):
  - [x] Chuẩn hóa và tách từ
  - [x] Tóm tắt
  - [x] Trích xuất thông tin
- [x] Ghép nối toàn bộ hệ thống
- [x] Giao diện
- [x] Bước tóm tắt chạy tại máy (Ollama) và chọn cách tóm tắt ngay trên giao diện
- [x] Đánh giá nhận dạng giọng nói và tách người nói (Hân)
- [ ] Đánh giá kết quả đầu ra: tóm tắt, trích xuất trên cuộc họp thật (Anh)


## Demo: mở file .bat, chọn cách tóm tắt, thêm ghi âm, bấm Tóm tắt (tự xử lý bên trong)

Chuẩn bị MỘT LẦN, tùy cách tóm tắt sẽ dùng khi demo:
- **Chạy tại máy:** cài Ollama và tải mô hình (`ollama pull qwen3:8b`, hoặc mô hình khác đặt ở `tai_may.mo_hinh`). Không cần tài khoản hay mạng cho bước tóm tắt.
- **Máy chủ Kaggle/Colab** (`che_do = may_chu`): mở sẵn máy chủ trước buổi demo, xem `docs/ghep_nlp_moi.md` (Colab có `colab/Colab_may_chu_NLP.ipynb`).
- **Kaggle kernel** (`che_do = kaggle`, cần Internet và tài khoản Kaggle đã xác minh số điện thoại, có file `kaggle.json` trong thư mục `.kaggle` của người dùng): chạy `Cai_dat_demo_mot_lan.bat` để đẩy mã NLP lên Kaggle thành dataset và đặt `che_do = kaggle`; chạy lại khi mã trong `src/nlp_moi` đổi.
- Chung: `Chay_thu_truoc_demo.bat` - kéo thả file ghi âm sẽ dùng khi demo vào file này để chạy thử trọn vẹn một lần.

Lúc demo: mở `Mo_tom_tat_cuoc_hop.bat`. Ở khung bên trái, mục **Cách tóm tắt**: chọn *Theo cấu hình máy* (cách ghi trong `data/cau_hinh_may/nlp_moi.json`) hoặc *Chạy tại máy (không gửi ra ngoài)*; rồi thêm ghi âm, bấm **Tóm tắt cuộc họp**. Hệ thống tự làm tuần tự: kiểm tra cách tóm tắt đã chọn (vài giây, lỗi thì báo ngay) → nghe và tách người nói → làm sạch → tóm tắt → hiện kết quả.
- Gặp lại ĐÚNG file ghi âm đã chạy thử (cùng nội dung, cùng cấu hình, cùng phiên bản mã), hệ thống dùng lại kết quả đã có và hiện dòng thông báo; kết quả ra ngay. Kết quả chạy tại máy chỉ được dùng lại cho đúng mô hình đã chạy. Xóa `data/cache_demo` để ép xử lý lại.
- File ghi âm MỚI chạy toàn bộ: thời gian nghe phụ thuộc máy (khoảng 5 lần độ dài ghi âm trên máy 4GB không GPU) cộng thời gian tóm tắt: chạy tại máy vài phút đến hơn mười phút tùy cấu hình (chưa đo trên máy demo); máy chủ Kaggle/Colab vài phút (đo trước đây khoảng 8 phút cho họp 90 câu bằng Qwen3-8B, chưa đo lại với 14B); Kaggle kernel khoảng 10 đến 15 phút (ước lượng). Chưa đo thời gian trọn vẹn cả hai phần.
- Chế độ `kaggle` (đẩy kernel bằng công cụ `kaggle`) mới chỉ được thử với công cụ `kaggle` giả. Chế độ chạy tại máy mới được thử với Ollama giả (kiểm thử `src/kiem_thu_tai_may.py`); chưa ghi nhận lần chạy với Ollama thật.
