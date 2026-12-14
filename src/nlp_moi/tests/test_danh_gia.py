# -*- coding: utf-8 -*-
import copy, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import danh_gia as dg

VAN_BAN = {0: "mục một là tồn đầu ngày", 1: "báo cáo hệ thống hiển thị một nghìn hai trăm năm mươi đơn vị",
           2: "lộc rà phiếu xuất", 3: "phúc xác nhận biên bản nhập", 4: "mình sẽ đọc lại biên bản khi nhận được",
           5: "để mình xác nhận với bên liên quan rồi phản hồi trong kênh chung"}
NHAN = {
    "meeting": "x.json", "co_giao_viec": True,
    "key_points": [
        {"id": "K1", "loai": "chu_de", "noi_dung": "Tồn đầu ngày", "trang_thai": "da_thong_nhat", "bat_buoc": True, "stt": [0]},
        {"id": "K2", "loai": "so_lieu", "noi_dung": "Tồn đầu ngày 1.250 đơn vị", "trang_thai": "da_thong_nhat", "bat_buoc": True, "stt": [1]},
    ],
    "tasks": [
        {"id": "T1", "nguoi_thuc_hien": ["Lộc"], "noi_dung": "Rà phiếu xuất", "deadline_goc": "", "deadline_chuan_hoa": None,
         "trang_thai_deadline": "khong_co", "trang_thai_giao_viec": "da_giao", "stt": [2], "quan_trong": True},
        {"id": "T2", "nguoi_thuc_hien": ["Phúc"], "noi_dung": "Xác nhận biên bản nhập", "deadline_goc": "", "deadline_chuan_hoa": None,
         "trang_thai_deadline": "khong_co", "trang_thai_giao_viec": "da_giao", "stt": [3], "quan_trong": True},
        {"id": "T3", "nguoi_thuc_hien": ["B"], "noi_dung": "Đọc lại biên bản", "deadline_goc": "khi nhận được", "deadline_chuan_hoa": None,
         "trang_thai_deadline": "tuong_doi_chua_giai", "trang_thai_giao_viec": "tu_nhan", "stt": [4], "quan_trong": False},
    ],
    "khong_phai_viec": [{"stt": [5], "ly_do": "cam_ket_mo_ho"}],
}
KQ = {
    "meeting": "x.json",
    "summary": {"cau": [
        {"text": "Tồn đầu ngày theo hệ thống là 1250 đơn vị.", "stt": [0, 1]},
    ]},
    "tasks": [
        {"nguoi_thuc_hien": ["Lộc"], "noi_dung": "rà phiếu xuất", "deadline_goc": "", "deadline_chuan_hoa": None,
         "trang_thai_deadline": "khong_co", "stt": [2]},
        {"nguoi_thuc_hien": ["Phúc"], "noi_dung": "xác nhận biên bản nhập", "deadline_goc": "", "deadline_chuan_hoa": None,
         "trang_thai_deadline": "khong_co", "stt": [3]},
    ],
}


