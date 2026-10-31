# danh_gia/chay_tat_ca.py
# Chạy 2 bản (tom_tat_truoc = bản cũ, tom_tat = bản hiện tại) trên TẤT CẢ transcript trong một thư mục,
# đo số chính giữ/mất, mục đích buổi họp, độ dài, từ lạ (nghi dính chữ), thời gian.
#
# Cách dùng (chạy ở thư mục gốc dự án):
#   python danh_gia/chay_tat_ca.py data/transcripts
# Kết quả:
#   danh_gia/so_sanh_tat_ca.txt   <- gửi file này lại
#   danh_gia/so_sanh_tat_ca.csv   <- bảng từng file
#   danh_gia/tom_tat_ra/<phiên bản>/<tên file>.txt   <- bản tóm tắt để đọc tay
import csv
import importlib
import json
import re
import sys
import time
import traceback
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC / "src" / "nlp"))
sys.path.insert(0, str(GOC / "danh_gia"))

from doc_transcript import doc_transcript  # noqa: E402
from tien_xu_ly import tien_xu_ly  # noqa: E402
from cham_noi_dung_chinh import DANH_SACH, khop  # noqa: E402

PHIEN_BAN = ["tom_tat_truoc", "tom_tat"]  # bản cũ (trước khi sửa) và bản hiện tại
MOI = importlib.import_module("tom_tat")  # dùng bộ lọc/tách số của bản hiện tại để xác định "số cần có"

# Nhận file đã có danh sách nội dung chính theo NỘI DUNG (không phụ thuộc tên file)
NHAN_DANG = {
    "hop_06": r"phản hồi khách hàng về giao hàng",
    "hop_28": r"doanh số và tồn hàng",
    "ton_kho": r"đối soát tồn kho",
    "cong_dong": r"chương trình hỗ trợ cộng đồng",
    "giao_ban": r"doanh thu của công ty đạt 1 tỷ 200",
}


def so_can_co(tx):
    """Các số (kèm đơn vị) nằm trong câu nội dung của transcript: bản tóm tắt phải giữ."""
    keys = {}
    for c in MOI.bo_trung(MOI.tach_thanh_cau(tx)):
        t = c["sach"]
        if c.get("xa_giao") or MOI.MAU_XA_GIAO_THEM.search(t) or MOI.MAU_LICH_HOP.search(t):
            continue
        for k in MOI.so_kem_don_vi(t):
            keys.setdefault(k, t)
    co_dv = {so for so, dv in keys if dv is not None}
    return {k: t for k, t in keys.items() if not (k[1] is None and k[0] in co_dv)}


def co_trong(k, ket_qua):
    so, dv = k
    mau = r"(?<![\d.,])" + re.escape(so) + r"(?!\d)"
    if dv == "%":
        mau += r"\s*%"
    elif dv:
        mau += r"\s*" + re.escape(dv)
    return re.search(mau, ket_qua, re.I) is not None


def muc_dich(tx, ket_qua):
    """True/False nếu transcript có câu 'Hôm nay ... trao đổi về X'; None nếu không có câu đó."""
    cau = MOI.cau_muc_dich(MOI.bo_trung(MOI.tach_thanh_cau(tx)))
    if not cau:
        return None
    duoi = re.split(r"\bvề\b", cau[0]["sach"], maxsplit=1)[-1].strip(" .").lower()
    return duoi[:30] in ket_qua.lower()


def tu_la(goc, ket_qua):
    """Từ trong bản tóm tắt không hề có trong transcript: ứng viên của lỗi dính chữ."""
    vocab = set(re.findall(r"\w+", " ".join(c["text"] for c in goc).lower()))
    return sorted({w for w in re.findall(r"\w+", ket_qua.lower()) if w not in vocab and not w.isdigit()})


def tong_tu(goc):
    return sum(len(c["text"].split()) for c in goc)


