# -*- coding: utf-8 -*-
import json, sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import viet_lai_tom_tat as vl
import chay_pipeline as cp
import m0_dau_vao as m0

VB = {
    1: "Dạ thưa các anh chị tháng này nhân viên nhận lương đầy đủ.",
    2: "Công ty sẽ gửi tặng mười hộp khẩu trang và năm chai nước rửa tay cho mỗi nhân viên.",
    3: "Em đã ghi chép lại bắt đầu công bố và áp dụng chính sách từ ngày mai.",
    4: "Em có ý kiến gì không em sao em cười hoài vậy.",
    5: "Vấn đề này tôi xin nhường cho trưởng phòng nói.",
    6: "Nhân viên có thâm niên trên mười năm được hỗ trợ thêm hai triệu đồng.",
}
THE = [
    {"loai": "quyet_dinh", "noi_dung": "tháng này các nhân viên phải nhận lương đầy đủ", "trang_thai": "da_thong_nhat", "nguoi_noi": "A", "stt": [1]},
    {"loai": "quyet_dinh", "noi_dung": "công ty sẽ gửi tặng mười hộp khẩu trang và năm chai nước rửa tay", "trang_thai": "da_thong_nhat", "nguoi_noi": "A", "stt": [2]},
    {"loai": "quyet_dinh", "noi_dung": "chính sách thưởng sẽ được áp dụng từ ngày mai", "trang_thai": "da_thong_nhat", "nguoi_noi": "A", "stt": [3]},
    {"loai": "so_lieu", "noi_dung": "mười hộp khẩu trang", "trang_thai": "de_xuat", "nguoi_noi": "A", "stt": [2]},
    {"loai": "so_lieu", "noi_dung": "hai triệu đồng", "trang_thai": "de_xuat", "nguoi_noi": "A", "stt": [6]},
    {"loai": "y_kien", "noi_dung": "em có ý kiến gì không em sao em cười hoài vậy", "trang_thai": "de_xuat", "nguoi_noi": "B", "stt": [4]},
    {"loai": "ket_luan", "noi_dung": "tăng lương cho cả nhóm là hợp lý", "trang_thai": "da_thong_nhat", "nguoi_noi": "B", "stt": [1]},
    {"loai": "quyet_dinh", "noi_dung": "nhân viên có thâm niên trên mười năm được hỗ trợ thêm hai triệu đồng", "trang_thai": "da_thong_nhat", "nguoi_noi": "A", "stt": [6]},
]
DOAN_TOT = ("Cuộc họp thông báo chính sách hỗ trợ nhân viên trong thời điểm dịch bệnh. Nhân viên vẫn nhận lương đầy đủ trong tháng này. "
            "Công ty sẽ gửi tặng mười hộp khẩu trang và năm chai nước rửa tay, đồng thời hỗ trợ thêm hai triệu đồng cho nhân viên có thâm niên trên mười năm. "
            "Chính sách thưởng mới được áp dụng từ ngày mai.")


class Sinh:
    def __init__(self, *tra):
        self.tra, self.goi = list(tra), 0

    def __call__(self, msgs, n):
        self.goi += 1
        return self.tra[min(self.goi - 1, len(self.tra) - 1)]


class TestChonThe(unittest.TestCase):
    def test_bo_manh_so_cut_va_cau_hoi(self):
        nd = [t["noi_dung"] for t in vl.chon_the(THE, VB)]
        self.assertNotIn("mười hộp khẩu trang", nd)           # mảnh số liệu cụt đã nằm trong thẻ quyết định
        self.assertNotIn("hai triệu đồng", nd)
        self.assertFalse(any("ý kiến gì không" in x for x in nd))
        self.assertIn("công ty sẽ gửi tặng mười hộp khẩu trang và năm chai nước rửa tay", nd)

    def test_cau_dai_co_co_khong_khong_bi_coi_la_cau_hoi(self):
        t = [{"loai": "quyet_dinh", "noi_dung": "tháng này nhân viên phải nhận lương mặc dù không đi làm hoặc đi làm ngày có ngày không",
              "trang_thai": "da_thong_nhat", "nguoi_noi": "A", "stt": [1]}]
        self.assertEqual(len(vl.chon_the(t, VB)), 1)


