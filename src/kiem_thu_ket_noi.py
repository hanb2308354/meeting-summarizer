# -*- coding: utf-8 -*-
"""Kiểm thử phần nối NLP mới vào hệ thống (không cần GPU, không cần mạng, không cần Kaggle thật).

    python src/kiem_thu_ket_noi.py
"""
import importlib.util
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

THU_MUC_SRC = Path(__file__).resolve().parent
THU_MUC_GOC = THU_MUC_SRC.parent

# Bộ kiểm thử KHÔNG được đụng cấu hình thật của máy (che_do = kaggle sẽ gửi việc lên Kaggle thật, chờ hàng đợi GPU, tốn hạn mức):
# dùng một file cấu hình tạm che_do = da_chay_san cho cả bộ test.
_THU_MUC_TAM_CAU_HINH = tempfile.mkdtemp(prefix="kt_cau_hinh_")
_TEP_TAM_CAU_HINH = Path(_THU_MUC_TAM_CAU_HINH) / "nlp_moi.json"
_TEP_TAM_CAU_HINH.write_text(json.dumps({"che_do": "da_chay_san"}), encoding="utf-8")
os.environ["NLP_MOI_CAU_HINH"] = str(_TEP_TAM_CAU_HINH)


def nap(ten, tep):
    spec = importlib.util.spec_from_file_location(ten, tep)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[ten] = mod
    spec.loader.exec_module(mod)
    return mod


kn = nap("ket_noi_nlp_moi_kt", THU_MUC_SRC / "ket_noi_nlp_moi.py")


def tep_mau():
    """Một cuộc họp thật đã tiền xử lý trong data/processed (ưu tiên hop_that_03_01)."""
    ds = sorted(p for p in (THU_MUC_GOC / "data" / "processed").glob("*.json") if p.stat().st_size > 0)
    ten = [p for p in ds if "hop_that_03" in p.name] or ds
    return ten[0] if ten else None


def dong(stt, spk, a, b, text):
    return {"stt": stt, "speaker": spk, "start": a, "end": b, "goc": text, "sach": text, "tach_tu": text, "xa_giao": False}


