# -*- coding: utf-8 -*-
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from so_doc_chu import chuan_hoa, tim_so


class TestSoDocChu(unittest.TestCase):
    def kiem(self, vao, ra):
        self.assertEqual(chuan_hoa(vao)[0], ra, vao)

    def test_so_nguyen(self):
        for vao, ra in [
            ("hai mươi lăm người", "25 người"), ("mười hai người", "12 người"),
            ("mười lăm phút", "15 phút"), ("mười một người", "11 người"),
            ("bảy mươi mốt người", "71 người"), ("hai mươi tư giờ", "24 giờ"),
            ("một trăm linh năm người", "105 người"), ("một trăm hai mươi ba bản", "123 bản"),
            ("hai ngàn không trăm hai mươi sáu", "2026"),
            ("ba nghìn năm trăm đồng", "3500 đồng"), ("hai triệu rưỡi đồng", "2500000 đồng"),
            ("ba triệu rưỡi đồng", "3500000 đồng"), ("mười triệu đồng", "10000000 đồng"),
            ("một tỷ hai trăm triệu", "1200000000"),
        ]:
            self.kiem(vao, ra)

    def test_thap_phan_phan_tram(self):
        self.kiem("hai chấm năm phần trăm", "2.5%")
        self.kiem("ba phẩy một bốn", "3.14")
        self.kiem("mười lăm phần trăm", "15%")
        self.kiem("không phẩy ba phần trăm", "0.3%")

    def test_doc_tung_chu_so(self):
        self.kiem("số điện thoại không chín ba bốn", "số điện thoại 0934")

    def test_ngu_canh_ngay_thang(self):
        self.kiem("ngày hai mươi tháng mười", "ngày 20 tháng 10")
        self.kiem("tháng năm", "tháng 5")
        self.kiem("ngày mười hai tháng mười hai", "ngày 12 tháng 12")

    def test_khong_chuyen_nham(self):
        for van_ban in ["thứ năm tuần sau", "thứ tư", "thứ hai", "năm nay", "năm ngoái", "một số việc",
                        "một vài bạn", "hai bên cùng làm", "ba mẹ", "một chút nữa", "không đồng nghĩa",
                        "hoàn thành không đồng đều", "một lần", "một ý nhỏ", "một cái thái độ"]:
            self.assertEqual(chuan_hoa(van_ban)[0], van_ban, van_ban)

    def test_giu_vi_tri_goc(self):
        van_ban = "doanh thu tăng hai chấm năm phần trăm so với quý trước"
        cum = tim_so(van_ban)
        self.assertEqual(len(cum), 1)
        self.assertEqual(van_ban[cum[0].bat_dau:cum[0].ket_thuc], "hai chấm năm phần trăm")
        self.assertTrue(cum[0].phan_tram)
        self.assertEqual(cum[0].chuoi, "2.5")

    def test_muc_va_don_vi_manh(self):
        self.kiem("mục một là phản hồi", "mục 1 là phản hồi")
        self.kiem("mục năm là thông báo", "mục 5 là thông báo")
        self.kiem("họp một giờ", "họp 1 giờ")
        self.kiem("gọi hai lần", "gọi 2 lần")

    def test_gio_phut_co_so_khong(self):
        self.kiem("lúc chín giờ không tám", "lúc 9 giờ 08")
        self.kiem("chín giờ mười hai", "9 giờ 12")

    def test_nhieu_cum(self):
        self.kiem("hai mươi người họp lúc mười giờ", "20 người họp lúc 10 giờ")


if __name__ == "__main__":
    unittest.main()