class TestQuyetDinh(unittest.TestCase):
    def test_nhan_xet_khong_co_dau_hieu_chot_khong_phai_quyet_dinh(self):
        nd = [t["noi_dung"] for t in vl.loc_quyet_dinh(THE)]
        self.assertIn("chính sách thưởng sẽ được áp dụng từ ngày mai", nd)
        self.assertNotIn("tăng lương cho cả nhóm là hợp lý", nd)
        nx = [{"loai": "quyet_dinh", "noi_dung": "công tác chuẩn bị chu đáo", "trang_thai": "da_thong_nhat", "stt": [1]}]
        self.assertEqual(vl.loc_quyet_dinh(nx), [])


class TestVietGon(unittest.TestCase):
    def test_mo_hinh_viet_tot_duoc_dung(self):
        sinh = Sinh(json.dumps({"chu_de": "Chính sách hỗ trợ nhân viên mùa dịch", "tom_tat": DOAN_TOT}, ensure_ascii=False))
        kq = vl.viet_gon(sinh, THE, VB)
        self.assertEqual(kq["cach"], "mo_hinh")
        self.assertEqual(kq["tom_tat"], DOAN_TOT)
        self.assertEqual(kq["chu_de"], "Chính sách hỗ trợ nhân viên mùa dịch")
        self.assertEqual(sinh.goi, 1)

    def test_so_bia_chi_bo_cau_sai_con_lai_van_dung(self):
        xau = DOAN_TOT.replace("hai triệu", "năm triệu")
        sinh = Sinh(json.dumps({"chu_de": "x", "tom_tat": xau}, ensure_ascii=False))
        kq = vl.viet_gon(sinh, THE, VB)
        self.assertEqual(kq["cach"], "mo_hinh_da_loc")
        self.assertEqual(sinh.goi, 1)
        self.assertNotIn("năm triệu", kq["tom_tat"])
        self.assertTrue(any("năm triệu" in c for c in kq["da_bo"]))
        self.assertIn("Nhân viên vẫn nhận lương", kq["tom_tat"])

    def test_mot_cau_sai_thi_goi_lai_kem_ly_do_roi_ve_luat(self):
        xau = "Công ty hỗ trợ thêm năm triệu đồng cho nhân viên có thâm niên trên mười năm trong tháng này."
        prompts = []

        class S2(Sinh):
            def __call__(s, msgs, n):
                prompts.append(msgs[1]["content"])
                return super().__call__(msgs, n)
        s2 = S2(json.dumps({"chu_de": "x", "tom_tat": xau}, ensure_ascii=False))
        kq = vl.viet_gon(s2, THE, VB)
        self.assertEqual((kq["cach"], s2.goi), ("luat", 2))
        self.assertNotIn("bản nháp trước bị loại", prompts[0])
        self.assertIn("bản nháp trước bị loại vì", prompts[1])        # lần 2 có phản hồi, không gửi lại y hệt

    def test_json_hong_roi_ve_luat(self):
        kq = vl.viet_gon(Sinh("khong phai json"), THE, VB)
        self.assertEqual(kq["cach"], "luat")
        self.assertTrue(kq["tom_tat"])

    def test_cau_lap_bi_bat(self):
        lap = DOAN_TOT + " Nhân viên vẫn nhận lương đầy đủ trong tháng này."
        sinh = Sinh(json.dumps({"chu_de": "x", "tom_tat": lap}, ensure_ascii=False))
        kq = vl.viet_gon(sinh, THE, VB)
        self.assertEqual((kq["cach"], sinh.goi), ("mo_hinh_da_loc", 1))     # bỏ câu lặp, không cần gọi lại
        self.assertEqual(kq["tom_tat"].count("Nhân viên vẫn nhận lương"), 1)

    def test_qua_dai_bi_bat(self):
        dai = " ".join([DOAN_TOT] * 3)
        self.assertTrue(vl.kiem_doan(dai, vl.chon_the(THE, VB), VB))

    def test_khong_co_the(self):
        self.assertEqual(vl.viet_gon(Sinh("{}"), [], VB)["cach"], "khong_co_the")

    def test_du_phong_khong_vuot_gioi_han_tu(self):
        nhieu = [dict(THE[1], noi_dung=("công ty sẽ gửi tặng " + " ".join(["mười hộp khẩu trang"] * 8)), stt=[2 + 0 * i]) for i in range(8)]
        nhieu = [dict(t, noi_dung=t["noi_dung"] + " lần %d" % i) for i, t in enumerate(nhieu)]
        van, _ = vl.tom_tat_xac_dinh(nhieu)
        self.assertLessEqual(len(van.split()), vl.MAX_TU + 30)


