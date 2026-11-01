# -*- coding: utf-8 -*-
"""
Tách người nói (ai nói lúc nào) rồi gán người nói cho từng chữ của phần nhận dạng.

Công cụ: pyannote.audio 4 với mô hình pyannote/speaker-diarization-community-1 (CC BY 4.0).
Chọn vì là bộ tách người nói mã nguồn mở được dùng rộng rãi nhất, có số đo công khai trên nhiều bộ
ghi âm họp (AMI, AliMeeting, AISHELL-4) và chạy được trên CPU. Mô hình nằm sau trang "đồng ý điều
khoản" của Hugging Face: phải đăng nhập, bấm đồng ý một lần trên trang mô hình, rồi máy có token
(`hf auth login` hoặc biến môi trường HF_TOKEN). Tải một lần, các lần sau dùng bản đã lưu trên máy.

Thư viện này nặng (torch...) nên KHÔNG nằm trong requirements.txt (kiểm thử trên GitHub không cần):
    pip install -r requirements_tach_nguoi.txt
Thiếu thư viện hoặc chưa có quyền tải mô hình thì chuyen_giong_noi.py vẫn chạy, mọi câu gán người "A".

Cách gán người cho chữ:
    1. pyannote trả các khoảng (bắt đầu, kết thúc, người nói). Dùng bản "exclusive" (mỗi lúc chỉ một
       người, dành sẵn cho việc ghép với chữ nhận dạng) thay vì bản có nói chồng.
    2. Mỗi chữ thuộc người có khoảng trùng với chữ đó nhiều nhất; chữ không trùng khoảng nào thì lấy
       người có khoảng gần nhất (trong 1 giây), không có thì lấy theo chữ bên cạnh.
    3. Làm mượt: một cụm chữ rất ngắn (<= 2 chữ, < 0,6 giây) bị gán khác người, kẹp giữa hai cụm cùng
       một người, thì gán theo người đó (thường là lệch mốc thời gian, không phải đổi người thật).
    4. Đổi nhãn sang A, B, C... theo thứ tự người lên tiếng trước.
Tách câu (chuyen_giong_noi.tach_cau) luôn ngắt câu ở chỗ đổi người.
"""
import json
import os
import warnings
from collections import Counter
from pathlib import Path

MO_HINH_MAC_DINH = "pyannote/speaker-diarization-community-1"
TAN_SO_MAU = 16000
KHOANG_GAN_NHAT_TOI_DA = 1.0   # chữ không trùng khoảng nào: nhận người có khoảng cách xa nhất 1 giây
DAO_TOI_DA_SO_TU = 2           # làm mượt: cụm lạc người tối đa 2 chữ...
DAO_TOI_DA_GIAY = 0.6          # ...và ngắn hơn 0,6 giây

# Khi KHÔNG biết số người, nhân tham số Fb của bước gom giọng VBx với hệ số này. Fb mặc định (0,8) làm máy đếm
# thiếu. Chọn x0,5 trên hop_that (28/10: 82,4% -> 98,9% chữ đúng người, hội thoại giả DER không đổi 6,4%), rồi
# XÁC NHẬN trên 2 họp thật mới chưa dùng để chỉnh (01/11, luật định trước): hop_that_02 92,6% -> 96,9%, hop_that_03
# 90,4% -> 96,6% (trung bình 91,5% -> 96,8%) -> đổi mặc định. Biết số người thì luôn dùng Fb gốc.
HE_SO_FB_KHI_TU_DOAN = 0.5

# Thông số tốc độ đã chọn cho RIÊNG máy này (do `danh_gia_tach_nguoi.py toc_do` đo rồi ghi ra).
# Tốc độ phụ thuộc máy nên không ghi cứng trong code; không có file thì dùng mặc định của pyannote.
TEP_TOC_DO_MAY = Path(__file__).resolve().parents[2] / "data" / "cau_hinh_may" / "toc_do_tach_nguoi.json"