def main():
    thu_muc = Path(sys.argv[1] if len(sys.argv) > 1 else "data/transcripts")
    if not thu_muc.is_absolute():
        thu_muc = Path.cwd() / thu_muc
    files = sorted(thu_muc.glob("*.json"))
    if not files:
        sys.exit(f"Không thấy file .json nào trong {thu_muc}")

    ra_dir = GOC / "danh_gia" / "tom_tat_ra"
    mods = {pb: importlib.import_module(pb) for pb in PHIEN_BAN}
    dong, bao_cao = [], []
    tong = {pb: dict(n_so=0, giu=0, md_co=0, md_tong=0, ti_le=[], thoi_gian=[], loi=0,
                     file_mat_so=0, nl_so=0, nl_giu=0, nl_kl=0, nl_kl_giu=0, nl_md=0, nl_n=0)
            for pb in PHIEN_BAN}

    for f in files:
        try:
            goc = doc_transcript(f)
        except Exception:
            bao_cao.append(f"[{f.name}] LỖI ĐỌC FILE:\n{traceback.format_exc()}")
            continue
        cau_can = so_can_co(tx := tien_xu_ly(goc))
        van = " ".join(c["text"] for c in goc)
        nhan = next((k for k, p in NHAN_DANG.items() if re.search(p, van, re.I)), None)
        for pb in PHIEN_BAN:
            try:
                t0 = time.time()
                kq = mods[pb].tom_tat(tien_xu_ly(goc))
                dt = time.time() - t0
            except Exception:
                tong[pb]["loi"] += 1
                bao_cao.append(f"[{f.name}] [{pb}] LỖI:\n{traceback.format_exc()}")
                continue
            (ra_dir / pb).mkdir(parents=True, exist_ok=True)
            (ra_dir / pb / (f.stem + ".txt")).write_text(kq, encoding="utf-8")
            mat = [k for k in cau_can if not co_trong(k, kq)]
            md = muc_dich(tx, kq)
            ti_le = len(kq.split()) / max(1, tong_tu(goc))
            la = tu_la(goc, kq)
            t = tong[pb]
            t["n_so"] += len(cau_can); t["giu"] += len(cau_can) - len(mat)
            t["file_mat_so"] += bool(mat)
            if md is not None:
                t["md_tong"] += 1; t["md_co"] += md
            t["ti_le"].append(ti_le); t["thoi_gian"].append(dt)
            nl = ""
            if nhan:
                d = DANH_SACH[nhan]
                mat_so = [n for n, p in d["so"] if not khop(p, kq)]
                mat_kl = [n for n, p in d["ket_luan"] if not khop(p, kq)]
                co_md = bool(khop(d["muc_dich"], kq))
                t["nl_so"] += len(d["so"]); t["nl_giu"] += len(d["so"]) - len(mat_so)
                t["nl_kl"] += len(d["ket_luan"]); t["nl_kl_giu"] += len(d["ket_luan"]) - len(mat_kl)
                t["nl_md"] += co_md; t["nl_n"] += 1
                nl = (f" | danh sách tay [{nhan}]: số {len(d['so']) - len(mat_so)}/{len(d['so'])}, "
                      f"kết luận {len(d['ket_luan']) - len(mat_kl)}/{len(d['ket_luan'])}, mục đích {'CÓ' if co_md else 'MẤT'}")
                for n in mat_so:
                    nl += f"\n      MẤT số (danh sách tay): {n}"
                for n in mat_kl:
                    nl += f"\n      MẤT kết luận (danh sách tay): {n}"
            md_txt = "n/a" if md is None else ("CÓ" if md else "MẤT")
            dong.append([f.name, pb, len(cau_can), len(cau_can) - len(mat), md_txt,
                         len(kq.split()), f"{ti_le:.3f}", f"{dt:.2f}", " ".join(la), " | ".join(f"{s} {u or ''}".strip() for s, u in mat)])
            dong_txt = (f"[{f.name}] [{pb}] số {len(cau_can) - len(mat)}/{len(cau_can)} | mục đích {md_txt} | "
                        f"{len(kq.split())} từ = {ti_le:.1%} | {dt:.2f}s | từ lạ: {la if la else 'không'}{nl}")
            for s, u in mat:
                dong_txt += f"\n      MẤT số: {s} {u or ''}".rstrip()
            bao_cao.append(dong_txt)

    tom_tat_dong = [f"Số file: {len(files)} | thư mục: {thu_muc}", ""]
    for pb in PHIEN_BAN:
        t = tong[pb]
        n_ok = len(t["ti_le"])
        tb = sum(t["ti_le"]) / max(1, n_ok)
        tom_tat_dong.append(
            f"== {pb}: số giữ {t['giu']}/{t['n_so']} ({t['file_mat_so']} file mất số) | "
            f"mục đích {t['md_co']}/{t['md_tong']} | độ dài TB {tb:.1%} | "
            f"thời gian TB {sum(t['thoi_gian']) / max(1, n_ok):.2f}s | lỗi chạy {t['loi']} | "
            f"danh sách tay ({t['nl_n']} file): số {t['nl_giu']}/{t['nl_so']}, kết luận {t['nl_kl_giu']}/{t['nl_kl']}, mục đích {t['nl_md']}/{t['nl_n']}")
    noi_dung = "\n".join(tom_tat_dong + ["", "---- CHI TIẾT TỪNG FILE ----"] + bao_cao)
    (GOC / "danh_gia" / "so_sanh_tat_ca.txt").write_text(noi_dung, encoding="utf-8")
    with open(GOC / "danh_gia" / "so_sanh_tat_ca.csv", "w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["file", "phien_ban", "so_can_co", "so_giu", "muc_dich", "so_tu_ra", "ti_le", "giay", "tu_la", "so_mat"])
        w.writerows(dong)
    print("\n".join(tom_tat_dong))
    print(f"\nĐã ghi: {GOC / 'danh_gia' / 'so_sanh_tat_ca.txt'}")


if __name__ == "__main__":
    main()