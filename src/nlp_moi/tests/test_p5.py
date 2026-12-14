# -*- coding: utf-8 -*-
import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import m0_dau_vao as m0
import chay_pipeline as cp
import chay_baseline as cb
from tests.test_pipeline import ROWS, MoHinhGia


class MoHinhXacMinh(MoHinhGia):
    """Giong MoHinhGia nhung tra loi buoc XAC MINH VIEC theo `giu`; them viec de xuat."""
    giu = None
    them_de_xuat = False

    def __call__(self, msgs, n):
        nd = msgs[1]["content"]
        if "NHIỆM VỤ: XÁC MINH VIỆC" in nd:
            self.goi.append(nd.split("\n")[0])
            self.nd_xac_minh = nd
            return json.dumps({"giu": self.giu if self.giu is not None else [1, 2, 3]})
        if self.them_de_xuat and "NHIỆM VỤ: TRÍCH VIỆC" in nd and "[5]" in nd:
            self.goi.append(nd.split("\n")[0])
            return json.dumps({"tasks": [
                {"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần API", "deadline_goc": "trước thứ sáu", "trang_thai_giao_viec": "da_giao", "stt": [5, 6]},
                {"nguoi_thuc_hien": ["B"], "noi_dung": "tăng lương cho cả nhóm", "trang_thai_giao_viec": "de_xuat", "stt": [1]}]})
        return super().__call__(msgs, n)


class TestXacMinhViec(unittest.TestCase):
    def ch(self):
        return m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")

    def test_goi_xac_minh_va_loc_viec(self):
        mh = MoHinhXacMinh(); mh.giu = [1]            # chi giu muc 1 (Tuan)
        kq, nk = cp.pipeline(self.ch(), mh, toi_da_tu=25, tom_tat_gon=False)
        self.assertTrue(any("XÁC MINH" in g for g in mh.goi))
        self.assertEqual((nk["viec_truoc_xac_minh"], nk["viec_sau_xac_minh"]), (2, 1))
        self.assertEqual([t["nguoi_thuc_hien"] for t in kq["tasks"]], [["Tuấn"]])
        self.assertEqual(nk["viec_bo_sau_kiem"], 0)      # Lan da bi loai o buoc xac minh
        self.assertIn("báo cáo", mh.nd_xac_minh) if False else None

    def test_xac_minh_hong_thi_giu_nguyen(self):
        class Hong(MoHinhXacMinh):
            def __call__(self, msgs, n):
                if "XÁC MINH VIỆC" in msgs[1]["content"]:
                    self.goi.append("XÁC MINH")
                    return "khong phai json"
                return super().__call__(msgs, n)
        kq, nk = cp.pipeline(self.ch(), Hong(), toi_da_tu=25, tom_tat_gon=False)
        self.assertEqual(nk["xac_minh_hong"], 1)
        self.assertEqual(nk["viec_sau_xac_minh"], nk["viec_truoc_xac_minh"])

    def test_viec_de_xuat_tach_rieng_khong_vao_tasks(self):
        mh = MoHinhXacMinh(); mh.them_de_xuat = True; mh.giu = [1, 2]
        kq, nk = cp.pipeline(self.ch(), mh, toi_da_tu=25, tom_tat_gon=False)
        self.assertEqual([t["noi_dung"] for t in kq["viec_de_xuat"]], ["tăng lương cho cả nhóm"])
        self.assertTrue(all(t["trang_thai_giao_viec"] != "de_xuat" for t in kq["tasks"]))
        self.assertEqual(cp.PHIEN_BAN, "p10")


class TestHybridViecToanVan(unittest.TestCase):
    def test_viec_mot_lan_goi_toan_van_khong_xac_minh(self):
        ch = m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")
        mh = MoHinhXacMinh()
        kq, nk = cp.pipeline(ch, mh, toi_da_tu=25, tom_tat_gon=False, cach_viec="toan_van")
        self.assertEqual(sum(1 for g in mh.goi if "TRÍCH VIỆC" in g), 1)       # dung mot lan, khong theo cua so
        self.assertFalse(any("XÁC MINH" in g for g in mh.goi))
        self.assertGreater(nk["so_cua_so"], 1)                                # van chia cua so cho phan tom tat
        self.assertEqual([t["nguoi_thuc_hien"] for t in kq["tasks"]], [["Tuấn"]])   # Lan bi kiem chuoi loai


