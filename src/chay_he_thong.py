# -*- coding: utf-8 -*-
"""
Chạy CẢ HỆ THỐNG trên một file ghi âm: một lệnh, từ âm thanh ra bản tóm tắt.

    file ghi âm
      -> [src/asr, Hân]        chép lời + tách người nói      -> data/transcripts/<tên>.json
      -> [src/tien_xu_ly, Hân] làm sạch văn bản               -> data/processed/<tên>.json
      -> [src/nlp_moi]         chủ đề, nội dung chính, việc cần làm (nối qua src/ket_noi_nlp_moi.py) -> outputs/<tên>.json, .md

File này chỉ NỐI các phần lại, không sửa logic phần nào. Giao diện (src/giao_dien.py) cũng gọi hàm
chay() ở đây, nên chạy dòng lệnh và chạy trên giao diện ra kết quả giống hệt.

Cách dùng:
    python src/chay_he_thong.py data/audio/hop_01.mp3
    python src/chay_he_thong.py data/audio/hop_01.mp3 --so-nguoi 4
    python src/chay_he_thong.py data/transcripts/hop_01.json     (đã có bản chép lời: bỏ qua bước nghe)
    python src/chay_he_thong.py data/audio/hop_01.mp3 --tach-lai-nguoi --so-nguoi 5   (chỉ tách lại người nói)
"""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

THU_MUC_GOC = Path(__file__).resolve().parents[1]
THU_MUC_SRC = THU_MUC_GOC / "src"
for thu_muc in ("asr", "tien_xu_ly"):
    if str(THU_MUC_SRC / thu_muc) not in sys.path:
        sys.path.insert(0, str(THU_MUC_SRC / thu_muc))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Thông số tốc độ tách người nói: không ghi ở đây. `danh_gia_tach_nguoi.py toc_do` đo trên máy rồi ghi
# data/cau_hinh_may/toc_do_tach_nguoi.json, tach_nguoi_noi.nap_mo_hinh tự đọc file đó.

_bo_nho = {}   # model đã tải, dùng lại giữa các lần chạy (giao diện chạy nhiều file không phải tải lại)


def nap_module(ten, tep):
    """Nạp module theo đường dẫn file với tên riêng (tránh trùng tên module giữa các thư mục)."""
    spec = importlib.util.spec_from_file_location(ten, tep)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def nap_model_nghe(bao=print):
    if "nghe" not in _bo_nho:
        import chuyen_giong_noi as asr
        from faster_whisper import WhisperModel
        model, dem_im_lang, goi_y, canh_bao = asr.chon_che_do("chinh_xac")
        if canh_bao:
            bao(f"⚠ {canh_bao}")
        if asr.loi_thu_muc_model(model):
            raise RuntimeError(asr.loi_thu_muc_model(model))
        bao("Đang tải mô hình nghe (PhoWhisper)...")
        try:
            _bo_nho["nghe"] = (WhisperModel(str(model), device="cpu", compute_type=asr.KIEU_TINH,
                                            cpu_threads=asr.SO_LUONG_CPU), dem_im_lang, goi_y)
        except (RuntimeError, MemoryError) as loi:
            if not isinstance(loi, MemoryError) and "alloc" not in str(loi).lower():
                raise
            # Hết RAM khi tải model lớn: lùi sang model nhỏ hơn (PhoWhisper-small nếu đã chuyển, không thì Whisper small), nói rõ trên màn hình
            nho, dem_nho, goi_nho, canh_bao_nho = asr.chon_che_do("nhanh")
            if str(nho) == str(model):
                raise RuntimeError("Không đủ bộ nhớ để tải mô hình nghe. Đóng bớt chương trình (trình duyệt, VS Code...) "
                                   "hoặc tăng bộ nhớ ảo Windows rồi chạy lại.") from loi
            bao(f"⚠ Không đủ RAM để tải mô hình nghe lớn ({loi}). Tạm dùng mô hình nhỏ hơn: {Path(str(nho)).name}; "
                "độ chính xác thấp hơn một chút. Muốn dùng mô hình lớn: đóng bớt chương trình rồi chạy lại.")
            try:
                _bo_nho["nghe"] = (WhisperModel(str(nho), device="cpu", compute_type=asr.KIEU_TINH,
                                                cpu_threads=asr.SO_LUONG_CPU), dem_nho, goi_nho)
            except (RuntimeError, MemoryError) as loi2:
                raise RuntimeError("Không đủ bộ nhớ để tải mô hình nghe, kể cả bản nhỏ. Đóng bớt chương trình "
                                   "hoặc tăng bộ nhớ ảo Windows (xem hướng dẫn) rồi chạy lại.") from loi2
    return _bo_nho["nghe"]


