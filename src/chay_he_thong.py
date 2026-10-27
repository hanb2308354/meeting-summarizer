# -*- coding: utf-8 -*-
"""
Chạy CẢ HỆ THỐNG trên một file ghi âm: một lệnh, từ âm thanh ra bản tóm tắt.

    file ghi âm
      -> [src/asr, Hân]        chép lời + tách người nói      -> data/transcripts/<tên>.json
      -> [src/tien_xu_ly, Hân] làm sạch văn bản               -> data/processed/<tên>.json
      -> [src/nlp, Tuấn Anh]   tóm tắt, quyết định, việc cần làm, lịch họp -> outputs/<tên>.json, .md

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
import importlib.util
import os
import sys
import time
from pathlib import Path

THU_MUC_GOC = Path(__file__).resolve().parents[1]
THU_MUC_SRC = THU_MUC_GOC / "src"
for thu_muc in ("asr", "tien_xu_ly", "nlp"):
    if str(THU_MUC_SRC / thu_muc) not in sys.path:
        sys.path.insert(0, str(THU_MUC_SRC / thu_muc))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Thông số tốc độ tách người nói: không ghi ở đây. `danh_gia_tach_nguoi.py toc_do` đo trên máy rồi ghi
# data/cau_hinh_may/toc_do_tach_nguoi.json, tach_nguoi_noi.nap_mo_hinh tự đọc file đó.

_bo_nho = {}   # model đã tải, dùng lại giữa các lần chạy (giao diện chạy nhiều file không phải tải lại)


def nap_module(ten, tep):
    """Nạp module theo đường dẫn file với tên riêng (src/tien_xu_ly và src/nlp có file trùng tên)."""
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
        _bo_nho["nghe"] = (WhisperModel(str(model), device="cpu", compute_type=asr.KIEU_TINH,
                                        cpu_threads=asr.SO_LUONG_CPU), dem_im_lang, goi_y)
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


def chay(duong_dan, so_nguoi=None, bao=print, an_chi_tiet=False, theo_doi=None, toi_da_nguoi=None,
         chi_tach_lai_nguoi=False):
    """Chạy cả hệ thống. duong_dan: file ghi âm, hoặc file transcript .json đã có (bỏ qua bước nghe).
    bao: hàm nhận một dòng chữ để báo tiến độ. an_chi_tiet: không in chi tiết từng câu của các bước.
    theo_doi: hàm (tên bước, đã xong, tổng) báo tiến độ chi tiết trong bước nghe (giao diện).
    so_nguoi: số người NÓI nếu biết chắc. toi_da_nguoi: giới hạn trên số người (đo 28/10: không giúp được khi máy
    đếm thiếu, giữ để dùng khi cần). chi_tach_lai_nguoi: file đã chạy đầy đủ một lần, chỉ tách lại người nói với
    so_nguoi mới (không nghe lại, nhanh hơn nhiều) rồi làm sạch + tóm tắt lại.
    Trả dict: đường dẫn các file, kết quả tóm tắt (dict của phần NLP) và thời gian từng bước."""
    import chuyen_giong_noi as asr
    duong_dan = Path(duong_dan).resolve()
    thoi_gian = {}
    lang = contextlib.redirect_stdout(open(os.devnull, "w", encoding="utf-8")) if an_chi_tiet \
        else contextlib.nullcontext()

    if duong_dan.suffix.lower() == ".json":
        tep_transcript = duong_dan
        bao(f"Dùng bản chép lời có sẵn: {tep_transcript.name}")
    elif chi_tach_lai_nguoi:
        tach_nguoi = nap_model_tach_nguoi(bao)
        if tach_nguoi is None:
            raise RuntimeError("chưa tải được mô hình tách người nói")
        bao(f"Bước 1/3: tách lại người nói ({so_nguoi or 'máy tự đoán'} người), không nghe lại...")
        bd = time.time()
        with lang:
            tep_transcript = asr.tach_lai_nguoi(duong_dan, tach_nguoi, so_nguoi, theo_doi=theo_doi)
        thoi_gian["tach_lai_nguoi"] = time.time() - bd
    else:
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

    bao("Bước 3/3: tóm tắt, quyết định, việc cần làm...")
    bd = time.time()
    nlp = nap_module("chay_nlp_he_thong", THU_MUC_SRC / "nlp" / "chay_nlp.py")
    thu_muc_cu = Path.cwd()
    try:
        os.chdir(THU_MUC_GOC)   # phần NLP ghi vào outputs/ theo thư mục đang đứng
        ket_qua, tep_json, tep_md = nlp.chay_nlp(tep_sach)
    finally:
        os.chdir(thu_muc_cu)
    thoi_gian["tom_tat"] = time.time() - bd
    bao("Xong.")
    return {"transcript": Path(tep_transcript), "van_ban_sach": Path(tep_sach),
            "ket_qua_json": THU_MUC_GOC / tep_json, "ket_qua_md": THU_MUC_GOC / tep_md,
            "ket_qua": ket_qua, "thoi_gian": thoi_gian}


def main():
    parser = argparse.ArgumentParser(description="Chạy cả hệ thống: file ghi âm -> bản tóm tắt cuộc họp.")
    parser.add_argument("duong_dan", help="File ghi âm, hoặc file transcript .json đã có")
    parser.add_argument("--so-nguoi", type=int, default=None, help="Số người nói nếu biết chắc (chính xác nhất)")
    parser.add_argument("--tach-lai-nguoi", action="store_true",
                        help="File đã chạy đầy đủ một lần: chỉ tách lại người nói với --so-nguoi mới (không nghe lại)")
    args = parser.parse_args()
    bd = time.time()
    kq = chay(args.duong_dan, args.so_nguoi, chi_tach_lai_nguoi=args.tach_lai_nguoi)
    print(f"\nBản chép lời : {kq['transcript']}")
    print(f"Văn bản sạch : {kq['van_ban_sach']}")
    print(f"Kết quả      : {kq['ket_qua_md']}")
    print("Thời gian    : " + ", ".join(f"{k} {v:.0f} giây" for k, v in kq["thoi_gian"].items())
          + f" (tổng {time.time() - bd:.0f} giây)")
    print("\n" + Path(kq["ket_qua_md"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
