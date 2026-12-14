# -*- coding: utf-8 -*-
import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tinh_ngay as tn

D = date(2026, 11, 4)   # thu Tu


class TestTinhNgay(unittest.TestCase):
    def ngay(self, cum, mong, huong=None, suy_ra=None, moc=D):
        kq = tn.giai(cum, moc, huong)
        self.assertEqual(kq.kieu, "ngay", (cum, kq))
        self.assertEqual(kq.tu, mong, cum)
        if suy_ra is not None:
            self.assertEqual(kq.suy_ra, suy_ra, cum)
        return kq

    def khoang(self, cum, a, b, huong=None):
        kq = tn.giai(cum, D, huong)
        self.assertEqual((kq.kieu, kq.tu, kq.den), ("khoang", a, b), cum)

    def chua(self, cum, huong=None):
        self.assertEqual(tn.giai(cum, D, huong).kieu, "chua_giai", cum)

    def test_ten_file(self):
        self.assertEqual(tn.ngay_tu_ten_file("2026-11-04_hop.json"), D)
        self.assertIsNone(tn.ngay_tu_ten_file("hop.json"))
        self.assertIsNone(tn.ngay_tu_ten_file("2026-13-40_hop.json"))

    def test_tuong_doi_ngay(self):
        self.ngay("hôm nay", D, suy_ra=False)
        self.ngay("ngày mai", date(2026, 11, 5))
        self.ngay("ngày kia", date(2026, 11, 6))
        self.ngay("hôm qua", date(2026, 11, 3))
        self.ngay("2 ngày nữa", date(2026, 11, 6))
        self.ngay("3 ngày trước", date(2026, 11, 1))
        self.ngay("ngày mai", date(2027, 1, 1), moc=date(2026, 12, 31))

    def test_thu_tro_tran(self):
        self.ngay("thứ sáu", date(2026, 11, 6), "tuong_lai", suy_ra=True)
        self.ngay("thứ 6", date(2026, 11, 6), "tuong_lai")
        self.ngay("thứ ba", date(2026, 11, 10), "tuong_lai")
        self.ngay("chủ nhật", date(2026, 11, 8), "tuong_lai")
        self.ngay("thứ sáu", date(2026, 10, 30), "qua_khu")
        self.chua("thứ tư", "tuong_lai")      # trung thu cua ngay hop
        self.chua("thứ sáu", None)            # thieu huong

    def test_thu_co_tuan(self):
        self.ngay("thứ sáu tuần này", date(2026, 11, 6), suy_ra=False)
        self.ngay("thứ 4 tuần sau", date(2026, 11, 11))
        self.ngay("thứ tư tuần tới", date(2026, 11, 11))
        self.ngay("thứ sáu tuần trước", date(2026, 10, 30))
        self.ngay("chủ nhật tuần này", date(2026, 11, 8))
        self.ngay("thứ sáu tới", date(2026, 11, 6), suy_ra=True)
        self.ngay("thứ tư tới", date(2026, 11, 11), suy_ra=True)   # trung thu: lan tiep theo
        self.ngay("thứ ba vừa rồi", date(2026, 11, 3), suy_ra=True)

    def test_han_chot_da_qua(self):
        kq = tn.giai("thứ hai tuần này", D, "tuong_lai")
        self.assertEqual(kq.tu, date(2026, 11, 2))
        self.assertTrue(kq.can_nguoi_duyet)
        self.assertFalse(tn.giai("thứ sáu tuần này", D, "tuong_lai").can_nguoi_duyet)

    def test_tuan_thang(self):
        self.khoang("tuần này", date(2026, 11, 2), date(2026, 11, 8))
        self.khoang("tuần sau", date(2026, 11, 9), date(2026, 11, 15))
        self.khoang("tuần trước", date(2026, 10, 26), date(2026, 11, 1))
        self.khoang("cuối tuần này", date(2026, 11, 7), date(2026, 11, 8))
        self.khoang("đầu tuần sau", date(2026, 11, 9), date(2026, 11, 10))
        self.khoang("tháng sau", date(2026, 12, 1), date(2026, 12, 31))
        self.khoang("tháng này", date(2026, 11, 1), date(2026, 11, 30))
        self.ngay("cuối tháng này", date(2026, 11, 30), suy_ra=True)
        self.ngay("cuối tháng sau", date(2026, 12, 31))

    def test_ngay_thang(self):
        self.ngay("ngày 20 tháng 11", date(2026, 11, 20), "tuong_lai", suy_ra=True)
        self.ngay("ngày 20 tháng 10", date(2027, 10, 20), "tuong_lai")
        self.ngay("ngày 20 tháng 10", date(2026, 10, 20), "qua_khu")
        self.ngay("ngày 9 tháng 10 năm 2026", date(2026, 10, 9), suy_ra=False)
        self.ngay("15/11", date(2026, 11, 15), "tuong_lai")
        self.ngay("15/11/2026", date(2026, 11, 15))
        self.ngay("ngày 5 tháng 1", date(2027, 1, 5), "tuong_lai", moc=date(2026, 12, 30))
        self.ngay("ngày 20", date(2026, 11, 20), "tuong_lai", suy_ra=True)
        self.chua("30 tháng 2", "tuong_lai")
        self.chua("ngày 20 tháng 11", None)   # thieu huong, khong co nam

    def test_khong_nhan_dang(self):
        self.chua("sau khi xong phần A", "tuong_lai")
        self.chua("khi nào có kết quả", "tuong_lai")

    def test_tim_cum(self):
        vb = "nộp trước thứ sáu tuần này, họp lại ngày 20 tháng 11 và báo cáo vào cuối tháng sau"
        cum = [c for _, _, c in tn.tim_cum(vb)]
        self.assertEqual(cum, ["thứ sáu tuần này", "ngày 20 tháng 11", "cuối tháng sau"])

    def test_kiem_cheo(self):
        self.assertTrue(tn.kiem_cheo_thu_ngay("sáu", 9, 10, 2026))      # 9/10/2026 la thu Sau
        self.assertFalse(tn.kiem_cheo_thu_ngay("hai", 9, 10, 2026))
        self.assertIsNone(tn.kiem_cheo_thu_ngay("sáu", 30, 2, 2026))
        self.assertEqual(tn.phat_hien_ngay_hien_tai("hôm nay là thứ sáu ngày 9 tháng 10")["thang"], 10)

    def test_doi_chieu_moc(self):
        self.assertEqual(tn.doi_chieu_moc(date(2026, 10, 9), "hôm nay là thứ sáu ngày 9 tháng 10")[0], True)
        self.assertEqual(tn.doi_chieu_moc(date(2026, 11, 4), "hôm nay là ngày 9 tháng 10")[0], False)
        self.assertEqual(tn.doi_chieu_moc(D, "không có câu ngày")[0], None)


if __name__ == "__main__":
    unittest.main()