def nap_model_tach_nguoi(bao=print):
    """Trả pipeline pyannote, hoặc None nếu máy chưa cài / chưa có quyền (vẫn chạy, mọi câu là A)."""
    if "tach" not in _bo_nho:
        import chuyen_giong_noi as asr
        tnn = asr.tnn
        bao("Đang tải mô hình tách người nói (pyannote)...")
        try:
            pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, asr.SO_LUONG_CPU, bao=lambda s: bao(f"  ({s})"))
        except tnn.LoiTachNguoi as loi:
            bao(f"⚠ Không tách người nói được: {loi}. Vẫn chạy, mọi câu gán người A.")
            pipeline = None
        _bo_nho["tach"] = pipeline
    return _bo_nho["tach"]


THU_MUC_CACHE = THU_MUC_GOC / "data" / "cache_demo"
GIAY_PHAT_LAI = 1.5           # khi mở lại kết quả đã lưu: mỗi giai đoạn hiện chừng này giây để người xem thấy các bước (KHÔNG phải thời gian xử lý thật)
PHIEN_BAN_NOI = "noi_v3"      # tăng khi đổi cách ghép/đổi định dạng kết quả để không dùng nhầm kết quả cũ


def _kiem_tra_openrouter(cau_hinh, bao=print):
    orr = nap_module("chay_openrouter", THU_MUC_SRC / "chay_openrouter.py")
    try:
        bao("OpenRouter sẵn sàng: " + orr.kiem_tra_san_sang(cau_hinh))
    except orr.LoiOpenRouter as loi:
        raise RuntimeError(f"NLP mới chưa chạy được: OpenRouter chưa sẵn sàng: {loi}") from loi


