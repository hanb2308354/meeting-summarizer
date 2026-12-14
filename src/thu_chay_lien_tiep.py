# -*- coding: utf-8 -*-
"""
Thử độ ổn định: chạy cả hệ thống (src/chay_he_thong.chay) trên nhiều file liền nhau TRONG MỘT TIẾN TRÌNH, giống
khi dùng giao diện (mô hình tải một lần, dùng lại). Theo dõi sau mỗi file:
    - thời gian (file sau có chậm dần không),
    - bộ nhớ của tiến trình (có phình ra sau mỗi file không: dấu hiệu rò bộ nhớ),
    - có lỗi không (một file lỗi không được làm dừng các file sau).

    python src/thu_chay_lien_tiep.py data/bo_danh_gia/hop_va_dien_thoai_dai/audio/*.wav
    python src/thu_chay_lien_tiep.py a.wav b.wav --so-nguoi 4 --giu   (giữ lại file kết quả)

Mặc định xóa các file kết quả nó tạo ra (data/transcripts, data/processed, outputs) để không làm bẩn thư mục.
"""
import argparse
import glob
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chay_he_thong as he_thong  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

NGUONG_PHINH_MB = 300   # bộ nhớ tăng hơn mức này từ file thứ 2 đến file cuối thì báo nghi rò bộ nhớ
NGUONG_CHAM_DAN = 1.3   # file cuối chậm hơn file thứ 2 quá 1,3 lần (tính theo độ dài) thì báo chậm dần


def bo_nho_mb():
    import psutil
    return psutil.Process().memory_info().rss / 1024 ** 2


def do_dai_giay(tep):
    import chuyen_giong_noi as asr
    return len(asr.doc_am_thanh(Path(tep))) / asr.TAN_SO_MAU


def main():
    parser = argparse.ArgumentParser(description="Chạy cả hệ thống liền nhiều file trong một tiến trình.")
    parser.add_argument("cac_tep", nargs="+", help="Các file ghi âm (có thể dùng *)")
    parser.add_argument("--so-nguoi", type=int, default=None)
    parser.add_argument("--giu", action="store_true", help="Giữ lại file kết quả")
    args = parser.parse_args()
    cac_tep = sorted({Path(p) for mau in args.cac_tep for p in (glob.glob(mau) or [mau])})

    bang, tao_ra = [], []
    print(f"Bộ nhớ lúc đầu: {bo_nho_mb():.0f} MB, {len(cac_tep)} file")
    for i, tep in enumerate(cac_tep, 1):
        giay, bd = 0.0, time.time()
        try:
            giay = do_dai_giay(tep)
            kq = he_thong.chay(tep, so_nguoi=args.so_nguoi, bao=lambda s: None, an_chi_tiet=True)
            tao_ra += [kq["transcript"], kq["van_ban_sach"], kq["ket_qua_json"], kq["ket_qua_md"]]
            loi = None
        except Exception as e:   # một file lỗi không được làm dừng cả lượt thử
            loi = f"{type(e).__name__}: {e}"
            traceback.print_exc(limit=3)
        thoi_gian = time.time() - bd
        bang.append({"tep": tep.name, "giay": giay, "thoi_gian": thoi_gian, "bo_nho": bo_nho_mb(), "loi": loi})
        print(f"[{i}/{len(cac_tep)}] {tep.name}: {giay / 60:.1f} phút âm thanh, chạy {thoi_gian:.0f} giây "
              f"({thoi_gian / max(giay, 1e-9):.2f} lần độ dài), bộ nhớ {bang[-1]['bo_nho']:.0f} MB" + (f" | LỖI {loi}" if loi else ""))

    print("\n=== KẾT LUẬN ĐỘ ỔN ĐỊNH ===")
    so_loi = sum(1 for d in bang if d["loi"])
    print(f"Lỗi: {so_loi}/{len(bang)} file")
    ok = [d for d in bang if not d["loi"]]
    if len(ok) >= 3:
        # So từ file thứ 2 (file đầu gồm cả thời gian tải mô hình)
        phinh = ok[-1]["bo_nho"] - ok[1]["bo_nho"]
        cham = (ok[-1]["thoi_gian"] / ok[-1]["giay"]) / (ok[1]["thoi_gian"] / ok[1]["giay"])
        print(f"Bộ nhớ từ file 2 đến file cuối: {phinh:+.0f} MB -> "
              + ("NGHI RÒ BỘ NHỚ" if phinh > NGUONG_PHINH_MB else "ổn định"))
        print(f"Tốc độ file cuối so với file 2: {cham:.2f} lần -> "
              + ("CHẬM DẦN" if cham > NGUONG_CHAM_DAN else "ổn định"))
    tong_giay = sum(d["giay"] for d in ok)
    if tong_giay:
        print(f"Tổng: {tong_giay / 60:.1f} phút âm thanh, {sum(d['thoi_gian'] for d in ok) / 60:.1f} phút chạy "
              f"({sum(d['thoi_gian'] for d in ok) / tong_giay:.2f} lần độ dài)")

    if not args.giu:
        for tep in tao_ra:
            Path(tep).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
