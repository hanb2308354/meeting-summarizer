# danh_gia/truy_vet.py - truy vết: mỗi số (kèm đơn vị) trong transcript mất ở giai đoạn nào.
#   GIỮ  = có trong tóm tắt (đúng cặp số + đơn vị)
#   A    = không còn trong 'sach' sau tiền xử lý
#   S1b  = câu bị bộ lọc giao việc/lịch họp bỏ hoặc cắt (loc_giao_viec_lich_hop)
#   S2   = câu không thành ứng viên (xã giao / quá ngắn)
#   S3/S4= ứng viên bị loại trước khi vào TF-IDF
#   S6   = có vào TF-IDF nhưng không được chọn (MMR/ngân sách)
#   S7   = được chọn nhưng số mất khi rút gọn
import csv, re, sys
from collections import Counter
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC / "src" / "nlp"))
sys.stdout.reconfigure(encoding="utf-8")

import tom_tat as tt
from doc_transcript import doc_transcript
from tien_xu_ly import tien_xu_ly


def co_trong(k, tom):
    """Khớp theo cặp (số, đơn vị), có ranh giới số bên trái."""
    so, dv = k
    mau = r"(?<![\d.,])" + re.escape(so) + r"(?![\d]|[.,]\d)"
    if dv == "%":
        mau += r"\s*%"
    elif dv:
        mau += r"\s*" + re.escape(dv)
    return re.search(mau, tom, re.I) is not None


def chay_vet(tp):
    ghi = {"tach": [], "sau_loc": [], "ung_vien": [], "tfidf": [], "rut_gon": []}
    goc = (tt.tach_thanh_cau, tt.loc_giao_viec_lich_hop, tt.chon_cau_ung_vien, tt.rut_gon, tt.TfidfVectorizer)

    class V(tt.TfidfVectorizer):
        def fit_transform(self, texts, *a, **k):
            ghi["tfidf"] = list(texts)
            return super().fit_transform(texts, *a, **k)

    def w_tach(c):
        r = goc[0](c); ghi["tach"] = [x["sach"] for x in r]; return r

    def w_loc(c):
        r = goc[1](c); ghi["sau_loc"] = [x["sach"] for x in r]; return r

    def w_cv(c, *a, **k):
        r = goc[2](c, *a, **k); ghi["ung_vien"] = [x["sach"] for x in r]; return r

    def w_rg(t):
        o = goc[3](t); ghi["rut_gon"].append(t); return o

    tt.tach_thanh_cau, tt.loc_giao_viec_lich_hop, tt.chon_cau_ung_vien, tt.rut_gon, tt.TfidfVectorizer = w_tach, w_loc, w_cv, w_rg, V
    try:
        goc_tx = doc_transcript(tp)
        doan = tien_xu_ly(goc_tx)
        tom = tt.tom_tat(doan)
    finally:
        tt.tach_thanh_cau, tt.loc_giao_viec_lich_hop, tt.chon_cau_ung_vien, tt.rut_gon, tt.TfidfVectorizer = goc
    return goc_tx, doan, tom, ghi


rows = []
for tp in sorted((GOC / "data" / "transcripts").rglob("*.json")):
    try:
        goc_tx, doan, tom, ghi = chay_vet(tp)
    except Exception as e:
        rows.append([tp.name, "", "", "LỖI_CHẠY", str(e)]); continue
    tfidf = ghi["tfidf"] or ghi["ung_vien"]   # nhánh <=4 câu không qua TF-IDF
    done = set()
    for cau in ghi["tach"]:
        for k in sorted(tt.so_kem_don_vi(cau), key=str):
            if (cau, k) in done:
                continue
            done.add((cau, k))
            so = f"{k[0]} {k[1] or ''}".strip()
            if co_trong(k, tom):
                gd = "GIỮ"
            elif cau not in ghi["sau_loc"]:
                gd = "S1b"
            elif cau not in ghi["ung_vien"]:
                gd = "S2"
            elif cau not in tfidf:
                gd = "S3/S4"
            elif not any(cau == t or cau in t for t in ghi["rut_gon"]):
                gd = "S6"
            else:
                gd = "S7"
            rows.append([tp.name, so, cau, gd, ""])
    # số có trong lời nói gốc (chỉ trường text) nhưng không còn sau tiền xử lý
    sach_keys = set()
    for c in doan:
        sach_keys |= tt.so_kem_don_vi(c["sach"])
    for c in goc_tx:
        for k in tt.so_kem_don_vi(c["text"]):
            if k not in sach_keys and k[1] is not None:
                rows.append([tp.name, f"{k[0]} {k[1]}", "(không còn trong 'sach')", "A", ""])

out = GOC / "danh_gia" / "truy_vet.csv"
with open(out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["file", "so", "cau", "giai_doan", "ghi_chu"])
    w.writerows(rows)

print("Tổng số theo giai đoạn:", dict(Counter(r[3] for r in rows)))
for r in rows:
    if r[3] not in ("GIỮ",):
        print(r[0], "|", r[1], "|", r[3], "|", r[2][:80])
print("Kết quả:", out)