def kiem_tra_nlp_truoc(bao=print):
    """Kiểm tra NHANH bước tóm tắt có chạy được không TRƯỚC khi nghe (nghe mất nhiều phút, không để lỗi Kaggle đến sau mới biết)."""
    kn = nap_module("ket_noi_nlp_moi", THU_MUC_SRC / "ket_noi_nlp_moi.py")
    try:
        cau_hinh = kn.doc_cau_hinh()
    except kn.NlpMoiKhongSanSang as loi:
        raise RuntimeError(f"NLP mới chưa chạy được: {loi}") from loi
    if cau_hinh.get("che_do") == "openrouter":
        _kiem_tra_openrouter(cau_hinh, bao)
        return
    if cau_hinh.get("che_do") == "tai_may":
        tm = nap_module("chay_tai_may", THU_MUC_SRC / "chay_tai_may.py")
        try:
            bao("Mô hình trên máy sẵn sàng: " + tm.kiem_tra_san_sang(cau_hinh))
        except tm.LoiTaiMay as loi:
            raise RuntimeError(f"NLP mới chưa chạy được: {loi}") from loi
        return
    if cau_hinh.get("che_do") == "may_chu":
        mc = nap_module("chay_may_chu", THU_MUC_SRC / "chay_may_chu.py")
        # Thử lần lượt Kaggle -> Colab (đúng thứ tự mà bước tóm tắt sẽ thử), chỉ khi hết máy chủ mới tính đến OpenRouter.
        url, ten_may, loi_tung_may = None, None, []
        for ten, con in kn.cac_may_chu(cau_hinh):
            try:
                url, ten_may = mc.kiem_tra_san_sang(con), ten
                break
            except mc.LoiMayChu as loi:
                loi_tung_may.append(f"{ten}: {loi}")
        if url is None:
            loi_gop = "; ".join(loi_tung_may)
            if cau_hinh.get("du_phong_openrouter"):
                bao(f"⚠ Chưa có máy chủ NLP nào sẵn sàng ({loi_gop}). Bước tóm tắt sẽ chạy bằng OpenRouter (dự phòng).")
                _kiem_tra_openrouter(cau_hinh, bao)
                return
            raise RuntimeError(f"NLP mới chưa chạy được: chưa có máy chủ NLP nào sẵn sàng ({loi_gop})")
        if loi_tung_may:
            bao(f"⚠ Máy chủ {loi_tung_may[0]}. Dùng máy chủ {ten_may} thay thế.")
        bao(f"Máy chủ {ten_may} sẵn sàng ({url}).")
        if cau_hinh.get("du_phong_openrouter") and not nap_module("chay_openrouter", THU_MUC_SRC / "chay_openrouter.py").doc_cau_hinh_openrouter(cau_hinh)[0]:
            bao("⚠ du_phong_openrouter đang bật nhưng chưa có API key OpenRouter: nếu Kaggle chết giữa chừng sẽ không có đường lui.")
        return
    if cau_hinh.get("che_do") != "kaggle":
        return
    kg = nap_module("chay_kaggle", THU_MUC_SRC / "chay_kaggle.py")
    try:
        ma = kg.kiem_tra_san_sang(cau_hinh)
    except kg.LoiKaggle as loi:
        if cau_hinh.get("du_phong_openrouter"):
            bao(f"⚠ Kaggle chưa sẵn sàng ({loi}). Bước tóm tắt sẽ chạy bằng OpenRouter (dự phòng).")
            _kiem_tra_openrouter(cau_hinh, bao)
            return
        raise RuntimeError(f"NLP mới chưa chạy được: Kaggle chưa sẵn sàng: {loi}") from loi
    bao(f"Kaggle sẵn sàng ({ma}).")


def _khoa_cache(duong_dan, so_nguoi):
    """Khóa theo NỘI DUNG file ghi âm + số người + cấu hình tóm tắt + phiên bản mã; đổi bất kỳ thứ gì thì không dùng lại.
    KHÔNG gồm che_do: kết quả tạo bằng da_chay_san hay kaggle đều mở lại được (mô phỏng thì không bao giờ lưu/mở)."""
    kn = nap_module("ket_noi_nlp_moi", THU_MUC_SRC / "ket_noi_nlp_moi.py")
    cau_hinh = kn.doc_cau_hinh()
    if not cau_hinh.get("dung_lai_ket_qua", True) or cau_hinh.get("che_do") == "mo_phong":
        return None
    phien_ban = kn._nap_nlp_moi()[1].PHIEN_BAN
    if cau_hinh.get("che_do") == "tai_may":      # chạy thử trên máy: không phát lại kết quả của Kaggle/mô hình khác
        phien_ban = "%s|tai_may|%s" % (phien_ban, (cau_hinh.get("tai_may") or {}).get("mo_hinh"))
    h = hashlib.sha1()
    with open(duong_dan, "rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    h.update(("|%s|%s|%s|%s|%s|%s" % (so_nguoi, cau_hinh.get("cach_viec"), cau_hinh.get("toi_da_cau"),
                                    cau_hinh.get("ngay_hop"), phien_ban, PHIEN_BAN_NOI)).encode("utf-8"))
    return h.hexdigest()


def _doc_cache(khoa):
    tep = THU_MUC_CACHE / (khoa + ".json")
    try:
        d = json.loads(tep.read_text(encoding="utf-8"))
        kq = {k: THU_MUC_GOC / d[k] for k in ("transcript", "van_ban_sach", "ket_qua_json", "ket_qua_md")}
        if not all(v.exists() for v in kq.values()):
            return None
        kq["ket_qua"] = json.loads(kq["ket_qua_json"].read_text(encoding="utf-8"))
        goc = {k: float(v) for k, v in (d.get("thoi_gian") or {}).items()}
        kq["thoi_gian"] = goc                                                # thời gian từng bước của LẦN CHẠY GỐC
        kq["dung_lai"] = {"thoi_gian_goc": goc, "tong_giay_goc": (sum(goc.values()) or None) if "tom_tat" in goc else None}   # chỉ có tổng khi ghi đủ cả bước tóm tắt
        return kq
    except (OSError, ValueError, KeyError):
        return None