class TestDanhGia(unittest.TestCase):
    def test_hoan_hao_cong_viec_quan_trong(self):
        r = dg.danh_gia_mot(NHAN, KQ, VAN_BAN)
        cv = r["cong_viec"]
        self.assertEqual(cv["precision"], 1.0)
        self.assertEqual(cv["recall_quan_trong"], 1.0)
        self.assertEqual(cv["dung_nguoi"], 1.0)
        self.assertEqual(cv["dung_han"], 1.0)
        self.assertEqual(cv["recall_tat_ca"], 2 / 3)
        self.assertEqual(r["tom_tat"]["do_phu_bat_buoc"], 1.0)
        self.assertEqual(r["tom_tat"]["so_lieu_recall"], 1.0)

    def test_thieu_viec(self):
        kq = copy.deepcopy(KQ); kq["tasks"].pop()
        cv = dg.danh_gia_mot(NHAN, kq, VAN_BAN)["cong_viec"]
        self.assertEqual(cv["recall_quan_trong"], 0.5)
        self.assertEqual(cv["precision"], 1.0)

    def test_sai_nguoi(self):
        kq = copy.deepcopy(KQ); kq["tasks"][0]["nguoi_thuc_hien"] = ["Vy"]
        cv = dg.danh_gia_mot(NHAN, kq, VAN_BAN)["cong_viec"]
        # Vy khac Lộc nen khong ghep duoc: mat 1 viec, them 1 viec thua
        self.assertEqual(cv["recall_quan_trong"], 0.5)
        self.assertEqual(cv["precision"], 0.5)

    def test_viec_bia_va_bay(self):
        kq = copy.deepcopy(KQ)
        kq["tasks"].append({"nguoi_thuc_hien": ["E"], "noi_dung": "xác nhận với bên liên quan", "stt": [5]})
        kq["tasks"].append({"nguoi_thuc_hien": ["Z"], "noi_dung": "việc bịa", "stt": []})
        cv = dg.danh_gia_mot(NHAN, kq, VAN_BAN)["cong_viec"]
        self.assertEqual(cv["du_doan_trung_bay"], 1)
        self.assertEqual(cv["du_doan_khong_stt"], 1)
        self.assertLess(cv["precision"], 1.0)

    def test_sai_deadline(self):
        kq = copy.deepcopy(KQ); kq["tasks"][0]["deadline_goc"] = "thứ sáu"; kq["tasks"][0]["deadline_chuan_hoa"] = "2026-11-06"
        cv = dg.danh_gia_mot(NHAN, kq, VAN_BAN)["cong_viec"]
        self.assertEqual(cv["dung_han"], 0.5)

    def test_so_lieu_sai_va_cau_khong_stt(self):
        kq = copy.deepcopy(KQ)
        kq["summary"]["cau"] = [{"text": "Tồn đầu ngày là 1300 đơn vị.", "stt": [1]}, {"text": "Câu không dẫn nguồn.", "stt": []}]
        tt = dg.danh_gia_mot(NHAN, kq, VAN_BAN)["tom_tat"]
        self.assertEqual(tt["so_lieu_recall"], 0.0)
        self.assertEqual(tt["cau_co_so_khong_co_trong_bang_chung"], 1)
        self.assertEqual(tt["cau_khong_stt"], 1)

    def test_hop_khong_giao_viec(self):
        nhan = copy.deepcopy(NHAN); nhan["co_giao_viec"] = False; nhan["tasks"] = []
        kq = {"summary": {"cau": []}, "tasks": [{"nguoi_thuc_hien": ["A"], "noi_dung": "x", "stt": [2]}]}
        cv = dg.danh_gia_mot(nhan, kq, VAN_BAN)["cong_viec"]
        self.assertEqual(cv["du_doan_thua_o_hop_khong_giao_viec"], 1)
        self.assertEqual(cv["precision"], 0.0)

    def test_nhan_that_cua_ai_tu_cham_chinh_no(self):
        """Dung nhan lam ket qua: phai dat diem toi da (kiem tra ghep dung)."""
        import json
        thu = Path("/tmp/nbs/nhan_bo_sung")
        if not thu.exists():
            self.skipTest("khong co nhan mau")
        du_lieu = Path("/tmp/zin/processed_moi")
        for p in sorted(thu.glob("*.nhan.json"))[:6]:
            nhan = json.loads(p.read_text(encoding="utf-8"))
            vb = dg.doc_van_ban(du_lieu / nhan["meeting"])
            kq = {"summary": {"cau": [{"text": k["noi_dung"], "stt": k["stt"]} for k in nhan["key_points"]]},
                  "tasks": [{k: t[k] for k in ("nguoi_thuc_hien", "noi_dung", "deadline_goc", "deadline_chuan_hoa",
                                                 "trang_thai_deadline", "stt")} for t in nhan["tasks"]]}
            r = dg.danh_gia_mot(nhan, kq, vb)
            self.assertEqual(r["cong_viec"]["precision"], 1.0, p.name)
            if r["cong_viec"]["recall_tat_ca"] is not None:
                self.assertEqual(r["cong_viec"]["recall_tat_ca"], 1.0, p.name)
            self.assertEqual(r["tom_tat"]["do_phu_bat_buoc"] if r["tom_tat"]["do_phu_bat_buoc"] is not None else 1.0, 1.0, p.name)


if __name__ == "__main__":
    unittest.main()
