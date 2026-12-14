# -*- coding: utf-8 -*-
import sys, unittest, unicodedata
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import m0_dau_vao as m0
import m2_luot_noi as m2


def dong(stt, spk, a, b, text, xg=False):
    return {"stt": stt, "speaker": spk, "start": a, "end": b, "goc": text, "sach": text, "tach_tu": text, "xa_giao": xg}


class TestM0(unittest.TestCase):
    def test_hop_le_va_ngay(self):
        ch = m0.chuan_hoa_cuoc_hop([dong(0, "SPEAKER_00", 0, 2, "xin chào"), dong(1, "SPEAKER_01", 2, 4, "dạ")], "2026-11-04_hop.json")
        self.assertEqual(ch.ngay_hop, date(2026, 11, 4))
        self.assertEqual(ch.anh_xa_speaker, {"SPEAKER_00": "A", "SPEAKER_01": "B"})
        self.assertEqual([x["spk"] for x in ch.cau], ["A", "B"])
        self.assertEqual(ch.canh_bao, [])

    def test_giu_nhan_mot_chu(self):
        ch = m0.chuan_hoa_cuoc_hop([dong(0, "C", 0, 1, "a"), dong(1, "A", 1, 2, "b")], "2026-11-04_x.json")
        self.assertEqual([x["spk"] for x in ch.cau], ["C", "A"])

    def test_thieu_ngay_chi_canh_bao(self):
        ch = m0.chuan_hoa_cuoc_hop([dong(0, "A", 0, 1, "a")], "hop.json")
        self.assertIsNone(ch.ngay_hop)
        self.assertTrue(any("ngay hop" in c for c in ch.canh_bao))

    def test_chuan_hoa_nfc(self):
        tu = unicodedata.normalize("NFD", "tiếng việt")
        ch = m0.chuan_hoa_cuoc_hop([dong(0, "A", 0, 1, tu)], "2026-11-04_x.json")
        self.assertEqual(ch.cau[0]["sach"], unicodedata.normalize("NFC", "tiếng việt"))
        self.assertTrue(any("NFC" in c for c in ch.canh_bao))

    def test_loi_chan(self):
        for du_lieu in ([], {}, [dong(1, "A", 0, 1, "a")], [dong(0, "A", 2, 1, "a")],
                        [{"stt": 0, "speaker": "A"}], [dict(dong(0, "A", 0, 1, "a"), xa_giao="x")]):
            with self.assertRaises(m0.LoiDauVao):
                m0.chuan_hoa_cuoc_hop(du_lieu, "2026-11-04_x.json")