class TestVietNhan(unittest.TestCase):
    NN = {1: "A", 2: "A", 3: "A", 4: "B", 5: "C", 6: "A"}

    def test_tu_nhan_co_han(self):
        v = vl.viec_tu_nhan(THE, VB, self.NN, date(2026, 6, 12))
        self.assertEqual(len(v), 1)
        self.assertEqual(v[0]["nguoi_thuc_hien"], ["A"])
        self.assertEqual(v[0]["deadline_goc"], "ngày mai")
        self.assertEqual(v[0]["deadline_chuan_hoa"], "2026-06-13")

    def test_khong_biet_ngay_hop_thi_giu_chu(self):
        v = vl.viec_tu_nhan(THE, VB, self.NN, None)
        self.assertIsNone(v[0]["deadline_chuan_hoa"])

    def test_hom_nay_khong_tinh_la_han(self):
        vb = {**VB, 3: "Em đã ghi chép lại và áp dụng chính sách hôm nay."}
        self.assertEqual(vl.viec_tu_nhan(THE, vb, self.NN, date(2026, 6, 12)), [])

    def test_loc_viec_khong_that(self):
        ds = [{"noi_dung": "vấn đề này tôi xin nhường cho trưởng phòng nói về vấn đề này"},
              {"noi_dung": "em xin lỗi mọi người"}, {"noi_dung": "soạn báo cáo quý ba"}]
        giu, bo = vl.loc_viec_that(ds)
        self.assertEqual([v["noi_dung"] for v in giu], ["soạn báo cáo quý ba"])
        self.assertEqual(bo, 2)


_VB0 = {0: "Xin chào mọi người, chúng ta bắt đầu cuộc họp.", **VB}
_ROWS = [{"stt": i, "speaker": "A" if i != 4 else "B", "start": float(i * 5), "end": float(i * 5 + 4), "goc": _VB0[i], "sach": _VB0[i],
          "tach_tu": _VB0[i], "xa_giao": False} for i in sorted(_VB0)]


class TestPipelineGon(unittest.TestCase):
    ROWS = _ROWS

    def test_pipeline_dung_doan_viet_lai_va_viec_tu_nhan(self):
        ch = m0.chuan_hoa_cuoc_hop(self.ROWS, "2026-06-12_hop.json")

        class MH:
            def __init__(s):
                s.dem = []

            def __call__(s, msgs, n):
                nd = msgs[1]["content"]
                s.dem.append(nd.split("\n")[0])
                if "TRÍCH THẺ" in nd:
                    return json.dumps({"the": THE}, ensure_ascii=False)
                if "VIẾT TÓM TẮT GỌN" in nd:
                    return json.dumps({"chu_de": "Chính sách hỗ trợ nhân viên mùa dịch", "tom_tat": DOAN_TOT}, ensure_ascii=False)
                if "TRÍCH VIỆC" in nd:
                    return json.dumps({"tasks": []})
                return "{}"
        mh = MH()
        kq, nk = cp.pipeline(ch, mh, toi_da_tu=900, cach_viec="toan_van")
        self.assertEqual(kq["tom_tat_gon"], DOAN_TOT)
        self.assertEqual(kq["chu_de"], "Chính sách hỗ trợ nhân viên mùa dịch")
        self.assertEqual(nk["tom_tat_cach"], "mo_hinh")
        self.assertNotIn("NHIỆM VỤ: VIẾT TÓM TẮT", mh.dem)       # không còn viết-gộp-sửa nhiều lần
        self.assertEqual([v["deadline_chuan_hoa"] for v in kq["tasks"]], ["2026-06-13"])


