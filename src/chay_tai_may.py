# -*- coding: utf-8 -*-
"""Mô hình NLP chạy NGAY TRÊN MÁY NÀY qua Ollama (che_do = "tai_may"): văn bản cuộc họp không gửi ra ngoài. Chỉ dùng thư viện chuẩn.

Gọi giống mô hình trên Kaggle/OpenRouter: sinh(messages, max_new_tokens) -> chuỗi, nên chay_pipeline.pipeline và
các prompt dùng lại nguyên vẹn.

Cài một lần:  cài Ollama (ollama.com/download), rồi  ollama pull qwen3:8b   (hoặc qwen3:14b nếu máy đủ mạnh)
Ollama chưa mở thì hệ thống tự mở (ollama serve) khi máy có lệnh `ollama` và url là máy này.
Cấu hình (data/cau_hinh_may/nlp_moi.json, khóa "tai_may"):
    mo_hinh       tên mô hình đã tải (mặc định qwen3:8b)
    url           mặc định http://127.0.0.1:11434
    num_ctx       cửa sổ ngữ cảnh, tính bằng token (mặc định 16384). Máy thiếu bộ nhớ thì hạ 8192
    timeout_giay  thời gian chờ MỘT lần gọi (mặc định 1800, vì chạy bằng CPU rất chậm)

Dùng trên dòng lệnh:
    python src/chay_tai_may.py                           chỉ kiểm tra nhanh Ollama + mô hình có trả lời không
    python src/chay_tai_may.py data/audio/hop_01.mp3     XỬ LÝ CẢ CUỘC HỌP: nghe -> làm sạch -> tóm tắt, tất cả trên máy này
    python src/chay_tai_may.py data/transcripts/x.json   đã có bản chép lời: làm sạch -> tóm tắt
    python src/chay_tai_may.py data/processed/x.json     đã làm sạch: chỉ tóm tắt
    thêm --so-nguoi N (biết chắc số người nói), --thu-muc-ra THU_MUC
Trên giao diện: chọn "Chạy tại máy" ở mục "Cách tóm tắt" (xem docs/ghep_nlp_moi.md).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MAC_DINH = {"mo_hinh": "qwen3:8b", "url": "http://127.0.0.1:11434", "num_ctx": 16384, "timeout_giay": 1800}
THU_MUC_SRC = Path(__file__).resolve().parent
THU_MUC_GOC = THU_MUC_SRC.parent
KY_TU_MOI_TOKEN = 2.5      # ước lượng thận trọng cho tiếng Việt (đếm thiếu ký tự/token thì báo tràn sớm hơn)


class LoiTaiMay(Exception):
    """Không dùng được mô hình trên máy (Ollama chưa chạy, chưa tải mô hình, hết bộ nhớ...)."""


class KhongKetNoi(LoiTaiMay):
    """Ollama chưa chạy (không nối được tới url). Khác với 'chưa tải mô hình': mở Ollama lên là hết."""


class QuaDai(LoiTaiMay):
    """Đầu vào dài hơn cửa sổ ngữ cảnh. Ollama sẽ tự cắt bớt mà không báo lỗi, nên phải chặn từ trước."""


def doc_cau_hinh_tai_may(cau_hinh):
    c = dict(MAC_DINH)
    c.update({k: v for k, v in (cau_hinh.get("tai_may") or {}).items() if v not in (None, "")})
    c["url"] = str(c["url"]).rstrip("/")
    return c


def _http(phuong_thuc, url, du_lieu=None, timeout=30):
    than = None if du_lieu is None else json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
    yc = urllib.request.Request(url, data=than, method=phuong_thuc, headers={"Content-Type": "application/json"})
    mo = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # máy cục bộ: không đi qua proxy
    try:
        with mo.open(yc, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as loi:
        return loi.code, loi.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as loi:
        raise KhongKetNoi("không kết nối được Ollama ở %s (%s). Hãy mở ứng dụng Ollama (hoặc chạy `ollama serve`); "
                          "chưa cài thì tải ở ollama.com/download" % (url, getattr(loi, "reason", None) or loi))


def la_may_nay(url):
    """url trỏ về chính máy này (chỉ khi đó mới được tự mở Ollama)."""
    may = (urllib.parse.urlparse(url).hostname or "").lower()
    return may in ("127.0.0.1", "localhost", "::1", "0.0.0.0")


def khoi_dong_ollama(cau_hinh, cho_giay=30, http=_http):
    """Ollama chưa chạy thì mở `ollama serve` chạy nền rồi đợi tới khi trả lời. True nếu Ollama sẵn sàng sau đó.
    Không mở khi url không phải máy này hoặc máy không có lệnh `ollama` (khi đó người dùng phải tự mở / cài)."""
    c = doc_cau_hinh_tai_may(cau_hinh)
    lenh = shutil.which("ollama")
    if not la_may_nay(c["url"]) or not lenh:
        return False
    cach = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        cach["creationflags"] = 0x08000000 | 0x00000008          # CREATE_NO_WINDOW | DETACHED_PROCESS: không hiện cửa sổ, sống tiếp khi đóng giao diện
    else:
        cach["start_new_session"] = True
    try:
        subprocess.Popen([lenh, "serve"], **cach)
    except OSError:
        return False
    han = time.time() + cho_giay
    while time.time() < han:
        try:
            if http("GET", c["url"] + "/api/tags")[0] == 200:
                return True
        except LoiTaiMay:
            pass
        time.sleep(1)
    return False


def kiem_tra_san_sang(cau_hinh, http=_http, tu_mo=True):
    """Ollama đang chạy và đã có mô hình. tu_mo=True: Ollama chưa chạy thì thử tự mở trước khi báo lỗi."""
    c = doc_cau_hinh_tai_may(cau_hinh)
    try:
        ma, nd = http("GET", c["url"] + "/api/tags")
    except KhongKetNoi:
        if not (tu_mo and khoi_dong_ollama(cau_hinh, http=http)):
            raise
        ma, nd = http("GET", c["url"] + "/api/tags")
    if ma != 200:
        raise LoiTaiMay("Ollama trả mã %d" % ma)
    co = [m.get("name", "") for m in json.loads(nd).get("models") or []]
    ten = c["mo_hinh"] if ":" in c["mo_hinh"] else c["mo_hinh"] + ":latest"
    if ten not in co:
        raise LoiTaiMay("chưa tải mô hình %s: chạy `ollama pull %s` (đang có: %s)"
                        % (c["mo_hinh"], c["mo_hinh"], ", ".join(co) or "chưa có mô hình nào"))
    return "%s, num_ctx %s" % (c["mo_hinh"], c["num_ctx"])


class MoHinhTaiMay:
    def __init__(self, cau_hinh, bao=print, http=_http):
        self.c, self.bao, self.http = doc_cau_hinh_tai_may(cau_hinh), bao, http
        self.so_lan_goi = 0
        self.ten_mo_hinh = self.c["mo_hinh"]

    def __call__(self, messages, max_new_tokens=0):
        toi_da = int(max_new_tokens) or 1500
        num_ctx = int(self.c["num_ctx"])
        uoc = int(sum(len(m.get("content") or "") for m in messages) / KY_TU_MOI_TOKEN)
        if uoc + toi_da > num_ctx:
            raise QuaDai("đầu vào khoảng %d token + %d token trả lời, vượt num_ctx %d" % (uoc, toi_da, num_ctx))
        than = {"model": self.c["mo_hinh"], "messages": messages, "stream": False,
                "think": False,                     # Qwen3: tắt "suy nghĩ", giống enable_thinking=False trên Kaggle
                "options": {"temperature": 0, "num_ctx": num_ctx, "num_predict": toi_da}}
        self.so_lan_goi += 1
        bat_dau = time.time()
        ma, nd = self.http("POST", self.c["url"] + "/api/chat", than, float(self.c["timeout_giay"]))
        if ma != 200:
            raise LoiTaiMay("Ollama trả mã %d: %s" % (ma, nd[:300]))
        try:
            kq = json.loads(nd)
            chu = (kq["message"]["content"] or "").strip()
        except (ValueError, KeyError, TypeError):
            raise LoiTaiMay("Ollama trả dữ liệu lạ: %s" % nd[:200])
        self.bao("  mô hình trên máy: lần gọi %d, vào %s token, ra %s token, %.0f giây"
                 % (self.so_lan_goi, kq.get("prompt_eval_count", "?"), kq.get("eval_count", "?"), time.time() - bat_dau))
        return chu


def _nap_anh_em(ten):
    """Nạp module cùng thư mục src theo đường dẫn (không phụ thuộc sys.path)."""
    spec = importlib.util.spec_from_file_location("tm_" + ten, THU_MUC_SRC / (ten + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["tm_" + ten] = mod
    spec.loader.exec_module(mod)
    return mod


def doc_cau_hinh_file():
    kn = _nap_anh_em("ket_noi_nlp_moi")
    return kn, kn.doc_cau_hinh()


def xu_ly_cuoc_hop(tep_sach, bao=print, cau_hinh=None, thu_muc_ra=None):
    """Tóm tắt MỘT cuộc họp đã làm sạch (data/processed/<tên>.json) bằng mô hình trên máy: ép che_do = tai_may rồi đi đúng
    đường ống thật (ket_noi_nlp_moi.chay_nlp_moi). Trả (kết quả, file json, file md)."""
    kn = _nap_anh_em("ket_noi_nlp_moi")
    ch = dict(cau_hinh if cau_hinh is not None else kn.doc_cau_hinh())
    ch["che_do"] = "tai_may"
    try:
        return kn.chay_nlp_moi(tep_sach, bao=bao, cau_hinh=ch, thu_muc_ra=thu_muc_ra)
    except kn.NlpMoiKhongSanSang as loi:
        raise LoiTaiMay(str(loi))


def kiem_tra_nhanh(cau_hinh):
    print("Sẵn sàng:", kiem_tra_san_sang(cau_hinh))
    print("Trả lời:", MoHinhTaiMay(cau_hinh)([{"role": "user", "content": "Trả lời đúng một câu ngắn: họp nhóm là gì?"}], 100))


def main(argv=None):
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Mô hình trên máy (Ollama). Không đưa file: chỉ kiểm tra nhanh. Có file: xử lý cả cuộc họp.")
    ap.add_argument("duong_dan", nargs="?", help="file ghi âm, hoặc .json: data/transcripts (đã chép lời) / data/processed (đã làm sạch)")
    ap.add_argument("--so-nguoi", type=int, default=None, help="số người nói nếu biết chắc")
    ap.add_argument("--thu-muc-ra", default=None, help="chỉ dùng với file .json trong data/processed: nơi lưu kết quả (mặc định outputs/)")
    a = ap.parse_args(argv)
    try:
        kn, ch = doc_cau_hinh_file()
        if not a.duong_dan:
            return kiem_tra_nhanh(ch)
        tep = Path(a.duong_dan).resolve()
        if not tep.exists():
            sys.exit("Lỗi: không thấy file %s" % tep)
        he_thong = _nap_anh_em("chay_he_thong")
        he_thong.dat_che_do("tai_may")
        bd = time.time()
        if tep.suffix.lower() == ".json" and tep.parent.name == "processed":
            kq, tep_json, tep_md = xu_ly_cuoc_hop(tep, thu_muc_ra=a.thu_muc_ra)
            tep_md = Path(tep_md) if Path(tep_md).is_absolute() else THU_MUC_GOC / tep_md
        else:
            r = he_thong.chay(tep, so_nguoi=a.so_nguoi)
            tep_md = r["ket_qua_md"]
            print("Thời gian    : " + ", ".join("%s %.0f giây" % (k, v) for k, v in r["thoi_gian"].items()))
        print("\nKết quả      : %s (tổng %.0f giây)\n" % (tep_md, time.time() - bd))
        print(Path(tep_md).read_text(encoding="utf-8"))
    except (LoiTaiMay, RuntimeError) as loi:
        sys.exit("Lỗi: %s" % loi)


if __name__ == "__main__":
    main()
