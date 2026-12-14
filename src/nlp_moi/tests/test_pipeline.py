# -*- coding: utf-8 -*-
import json, re, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import m0_dau_vao as m0
import chay_pipeline as cp
import danh_gia as dg


def dong(stt, spk, text):
    return {"stt": stt, "speaker": spk, "start": stt * 12.0, "end": stt * 12.0 + 9, "goc": text, "sach": text, "tach_tu": text, "xa_giao": False}


ROWS = [
    dong(0, "A", "hôm nay mình họp về chính sách thưởng."),
    dong(1, "B", "mình đề xuất tăng lương cho cả nhóm."),
    dong(2, "A", "chưa thống nhất việc tăng lương nhé."),
    dong(3, "A", "công ty tặng mười hộp khẩu trang cho mọi người."),
    dong(4, "B", "dạ vâng."),
    dong(5, "A", "tuấn phụ trách phần api trước thứ sáu."),
    dong(6, "B", "dạ em làm."),
    dong(7, "A", "từ ngày mai áp dụng chính sách thưởng mới."),
]


class MoHinhGia:
    def __init__(self):
        self.goi = []

    def __call__(self, msgs, n):
        nd = msgs[1]["content"]
        self.goi.append(nd.split("\n")[0])
        co = lambda s: ("[%d]" % s) in nd
        if "NHIỆM VỤ: TRÍCH THẺ" in nd:
            the = []
            if co(3):
                the += [{"loai": "quyet_dinh", "noi_dung": "Công ty tặng 10 hộp khẩu trang", "trang_thai": "da_thong_nhat", "nguoi_noi": "A", "stt": [3]},
                        {"loai": "so_lieu", "noi_dung": "10 hộp khẩu trang", "trang_thai": "da_thong_nhat", "stt": [3]}]
            if co(1):
                the += [{"loai": "y_kien", "noi_dung": "B đề xuất tăng lương cho cả nhóm, chưa thống nhất", "trang_thai": "de_xuat", "nguoi_noi": "B", "stt": [1, 2]},
                        {"loai": "chu_de", "noi_dung": "bịa không stt", "trang_thai": "da_thong_nhat", "stt": []}]
            return json.dumps({"the": the})
        if "NHIỆM VỤ: TRÍCH VIỆC" in nd:
            if co(5):
                return json.dumps({"tasks": [
                    {"nguoi_thuc_hien": ["Tuấn"], "nguoi_giao": "A", "noi_dung": "phụ trách phần API", "deadline_goc": "trước thứ sáu", "trang_thai_giao_viec": "da_giao", "stt": [5, 6]},
                    {"nguoi_thuc_hien": ["Lan"], "noi_dung": "gửi báo cáo", "trang_thai_giao_viec": "da_giao", "stt": [5]}]})
            return json.dumps({"tasks": []})
        if "NHIỆM VỤ: BỔ SUNG THẺ" in nd:
            return json.dumps({"the": [{"loai": "quyet_dinh", "noi_dung": "Áp dụng chính sách thưởng mới từ ngày mai", "trang_thai": "da_thong_nhat", "stt": [7]}]})
        if "NHIỆM VỤ: VIẾT TÓM TẮT" in nd:
            return json.dumps({"summary": {"cau": [
                {"text": "Cuộc họp bàn về chính sách thưởng.", "stt": [0]},
                {"text": "Công ty tặng 20 hộp khẩu trang.", "stt": [3]},
                {"text": "B đề xuất tăng lương nhưng chưa được thống nhất.", "stt": [1, 2]},
                {"text": "Chính sách mới áp dụng từ ngày mai.", "stt": [7]}]}})
        if "NHIỆM VỤ: SỬA CÂU" in nd:
            return json.dumps({"summary": {"cau": [{"text": "Công ty tặng 10 hộp khẩu trang.", "stt": [3]}]}})
        if "NHIỆM VỤ: CHỦ ĐỀ" in nd:
            return json.dumps({"chu_de": "Chính sách thưởng"})
        return "{}"


