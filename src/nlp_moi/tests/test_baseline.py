# -*- coding: utf-8 -*-
import sys, json, tempfile, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import m0_dau_vao as m0
from phan_tich_dau_ra import tach_json, chuan_ket_qua
import chay_baseline as cb


def dong(stt, spk, a, b, text):
    return {"stt": stt, "speaker": spk, "start": a, "end": b, "goc": text, "sach": text, "tach_tu": text, "xa_giao": False}


class TestTachJson(unittest.TestCase):
    def test_thuan(self):
        self.assertEqual(tach_json('{"a": 1}'), {"a": 1})

    def test_hang_rao_va_think(self):
        self.assertEqual(tach_json('<think>nghĩ {x}</think>\n```json\n{"a": [1, 2]}\n```\nhết'), {"a": [1, 2]})

    def test_co_van_ban_thua_va_dau_phay_thua(self):
        self.assertEqual(tach_json('Đây là kết quả: {"a": [1, 2,], "b": "x}y"} cảm ơn'), {"a": [1, 2], "b": "x}y"})

    def test_hong(self):
        self.assertIsNone(tach_json('{"a": '))
        self.assertIsNone(tach_json("khong co json"))
        self.assertIsNone(tach_json(""))


class TestChuanKetQua(unittest.TestCase):
    OBJ = {"summary": {"cau": [{"text": "Chốt họp lại.", "stt": [1, 2, 99]}, {"text": "Không nguồn", "stt": []},
                              {"text": "Sai nguồn", "stt": [500]}]},
           "tasks": [{"nguoi_thuc_hien": "Tuấn", "noi_dung": "Làm lại trang chủ", "deadline_goc": "thứ sáu",
                      "trang_thai_giao_viec": "da_giao", "stt": [3]},
                     {"nguoi_thuc_hien": ["Lan"], "noi_dung": "Việc bịa", "stt": []},
                     {"nguoi_thuc_hien": [], "noi_dung": "Việc lạ trạng thái", "trang_thai_giao_viec": "khac", "stt": [4]}]}

    def test_loc_stt_va_tinh_ngay(self):
        kq, loi = chuan_ket_qua(self.OBJ, "x.json", {0, 1, 2, 3, 4}, date(2026, 11, 4))
        self.assertEqual(kq["summary"]["cau"], [{"text": "Chốt họp lại.", "stt": [1, 2]}])
        self.assertEqual(loi["cau_bo_vi_khong_co_stt"], 1)
        self.assertEqual(loi["cau_stt_khong_hop_le"], 2)       # 99 bi bo, 500 bi bo ca cau
        self.assertEqual(loi["viec_bo_vi_khong_co_stt"], 1)
        t = kq["tasks"]
        self.assertEqual(len(t), 2)
        self.assertEqual(t[0]["nguoi_thuc_hien"], ["Tuấn"])
        self.assertEqual((t[0]["deadline_chuan_hoa"], t[0]["trang_thai_deadline"]), ("2026-11-06", "ro"))
        self.assertEqual(t[1]["trang_thai_giao_viec"], "chua_phan_cong")

    def test_khong_co_ngay_hop_thi_chua_giai(self):
        kq, _ = chuan_ket_qua(self.OBJ, "x.json", {0, 1, 2, 3, 4}, None)
        self.assertEqual((kq["tasks"][0]["deadline_chuan_hoa"], kq["tasks"][0]["trang_thai_deadline"]), (None, "tuong_doi_chua_giai"))

    def test_khong_phai_dict(self):
        kq, loi = chuan_ket_qua(["x"], "x.json", {0})
        self.assertEqual(kq["tasks"], [])
        self.assertEqual(loi["khong_phai_dict"], 1)


class TestBaseline(unittest.TestCase):
    def ch(self, n=30):
        rows = [dong(i, "AB"[i % 2], i * 10, i * 10 + 9, " ".join(["từ"] * 60) + ".") for i in range(n)]
        return m0.chuan_hoa_cuoc_hop(rows, "2026-11-04_x.json")

    def test_a_goi_mot_lan(self):
        goi = []
        def sinh(msgs, n):
            goi.append(msgs)
            return json.dumps({"summary": {"cau": [{"text": "ý", "stt": [0]}]}, "tasks": []})
        kq, nk = cb.baseline_a(self.ch(), sinh)
        self.assertEqual(len(goi), 1)
        self.assertEqual(kq["summary"]["cau"][0]["stt"], [0])
        self.assertTrue(nk["json_hop_le"])
        self.assertIn("[0] A:", goi[0][1]["content"])

    def test_a_json_hong_khong_sap(self):
        kq, nk = cb.baseline_a(self.ch(), lambda m, n: "xin loi toi khong biet")
        self.assertEqual(kq["summary"]["cau"], [])
        self.assertFalse(nk["json_hop_le"])

    def test_b_gop_cac_cua_so_va_khu_trung_viec(self):
        dem = {"n": 0}
        def sinh(msgs, n):
            dem["n"] += 1
            if "gộp các câu trùng ý" in msgs[1]["content"]:
                return json.dumps({"summary": {"cau": [{"text": "gộp", "stt": [1, 2]}]}})
            return json.dumps({"summary": {"cau": [{"text": "ý %d" % i, "stt": [i]} for i in range(0, 30, 3)]},
                               "tasks": [{"nguoi_thuc_hien": ["Lộc"], "noi_dung": "rà phiếu xuất", "stt": [2]}]})
        kq, nk = cb.baseline_b(self.ch(), sinh, toi_da_tu=300, toi_da_cau_cuoi=5)
        self.assertGreater(nk["so_cua_so"], 1)
        self.assertEqual(len(kq["tasks"]), 1)                 # viec trung o nhieu cua so chi giu mot
        self.assertEqual(kq["summary"]["cau"], [{"text": "gộp", "stt": [1, 2]}])
        self.assertEqual(nk["so_lan_goi"], nk["so_cua_so"] + 1)

    def test_chay_thu_muc_va_bo_qua_file_da_co(self):
        with tempfile.TemporaryDirectory() as d:
            dl = Path(d) / "dl"; dl.mkdir()
            rows = [dong(i, "A", i * 10, i * 10 + 9, "nội dung %d." % i) for i in range(5)]
            (dl / "2026-11-04_x.json").write_text(json.dumps(rows), encoding="utf-8")
            sinh = lambda m, n: json.dumps({"summary": {"cau": [{"text": "ý", "stt": [1]}]}, "tasks": []})
            r1 = cb.chay_thu_muc(dl, ["2026-11-04_x.json"], Path(d) / "ra", sinh, "A")
            r2 = cb.chay_thu_muc(dl, ["2026-11-04_x.json"], Path(d) / "ra", sinh, "A")
            self.assertEqual((len(r1), len(r2)), (1, 0))
            self.assertTrue((Path(d) / "ra" / "2026-11-04_x.ket_qua.json").exists())


if __name__ == "__main__":
    unittest.main()