def _ghi_cache(khoa, kq):
    try:
        THU_MUC_CACHE.mkdir(parents=True, exist_ok=True)
        d = {k: Path(kq[k]).resolve().relative_to(THU_MUC_GOC).as_posix() for k in ("transcript", "van_ban_sach", "ket_qua_json", "ket_qua_md")}
        d["thoi_gian"] = {k: round(float(v), 1) for k, v in (kq.get("thoi_gian") or {}).items()}
        (THU_MUC_CACHE / (khoa + ".json")).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, ValueError):
        pass              # không ghi được bộ nhớ đệm thì thôi, kết quả vẫn trả bình thường


def _phat_lai(cu, bao, nghi=None):
    """Mở lại kết quả đã lưu NHƯNG vẫn cho người xem thấy đủ các bước, và nói thẳng đây là kết quả của lần chạy trước (không giả vờ đang xử lý)."""
    nghi = nghi or time.sleep
    goc = (cu.get("dung_lai") or {}).get("thoi_gian_goc") or {}
    ten = {"nghe": "nghe và tách người nói", "tach_lai_nguoi": "tách lại người nói", "lam_sach": "làm sạch văn bản", "tom_tat": "tóm tắt"}
    chi_tiet = ", ".join("%s %d giây" % (ten.get(k, k), round(v)) for k, v in goc.items())
    bao("⚠ Đã có kết quả xử lý đầy đủ từ lần chạy trước của chính file ghi âm này: hệ thống phát lại các bước và mở kết quả đã lưu, "
        "không chạy lại." + ((" Thời gian đã ghi ở lần chạy gốc: " + chi_tiet + ".") if chi_tiet else ""))
    for dong in ("Bước 1/3: nghe và chuyển thành văn bản (kết quả đã xử lý trước)...",
                 "Bước 1/3: tách lại người nói (kết quả đã xử lý trước)...",
                 "Bước 2/3: làm sạch văn bản (kết quả đã xử lý trước)...",
                 "Bước 3/3: chủ đề, nội dung chính, việc cần làm (kết quả đã xử lý trước)..."):
        bao(dong)
        nghi(GIAY_PHAT_LAI)
    bao("Xong.")


