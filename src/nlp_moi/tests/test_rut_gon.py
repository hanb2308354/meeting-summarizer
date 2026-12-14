# -*- coding: utf-8 -*-
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rut_gon_tom_tat as rg


class TestKhuTrung(unittest.TestCase):
    def test_vong_lap_mot_mau_cau(self):
        mau = "Các đồng chí đề xuất rằng cần tiếp tục nghiên cứu và áp dụng các %s trong bài giảng."
        cau = [{"text": "Cuộc họp đánh giá bài học.", "stt": [1]}] + \
              [{"text": mau % x, "stt": [10 + i]} for i, x in enumerate(["bước", "hoạt động", "bản đầm"] * 10)]
        moi, bo = rg.khu_trung_cau(cau)
        self.assertEqual(len(moi), 2)
        self.assertEqual(bo, 29)
        self.assertEqual(moi[1]["stt"], list(range(10, 40)))            # giữ đủ bằng chứng của các câu trùng

    def test_cau_khac_nhau_khong_bi_bo(self):
        cau = [{"text": "Công ty tặng mười hộp khẩu trang.", "stt": [1]}, {"text": "Thưởng dự án chia theo đóng góp.", "stt": [2]},
               {"text": "Du lịch dời đến cuối năm.", "stt": [3]}]
        moi, bo = rg.khu_trung_cau(cau)
        self.assertEqual((len(moi), bo), (3, 0))

    def test_giu_thu_tu_va_cau_dau(self):
        cau = [{"text": "Họp về thưởng và lương.", "stt": [1]}, {"text": "Họp về thưởng và lương nữa.", "stt": [2]}]
        moi, _ = rg.khu_trung_cau(cau)
        self.assertEqual(moi[0]["text"], "Họp về thưởng và lương.")


if __name__ == "__main__":
    unittest.main()