class TestVietLaiKetQuaCu(unittest.TestCase):
    def test_viet_lai_tu_the_da_luu(self):
        kq = {"meeting": "2026-06-12_hop.json", "the": THE, "tasks": [], "summary": {"cau": []}}
        sinh = Sinh(json.dumps({"chu_de": "Chính sách hỗ trợ nhân viên mùa dịch", "tom_tat": DOAN_TOT}, ensure_ascii=False))
        moi = vl.viet_lai_ket_qua(kq, VB, sinh)
        self.assertEqual(moi["tom_tat_gon"], DOAN_TOT)
        self.assertEqual(moi["chu_de"], "Chính sách hỗ trợ nhân viên mùa dịch")
        self.assertEqual(moi["tom_tat_cach"], "mo_hinh")
        self.assertNotIn("tom_tat_gon", kq)                  # không sửa dict gốc

    def test_mo_hinh_hong_thi_van_co_ban_luat(self):
        moi = vl.viet_lai_ket_qua({"the": THE}, VB, Sinh("???"))
        self.assertEqual(moi["tom_tat_cach"], "luat")
        self.assertTrue(moi["tom_tat_gon"])


class TestNhanNguoiNoiVaBanNhap(unittest.TestCase):
    def test_nhan_nguoi_noi_khong_bi_coi_la_ten_bia(self):
        doan = DOAN_TOT.replace("Nhân viên vẫn nhận lương", "Theo A, nhân viên vẫn nhận lương")
        self.assertEqual(vl.kiem_doan(doan, vl.chon_the(THE, VB), VB), [])

    def test_ban_nhap_duoc_giu_ke_ca_khi_bi_loai(self):
        xau = DOAN_TOT.replace("hai triệu", "năm triệu")
        kq = vl.viet_gon(Sinh(json.dumps({"chu_de": "x", "tom_tat": xau}, ensure_ascii=False)), THE, VB)
        self.assertEqual(len(kq["ban_nhap"]), 1)
        self.assertEqual(kq["ban_nhap"][0]["doan"], xau)
        self.assertTrue(kq["ban_nhap"][0]["loi"])


VB_DOI = {**VB, 7: "Theo dự định cuối tháng sáu công ty tổ chức chuyến du lịch Nha Trang nhưng vì dịch bệnh công ty quyết định dời lại đến cuối năm."}
THE_DOI = THE + [{"loai": "quyet_dinh", "noi_dung": "tổ chức chuyến du lịch vào cuối tháng sáu", "trang_thai": "de_xuat", "nguoi_noi": "C", "stt": [7]}]


class TestDoiHoan(unittest.TestCase):
    CAU_SAI = "Công ty đề xuất tổ chức chuyến du lịch Nha Trang vào cuối tháng sáu nếu tình hình dịch bệnh ổn định."
    CAU_DUNG = "Chuyến du lịch Nha Trang dự định cuối tháng sáu bị dời lại đến cuối năm vì dịch bệnh."

    def test_bat_cau_viet_nhu_ke_hoach_cu_con_nguyen(self):
        chon = vl.chon_the(THE_DOI, VB_DOI)
        self.assertTrue(vl._cau_bo_sot_doi(self.CAU_SAI, chon, VB_DOI))
        self.assertFalse(vl._cau_bo_sot_doi(self.CAU_DUNG, chon, VB_DOI))
        self.assertFalse(vl._cau_bo_sot_doi("Công ty tặng quà chống dịch.", chon, VB_DOI))      # câu về việc khác không bị oan

    def test_sua_doan_bo_dung_cau_sai(self):
        chon = vl.chon_the(THE_DOI, VB_DOI)
        moi, bo = vl.sua_doan(DOAN_TOT + " " + self.CAU_SAI, chon, VB_DOI)
        self.assertEqual(bo, [self.CAU_SAI])
        self.assertEqual(moi, DOAN_TOT)

    def test_qua_it_cau_con_lai_thi_khong_sua(self):
        chon = vl.chon_the(THE_DOI, VB_DOI)
        self.assertEqual(vl.sua_doan(self.CAU_SAI, chon, VB_DOI)[0], None)

    def test_viet_lai_tu_ban_nhap_khong_goi_mo_hinh(self):
        kq = {"the": THE_DOI, "tom_tat_ban_nhap": [{"doan": DOAN_TOT + " " + self.CAU_SAI, "loi": ["bỏ sót dời/hoãn"]}]}
        r = vl.viet_lai_tu_ban_nhap(kq, VB_DOI)
        self.assertEqual((r["tom_tat_gon"], r["tom_tat_cach"], r["tom_tat_da_bo"]), (DOAN_TOT, "mo_hinh_da_loc", [self.CAU_SAI]))
        self.assertEqual(vl.viet_lai_tu_ban_nhap({"the": THE}, VB), {"the": THE})        # không có bản nháp thì giữ nguyên


if __name__ == "__main__":
    unittest.main()