class LoiTachNguoi(Exception):
    pass


def thong_so_toc_do(pipeline):
    """Các thông số ảnh hưởng tốc độ của pipeline pyannote (để in ra và so sánh)."""
    tt = {}
    for khoa in ("embedding_batch_size", "segmentation_batch_size"):
        if hasattr(pipeline, khoa):
            tt[khoa] = getattr(pipeline, khoa)
    phan_doan = getattr(pipeline, "_segmentation", None)
    if phan_doan is not None and getattr(phan_doan, "duration", None):
        tt["buoc_cua_so"] = round(phan_doan.step / phan_doan.duration, 3)   # tỉ lệ so với cửa sổ 10 giây
    return tt


def doc_toc_do_may(tep=None):
    """{"lo", "buoc", "luong", "buoc_biet_so_nguoi"} đã chọn cho máy này, hoặc {} nếu chưa đo / file hỏng.
    buoc_biet_so_nguoi: bước trượt cửa sổ dùng RIÊNG khi người dùng nhập số người nói (đo: bước lớn hơn
    nhanh gấp đôi mà không kém khi biết số người, nhưng kém hẳn khi máy phải tự đoán số người)."""
    tep = Path(tep or TEP_TOC_DO_MAY)
    try:
        du_lieu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: du_lieu.get(k) for k in ("lo", "buoc", "luong", "buoc_biet_so_nguoi") if du_lieu.get(k)}


def ghi_toc_do_may(lo=None, buoc=None, luong=None, ghi_chu="", tep=None, **them):
    """Ghi thông số tốc độ của máy. Các khóa khác (them, vd buoc_biet_so_nguoi) được giữ nếu không truyền."""
    tep = Path(tep or TEP_TOC_DO_MAY)
    tep.parent.mkdir(parents=True, exist_ok=True)
    try:
        cu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cu = {}
    moi = {"lo": lo, "buoc": buoc, "luong": luong, "ghi_chu": ghi_chu}
    for khoa in ("buoc_biet_so_nguoi", "ghi_chu_buoc_biet_so_nguoi"):
        if khoa in them or khoa in cu:
            moi[khoa] = them.get(khoa, cu.get(khoa))
    tep.write_text(json.dumps(moi, ensure_ascii=False, indent=2), encoding="utf-8")
    return tep