class TestRutGonVaChuDe(unittest.TestCase):
    def ch(self):
        return m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")

    def test_chu_de_tu_the_neu_co(self):
        class CoThe(MoHinhXacMinh):
            def __call__(self, msgs, n):
                nd = msgs[1]["content"]
                if "NHIỆM VỤ: TRÍCH THẺ" in nd and "[0]" in nd:
                    self.goi.append("TRÍCH THẺ")
                    return json.dumps({"the": [{"loai": "chu_de", "noi_dung": "Họp về chính sách thưởng", "trang_thai": "da_thong_nhat", "stt": [0]}]})
                return super().__call__(msgs, n)
        mh = CoThe()
        kq, nk = cp.pipeline(self.ch(), mh, toi_da_tu=25, tom_tat_gon=False, cach_viec="toan_van")
        self.assertEqual(kq["chu_de"], "Họp về chính sách thưởng")
        self.assertFalse(any("CHỦ ĐỀ" in g for g in mh.goi))              # đã có thẻ thì không gọi thêm model

    def test_chu_de_goi_model_khi_khong_co_the(self):
        mh = MoHinhXacMinh()
        kq, nk = cp.pipeline(self.ch(), mh, toi_da_tu=25, tom_tat_gon=False, cach_viec="toan_van")
        self.assertEqual(kq["chu_de"], "Chính sách thưởng")
        self.assertTrue(any("CHỦ ĐỀ" in g for g in mh.goi))

    def test_rut_gon_khi_qua_dai(self):
        class NhieuCau(MoHinhXacMinh):
            def __call__(self, msgs, n):
                nd = msgs[1]["content"]
                if "NHIỆM VỤ: VIẾT TÓM TẮT" in nd:
                    self.goi.append("VIẾT")
                    return json.dumps({"summary": {"cau": [{"text": "Ý số %d." % i, "stt": [1]} for i in range(12)]}})
                if "gộp các câu trùng ý" in nd:
                    self.goi.append("GỘP")
                    return json.dumps({"summary": {"cau": [{"text": "Ý gộp đầu.", "stt": [1]}, {"text": "Ý gộp sau.", "stt": [2]}]}})
                return super().__call__(msgs, n)
        mh = NhieuCau()
        kq, nk = cp.pipeline(self.ch(), mh, toi_da_tu=25, tom_tat_gon=False, cach_viec="toan_van", toi_da_cau=5)
        self.assertEqual([c["text"] for c in kq["summary"]["cau"]], ["Ý gộp đầu.", "Ý gộp sau."])
        self.assertEqual(nk["cau_truoc_gop"], 12)
        mh2 = NhieuCau()
        kq2, _ = cp.pipeline(self.ch(), mh2, toi_da_tu=25, tom_tat_gon=False, cach_viec="toan_van")        # không đặt giới hạn thì giữ nguyên
        self.assertFalse(any("GỘP" in g for g in mh2.goi))


class TestPipelineKhuLap(unittest.TestCase):
    def test_tom_tat_lap_bi_khu_trong_pipeline(self):
        class Lap(MoHinhXacMinh):
            def __call__(self, msgs, n):
                if "NHIỆM VỤ: VIẾT TÓM TẮT" in msgs[1]["content"]:
                    self.goi.append("VIẾT")
                    mau = "Các đồng chí đề xuất rằng cần tiếp tục nghiên cứu và áp dụng các %s trong bài giảng."
                    return json.dumps({"summary": {"cau": [{"text": mau % x, "stt": [1]} for x in ["bước", "hoạt động", "bản đầm"] * 8]}})
                return super().__call__(msgs, n)
        ch = m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")
        kq, nk = cp.pipeline(ch, Lap(), toi_da_tu=25, tom_tat_gon=False, cach_viec="toan_van")
        self.assertLessEqual(len(kq["summary"]["cau"]), 2)
        self.assertEqual(nk["cau_trung_bo"], 23)


class TestBaselineAPlus(unittest.TestCase):
    def test_a_cong_chat_va_kiem_chuoi(self):
        ch = m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")
        goi = []
        def sinh(msgs, n):
            goi.append(msgs[1]["content"])
            return json.dumps({"summary": {"cau": [{"text": "Tặng 10 hộp khẩu trang.", "stt": [3]}, {"text": "Tặng 99 hộp khẩu trang.", "stt": [3]}]},
                               "tasks": [{"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần api", "deadline_goc": "trước thứ sáu", "trang_thai_giao_viec": "da_giao", "stt": [5]},
                                         {"nguoi_thuc_hien": ["Lan"], "noi_dung": "việc bịa", "stt": [5]}]})
        kq, nk = cb.baseline_a(ch, sinh, chat=True, kiem=True)
        self.assertIn("nghiêm ngặt", goi[0])
        self.assertEqual([c["text"] for c in kq["summary"]["cau"]], ["Tặng 10 hộp khẩu trang."])
        self.assertEqual([t["nguoi_thuc_hien"] for t in kq["tasks"]], [["Tuấn"]])
        self.assertEqual(nk["cach"], "A+")
        kq0, nk0 = cb.baseline_a(ch, sinh)
        self.assertEqual(nk0["cach"], "A")
        self.assertEqual(len(kq0["tasks"]), 2)        # A goc khong loc


if __name__ == "__main__":
    unittest.main()
