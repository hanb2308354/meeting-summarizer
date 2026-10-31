# danh_gia/cau_bi_loai_them.py
# Liệt kê các câu bản MỚI (tom_tat) loại/cắt khỏi tóm tắt mà bản CŨ (tom_tat_truoc) không loại,
# để kiểm tra xem có câu mang nội dung bị cắt nhầm không.
#   A = câu điều phối/xã giao mới; B = bỏ hẳn (lịch họp sau / giao việc rõ ràng);
#   C = cắt bớt: giữ phần nội dung, bỏ phần lịch họp/giao việc (hiện "câu gốc  =>  phần giữ").
# Cách dùng (ở thư mục gốc dự án):
#   python danh_gia/cau_bi_loai_them.py data/transcripts
# Kết quả: danh_gia/cau_bi_loai_them.txt
import importlib
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC / "src" / "nlp"))

from doc_transcript import doc_transcript  # noqa: E402
from tien_xu_ly import tien_xu_ly  # noqa: E402

MOI = importlib.import_module("tom_tat")
CU = importlib.import_module("tom_tat_truoc")

NHOM = {
    "A. Câu điều phối/xã giao mới (MAU_XA_GIAO_THEM mở rộng)": defaultdict(set),
    "B. Bỏ hẳn: lịch họp sau / giao việc rõ ràng": defaultdict(set),
    "C. Cắt bớt, giữ phần nội dung (câu gốc  =>  phần giữ)": defaultdict(set),
}
KHOA = list(NHOM)


def main():
    thu_muc = Path(sys.argv[1] if len(sys.argv) > 1 else "data/transcripts")
    if not thu_muc.is_absolute():
        thu_muc = Path.cwd() / thu_muc
    files = sorted(thu_muc.glob("*.json"))
    for f in files:
        for c in MOI.bo_trung(MOI.tach_thanh_cau(tien_xu_ly(doc_transcript(f)))):
            t = c["sach"]
            if MOI.MAU_XA_GIAO_THEM.search(t) and not CU.MAU_XA_GIAO_THEM.search(t):
                NHOM[KHOA[0]][t].add(f.name)
            else:
                giu = MOI.loai_phan_ngoai_le(t)
                if giu is None:
                    NHOM[KHOA[1]][t].add(f.name)
                elif giu != t:
                    NHOM[KHOA[2]][f"{t}  =>  {giu}"].add(f.name)

    ra = [f"Số file: {len(files)}", ""]
    for ten, d in NHOM.items():
        ra.append(f"=== {ten}: {len(d)} câu khác nhau")
        for t, fs in sorted(d.items(), key=lambda x: (-len(x[1]), x[0])):
            ra.append(f"  [{len(fs):>2} file] {t}")
        ra.append("")
    noi_dung = "\n".join(ra)
    (GOC / "danh_gia" / "cau_bi_loai_them.txt").write_text(noi_dung, encoding="utf-8")
    print(noi_dung[:6000])
    print(f"\nĐã ghi: {GOC / 'danh_gia' / 'cau_bi_loai_them.txt'}")


if __name__ == "__main__":
    main()