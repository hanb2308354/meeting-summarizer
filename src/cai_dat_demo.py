# -*- coding: utf-8 -*-
"""Cài đặt MỘT LẦN cho demo: sau đó chỉ cần mở Mo_tom_tat_cuoc_hop.bat, thêm ghi âm, bấm "Tóm tắt cuộc họp".

    python src/cai_dat_demo.py              cài đặt (làm lại được nhiều lần; mã NLP đổi thì chạy lại để đẩy bản mới lên Kaggle)
    python src/cai_dat_demo.py --kiem-tra   chỉ kiểm tra sẵn sàng (vài giây), không đổi gì

Việc nó làm: (1) kiểm tra công cụ `kaggle` và khóa; (2) đẩy thư mục src/nlp_moi lên Kaggle thành dataset mã NLP
(tạo mới, hoặc đưa lên phiên bản mới nếu đã có); (3) ghi data/cau_hinh_may/nlp_moi.json: che_do = kaggle.
Cần có sẵn tài khoản Kaggle đã xác minh số điện thoại (để bật GPU và Internet) và file kaggle.json (Kaggle > Settings > API > Create New Token,
chép vào thư mục .kaggle của người dùng).
LƯU Ý: chưa được thử với Kaggle thật (chỉ thử với công cụ `kaggle` giả).
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

THU_MUC_GOC = Path(__file__).resolve().parents[1]
THU_MUC_SRC = THU_MUC_GOC / "src"
if str(THU_MUC_SRC) not in sys.path:
    sys.path.insert(0, str(THU_MUC_SRC))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import chay_kaggle as kg  # noqa: E402

TEP_CAU_HINH = THU_MUC_GOC / "data" / "cau_hinh_may" / "nlp_moi.json"


def dong_goi_ma(thu_muc_goc, dich, nguoi_dung, slug):
    """Chép mã NLP (không chép test, __pycache__) thẳng vào GỐC dich (không thư mục con, tránh lỗi chế độ thư mục/zip của Kaggle)
    và ghi dataset-metadata.json."""
    nguon = Path(thu_muc_goc) / "src" / "nlp_moi"
    ra = Path(dich)
    ra.mkdir(parents=True, exist_ok=True)
    so_file = 0
    for f in sorted(nguon.glob("*.py")):
        shutil.copy2(f, ra / f.name)
        so_file += 1
    if not (ra / "chay_pipeline.py").exists():
        raise kg.LoiKaggle("không thấy src/nlp_moi/chay_pipeline.py")
    meta = {"title": slug, "id": "%s/%s" % (nguoi_dung, slug), "licenses": [{"name": "CC0-1.0"}]}
    (Path(dich) / "dataset-metadata.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return so_file


def ghi_cau_hinh(tep, nguoi_dung, slug):
    """Gộp vào file cấu hình sẵn có (giữ các khóa khác): che_do = kaggle, ten_dang_nhap, dataset_ma."""
    cau_hinh = {}
    if Path(tep).exists():
        try:
            cau_hinh = json.loads(Path(tep).read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            cau_hinh = {}
    if cau_hinh.get("che_do") != "may_chu":          # đang dùng máy chủ ngrok thì giữ nguyên, chỉ đẩy mã mới lên dataset
        cau_hinh["che_do"] = "kaggle"
    cau_hinh.setdefault("kaggle", {})
    cau_hinh["kaggle"].update({"ten_dang_nhap": nguoi_dung, "dataset_ma": slug})
    Path(tep).parent.mkdir(parents=True, exist_ok=True)
    Path(tep).write_text(json.dumps(cau_hinh, ensure_ascii=False, indent=2), encoding="utf-8")


def cai_dat(thu_muc_goc=THU_MUC_GOC, tep_cau_hinh=TEP_CAU_HINH, kaggle=None, hoi=input, bao=print):
    """Trả 0 nếu xong, 1 nếu chưa làm được (đã in cách sửa)."""
    kaggle = kaggle or kg._kaggle
    try:
        kg.kiem_tra_moi_truong()
    except kg.LoiKaggle as loi:
        bao("CHUA XONG: %s" % loi)
        bao("Cach lam: dang nhap kaggle.com > anh dai dien > Settings > API > Create New Token, "
            "chep file kaggle.json vao thu muc .kaggle trong thu muc nguoi dung, roi chay lai.")
        return 1
    nguoi_dung = kg.doc_ten_dang_nhap()
    if not nguoi_dung:
        nguoi_dung = (hoi("Nhap ten dang nhap Kaggle: ") or "").strip()
    if not nguoi_dung:
        bao("CHUA XONG: khong co ten dang nhap Kaggle.")
        return 1
    slug = "nlp-moi-code"
    try:
        with tempfile.TemporaryDirectory() as tam:
            so_file = dong_goi_ma(thu_muc_goc, tam, nguoi_dung, slug)
            bao("Da gom %d file ma NLP." % so_file)
            try:
                kaggle("datasets", "status", "%s/%s" % (nguoi_dung, slug), timeout=60)
                co_san = True
            except kg.LoiKaggle:
                co_san = False
            if co_san:
                bao("Dataset %s/%s da co: dua phien ban moi len..." % (nguoi_dung, slug))
                kaggle("datasets", "version", "-p", tam, "-m", "cap nhat ma NLP", timeout=600)
            else:
                bao("Tao dataset %s/%s tren Kaggle..." % (nguoi_dung, slug))
                kaggle("datasets", "create", "-p", tam, timeout=600)
    except kg.LoiKaggle as loi:
        bao("CHUA XONG: %s" % loi)
        return 1
    ghi_cau_hinh(tep_cau_hinh, nguoi_dung, slug)
    bao("XONG. Da ghi cau hinh: che_do = kaggle, tai khoan %s." % nguoi_dung)
    bao("Luu y: Kaggle can vai chuc giay den vai phut de dataset san sang. Tu gio: mo Mo_tom_tat_cuoc_hop.bat, them ghi am, bam Tom tat cuoc hop.")
    return 0


def kiem_tra(tep_cau_hinh=TEP_CAU_HINH, bao=print):
    """Chỉ đọc: báo cách NLP đang chạy và (nếu là Kaggle) Kaggle đã sẵn sàng chưa. Trả 0/1."""
    cau_hinh = {}
    if Path(tep_cau_hinh).exists():
        try:
            cau_hinh = json.loads(Path(tep_cau_hinh).read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            bao("CANH BAO: file cau hinh khong doc duoc: %s" % tep_cau_hinh)
            return 1
    che_do = cau_hinh.get("che_do", "da_chay_san")
    if che_do != "kaggle":
        bao("CANH BAO: che_do dang la '%s', KHONG tu dong tom tat duoc ghi am moi. Chay Cai_dat_demo_mot_lan.bat." % che_do)
        return 1
    try:
        ma = kg.kiem_tra_san_sang(cau_hinh)
    except kg.LoiKaggle as loi:
        bao("CANH BAO: Kaggle chua san sang: %s" % loi)
        return 1
    bao("San sang: che_do kaggle, dataset %s." % ma)
    return 0


if __name__ == "__main__":
    sys.exit(kiem_tra() if "--kiem-tra" in sys.argv[1:] else cai_dat())