class TestPipeline(unittest.TestCase):
    def ch(self):
        return m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")

    def chay(self, **kw):
        mh = MoHinhGia()
        kq, nk = cp.pipeline(self.ch(), mh, toi_da_tu=25, tom_tat_gon=False, **kw)
        return kq, nk, mh

    def test_nhieu_cua_so_va_goi_dung_loai(self):
        kq, nk, mh = self.chay()
        self.assertGreater(nk["so_cua_so"], 1)
        self.assertEqual(sum(1 for g in mh.goi if "TRÍCH THẺ" in g), nk["so_cua_so"])
        self.assertEqual(sum(1 for g in mh.goi if "TRÍCH VIỆC" in g), nk["so_cua_so"])

    def test_the_khong_stt_bi_bo(self):
        kq, nk, _ = self.chay()
        self.assertGreaterEqual(nk["the_bo_khong_stt"], 1)
        self.assertTrue(all(t["stt"] for t in kq["the"]))

    def test_sua_so_sai_bang_vong_sua(self):
        kq, nk, _ = self.chay()
        texts = [c["text"] for c in kq["summary"]["cau"]]
        self.assertNotIn("Công ty tặng 20 hộp khẩu trang.", texts)
        self.assertIn("Công ty tặng 10 hộp khẩu trang.", texts)
        self.assertEqual(nk["vong_sua"], 1)

    def test_khong_sua_thi_cau_sai_bi_bo(self):
        kq, nk, _ = self.chay(so_vong_sua=0)
        self.assertNotIn("Công ty tặng 20 hộp khẩu trang.", [c["text"] for c in kq["summary"]["cau"]])
        self.assertGreaterEqual(nk["cau_bo_sau_kiem"], 1)

    def test_viec_bia_bi_loai_va_han_duoc_tinh(self):
        kq, nk, _ = self.chay()
        self.assertEqual(len(kq["tasks"]), 1)
        t = kq["tasks"][0]
        self.assertEqual(t["nguoi_thuc_hien"], ["Tuấn"])
        self.assertEqual((t["deadline_chuan_hoa"], t["trang_thai_deadline"]), ("2026-11-06", "ro"))
        self.assertEqual(nk["viec_bo_sau_kiem"], 1)

    def test_bu_thieu_goi_lai_luot_quan_trong(self):
        kq, nk, mh = self.chay()
        self.assertEqual(nk["luot_chua_phu_goi_lai"], 1)           # chi luot 7 ("tu ngay mai")
        self.assertTrue(any("BỔ SUNG" in g for g in mh.goi))
        self.assertTrue(any("ngày mai" in t["noi_dung"] for t in kq["the"]))
        kq2, nk2, mh2 = self.chay(bu_thieu=False)
        self.assertFalse(any("BỔ SUNG" in g for g in mh2.goi))

    def test_bang_so_lieu(self):
        kq, _, _ = self.chay()
        self.assertEqual([b["text"] for b in kq["bang_so_lieu"]], ["10 hộp khẩu trang"])

    def test_cham_duoc_bang_danh_gia(self):
        kq, _, _ = self.chay()
        nhan = {"meeting": "2026-11-04_hop.json", "co_giao_viec": True,
                "key_points": [{"id": "K1", "loai": "so_lieu", "noi_dung": "Tặng 10 hộp khẩu trang", "trang_thai": "da_thong_nhat", "bat_buoc": True, "stt": [3]}],
                "tasks": [{"id": "T1", "nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần API", "deadline_goc": "trước thứ sáu", "deadline_chuan_hoa": "2026-11-06",
                           "trang_thai_deadline": "ro", "trang_thai_giao_viec": "da_giao", "stt": [5, 6], "quan_trong": True}],
                "khong_phai_viec": []}
        r = dg.danh_gia_mot(nhan, kq, {x["stt"]: x["sach"] for x in ROWS})
        self.assertEqual(r["cong_viec"]["f1_quan_trong"], 1.0)
        self.assertEqual(r["cong_viec"]["dung_han"], 1.0)
        self.assertEqual(r["tom_tat"]["so_lieu_recall"], 1.0)


class TestTheVaGop(unittest.TestCase):
    def test_chuan_the(self):
        the, bo = cp.chuan_the({"the": [{"loai": "la", "noi_dung": "a", "trang_thai": "x", "stt": [1, 99]}, {"noi_dung": "b", "stt": []}]}, {1, 2})
        self.assertEqual(bo, 1)
        self.assertEqual(the[0]["loai"], "y_chinh")
        self.assertEqual(the[0]["trang_thai"], "chua_ket_luan")
        self.assertEqual(the[0]["stt"], [1])

    def test_gop_trung_va_trang_thai_moi_nhat(self):
        a = {"loai": "de_xuat", "noi_dung": "tăng lương cho cả nhóm", "trang_thai": "de_xuat", "nguoi_noi": "B", "stt": [1]}
        b = {"loai": "de_xuat", "noi_dung": "tăng lương cho cả nhóm ngay", "trang_thai": "bi_bac", "nguoi_noi": "", "stt": [9]}
        c = {"loai": "quyet_dinh", "noi_dung": "tăng lương cho cả nhóm", "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [4]}
        kq = cp.gop_the([a, b, c])
        self.assertEqual(len(kq), 2)
        g = kq[0]
        self.assertEqual((g["trang_thai"], g["stt"], g["nguoi_noi"]), ("bi_bac", [1, 9], "B"))
        self.assertEqual(g["noi_dung"], "tăng lương cho cả nhóm ngay")

    def test_chay_thu_muc(self):
        with tempfile.TemporaryDirectory() as d:
            dl = Path(d) / "dl"; dl.mkdir()
            (dl / "2026-11-04_hop.json").write_text(json.dumps(ROWS), encoding="utf-8")
            r1 = cp.chay_thu_muc(dl, ["2026-11-04_hop.json"], Path(d) / "ra", MoHinhGia())
            r2 = cp.chay_thu_muc(dl, ["2026-11-04_hop.json"], Path(d) / "ra", MoHinhGia())
            self.assertEqual((len(r1), len(r2)), (1, 0))
            kq = json.loads((Path(d) / "ra" / "2026-11-04_hop.ket_qua.json").read_text(encoding="utf-8"))
            self.assertIn("summary", kq)


if __name__ == "__main__":
    unittest.main()