class TestM2(unittest.TestCase):
    def ch(self, rows):
        return m0.chuan_hoa_cuoc_hop(rows, "2026-11-04_x.json")

    def test_gop_cung_nguoi_khoang_lang_nho(self):
        l = m2.gop_luot(self.ch([dong(0, "A", 0, 9, "mình bắt đầu họp."), dong(1, "A", 9.5, 18, "hôm nay bàn về kế hoạch.")]))
        self.assertEqual(len(l), 1)
        self.assertEqual(l[0].stt, [0, 1])

    def test_cat_giua_cau_cho_phep_khoang_lang_lon(self):
        rows = [dong(0, "A", 0, 9, "tuần này nhóm cần hoàn thành"), dong(1, "A", 13, 20, "phần giao diện.")]
        self.assertEqual(len(m2.gop_luot(self.ch(rows))), 1)
        rows2 = [dong(0, "A", 0, 9, "tuần này nhóm cần hoàn thành."), dong(1, "A", 13, 20, "phần giao diện.")]
        self.assertEqual(len(m2.gop_luot(self.ch(rows2))), 2)     # da ket cau va lang > 2s

    def test_khac_nguoi_khong_gop(self):
        l = m2.gop_luot(self.ch([dong(0, "A", 0, 9, "Tuấn phụ trách phần API."), dong(1, "B", 9.2, 15, "mình sẽ làm trước thứ Sáu.")]))
        self.assertEqual(len(l), 2)

    def test_phan_hoi_giu_rieng(self):
        rows = [dong(0, "A", 0, 9, "em Tuấn làm phần API nhé"), dong(1, "B", 9.1, 10, "dạ vâng"), dong(2, "B", 10.2, 18, "em làm trước thứ Sáu")]
        l = m2.gop_luot(self.ch(rows))
        self.assertEqual([x.stt for x in l], [[0], [1], [2]])
        self.assertTrue(l[1].la_phan_hoi)

    def test_manh_vun_khac_nguoi_gop_va_giu_stt(self):
        rows = [dong(0, "C", 0, 9, "đối thủ họ chiếm vị trí tốt và có chiến lược"), dong(1, "D", 9.3, 10, "tiếng"), dong(2, "B", 10.5, 18, "tôi cảm thấy lý do đó chưa thỏa đáng.")]
        l = m2.gop_luot(self.ch(rows))
        self.assertEqual([x.stt for x in l], [[0, 1], [2]])
        self.assertTrue(l[0].nhieu_speaker)

    def test_moi_stt_dung_mot_lan_va_dung_thu_tu(self):
        rows = [dong(i, "AB"[i % 2] if i % 3 else "A", i * 5, i * 5 + 4, "ý số %d" % i) for i in range(30)]
        l = m2.gop_luot(self.ch(rows))
        tat_ca = [s for x in l for s in x.stt]
        self.assertEqual(tat_ca, list(range(30)))

    def test_toi_da_tu(self):
        rows = [dong(i, "A", i * 3, i * 3 + 2.5, " ".join(["từ"] * 40) + ".") for i in range(12)]
        l = m2.gop_luot(self.ch(rows), toi_da_tu=100)
        self.assertTrue(all(x.so_tu <= 120 for x in l))
        self.assertEqual([s for x in l for s in x.stt], list(range(12)))

    def test_doc_thoai_khong_dau_cau_van_bi_cat(self):
        rows = [dong(i, "A", i * 3, i * 3 + 2.9, " ".join(["từ"] * 40)) for i in range(40)]   # khong dau cau, khong lang
        l = m2.gop_luot(self.ch(rows), toi_da_tu=220)
        self.assertGreater(len(l), 1)
        self.assertTrue(all(x.so_tu <= 2 * 220 + 40 for x in l))
        self.assertEqual([s for x in l for s in x.stt], list(range(40)))

    def test_dinh_dang_giu_stt(self):
        l = m2.gop_luot(self.ch([dong(0, "A", 0, 9, "một"), dong(1, "A", 9.5, 18, "hai.")]))
        self.assertEqual(l[0].dinh_dang(), "A: [0] một [1] hai.")

    def test_chia_cua_so(self):
        rows = [dong(i, "AB"[i % 2], i * 10, i * 10 + 9, " ".join(["từ"] * 50) + ".") for i in range(40)]
        l = m2.gop_luot(self.ch(rows))
        cs = m2.chia_cua_so(l, toi_da_tu=400, chong_lan=2)
        self.assertGreater(len(cs), 1)
        # moi luot xuat hien trong it nhat mot cua so, cua so lien tiep chong lan
        thay = {x.id for c in cs for x in c["luot"]}
        self.assertEqual(thay, {x.id for x in l})
        self.assertLess(cs[1]["luot"][0].id, cs[0]["luot"][-1].id + 1)


class TestDuLieuThat(unittest.TestCase):
    def test_41_file(self):
        thu = Path("/tmp/zin/processed_moi")
        if not thu.exists():
            self.skipTest("khong co du lieu mau")
        for p in sorted(thu.glob("*.json")):
            ch = m0.doc_cuoc_hop(p)
            l = m2.gop_luot(ch)
            self.assertEqual([s for x in l for s in x.stt], list(range(len(ch.cau))), p.name)
            self.assertTrue(all(x.so_tu <= 520 for x in l), (p.name, max(x.so_tu for x in l)))


if __name__ == "__main__":
    unittest.main()
