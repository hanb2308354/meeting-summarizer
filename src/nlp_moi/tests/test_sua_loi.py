# -*- coding: utf-8 -*-
import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import m0_dau_vao as m0
import chay_pipeline as cp
import kiem_chuoi as kc
import danh_gia as dg
from phan_tich_dau_ra import cuu_mang, tach_hoac_cuu
from tests.test_pipeline import ROWS, MoHinhGia


class TestCuuJson(unittest.TestCase):
    CAT = '{"the": [{"loai": "quyet_dinh", "noi_dung": "a", "stt": [1]}, {"loai": "y_chinh", "noi_dung": "b", "stt": [2]}, {"loai": "so_lieu", "noi_dung": "bi cat'

    def test_cuu_doi_tuong_day_du(self):
        self.assertEqual([x["noi_dung"] for x in cuu_mang(self.CAT, "the")], ["a", "b"])

    def test_tach_hoac_cuu(self):
        obj, cuu = tach_hoac_cuu(self.CAT, "the")
        self.assertTrue(cuu)
        self.assertEqual(len(obj["the"]), 2)
        obj, cuu = tach_hoac_cuu('{"the": []}', "the")
        self.assertFalse(cuu)
        self.assertEqual(tach_hoac_cuu("khong co gi", "the"), (None, False))

    def test_cuu_cau_tom_tat(self):
        txt = '{"summary": {"cau": [{"text": "x", "stt": [1]}, {"text": "bi cat'
        obj, cuu = tach_hoac_cuu(txt, "cau")
        self.assertEqual(obj["summary"]["cau"][0]["text"], "x")


class TestNhanSpeaker(unittest.TestCase):
    def test_nhan_speaker_khong_bi_coi_la_ten_la(self):
        vb = {5: "tuấn phụ trách phần api"}
        viec = {"nguoi_thuc_hien": ["C"], "noi_dung": "phụ trách phần api", "stt": [5]}
        self.assertFalse(kc.kiem_viec(viec, vb)["hop_le"])                      # khong biet nhan -> bi loai
        self.assertTrue(kc.kiem_viec(viec, vb, nhan_speaker={"A", "B", "C"})["hop_le"])


class TestDuPhong(unittest.TestCase):
    def test_tom_tat_hong_dung_du_phong_va_luu_tho(self):
        class Hong(MoHinhGia):
            def __call__(self, msgs, n):
                if "VIẾT TÓM TẮT" in msgs[1]["content"]:
                    self.goi.append("VIẾT TÓM TẮT")
                    return "xin loi, khong the"
                return super().__call__(msgs, n)
        ch = m0.chuan_hoa_cuoc_hop(ROWS, "2026-11-04_hop.json")
        kq, nk = cp.pipeline(ch, Hong(), toi_da_tu=25, tom_tat_gon=False)
        self.assertTrue(nk.get("tom_tat_du_phong"))
        self.assertGreater(len(kq["summary"]["cau"]), 0)
        self.assertTrue(all(c["stt"] for c in kq["summary"]["cau"]))
        self.assertTrue(any(t["loai"] == "viet" for t in nk["tho"]))

    def test_chay_thu_muc_luu_file_tho(self):
        with tempfile.TemporaryDirectory() as d:
            dl = Path(d) / "dl"; dl.mkdir()
            (dl / "2026-11-04_hop.json").write_text(json.dumps(ROWS), encoding="utf-8")
            cp.chay_thu_muc(dl, ["2026-11-04_hop.json"], Path(d) / "ra", MoHinhGia())
            self.assertTrue((Path(d) / "ra" / "2026-11-04_hop.tho.json").exists())


class TestPhuChat(unittest.TestCase):
    NHAN = {"meeting": "x", "co_giao_viec": False, "tasks": [], "khong_phai_viec": [],
            "key_points": [{"id": "K1", "loai": "quyet_dinh", "noi_dung": "a", "trang_thai": "da_thong_nhat", "bat_buoc": True, "stt": [3, 4]},
                           {"id": "K2", "loai": "quyet_dinh", "noi_dung": "b", "trang_thai": "da_thong_nhat", "bat_buoc": True, "stt": [20]}]}
    VB = {i: "x" for i in range(40)}

    def test_trich_dan_rong_khong_duoc_phu_chat(self):
        kq = {"summary": {"cau": [{"text": "tóm tắt cả cuộc họp", "stt": list(range(0, 30))}]}}
        r = dg.danh_gia_tom_tat(self.NHAN, kq, self.VB)
        self.assertEqual(r["do_phu_bat_buoc"], 1.0)          # xap xi long: phu het
        self.assertEqual(r["do_phu_chat"], 0.0)               # chat: khong phu
        self.assertEqual(r["chieu_rong_trich_dan_tb"], 30)

    def test_trich_dan_tap_trung_duoc_phu_chat(self):
        kq = {"summary": {"cau": [{"text": "a", "stt": [3, 4]}, {"text": "b", "stt": [20]}]}}
        r = dg.danh_gia_tom_tat(self.NHAN, kq, self.VB)
        self.assertEqual(r["do_phu_chat"], 1.0)


if __name__ == "__main__":
    unittest.main()
