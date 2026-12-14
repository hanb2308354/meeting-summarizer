# -*- coding: utf-8 -*-
"""Thử đường ống máy chủ Kaggle ở MÁY NÀY bằng mô hình giả (không cần Kaggle, GPU, mạng): python -m unittest src.kiem_thu_may_chu"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(GOC / "src"), str(GOC / "src" / "nlp_moi")]
try:
    import fastapi  # noqa: F401
    import uvicorn
    import kaggle_server
except ImportError:                      # thiếu fastapi/uvicorn: bỏ qua
    uvicorn = None


@unittest.skipIf(uvicorn is None, "chưa cài fastapi, uvicorn")
class TestMayChu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import mo_phong_nlp
        cls.srv = uvicorn.Server(uvicorn.Config(kaggle_server.tao_ung_dung(mo_phong_nlp.MoHinhMoPhong(), "tok"), host="127.0.0.1", port=8766, log_level="warning"))
        threading.Thread(target=cls.srv.run, daemon=True).start()
        while not cls.srv.started:
            time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.srv.should_exit = True

    def cau_hinh(self, token="tok", url="http://127.0.0.1:8766"):
        return {"cach_viec": "toan_van", "toi_da_cau": 8, "may_chu": {"url": url, "token": token, "giay_giua_cac_lan_hoi": 0.2}}

    def test_chay_tron_vong(self):
        import chay_may_chu as mc
        du_lieu = json.loads((GOC / "data" / "processed" / "hop_01.json").read_text(encoding="utf-8-sig"))
        kq = mc.chay(du_lieu, "hop_01.json", self.cau_hinh(), bao=lambda _: None)
        self.assertIn("ket_qua", kq)
        self.assertEqual(mc.kiem_tra_san_sang(self.cau_hinh()), "http://127.0.0.1:8766")

    def test_sai_token_va_server_tat(self):
        import chay_may_chu as mc
        with self.assertRaisesRegex(mc.LoiMayChu, "sai token"):
            mc.chay([], "x.json", self.cau_hinh(token="sai"), bao=lambda _: None)
        with self.assertRaisesRegex(mc.LoiMayChu, "không kết nối"):
            mc.kiem_tra_san_sang(self.cau_hinh(url="http://127.0.0.1:1"))
        with self.assertRaisesRegex(mc.LoiMayChu, "chưa có URL"):
            mc.kiem_tra_san_sang({"may_chu": {}})


@unittest.skipIf(uvicorn is None, "chưa cài fastapi, uvicorn")
class TestCuocHopDai(unittest.TestCase):
    """Cuộc họp dài làm tràn GPU (lỗi thật trên hop_that_02_01): phải tự chuyển sang chạy theo cửa sổ, không báo lỗi."""

    def _dau_vao(self, ten):
        import m0_dau_vao
        du_lieu = json.loads((GOC / "data" / "processed" / (ten + ".json")).read_text(encoding="utf-8-sig"))
        return m0_dau_vao.chuan_hoa_cuoc_hop(du_lieu, ten + ".json"), du_lieu

    def test_pipeline_tu_chuyen_khi_van_ban_dai(self):
        import chay_pipeline
        import mo_phong_nlp
        ch, _ = self._dau_vao("hop_that_02_01")
        _, nk = chay_pipeline.pipeline(ch, mo_phong_nlp.MoHinhMoPhong(), cach_viec="toan_van")
        self.assertGreater(nk.get("toan_van_doi_sang_cua_so", 0), chay_pipeline.GIOI_HAN_KY_TU_TOAN_VAN)
        ch2, _ = self._dau_vao("hop_17")
        _, nk2 = chay_pipeline.pipeline(ch2, mo_phong_nlp.MoHinhMoPhong(), cach_viec="toan_van")
        self.assertNotIn("toan_van_doi_sang_cua_so", nk2)            # họp vừa phải vẫn chạy toàn văn như cũ

    def test_may_chu_lam_lai_khi_het_bo_nho(self):
        import chay_may_chu as mc
        import mo_phong_nlp
        goc = mo_phong_nlp.MoHinhMoPhong()

        def sinh_hay_tran(messages, max_new_tokens):
            if sum(len(m["content"]) for m in messages) > 9000:        # giả lập GPU tràn khi một lần gọi quá dài
                raise kaggle_server.QuaTai("test")
            return goc(messages, max_new_tokens)
        srv = uvicorn.Server(uvicorn.Config(kaggle_server.tao_ung_dung(sinh_hay_tran, "tok"), host="127.0.0.1", port=8767, log_level="warning"))
        threading.Thread(target=srv.run, daemon=True).start()
        while not srv.started:
            time.sleep(0.1)
        try:
            _, du_lieu = self._dau_vao("hop_17")
            cau_hinh = {"cach_viec": "toan_van", "may_chu": {"url": "http://127.0.0.1:8767", "token": "tok", "giay_giua_cac_lan_hoi": 0.2}}
            thong_bao = []
            kq = mc.chay(du_lieu, "hop_17.json", cau_hinh, bao=thong_bao.append)
            self.assertTrue(kq["nhat_ky"].get("da_lam_lai_theo_cua_so"))
            self.assertEqual(kq["nhat_ky"].get("cach_viec_da_chay"), "cua_so")
        finally:
            srv.should_exit = True


@unittest.skipIf(uvicorn is None, "chưa cài fastapi, uvicorn")
class TestDuPhongKaggleColab(unittest.TestCase):
    """che_do = may_chu: thử Kaggle -> Colab; hết máy chủ thì ném NlpMoiKhongSanSang (OpenRouter do chay_nlp_moi lo)."""
    CHET = "http://127.0.0.1:1"

    @classmethod
    def setUpClass(cls):
        import mo_phong_nlp
        cls.srv = uvicorn.Server(uvicorn.Config(kaggle_server.tao_ung_dung(mo_phong_nlp.MoHinhMoPhong(), "tok-colab"), host="127.0.0.1", port=8768, log_level="warning"))
        threading.Thread(target=cls.srv.run, daemon=True).start()
        while not cls.srv.started:
            time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.srv.should_exit = True

    def cau_hinh(self, url_kaggle, url_colab, token_colab="tok-colab"):
        return {"cach_viec": "toan_van", "toi_da_cau": 8,
                "may_chu": {"url": url_kaggle, "token": "tok-kaggle", "giay_giua_cac_lan_hoi": 0.2, "timeout_ket_noi_giay": 2},
                "may_chu_colab": {"url": url_colab, "token": token_colab}}

    def du_lieu(self):
        return json.loads((GOC / "data" / "processed" / "hop_01.json").read_text(encoding="utf-8-sig"))

    def test_khong_khai_bao_colab_thi_chi_co_kaggle(self):
        import ket_noi_nlp_moi as kn
        self.assertEqual([t for t, _ in kn.cac_may_chu({"may_chu": {"url": "x"}})], ["Kaggle"])
        self.assertEqual([t for t, _ in kn.cac_may_chu({"may_chu": {"url": "x"}, "may_chu_colab": {"url": ""}})], ["Kaggle"])

    def test_kaggle_chet_thi_sang_colab(self):
        import ket_noi_nlp_moi as kn
        thong_bao = []
        kq, ten = kn._chay_may_chu(self.du_lieu(), "hop_01.json", self.cau_hinh(self.CHET, "http://127.0.0.1:8768"), thong_bao.append)
        self.assertEqual(ten, "Colab")
        self.assertIn("tasks", kq)                 # đúng phần kết quả NLP (không còn bọc ngoài "ket_qua")
        self.assertTrue(any("Kaggle" in t and "Colab" in t for t in thong_bao))          # có cảnh báo rõ trên màn hình

    def test_kaggle_song_thi_dung_kaggle(self):
        import ket_noi_nlp_moi as kn
        ch = self.cau_hinh("http://127.0.0.1:8768", self.CHET)
        ch["may_chu"]["token"] = "tok-colab"      # máy chủ thử dùng một token; ở đây nó đóng vai Kaggle còn Colab thì chết
        _, ten = kn._chay_may_chu(self.du_lieu(), "hop_01.json", ch, lambda _: None)
        self.assertEqual(ten, "Kaggle")

    def test_het_may_chu_thi_bao_loi_de_chuyen_openrouter(self):
        import ket_noi_nlp_moi as kn
        with self.assertRaises(kn.NlpMoiKhongSanSang) as c:
            kn._chay_may_chu(self.du_lieu(), "hop_01.json", self.cau_hinh(self.CHET, self.CHET), lambda _: None)
        self.assertIn("Kaggle", str(c.exception))
        self.assertIn("Colab", str(c.exception))

    def test_bien_moi_truong_cua_kaggle_khong_de_len_colab(self):
        import ket_noi_nlp_moi as kn
        cu = {k: os.environ.get(k) for k in ("NLP_MOI_URL", "NLP_MOI_TOKEN")}
        os.environ["NLP_MOI_URL"], os.environ["NLP_MOI_TOKEN"] = self.CHET, "sai"
        try:
            _, ten = kn._chay_may_chu(self.du_lieu(), "hop_01.json", self.cau_hinh(self.CHET, "http://127.0.0.1:8768"), lambda _: None)
            self.assertEqual(ten, "Colab")
        finally:
            for k, v in cu.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