def chay(duong_dan, so_nguoi=None, bao=print, an_chi_tiet=False, theo_doi=None, toi_da_nguoi=None,
         chi_tach_lai_nguoi=False, audio_goc=None, thoi_gian_nghe=None):
    """Chạy cả hệ thống. duong_dan: file ghi âm, hoặc file transcript .json đã có (bỏ qua bước nghe).
    bao: hàm nhận một dòng chữ để báo tiến độ. an_chi_tiet: không in chi tiết từng câu của các bước.
    theo_doi: hàm (tên bước, đã xong, tổng) báo tiến độ chi tiết trong bước nghe (giao diện).
    so_nguoi: số người NÓI nếu biết chắc. toi_da_nguoi: giới hạn trên số người (đo 28/10: không giúp được khi máy
    đếm thiếu, giữ để dùng khi cần). chi_tach_lai_nguoi: file đã chạy đầy đủ một lần, chỉ tách lại người nói với
    so_nguoi mới (không nghe lại, nhanh hơn nhiều) rồi làm sạch + tóm tắt lại.
    audio_goc (dùng cùng file transcript .json): tiếp tục từ bản chép lời đã có của file ghi âm này (đã nghe xong, chỉ còn bước sau, vd. Kaggle
    trước đó không cấp GPU) và, khi xong, lưu kết quả để lần sau thêm đúng file ghi âm đó thì mở lại ngay. thoi_gian_nghe: số giây bước nghe
    ở lần chạy gốc nếu biết (chỉ để hiển thị khi mở lại; không biết thì bỏ trống, không ghi bậy).
    Trả dict: đường dẫn các file, kết quả tóm tắt (dict của phần NLP) và thời gian từng bước."""
    duong_dan = Path(duong_dan).resolve()
    la_ghi_am = duong_dan.suffix.lower() != ".json" and not chi_tach_lai_nguoi
    khoa = None
    if la_ghi_am:
        try:
            khoa = _khoa_cache(duong_dan, so_nguoi)
        except Exception:                             # noqa: BLE001 - không tính được khóa thì coi như chưa có, chạy bình thường
            khoa = None
        cu = _doc_cache(khoa) if khoa and os.environ.get("TOM_TAT_CHAY_LAI_THAT") != "1" else None   # tick "chạy lại thật" trên giao diện: bỏ qua kết quả đã lưu, chạy mới và ghi đè
        if cu is not None:                            # có kết quả cũ: không cần Kaggle, không cần Internet
            _phat_lai(cu, bao)
            return cu
        kiem_tra_nlp_truoc(bao)                       # chưa có: lỗi Kaggle thì báo NGAY, không đợi nghe xong
    elif audio_goc and duong_dan.suffix.lower() == ".json":
        audio_goc = Path(audio_goc).resolve()
        if not audio_goc.exists():
            raise RuntimeError(f"không thấy file ghi âm gốc: {audio_goc}")
        khoa = _khoa_cache(audio_goc, so_nguoi)       # lưu kết quả theo file ghi âm gốc (không nghe lại)
        kiem_tra_nlp_truoc(bao)
    thoi_gian = {}
    lang = contextlib.redirect_stdout(open(os.devnull, "w", encoding="utf-8")) if an_chi_tiet \
        else contextlib.nullcontext()

    if duong_dan.suffix.lower() == ".json":
        tep_transcript = duong_dan
        bao(f"Dùng bản chép lời có sẵn: {tep_transcript.name}")
        if khoa and thoi_gian_nghe:
            thoi_gian["nghe"] = float(thoi_gian_nghe)
    elif chi_tach_lai_nguoi:
        import chuyen_giong_noi as asr
        tach_nguoi = nap_model_tach_nguoi(bao)
        if tach_nguoi is None:
            raise RuntimeError("chưa tải được mô hình tách người nói")
        bao(f"Bước 1/3: tách lại người nói ({so_nguoi or 'máy tự đoán'} người), không nghe lại...")
        bd = time.time()
        with lang:
            tep_transcript = asr.tach_lai_nguoi(duong_dan, tach_nguoi, so_nguoi, theo_doi=theo_doi)
        thoi_gian["tach_lai_nguoi"] = time.time() - bd
    else:
        import chuyen_giong_noi as asr
        model, dem_im_lang, goi_y = nap_model_nghe(bao)
        tach_nguoi = nap_model_tach_nguoi(bao)
        bao("Bước 1/3: nghe và tách người nói (bước lâu nhất)...")
        bd = time.time()
        with lang:
            tep_transcript = asr.xu_ly_mot_file(model, duong_dan, False, True, dem_im_lang, goi_y, tach_nguoi,
                                                so_nguoi, toi_da_nguoi=None if so_nguoi else toi_da_nguoi,
                                                theo_doi=theo_doi)
        thoi_gian["nghe"] = time.time() - bd

    bao("Bước 2/3: làm sạch văn bản...")
    bd = time.time()
    txl = nap_module("tien_xu_ly_cli", THU_MUC_SRC / "tien_xu_ly" / "tien_xu_ly.py")
    with lang:
        tep_sach = txl.xu_ly_mot_file(tep_transcript)
    thoi_gian["lam_sach"] = time.time() - bd

    bao("Bước 3/3: chủ đề, nội dung chính, việc cần làm...")
    bd = time.time()
    ket_qua, tep_json, tep_md = chay_buoc_nlp(tep_sach, bao)
    thoi_gian["tom_tat"] = time.time() - bd
    bao("Xong.")
    kq = {"transcript": Path(tep_transcript), "van_ban_sach": Path(tep_sach),
          "ket_qua_json": THU_MUC_GOC / tep_json, "ket_qua_md": THU_MUC_GOC / tep_md,
          "ket_qua": ket_qua, "thoi_gian": thoi_gian}
    la_du_phong = (ket_qua.get("nlp") or {}).get("che_do") == "openrouter" and che_do_nlp() != "openrouter"
    if khoa and not la_du_phong:          # kết quả OpenRouter dự phòng không lưu để phát lại: lần sau thử lại Kaggle
        kq_luu = dict(kq)
        if che_do_nlp() == "da_chay_san":     # bước tóm tắt chỉ ĐỌC kết quả đã lưu (0 giây), không phải thời gian xử lý thật: không ghi để khỏi hiểu nhầm
            kq_luu["thoi_gian"] = {k: v for k, v in thoi_gian.items() if k != "tom_tat"}
        _ghi_cache(khoa, kq_luu)
    return kq


