# -*- coding: utf-8 -*-
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kiem_chuoi as kc

VB = {
    66: "tháng này nhân viên nhận lương đầy đủ dù không đi làm",
    67: "công ty tặng mười hộp khẩu trang và năm chai nước rửa tay",
    68: "nhân viên thâm niên trên mười năm hỗ trợ thêm hai triệu đồng",
    38: "thư ký em ghi nhận lại nội dung",
    39: "em bắt đầu công bố và áp dụng chính sách từ ngày mai",
    57: "tuấn phụ trách phần api trước thứ sáu",
}


class TestKiemChuoi(unittest.TestCase):
    def test_so_khop_qua_chu_so(self):
        r = kc.kiem_cau("Công ty tặng 10 hộp khẩu trang và 5 chai nước rửa tay.", [67], VB)
        self.assertTrue(r["hop_le"], r)

    def test_so_sai_bi_bat(self):
        r = kc.kiem_cau("Công ty tặng 20 hộp khẩu trang.", [67], VB)
        self.assertEqual(r["so_sai"], ["20"])
        self.assertFalse(r["hop_le"])

    def test_so_dinh_dang_nghin_va_phan_tram(self):
        vb = {1: "doanh thu một nghìn hai trăm năm mươi đơn vị tăng hai chấm năm phần trăm"}
        self.assertTrue(kc.kiem_cau("Doanh thu 1.250 đơn vị, tăng 2,5%.", [1], vb)["hop_le"])

    def test_so_kem_don_vi_lon(self):
        self.assertEqual(kc.so_trong("hai triệu đồng"), {"2000000"})
        self.assertEqual(kc.so_trong("2 triệu đồng"), {"2000000"})
        self.assertEqual(kc.so_trong("3,5 triệu"), {"3500000"})
        self.assertTrue(kc.kiem_cau("Hỗ trợ thêm 2 triệu đồng.", [68], VB)["hop_le"])
        self.assertEqual(kc.kiem_cau("Hỗ trợ thêm 3 triệu đồng.", [68], VB)["so_sai"], ["3000000"])

    def test_ten_la_bi_bat(self):
        r = kc.kiem_cau("Thư ký Lan công bố chính sách.", [38, 39], VB)
        self.assertEqual(r["ten_la"], ["lan"])

    def test_ten_co_trong_bang_chung(self):
        r = kc.kiem_cau("Giao cho Tuấn phụ trách phần API.", [57], VB)
        self.assertEqual(r["ten_la"], [])

    def test_ngay_mai_co_trong_bang_chung(self):
        self.assertTrue(kc.kiem_cau("Chính sách áp dụng từ ngày mai.", [39], VB)["hop_le"])
        self.assertEqual(kc.kiem_cau("Chính sách áp dụng từ thứ sáu tuần sau.", [39], VB)["ngay_la"], ["thứ sáu tuần sau"])

    def test_khong_bat_duoc_dao_nghia(self):
        """Gioi han da biet: dao dieu kien khong bi bat vi cac tu van co trong bang chung."""
        vb = {76: "do dịch bệnh du lịch dời đến cuối năm nếu tình hình tốt sẽ đi"}
        self.assertTrue(kc.kiem_cau("Dời du lịch đến cuối năm nếu dịch bệnh chưa ổn định.", [76], vb)["hop_le"])

    def test_viec(self):
        tot = {"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần API", "deadline_goc": "trước thứ sáu", "stt": [57]}
        self.assertTrue(kc.kiem_viec(tot, VB)["hop_le"])
        bia = {"nguoi_thuc_hien": ["Lan"], "noi_dung": "gửi báo cáo doanh thu", "deadline_goc": "", "stt": [57]}
        r = kc.kiem_viec(bia, VB)
        self.assertEqual(r["nguoi_la"], ["Lan"])
        self.assertTrue(r["noi_dung_it_trung"])
        han = dict(tot, deadline_goc="ngày 20 tháng 11")
        self.assertTrue(kc.kiem_viec(han, VB)["han_la"])
        nhom = {"nguoi_thuc_hien": ["nhóm"], "noi_dung": "phụ trách phần api", "deadline_goc": "", "stt": [57]}
        self.assertEqual(kc.kiem_viec(nhom, VB)["nguoi_la"], [])

    def test_loc_ket_qua(self):
        kq = {"summary": {"cau": [{"text": "Tặng 10 hộp khẩu trang.", "stt": [67]}, {"text": "Tặng 99 hộp.", "stt": [67]}, {"text": "Không nguồn.", "stt": []}]},
              "tasks": [{"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần API", "stt": [57]},
                        {"nguoi_thuc_hien": ["Lan"], "noi_dung": "việc bịa", "stt": [57]}]}
        moi, tk = kc.loc_ket_qua(kq, VB)
        self.assertEqual([c["text"] for c in moi["summary"]["cau"]], ["Tặng 10 hộp khẩu trang."])
        self.assertEqual(len(moi["tasks"]), 1)
        self.assertEqual(tk, {"cau_bo": 2, "viec_bo": 1})


class TestSaoChep(unittest.TestCase):
    DONG = "có khi em còn phải làm luôn cả phần của nhân viên khác vì họ đi trễ về sớm và không báo trước cho ai biết cả"
    VB = {5: DONG, 6: "tuấn phụ trách phần api trước thứ sáu"}

    def test_chep_nguyen_van_dai_bi_bat(self):
        self.assertTrue(kc.la_sao_chep(self.DONG, [5], self.VB))
        self.assertTrue(kc.la_sao_chep("Có khi em còn phải làm luôn cả phần của nhân viên khác vì họ đi trễ về sớm và không báo trước cho ai.", [5], self.VB))

    def test_dien_dat_lai_hoac_cau_ngan_khong_bi_bat(self):
        self.assertFalse(kc.la_sao_chep("Nhân viên đôi khi phải gánh việc của đồng nghiệp đi trễ, về sớm hoặc vắng mặt không báo trước.", [5], self.VB))
        self.assertFalse(kc.la_sao_chep("Tuấn phụ trách phần API.", [6], self.VB))            # ngắn: giữ

    def test_loc_sao_chep(self):
        kq = {"summary": {"cau": [{"text": self.DONG, "stt": [5]}, {"text": "Tuấn phụ trách API.", "stt": [6]}]},
              "tasks": [{"nguoi_thuc_hien": ["A"], "noi_dung": self.DONG, "stt": [5]}, {"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách API", "stt": [6]}]}
        moi, tk_ = kc.loc_sao_chep(kq, self.VB)
        self.assertEqual([c["text"] for c in moi["summary"]["cau"]], ["Tuấn phụ trách API."])
        self.assertEqual([v["noi_dung"] for v in moi["tasks"]], ["phụ trách API"])
        self.assertEqual(tk_, {"cau_sao_chep_bo": 1, "viec_sao_chep_bo": 1})

    def test_viec_mo_dau_bang_tu_dap_bi_bo(self):
        kq = {"summary": {"cau": []}, "tasks": [{"nguoi_thuc_hien": ["C"], "noi_dung": "dạ vâng em hiểu rồi tôi xin lỗi mọi người", "stt": [6]},
                                                  {"nguoi_thuc_hien": ["Tuấn"], "noi_dung": "phụ trách phần API", "stt": [6]}]}
        moi, tk_ = kc.loc_sao_chep(kq, self.VB)
        self.assertEqual([v["noi_dung"] for v in moi["tasks"]], ["phụ trách phần API"])
        self.assertEqual(tk_["viec_sao_chep_bo"], 1)


if __name__ == "__main__":
    unittest.main()