def doi_buoc_biet_so_nguoi(buoc=None, ghi_chu="", tep=None):
    """Ghi (hoặc xóa khi buoc=None) bước trượt dùng riêng khi biết số người, giữ nguyên các thông số khác."""
    tep = Path(tep or TEP_TOC_DO_MAY)
    try:
        cu = json.loads(tep.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cu = {}
    cu["buoc_biet_so_nguoi"] = buoc
    cu["ghi_chu_buoc_biet_so_nguoi"] = ghi_chu
    tep.parent.mkdir(parents=True, exist_ok=True)
    tep.write_text(json.dumps(cu, ensure_ascii=False, indent=2), encoding="utf-8")
    return tep


def dat_toc_do(pipeline, lo=None, buoc=None):
    """lo: số mẩu xử lý cùng lúc (batch) cho cả phân đoạn lẫn trích đặc trưng giọng; pyannote mặc định 1,
    rất phí trên CPU. Không đổi kết quả, chỉ đổi tốc độ.
    buoc: bước trượt cửa sổ phân đoạn, tính theo tỉ lệ cửa sổ (mặc định 0,1 = trượt 1 giây trên cửa sổ
    10 giây). Lớn hơn thì nhanh hơn nhưng có thể kém chính xác hơn -> phải đo trước khi dùng."""
    if lo:
        if hasattr(pipeline, "embedding_batch_size"):
            pipeline.embedding_batch_size = int(lo)
        if hasattr(pipeline, "segmentation_batch_size"):
            pipeline.segmentation_batch_size = int(lo)
    phan_doan = getattr(pipeline, "_segmentation", None)
    if buoc and phan_doan is not None and getattr(phan_doan, "duration", None):
        phan_doan.step = float(buoc) * phan_doan.duration
    return thong_so_toc_do(pipeline)


# ======================================================================
# TẢI MÔ HÌNH VÀ CHẠY
# ======================================================================
def da_luu_tren_may(ten):
    """Mô hình đã tải về bộ nhớ đệm Hugging Face của máy chưa (để chạy không cần mạng)."""
    if os.path.isdir(ten):
        return True
    try:
        from huggingface_hub import try_to_load_from_cache
        return isinstance(try_to_load_from_cache(ten, "config.yaml"), str)
    except Exception:
        return False


def _tai_pipeline(ten, token, khong_mang):
    """Tải pipeline; khong_mang=True: chỉ dùng bản đã lưu trên máy, không gọi mạng."""
    import huggingface_hub.constants as hf_hang_so
    from pyannote.audio import Pipeline
    cu = hf_hang_so.HF_HUB_OFFLINE
    hf_hang_so.HF_HUB_OFFLINE = bool(khong_mang) or cu
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return Pipeline.from_pretrained(ten, token=token)
    finally:
        hf_hang_so.HF_HUB_OFFLINE = cu


def nap_mo_hinh(ten=MO_HINH_MAC_DINH, so_luong=None, toc_do_may=True, bao=None):
    """Tải pipeline pyannote. Báo lỗi rõ ràng (LoiTachNguoi) khi thiếu thư viện / chưa có quyền.
    Đã có bản lưu trên máy thì tải KHÔNG cần mạng (demo không phụ thuộc wifi); hỏng thì mới lên mạng.
    toc_do_may: áp thông số tốc độ đã đo cho máy này (TEP_TOC_DO_MAY) nếu có."""
    os.environ["PYANNOTE_METRICS_ENABLED"] = "0"   # tắt gửi thống kê sử dụng của pyannote
    try:
        with warnings.catch_warnings():
            # pyannote cảnh báo khi torchcodec (giải mã file âm thanh) không chạy được. Không sao:
            # ở đây đưa thẳng sóng âm đã đọc sẵn vào, không cần torchcodec.
            warnings.simplefilter("ignore")
            import torch
            from pyannote.audio import Pipeline  # noqa: F401
    except ImportError as loi:
        raise LoiTachNguoi(f"chưa cài thư viện tách người nói ({loi.name}). "
                           "Chạy:  pip install -r requirements_tach_nguoi.txt")
    toc_do = doc_toc_do_may() if toc_do_may else {}
    if toc_do.get("luong") or so_luong:
        torch.set_num_threads(int(toc_do.get("luong") or so_luong))
    token = (os.environ.get("HF_TOKEN") or "").strip() or None
    pipeline, loi_cuoi = None, None
    lan_thu = ([True] if da_luu_tren_may(ten) else []) + [False]
    for khong_mang in lan_thu:
        try:
            pipeline = _tai_pipeline(ten, token, khong_mang)
        except Exception as loi:
            loi_cuoi = loi
            pipeline = None
        if pipeline is not None:
            if bao:
                bao("tải từ bản đã lưu trên máy (không cần mạng)" if khong_mang else "tải qua mạng")
            break
    if pipeline is None and loi_cuoi is not None:
        noi_dung = f"{type(loi_cuoi).__name__}: {loi_cuoi}"
        goi_y = ""
        if any(k in noi_dung for k in ("401", "403", "gated", "Gated", "restricted", "authenticated", "token")):
            goi_y = (f"\n  Cần: (1) đăng nhập huggingface.co, mở trang https://huggingface.co/{ten} và bấm đồng ý "
                     "điều khoản; (2) máy có token: chạy `hf auth login` hoặc đặt biến môi trường HF_TOKEN.")
        raise LoiTachNguoi(f"không tải được mô hình {ten}: {noi_dung[:300]}{goi_y}")
    if pipeline is None:
        raise LoiTachNguoi(f"không tải được mô hình {ten} (chưa bấm đồng ý điều khoản trên Hugging Face, "
                           "hoặc máy chưa có token)")
    if toc_do:
        dat_toc_do(pipeline, toc_do.get("lo"), toc_do.get("buoc"))
    # tach() dùng bước riêng khi biết số người; ghi lại bước thường để đổi qua lại giữa các lần chạy
    try:
        pipeline._buoc_thuong = thong_so_toc_do(pipeline).get("buoc_cua_so")
        pipeline._buoc_biet_so_nguoi = toc_do.get("buoc_biet_so_nguoi")
    except AttributeError:   # đối tượng không gắn thêm thuộc tính được: chạy như bình thường, không đổi bước
        pass
    return pipeline


def dat_fb(pipeline, he_so):
    """Đặt Fb của bước gom giọng = Fb gốc x he_so (nhớ Fb gốc ở lần gọi đầu). Mô hình không có Fb thì bỏ qua."""
    gom = getattr(pipeline, "clustering", None)
    if gom is None or not hasattr(gom, "Fb"):
        return
    try:
        if not hasattr(pipeline, "_fb_goc"):
            pipeline._fb_goc = float(gom.Fb)
        gom.Fb = pipeline._fb_goc * float(he_so)
    except (AttributeError, TypeError, ValueError):
        pass


def tach(song_am, pipeline, so_nguoi=None, toi_thieu=None, toi_da=None, theo_doi=None, he_so_fb=None):
    """Chạy tách người nói trên sóng âm 16 kHz (numpy). Trả [(bắt đầu, kết thúc, nhãn gốc)] theo thời gian.
    theo_doi: hàm (tên bước, đã xong, tổng) để báo tiến độ (giao diện), có thể None.
    he_so_fb: hệ số Fb khi không biết số người (None = HE_SO_FB_KHI_TU_DOAN); biết số người thì luôn dùng Fb gốc."""
    import numpy as np
    import torch

    tham_so = {}
    if so_nguoi:
        tham_so["num_speakers"] = int(so_nguoi)
    else:
        if toi_thieu:
            tham_so["min_speakers"] = int(toi_thieu)
        if toi_da:
            tham_so["max_speakers"] = int(toi_da)
    buoc_thuong = getattr(pipeline, "_buoc_thuong", None)
    buoc_rieng = getattr(pipeline, "_buoc_biet_so_nguoi", None)
    if buoc_thuong and buoc_rieng:   # chỉ đổi khi máy có bước riêng cho trường hợp biết số người
        dat_toc_do(pipeline, buoc=buoc_rieng if so_nguoi else buoc_thuong)
    dat_fb(pipeline, 1.0 if so_nguoi else (HE_SO_FB_KHI_TU_DOAN if he_so_fb is None else he_so_fb))
    song = torch.from_numpy(np.ascontiguousarray(song_am, dtype=np.float32)).unsqueeze(0)
    if theo_doi is not None:
        def hook(ten_buoc, _san_pham, file=None, completed=None, total=None):
            theo_doi(ten_buoc, completed, total)
        tham_so["hook"] = hook
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ket_qua = pipeline({"waveform": song, "sample_rate": TAN_SO_MAU}, **tham_so)
    return cac_khoang(ket_qua)


def cac_khoang(ket_qua):
    """Lấy danh sách khoảng từ kết quả pyannote (bản 4: DiarizeOutput; bản 3: Annotation)."""
    if hasattr(ket_qua, "exclusive_speaker_diarization"):
        bang = ket_qua.exclusive_speaker_diarization
    elif hasattr(ket_qua, "speaker_diarization"):
        bang = ket_qua.speaker_diarization
    else:
        bang = ket_qua
    khoang = [(float(doan.start), float(doan.end), str(nhan))
              for doan, _, nhan in bang.itertracks(yield_label=True) if doan.end > doan.start]
    return sorted(khoang)


# ======================================================================
# GÁN NGƯỜI NÓI CHO CHỮ (không cần pyannote, kiểm thử được)
# ======================================================================
def nguoi_cua_tu(bat_dau, ket_thuc, cac_luot):
    """Người có khoảng trùng chữ nhiều nhất; không trùng thì người có khoảng gần nhất (<= 1 giây)."""
    trung = Counter()
    for b, k, nhan in cac_luot:
        do_trung = min(ket_thuc, k) - max(bat_dau, b)
        if do_trung > 0:
            trung[nhan] += do_trung
    if trung:
        return trung.most_common(1)[0][0]
    giua = (bat_dau + ket_thuc) / 2
    gan_nhat, khoang_cach = None, KHOANG_GAN_NHAT_TOI_DA
    for b, k, nhan in cac_luot:
        cach = b - giua if giua < b else giua - k if giua > k else 0.0
        if cach <= khoang_cach:
            gan_nhat, khoang_cach = nhan, cach
    return gan_nhat


def dien_cho_trong(nhan):
    """Chữ chưa có người (None): lấy theo chữ ngay trước, đầu danh sách thì theo chữ ngay sau."""
    ket_qua = list(nhan)
    truoc = None
    for i, n in enumerate(ket_qua):
        if n is None:
            ket_qua[i] = truoc
        else:
            truoc = n
    sau = None
    for i in range(len(ket_qua) - 1, -1, -1):
        if ket_qua[i] is None:
            ket_qua[i] = sau
        else:
            sau = ket_qua[i]
    return ket_qua


def lam_muot(nhan, cac_tu):
    """Cụm chữ rất ngắn bị gán người khác, kẹp giữa hai cụm cùng một người -> gán theo người đó."""
    ket_qua = list(nhan)
    cum = []  # [(nhãn, vị trí đầu, vị trí cuối)]
    for i, n in enumerate(ket_qua):
        if cum and cum[-1][0] == n:
            cum[-1] = (n, cum[-1][1], i)
        else:
            cum.append((n, i, i))
    for j in range(1, len(cum) - 1):
        n, dau, cuoi = cum[j]
        ngan = (cuoi - dau + 1 <= DAO_TOI_DA_SO_TU
                and cac_tu[cuoi].end - cac_tu[dau].start < DAO_TOI_DA_GIAY)
        if ngan and cum[j - 1][0] == cum[j + 1][0] != n:
            for i in range(dau, cuoi + 1):
                ket_qua[i] = cum[j - 1][0]
    return ket_qua


def ten_nhan(thu_tu):
    """0 -> A, 1 -> B, ..., 25 -> Z, 26 -> A2..."""
    chu = chr(ord("A") + thu_tu % 26)
    return chu if thu_tu < 26 else f"{chu}{thu_tu // 26 + 1}"


def doi_ten_nhan(nhan):
    """Đổi nhãn gốc (SPEAKER_03...) sang A, B, C theo thứ tự lên tiếng."""
    bang = {}
    for n in nhan:
        if n not in bang:
            bang[n] = ten_nhan(len(bang))
    return [bang[n] for n in nhan]


def gan_nguoi_noi(cac_tu, cac_luot):
    """Gán người nói cho từng chữ. Trả danh sách nhãn A, B... cùng độ dài với cac_tu."""
    if not cac_tu:
        return []
    if not cac_luot:
        return ["A"] * len(cac_tu)
    nhan = dien_cho_trong([nguoi_cua_tu(t.start, t.end, cac_luot) for t in cac_tu])
    if nhan[0] is None:   # không chữ nào gần khoảng nào
        return ["A"] * len(cac_tu)
    return doi_ten_nhan(lam_muot(nhan, cac_tu))