class TestDoiDinhDang(unittest.TestCase):
    def setUp(self):
        m0, _, _ = kn._nap_nlp_moi()
        rows = [dong(0, "A", 0.0, 8.0, "hôm nay mình họp về chính sách thưởng."), dong(1, "B", 9.0, 15.0, "công ty tặng mười hộp khẩu trang."),
                dong(2, "A", 16.0, 24.0, "tuấn phụ trách phần api trước thứ sáu."), dong(3, "A", 25.0, 30.0, "mình chốt từ ngày mai áp dụng.")]
        self.ch = m0.chuan_hoa_cuoc_hop(rows, "2026-11-04_hop.json")
        self.kq = {"meeting": "2026-11-04_hop.json",
                   "summary": {"cau": [{"text": "Cuộc họp bàn về chính sách thưởng.", "stt": [0]}, {"text": "Áp dụng từ ngày mai.", "stt": [3]}]},
                   "the": [{"loai": "chu_de", "noi_dung": "Chính sách thưởng", "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [0]},
                           {"loai": "chu_de", "noi_dung": "chủ đề phụ", "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [3]},
                           {"loai": "quyet_dinh", "noi_dung": "Áp dụng từ ngày mai", "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [3]},
                           {"loai": "quyet_dinh", "noi_dung": "đề xuất chưa chốt", "trang_thai": "de_xuat", "nguoi_noi": "", "stt": [1]},
                           {"loai": "so_lieu", "noi_dung": "10 hộp khẩu trang", "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [1]}],
                   "bang_so_lieu": [{"text": "10 hộp khẩu trang", "stt": [1]}],
                   "tasks": [{"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần API", "deadline_goc": "trước thứ sáu",
                              "deadline_chuan_hoa": "2026-11-06", "trang_thai_giao_viec": "da_giao", "stt": [2]},
                             {"nguoi_thuc_hien": ["B"], "noi_dung": "gửi báo cáo", "deadline_goc": "", "deadline_chuan_hoa": None, "stt": [1]},
                             {"nguoi_thuc_hien": [], "noi_dung": "việc chưa rõ người", "deadline_goc": "tuần này", "deadline_chuan_hoa": None, "stt": [3]}],
                   "viec_de_xuat": []}

    def test_khoa_giao_dien_dang_dung(self):
        r = kn.doi_dinh_dang(self.kq, self.ch, "mo_phong")
        for khoa in ("source", "topic", "summary", "decisions", "tasks", "next_meeting"):
            self.assertIn(khoa, r)
        self.assertIsNone(r["next_meeting"])
        self.assertIsInstance(r["summary"], str)
        for q in r["decisions"]:
            self.assertEqual(set(q), {"text", "start"})
        for v in r["tasks"]:
            self.assertEqual(set(v), {"task", "owner", "deadline", "start"})

    def test_chu_de_chon_the_som_nhat(self):
        self.assertEqual(kn.doi_dinh_dang(self.kq, self.ch)["topic"], "Chính sách thưởng")
        kq2 = dict(self.kq, the=[t for t in self.kq["the"] if t["loai"] != "chu_de"])
        self.assertIsNone(kn.doi_dinh_dang(kq2, self.ch)["topic"])      # không có thẻ chủ đề: để trống, không lấy câu đầu tóm tắt làm chủ đề (từng sai)
        kq3 = dict(kq2, chu_de="Chính sách hỗ trợ nhân viên")
        self.assertEqual(kn.doi_dinh_dang(kq3, self.ch)["topic"], "Chính sách hỗ trợ nhân viên")      # chủ đề do mô hình viết lại (p10)

    def test_so_lieu_noi_vao_noi_dung_chinh(self):
        r = kn.doi_dinh_dang(self.kq, self.ch)
        self.assertNotIn("Số liệu:", r["summary"])          # p10: không còn nối mảnh số liệu cụt vào cuối; số liệu nằm trong câu quyết định chứa nó
        kq2 = dict(self.kq, tom_tat_gon="Công ty tặng 10 hộp khẩu trang cho mỗi nhân viên.")
        self.assertEqual(kn.doi_dinh_dang(kq2, self.ch)["summary"], "Công ty tặng 10 hộp khẩu trang cho mỗi nhân viên.")      # đoạn mô hình viết lại được dùng nguyên

    def test_quyet_dinh_chi_lay_da_thong_nhat_va_co_moc_gio(self):
        r = kn.doi_dinh_dang(self.kq, self.ch)
        self.assertEqual(r["decisions"], [{"text": "Áp dụng từ ngày mai", "start": 25.0}])

    def test_viec_chu_so_huu_han_va_moc(self):
        t = kn.doi_dinh_dang(self.kq, self.ch)["tasks"]
        self.assertEqual([(v["task"], v["owner"], v["deadline"], v["start"]) for v in t],
                         [("gửi báo cáo", "Người nói B", None, 9.0),
                          ("phụ trách phần API", "Tuấn", "trước thứ sáu (06/11/2026)", 16.0),
                          ("việc chưa rõ người", None, "tuần này", 25.0)])

    def test_markdown_khong_co_cuoc_hop_tiep_theo(self):
        md = kn.tao_markdown(kn.doi_dinh_dang(self.kq, self.ch, "mo_phong"))
        self.assertIn("## Chủ đề", md)
        self.assertIn("MÔ PHỎNG", md)
        self.assertNotIn("tiếp theo", md.lower())
        self.assertIn("| Tuấn | phụ trách phần API | trước thứ sáu (06/11/2026) |", md)


class TestChongLap(unittest.TestCase):
    def test_ket_qua_cu_bi_lap_van_duoc_lam_sach_va_co_chu_de_tam(self):
        m0, _, _ = kn._nap_nlp_moi()
        rows = [dong(i, "A", i * 10.0, i * 10.0 + 9, "nội dung số %d" % i) for i in range(5)]
        ch = m0.chuan_hoa_cuoc_hop(rows, "hop.json")
        mau = "Các đồng chí đề xuất rằng cần tiếp tục nghiên cứu và áp dụng các %s trong bài giảng."
        kq = {"meeting": "hop.json", "the": [], "tasks": [],
              "summary": {"cau": [{"text": "Cuộc họp đánh giá bài học hôm đó.", "stt": [0]}] +
                                 [{"text": mau % x, "stt": [1 + i % 4]} for i, x in enumerate(["bước", "hoạt động", "bản đầm"] * 10)]}}
        r = kn.doi_dinh_dang(kq, ch, "da_chay_san")
        self.assertEqual(r["summary"].count("Các đồng chí đề xuất"), 1)
        self.assertEqual(r["nlp"]["cau_trung_bo"], 29)
        self.assertIsNone(r["topic"])        # không lấy câu đầu tóm tắt làm chủ đề

    def test_khong_noi_manh_so_lieu_vao_cuoi(self):
        m0, _, _ = kn._nap_nlp_moi()
        ch = m0.chuan_hoa_cuoc_hop([dong(0, "A", 0.0, 5.0, "một hai ba")], "hop.json")
        kq = {"meeting": "hop.json", "the": [], "tasks": [], "summary": {"cau": [{"text": "Họp.", "stt": [0]}]},
              "bang_so_lieu": [{"text": "chỉ tiêu %d triệu" % (i + 10), "stt": [0]} for i in range(20)]}
        self.assertEqual(kn.doi_dinh_dang(kq, ch)["summary"].count("chỉ tiêu"), 0)


class TestChayMoPhong(unittest.TestCase):
    def test_chay_tren_cuoc_hop_that(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file trong data/processed")
        with tempfile.TemporaryDirectory() as d:
            ket_qua, tj, tm = kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh={**kn.MAC_DINH, "che_do": "mo_phong"}, thu_muc_ra=d)
            self.assertTrue(Path(d, tep.stem + ".mo_phong.json").exists() and Path(d, tep.stem + ".mo_phong.md").exists())
            self.assertFalse(Path(d, tep.stem + ".json").exists())     # mô phỏng không ghi đè tên của kết quả thật
            for khoa in ("topic", "summary", "decisions", "tasks", "next_meeting"):
                self.assertIn(khoa, ket_qua)
            self.assertEqual(ket_qua["nlp"]["che_do"], "mo_phong")
            self.assertTrue(ket_qua["summary"])
            self.assertEqual(json.loads(Path(d, tep.stem + ".mo_phong.json").read_text(encoding="utf-8"))["source"], ket_qua["source"])

    def test_file_hong_va_che_do_sai(self):
        with tempfile.TemporaryDirectory() as d:
            hong = Path(d) / "hong.json"
            hong.write_text('[{"stt": 0}]', encoding="utf-8")
            with self.assertRaises(kn.NlpMoiKhongSanSang):
                kn.chay_nlp_moi(hong, bao=lambda *_: None, thu_muc_ra=d)
            tep = tep_mau()
            if tep:
                with self.assertRaises(kn.NlpMoiKhongSanSang):
                    kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh={**kn.MAC_DINH, "che_do": "khong_co"}, thu_muc_ra=d)

    def test_da_chay_san_thieu_file(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        with tempfile.TemporaryDirectory() as d:
            cu = kn.THU_MUC_DA_CHAY
            kn.THU_MUC_DA_CHAY = Path(d) / "khong_co"                       # thư mục kết quả chạy sẵn trống
            try:
                with self.assertRaises(kn.NlpMoiKhongSanSang):
                    kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh={**kn.MAC_DINH, "che_do": "da_chay_san"}, thu_muc_ra=d)
            finally:
                kn.THU_MUC_DA_CHAY = cu


KAGGLE_GIA = r'''#!/usr/bin/env python3
import json, sys, os, pathlib
a = sys.argv[1:]
nhat_ky = pathlib.Path(os.environ["KAGGLE_GIA_DIR"])
(nhat_ky / "lenh.txt").open("a").write(" ".join(a) + "\n")
if a[:2] == ["kernels", "push"]:
    p = pathlib.Path(a[a.index("-p") + 1])
    assert (p / "kernel-metadata.json").exists() and (p / "chay_tren_kaggle.py").exists()
    (nhat_ky / "meta.json").write_text((p / "kernel-metadata.json").read_text(encoding="utf-8"), encoding="utf-8")
    (nhat_ky / "script.py").write_text((p / "chay_tren_kaggle.py").read_text(encoding="utf-8"), encoding="utf-8")
elif a[:2] == ["kernels", "status"]:
    d = nhat_ky / "dem"; n = int(d.read_text()) if d.exists() else 0; d.write_text(str(n + 1))
    if n < 1: print('has status "KernelWorkerStatus.RUNNING"')
    elif os.environ.get("KAGGLE_GIA_LOI"): print('has status "KernelWorkerStatus.ERROR"')
    else: print('has status "KernelWorkerStatus.COMPLETE"')
elif a[:2] == ["kernels", "output"]:
    ra = pathlib.Path(a[a.index("-p") + 1]); ra.mkdir(parents=True, exist_ok=True)
    (ra / "ket_qua.json").write_text((nhat_ky / "ket_qua_san.json").read_text(encoding="utf-8"), encoding="utf-8")
'''


class TestDungLai(unittest.TestCase):
    def test_ban_ghi_khong_doi_thi_dung_lai_va_doi_thi_chay_lai(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        m0, chay_pipeline, _ = kn._nap_nlp_moi()
        ch = m0.chuan_hoa_cuoc_hop(json.loads(tep.read_text(encoding="utf-8-sig")), tep.name)
        kq_gia, _ = chay_pipeline.pipeline(ch, kn._nap_anh_em("mo_phong_nlp").MoHinhMoPhong())
        with tempfile.TemporaryDirectory() as d:
            sao = Path(d) / "hop.json"
            sao.write_bytes(tep.read_bytes())
            da_chay = Path(d) / "da_chay"; da_chay.mkdir()
            (da_chay / "hop.ket_qua.json").write_text(json.dumps(kq_gia, ensure_ascii=False), encoding="utf-8")
            cu = kn.THU_MUC_DA_CHAY
            kn.THU_MUC_DA_CHAY = da_chay
            try:
                cau_hinh = {**kn.MAC_DINH, "che_do": "da_chay_san"}
                ra = Path(d) / "ra"
                kq1, _, _ = kn.chay_nlp_moi(sao, bao=lambda *_: None, cau_hinh=cau_hinh, thu_muc_ra=ra)
                (da_chay / "hop.ket_qua.json").unlink()                       # nguồn mất: nếu chạy lại sẽ lỗi
                thong_bao = []
                kq2, _, _ = kn.chay_nlp_moi(sao, bao=thong_bao.append, cau_hinh=cau_hinh, thu_muc_ra=ra)
                self.assertEqual(kq1["summary"], kq2["summary"])
                self.assertTrue(any("dùng lại" in t for t in thong_bao))
                sao.write_bytes(tep.read_bytes() + b" ")                       # bản ghi đổi dù chỉ một ký tự
                with self.assertRaises(kn.NlpMoiKhongSanSang):
                    kn.chay_nlp_moi(sao, bao=lambda *_: None, cau_hinh=cau_hinh, thu_muc_ra=ra)
                sao.write_bytes(tep.read_bytes())
                kq3, _, _ = kn.chay_nlp_moi(sao, bao=lambda *_: None, cau_hinh={**cau_hinh, "dung_lai_ket_qua": False}, thu_muc_ra=ra) if False else (None, None, None)
            finally:
                kn.THU_MUC_DA_CHAY = cu

    def test_mo_phong_khong_duoc_dung_lai_nhu_ket_qua_that(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        with tempfile.TemporaryDirectory() as d:
            kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh={**kn.MAC_DINH, "che_do": "mo_phong"}, thu_muc_ra=d)
            cu = kn.THU_MUC_DA_CHAY
            kn.THU_MUC_DA_CHAY = Path(d) / "khong_co"
            try:
                with self.assertRaises(kn.NlpMoiKhongSanSang):              # chế độ thật không nhặt kết quả mô phỏng
                    kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh={**kn.MAC_DINH, "che_do": "da_chay_san"}, thu_muc_ra=d)
            finally:
                kn.THU_MUC_DA_CHAY = cu


class TestKaggleGia(unittest.TestCase):
    def dung(self, d, co_loi=False):
        """Tạo công cụ `kaggle` giả trong thư mục d/bin; trả về (đường dẫn bin, thư mục nhật ký)."""
        bin_ = Path(d) / "bin"; bin_.mkdir()
        if os.name == "nt":
            # Windows chỉ chạy được file có đuôi trong PATHEXT: viết kaggle_gia.py rồi bọc bằng kaggle.bat (shutil.which tìm thấy kaggle.bat)
            (bin_ / "kaggle_gia.py").write_text(KAGGLE_GIA, encoding="utf-8")
            (bin_ / "kaggle.bat").write_text('@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, bin_ / "kaggle_gia.py"), encoding="utf-8")
        else:
            gia = bin_ / "kaggle"
            gia.write_text(KAGGLE_GIA.replace("#!/usr/bin/env python3", "#!" + sys.executable), encoding="utf-8")
            gia.chmod(gia.stat().st_mode | stat.S_IEXEC)
        nk = Path(d) / "nk"; nk.mkdir()
        return bin_, nk

    def test_luong_push_status_output(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        m0, chay_pipeline, _ = kn._nap_nlp_moi()
        mp = kn._nap_anh_em("mo_phong_nlp").MoHinhMoPhong()
        du_lieu = json.loads(tep.read_text(encoding="utf-8-sig"))
        ch = m0.chuan_hoa_cuoc_hop(du_lieu, tep.name)
        kq_gia, _ = chay_pipeline.pipeline(ch, mp)
        with tempfile.TemporaryDirectory() as d:
            bin_, nk = self.dung(d)
            (nk / "ket_qua_san.json").write_text(json.dumps({"ket_qua": kq_gia, "nhat_ky": {}}, ensure_ascii=False), encoding="utf-8")
            cu = {k: os.environ.get(k) for k in ("PATH", "KAGGLE_GIA_DIR", "KAGGLE_USERNAME", "KAGGLE_KEY")}
            os.environ.update({"PATH": str(bin_) + os.pathsep + os.environ["PATH"], "KAGGLE_GIA_DIR": str(nk),
                               "KAGGLE_USERNAME": "nguoi_dung", "KAGGLE_KEY": "x"})
            try:
                cau_hinh = {**kn.MAC_DINH, "che_do": "kaggle", "kaggle": {**kn.MAC_DINH["kaggle"], "ten_dang_nhap": "nguoi_dung", "giay_giua_cac_lan_hoi": 0}}
                ket_qua, _, _ = kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh=cau_hinh, thu_muc_ra=Path(d) / "ra")
            finally:
                for k, v in cu.items():
                    os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            lenh = (nk / "lenh.txt").read_text().splitlines()
            self.assertEqual([x.split()[:2] for x in lenh][0], ["kernels", "push"])
            self.assertTrue(any(x.startswith("kernels output nguoi_dung/nlp-moi-chay") for x in lenh))
            self.assertEqual(sum(1 for x in lenh if x.startswith("kernels status")), 2)        # lần 1 đang chạy, lần 2 xong
            meta = json.loads((nk / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual((meta["id"], meta["enable_gpu"], meta["enable_internet"], meta["is_private"]), ("nguoi_dung/nlp-moi-chay", "true", "true", "true"))
            self.assertEqual(meta["dataset_sources"], ["nguoi_dung/nlp-moi-code"])
            script = (nk / "script.py").read_text(encoding="utf-8")
            self.assertIn("Qwen/Qwen3-14B", script)
            self.assertIn('cach_viec="toan_van", toi_da_cau=8', script)
            compile(script, "chay_tren_kaggle.py", "exec")                                       # script nhúng phải đúng cú pháp
            self.assertEqual(ket_qua["source"], ch.ten)
            self.assertEqual(ket_qua["nlp"]["che_do"], "kaggle")

    def test_thieu_cong_cu_hoac_khoa_thi_bao_khong_san_sang(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        cu = {k: os.environ.get(k) for k in ("PATH", "KAGGLE_USERNAME", "KAGGLE_KEY", "HOME", "USERPROFILE")}
        with tempfile.TemporaryDirectory() as d:
            os.environ.update({"PATH": d, "HOME": d, "USERPROFILE": d})
            os.environ.pop("KAGGLE_USERNAME", None); os.environ.pop("KAGGLE_KEY", None)
            try:
                with self.assertRaises(kn.NlpMoiKhongSanSang) as ctx:
                    kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh={**kn.MAC_DINH, "che_do": "kaggle"}, thu_muc_ra=d)
                self.assertIn("kaggle", str(ctx.exception).lower())
            finally:
                for k, v in cu.items():
                    os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def test_kernel_loi_thi_bao_khong_san_sang(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        with tempfile.TemporaryDirectory() as d:
            bin_, nk = self.dung(d)
            (nk / "ket_qua_san.json").write_text("{}", encoding="utf-8")
            cu = {k: os.environ.get(k) for k in ("PATH", "KAGGLE_GIA_DIR", "KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_GIA_LOI")}
            os.environ.update({"PATH": str(bin_) + os.pathsep + os.environ["PATH"], "KAGGLE_GIA_DIR": str(nk), "KAGGLE_USERNAME": "u", "KAGGLE_KEY": "x", "KAGGLE_GIA_LOI": "1"})
            try:
                cau_hinh = {**kn.MAC_DINH, "che_do": "kaggle", "kaggle": {**kn.MAC_DINH["kaggle"], "ten_dang_nhap": "u", "giay_giua_cac_lan_hoi": 0}}
                with self.assertRaises(kn.NlpMoiKhongSanSang):
                    kn.chay_nlp_moi(tep, bao=lambda *_: None, cau_hinh=cau_hinh, thu_muc_ra=d)
            finally:
                for k, v in cu.items():
                    os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


class TestKhongAmThamDungCachKhac(unittest.TestCase):
    def test_cau_hinh_mac_dinh(self):
        with tempfile.TemporaryDirectory() as d:
            ch = kn.doc_cau_hinh(Path(d) / "khong_co.json")
        self.assertEqual(ch["che_do"], "da_chay_san")
        self.assertEqual(ch["toi_da_cau"], 8)
        self.assertNotIn("dung_du_phong_luat_cu", ch)                 # không còn cách chạy dự phòng âm thầm

    def test_chay_buoc_nlp_bao_loi_ro_khi_chua_chay_duoc(self):
        tep = tep_mau()
        if tep is None:
            self.skipTest("không có file")
        try:
            cht = nap("chay_he_thong_kt", THU_MUC_SRC / "chay_he_thong.py")
        except ImportError as loi:
            self.skipTest("thiếu thư viện của hệ thống: %s" % loi)
        with tempfile.TemporaryDirectory() as d:
            m = nap("ket_noi_nlp_moi", THU_MUC_SRC / "ket_noi_nlp_moi.py")
            cau_hinh = Path(d) / "nlp_moi.json"
            cau_hinh.write_text(json.dumps({"che_do": "da_chay_san"}), encoding="utf-8")
            m.TEP_CAU_HINH = cau_hinh
            os.environ["NLP_MOI_CAU_HINH"] = str(cau_hinh)
            m.THU_MUC_DA_CHAY = Path(d) / "khong_co"
            m.THU_MUC_KET_QUA = Path(d) / "ra"
            cu_nap = cht.nap_module
            cht.nap_module = lambda ten, tep_: m if ten == "ket_noi_nlp_moi" else cu_nap(ten, tep_)
            try:
                with self.assertRaises(RuntimeError) as ctx:
                    cht.chay_buoc_nlp(tep, lambda *_: None)
            finally:
                cht.nap_module = cu_nap
                os.environ["NLP_MOI_CAU_HINH"] = str(_TEP_TAM_CAU_HINH)
            self.assertTrue(str(ctx.exception).startswith("NLP mới chưa chạy được"))
            self.assertIn("docs/ghep_nlp_moi.md", str(ctx.exception))

    def test_ket_qua_chay_san_that_cho_hop_that_02(self):
        tep = THU_MUC_GOC / "data" / "processed" / "hop_that_02_01.json"
        if not tep.exists() or not (THU_MUC_GOC / "data" / "ket_qua_nlp_moi" / "hop_that_02_01.ket_qua.json").exists():
            self.skipTest("không có dữ liệu mẫu")
        with tempfile.TemporaryDirectory() as d:
            kq, _, _ = kn.chay_nlp_moi(tep, bao=lambda *_: None, thu_muc_ra=d)       # cấu hình mặc định = da_chay_san
            self.assertEqual(kq["nlp"]["che_do"], "da_chay_san")
            self.assertEqual(kq["source"], "hop_that_02_01.json")
            tu_tom_tat = len(kq["summary"].split())
            tu_goc = sum(len(r["sach"].split()) for r in json.loads(tep.read_text(encoding="utf-8")))
            self.assertLess(tu_tom_tat, 0.5 * tu_goc)                                 # không phải chép lại cả cuộc họp
            self.assertNotIn("Vâng thưa các đồng chí thì hôm nay chúng ta lại tiếp tục", kq["summary"])
            self.assertIsNone(kq["next_meeting"])


class TestCaiDatDemo(unittest.TestCase):
    """Cài đặt một lần + kiểm tra sẵn sàng, với công cụ kaggle GIẢ (chưa thử với Kaggle thật)."""

    def setUp(self):
        if str(THU_MUC_SRC) not in sys.path:
            sys.path.insert(0, str(THU_MUC_SRC))
        self.cd = nap("cai_dat_demo_kt", THU_MUC_SRC / "cai_dat_demo.py")
        self.kg = self.cd.kg
        self._moi_truong = self.kg.kiem_tra_moi_truong
        self._ten = self.kg.doc_ten_dang_nhap
        self.kg.kiem_tra_moi_truong = lambda: None
        self.kg.doc_ten_dang_nhap = lambda: "banhan"

    def tearDown(self):
        self.kg.kiem_tra_moi_truong = self._moi_truong
        self.kg.doc_ten_dang_nhap = self._ten

    def gia(self, co_san):
        goi = []

        def kaggle(*doi, timeout=0):
            goi.append(doi)
            if doi[:2] == ("datasets", "status") and not co_san:
                raise self.kg.LoiKaggle("404 not found")
            return "ready"
        return kaggle, goi

    def test_tao_moi_roi_ghi_cau_hinh(self):
        kaggle, goi = self.gia(False)
        with tempfile.TemporaryDirectory() as d:
            tep = Path(d) / "cfg.json"
            tep.write_text(json.dumps({"che_do": "da_chay_san", "toi_da_cau": 8, "kaggle": {"cho_toi_da_phut": 45}}), encoding="utf-8")
            ra = []
            self.assertEqual(self.cd.cai_dat(THU_MUC_GOC, tep, kaggle, bao=ra.append), 0)
            cfg = json.loads(tep.read_text(encoding="utf-8"))
        self.assertEqual([g[:2] for g in goi], [("datasets", "status"), ("datasets", "create")])
        self.assertEqual((cfg["che_do"], cfg["kaggle"]["ten_dang_nhap"], cfg["toi_da_cau"], cfg["kaggle"]["cho_toi_da_phut"]), ("kaggle", "banhan", 8, 45))

    def test_da_co_thi_dua_ban_moi_len(self):
        kaggle, goi = self.gia(True)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.cd.cai_dat(THU_MUC_GOC, Path(d) / "c.json", kaggle, bao=lambda *_: None), 0)
        self.assertEqual([g[:2] for g in goi], [("datasets", "status"), ("datasets", "version")])

    def test_dong_goi_khong_chep_test(self):
        with tempfile.TemporaryDirectory() as d:
            n = self.cd.dong_goi_ma(THU_MUC_GOC, d, "banhan", "nlp-moi-code")
            ra = Path(d)
            self.assertTrue((ra / "chay_pipeline.py").exists() and (ra / "viet_lai_tom_tat.py").exists())   # ở gốc, không thư mục con
            self.assertFalse((ra / "tests").exists() or (ra / "nlp_moi").exists())
            meta = json.loads((Path(d) / "dataset-metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["id"], "banhan/nlp-moi-code")
            self.assertGreater(n, 10)

    def test_thieu_khoa_thi_khong_lam_gi_va_bao_cach_sua(self):
        def loi():
            raise self.kg.LoiKaggle("chưa có khóa Kaggle")
        self.kg.kiem_tra_moi_truong = loi
        kaggle, goi = self.gia(False)
        ra = []
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.cd.cai_dat(THU_MUC_GOC, Path(d) / "c.json", kaggle, bao=ra.append), 1)
            self.assertFalse((Path(d) / "c.json").exists())
        self.assertEqual(goi, [])
        self.assertIn("kaggle.json", " ".join(ra))

    def test_kaggle_loi_khi_tao_thi_khong_ghi_cau_hinh(self):
        def kaggle(*doi, timeout=0):
            raise self.kg.LoiKaggle("403 forbidden")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.cd.cai_dat(THU_MUC_GOC, Path(d) / "c.json", kaggle, bao=lambda *_: None), 1)
            self.assertFalse((Path(d) / "c.json").exists())          # chưa tạo được dataset thì không chuyển sang che_do kaggle

    def test_kiem_tra_san_sang(self):
        kaggle, _ = self.gia(True)
        self.assertEqual(self.kg.kiem_tra_san_sang({"kaggle": {}}, kaggle), "banhan/nlp-moi-code")
        kaggle2, _ = self.gia(False)
        with self.assertRaises(self.kg.LoiKaggle) as r:
            self.kg.kiem_tra_san_sang({"kaggle": {}}, kaggle2)
        self.assertIn("Cai_dat_demo_mot_lan.bat", str(r.exception))

    def test_tim_kaggle_canh_python_khi_khong_co_tren_path(self):
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = ""
        try:
            with tempfile.TemporaryDirectory() as d:
                py = Path(d) / "python.exe"
                py.write_text("", encoding="utf-8")
                self.assertIsNone(self.kg._tim_kaggle(py))
                (Path(d) / "Scripts").mkdir()
                (Path(d) / "Scripts" / "kaggle.exe").write_text("", encoding="utf-8")
                self.assertEqual(Path(self.kg._tim_kaggle(py)).name, "kaggle.exe")
        finally:
            os.environ["PATH"] = old

    def test_script_kernel_hop_le_va_tim_ma_ca_ba_kieu_de_file(self):
        import ast
        kgm = self.kg
        with tempfile.TemporaryDirectory() as d:
            kgm.tao_thu_muc_kernel([{"stt": 0, "speaker": "A", "goc": "x", "sach": "x", "tach_tu": "x", "xa_giao": False, "start": 0, "end": 1}],
                                   "2026-06-12_x.json", {"ten_dang_nhap": "banhan"}, "toan_van", d)
            ma = next(Path(d).glob("*.py")).read_text(encoding="utf-8")
        ast.parse(ma)
        self.assertIn("_tim_ma", ma)
        self.assertLess(ma.index("sys.path.insert(0, _tim_ma())"), ma.index('"-m", "pip"'))          # tìm mã TRƯỚC khi cài thư viện: lỗi thì dừng sớm
        # chạy riêng hàm _tim_ma với thư mục giả cho 3 kiểu: ở gốc, trong thư mục con, trong file zip
        import zipfile
        for kieu in ("goc", "con", "zip"):
            with tempfile.TemporaryDirectory() as g:
                if kieu == "goc":
                    (Path(g) / "chay_pipeline.py").write_text("", encoding="utf-8")
                elif kieu == "con":
                    (Path(g) / "nlp_moi").mkdir()
                    (Path(g) / "nlp_moi" / "chay_pipeline.py").write_text("", encoding="utf-8")
                else:
                    with zipfile.ZipFile(Path(g) / "ma.zip", "w") as z:
                        z.writestr("nlp_moi/chay_pipeline.py", "")
                dau = ma[ma.index("def _tim_ma"):ma.index("sys.path.insert(0, _tim_ma())")]
                dau = dau.replace("/kaggle/input", g.replace("\\", "/")).replace("/kaggle/working/ma_nlp", g.replace("\\", "/") + "/_giai_nen")
                ns = {}
                exec("import glob, os, zipfile\n" + dau, ns)
                self.assertTrue(Path(ns["_tim_ma"]()).exists(), kieu)

    def test_xep_hang_gpu_qua_lau_thi_bao_loi_som(self):
        kg = self.kg
        gio = [0.0]

        class Dong:
            @staticmethod
            def time():
                return gio[0]
        goc_kaggle, goc_time, goc_tao = kg._kaggle, kg.time, kg.tao_thu_muc_kernel
        kg._kaggle = lambda *doi, timeout=0: "KernelWorkerStatus.QUEUED" if doi[1] == "status" else ""
        kg.time = Dong
        kg.tao_thu_muc_kernel = lambda *a, **k: "banhan/nlp-moi-chay"
        kg.kiem_tra_moi_truong = lambda: None
        try:
            ra = []
            with self.assertRaises(kg.LoiKaggle) as r:
                kg.chay([], "x.json", {"kaggle": {"cho_xep_hang_toi_da_phut": 2, "giay_giua_cac_lan_hoi": 30}}, bao=ra.append,
                        ngu=lambda s: gio.__setitem__(0, gio[0] + s))
            self.assertIn("xếp hàng chờ GPU quá 2 phút", str(r.exception))
            self.assertTrue(any("đang xếp hàng chờ GPU" in x for x in ra))
        finally:
            kg._kaggle, kg.time, kg.tao_thu_muc_kernel = goc_kaggle, goc_time, goc_tao

    def test_kiem_tra_che_do_khong_phai_kaggle(self):
        with tempfile.TemporaryDirectory() as d:
            tep = Path(d) / "c.json"
            tep.write_text(json.dumps({"che_do": "da_chay_san"}), encoding="utf-8")
            ra = []
            self.assertEqual(self.cd.kiem_tra(tep, ra.append), 1)
            self.assertIn("KHONG tu dong", ra[0])


class TestBoNhoDemBangFileGhiAm(unittest.TestCase):
    def setUp(self):
        self.ht = nap("chay_he_thong_kt", THU_MUC_SRC / "chay_he_thong.py")
        self.tam = tempfile.TemporaryDirectory()
        self.goc = Path(self.tam.name)
        self._goc, self._cache = self.ht.THU_MUC_GOC, self.ht.THU_MUC_CACHE
        self.ht.THU_MUC_GOC, self.ht.THU_MUC_CACHE = self.goc, self.goc / "data" / "cache_demo"

    def tearDown(self):
        self.ht.THU_MUC_GOC, self.ht.THU_MUC_CACHE = self._goc, self._cache
        self.tam.cleanup()

    def kq(self):
        for ten in ("t.json", "s.json", "kq.json", "kq.md"):
            (self.goc / ten).write_text(json.dumps({"summary": "x"}) if ten.endswith("json") else "# x", encoding="utf-8")
        return {"transcript": self.goc / "t.json", "van_ban_sach": self.goc / "s.json", "ket_qua_json": self.goc / "kq.json",
                "ket_qua_md": self.goc / "kq.md"}

    def test_ghi_roi_doc_lai(self):
        self.ht._ghi_cache("abc", self.kq())
        cu = self.ht._doc_cache("abc")
        self.assertEqual(cu["ket_qua"], {"summary": "x"})
        self.assertEqual(Path(cu["ket_qua_md"]).name, "kq.md")

    def test_thieu_file_ket_qua_thi_khong_dung_lai(self):
        self.ht._ghi_cache("abc", self.kq())
        (self.goc / "kq.md").unlink()
        self.assertIsNone(self.ht._doc_cache("abc"))
        self.assertIsNone(self.ht._doc_cache("khong_co"))

    def test_chay_dung_lai_khong_goi_kaggle_va_khong_nghe(self):
        audio = self.goc / "demo.wav"
        audio.write_bytes(b"RIFF-demo")
        khoa = self.ht._khoa_cache(audio, None)
        kq0 = self.kq()
        kq0["thoi_gian"] = {"nghe": 300.0, "lam_sach": 2.0, "tom_tat": 400.0}
        self.ht._ghi_cache(khoa, kq0)
        self.ht.kiem_tra_nlp_truoc = lambda bao=print: (_ for _ in ()).throw(AssertionError("khong duoc kiem tra Kaggle khi da co ket qua"))
        self.ht.GIAY_PHAT_LAI = 0
        ra = []
        kq = self.ht.chay(audio, bao=ra.append)
        self.assertEqual(kq["ket_qua"], {"summary": "x"})
        self.assertEqual(ra[-1], "Xong.")
        self.assertTrue(ra[0].startswith("⚠") and "không chạy lại" in ra[0] and "lần chạy trước" in ra[0])      # nói thẳng đây là kết quả cũ
        self.assertIn("nghe và tách người nói 300 giây", ra[0])                                          # kèm thời gian thật của lần gốc
        self.assertEqual(kq["dung_lai"]["tong_giay_goc"], 702.0)
        self.assertEqual(kq["thoi_gian"]["nghe"], 300.0)
        # các dòng báo phải đủ để giao diện lần lượt sáng các giai đoạn: nghe -> tách người nói -> làm sạch -> tóm tắt
        mau = [("Bước 1/3: tách lại", "tach"), ("Bước 1/3", "nghe"), ("Bước 2/3", "lam_sach"), ("Bước 3/3", "tom_tat")]
        giai_doan = []
        for dong in ra:
            for dau, g in mau:
                if dong.startswith(dau):
                    giai_doan.append(g)
                    break
        self.assertEqual(giai_doan, ["nghe", "tach", "lam_sach", "tom_tat"])

    def test_file_khac_noi_dung_thi_khong_dung_lai(self):
        a, b = self.goc / "a.wav", self.goc / "b.wav"
        a.write_bytes(b"AAAA"); b.write_bytes(b"BBBB")
        self.ht._ghi_cache(self.ht._khoa_cache(a, None), self.kq())
        self.assertIsNone(self.ht._doc_cache(self.ht._khoa_cache(b, None)))

    def test_khoa_theo_noi_dung_file_va_so_nguoi(self):
        a, b = self.goc / "a.wav", self.goc / "b.wav"
        a.write_bytes(b"1234"); b.write_bytes(b"1234")
        k1 = self.ht._khoa_cache(a, None)
        self.assertEqual(k1, self.ht._khoa_cache(b, None))           # cùng nội dung khác tên: cùng khóa
        self.assertNotEqual(k1, self.ht._khoa_cache(a, 3))
        b.write_bytes(b"12345")
        self.assertNotEqual(k1, self.ht._khoa_cache(b, None))


if __name__ == "__main__":
    unittest.main(verbosity=1)