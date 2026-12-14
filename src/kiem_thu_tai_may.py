# -*- coding: utf-8 -*-
"""Kiểm thử che_do = tai_may bằng một máy chủ Ollama GIẢ (không cần Ollama). Chạy: python src/kiem_thu_tai_may.py"""
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
import chay_tai_may as tm  # noqa: E402
import ket_noi_nlp_moi as kn  # noqa: E402
import mo_phong_nlp  # noqa: E402
import chay_he_thong as ht  # noqa: E402

YEU_CAU = []


class OllamaGia(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _tra(self, d):
        b = json.dumps(d).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._tra({"models": [{"name": "qwen3:8b"}]})

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        YEU_CAU.append(d)
        try:
            chu = mo_phong_nlp.MoHinhMoPhong()(d["messages"], d["options"]["num_predict"])
        except Exception:                     # noqa: BLE001 - câu hỏi lẻ ngoài đường ống (kiểm tra nhanh): mô phỏng không hiểu, trả câu cố định
            chu = "Họp nhóm là buổi gặp để trao đổi công việc."
        self._tra({"message": {"content": chu}})


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.may = ThreadingHTTPServer(("127.0.0.1", 0), OllamaGia)
        threading.Thread(target=cls.may.serve_forever, daemon=True).start()
        cls.ch = {"che_do": "tai_may", "tai_may": {"url": "http://127.0.0.1:%d" % cls.may.server_port}}

    @classmethod
    def tearDownClass(cls):
        cls.may.shutdown()
        cls.may.server_close()

    def test_chay_het_duong_ong(self):
        tep = SRC.parent / "data" / "processed" / "hop_01.json"
        with tempfile.TemporaryDirectory() as d:
            kq, _, _ = kn.chay_nlp_moi(tep, bao=lambda s: None, cau_hinh={**kn.MAC_DINH, **self.ch}, thu_muc_ra=d)
        self.assertEqual(kq["nlp"]["che_do"], "tai_may")
        self.assertTrue(kq["summary"])
        self.assertTrue(all(y["think"] is False and y["options"]["num_ctx"] == 16384 for y in YEU_CAU))

    def test_chua_tai_mo_hinh(self):
        ch = {"tai_may": {**self.ch["tai_may"], "mo_hinh": "qwen3:14b"}}
        with self.assertRaises(tm.LoiTaiMay):
            tm.kiem_tra_san_sang(ch)

    def test_qua_dai_thi_chan(self):
        with self.assertRaises(tm.QuaDai):
            tm.MoHinhTaiMay(self.ch)([{"role": "user", "content": "a" * 100000}], 800)

    def test_xu_ly_mot_cuoc_hop_that(self):
        """chay_tai_may.xu_ly_cuoc_hop: đi đúng đường ống thật, ép che_do = tai_may dù cấu hình đang là chế độ khác."""
        tep = SRC.parent / "data" / "processed" / "hop_01.json"
        with tempfile.TemporaryDirectory() as d:
            kq, tj, tmd = tm.xu_ly_cuoc_hop(tep, bao=lambda s: None, cau_hinh={**kn.MAC_DINH, **self.ch, "che_do": "kaggle"}, thu_muc_ra=d)
            self.assertEqual(kq["nlp"]["che_do"], "tai_may")
            self.assertTrue(Path(d, "hop_01.json").exists() and Path(d, "hop_01.md").exists())

    def test_dong_lenh_xu_ly_file(self):
        """python src/chay_tai_may.py <file>: xử lý cả cuộc họp và in bản tóm tắt (trước đây chỉ hỏi 'họp nhóm là gì?')."""
        tep = SRC.parent / "data" / "processed" / "hop_01.json"
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d, "cfg.json")
            cfg.write_text(json.dumps({"che_do": "kaggle", "tai_may": self.ch["tai_may"]}), encoding="utf-8")
            ra = io.StringIO()
            with mock.patch.dict(os.environ, {"NLP_MOI_CAU_HINH": str(cfg)}), contextlib.redirect_stdout(ra):
                tm.main([str(tep), "--thu-muc-ra", d])
            self.assertIn("# Tóm tắt cuộc họp", ra.getvalue())
            self.assertTrue(Path(d, "hop_01.md").exists())

    def test_khong_dua_file_thi_chi_kiem_tra_nhanh(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d, "cfg.json")
            cfg.write_text(json.dumps({"tai_may": self.ch["tai_may"]}), encoding="utf-8")
            ra = io.StringIO()
            with mock.patch.dict(os.environ, {"NLP_MOI_CAU_HINH": str(cfg)}), contextlib.redirect_stdout(ra):
                tm.main([])
            self.assertIn("Sẵn sàng", ra.getvalue())

    def test_dat_che_do_ghi_de_cau_hinh_va_tra_lai(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {}, clear=False):
            cfg = Path(d, "cfg.json")
            cfg.write_text(json.dumps({"che_do": "kaggle"}), encoding="utf-8")
            os.environ.pop("NLP_MOI_CHE_DO", None)
            self.assertEqual(kn.doc_cau_hinh(cfg)["che_do"], "kaggle")
            ht.dat_che_do("tai_may")
            self.assertEqual(kn.doc_cau_hinh(cfg)["che_do"], "tai_may")
            ht.dat_che_do(None)                              # người dùng đổi ý: trả lại đúng như cũ
            self.assertEqual(kn.doc_cau_hinh(cfg)["che_do"], "kaggle")

    def test_chua_mo_ollama_thi_bao_khong_ket_noi(self):
        ch = {"tai_may": {"url": "http://127.0.0.1:1"}}
        with self.assertRaises(tm.KhongKetNoi):
            tm.kiem_tra_san_sang(ch, tu_mo=False)

    def test_chi_tu_mo_ollama_tren_may_nay(self):
        with mock.patch.object(tm.subprocess, "Popen", side_effect=AssertionError("không được mở")), \
                mock.patch.object(tm.shutil, "which", return_value="/usr/bin/ollama"):
            self.assertFalse(tm.khoi_dong_ollama({"tai_may": {"url": "http://192.168.1.50:11434"}}))

    def test_tu_mo_ollama_roi_dung_duoc(self):
        """Ollama chưa chạy: gọi `ollama serve` rồi đợi; lần hỏi sau đã trả lời thì chạy tiếp, không báo lỗi."""
        dem = {"hoi": 0}

        def http(pt, url, du_lieu=None, timeout=30):
            dem["hoi"] += 1
            if dem["hoi"] == 1:
                raise tm.KhongKetNoi("chưa mở")
            return 200, json.dumps({"models": [{"name": "qwen3:8b"}]})
        with mock.patch.object(tm.subprocess, "Popen") as popen, mock.patch.object(tm.shutil, "which", return_value="/usr/bin/ollama"):
            self.assertIn("qwen3:8b", tm.kiem_tra_san_sang({}, http=http))
            self.assertEqual(popen.call_args[0][0], ["/usr/bin/ollama", "serve"])


if __name__ == "__main__":
    unittest.main()