def dat_che_do(che_do=None):
    """Chọn cách chạy bước tóm tắt cho các lần chạy SAU, không sửa file cấu hình (giao diện gọi mỗi lần vẽ lại trang).
    che_do: 'tai_may' (Ollama trên máy, văn bản không đi đâu cả), 'kaggle', 'may_chu', ... hoặc None = theo data/cau_hinh_may/nlp_moi.json."""
    if che_do:
        os.environ["NLP_MOI_CHE_DO"] = che_do
    else:
        os.environ.pop("NLP_MOI_CHE_DO", None)


def che_do_nlp():
    """Cách chạy NLP đang cấu hình: 'kaggle' (văn bản gửi lên Kaggle), 'tai_may', 'da_chay_san' hoặc 'mo_phong' (đều chạy tại máy). None nếu không đọc được."""
    try:
        return nap_module("ket_noi_nlp_moi", THU_MUC_SRC / "ket_noi_nlp_moi.py").doc_cau_hinh().get("che_do")
    except Exception:
        return None


def chay_buoc_nlp(tep_sach, bao=print):
    """Bước 3: NLP mới (src/nlp_moi, nối qua src/ket_noi_nlp_moi.py). Chưa chạy được thì báo lỗi rõ, không âm thầm dùng cách khác."""
    kn = nap_module("ket_noi_nlp_moi", THU_MUC_SRC / "ket_noi_nlp_moi.py")
    try:
        return kn.chay_nlp_moi(tep_sach, bao=bao)
    except kn.NlpMoiKhongSanSang as loi:
        raise RuntimeError(f"NLP mới chưa chạy được: {loi}. Xem docs/ghep_nlp_moi.md để cấu hình.") from loi


def main():
    parser = argparse.ArgumentParser(description="Chạy cả hệ thống: file ghi âm -> bản tóm tắt cuộc họp.")
    parser.add_argument("duong_dan", help="File ghi âm, hoặc file transcript .json đã có")
    parser.add_argument("--so-nguoi", type=int, default=None, help="Số người nói nếu biết chắc (chính xác nhất)")
    parser.add_argument("--audio-goc", default=None,
                        help="Dùng với file transcript .json: tên file ghi âm gốc, để lưu kết quả cho lần mở lại sau")
    parser.add_argument("--thoi-gian-nghe", type=float, default=None, help="Số giây bước nghe ở lần chạy gốc (nếu biết)")
    parser.add_argument("--tach-lai-nguoi", action="store_true",
                        help="File đã chạy đầy đủ một lần: chỉ tách lại người nói với --so-nguoi mới (không nghe lại)")
    args = parser.parse_args()
    bd = time.time()
    kq = chay(args.duong_dan, args.so_nguoi, chi_tach_lai_nguoi=args.tach_lai_nguoi,
              audio_goc=args.audio_goc, thoi_gian_nghe=args.thoi_gian_nghe)
    print(f"\nBản chép lời : {kq['transcript']}")
    print(f"Văn bản sạch : {kq['van_ban_sach']}")
    print(f"Kết quả      : {kq['ket_qua_md']}")
    print("Thời gian    : " + ", ".join(f"{k} {v:.0f} giây" for k, v in kq["thoi_gian"].items())
          + f" (tổng {time.time() - bd:.0f} giây)")
    print("\n" + Path(kq["ket_qua_md"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()