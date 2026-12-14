# -*- coding: utf-8 -*-
"""Mô hình NLP chạy qua OpenRouter (mô hình miễn phí), dùng làm DỰ PHÒNG khi máy chủ Kaggle không dùng được.

Gọi giống hệt mô hình trên Kaggle: sinh(messages, max_new_tokens) -> chuỗi, nên chay_pipeline.pipeline dùng được nguyên vẹn.
Chỉ dùng thư viện chuẩn. Cấu hình (data/cau_hinh_may/nlp_moi.json, khóa "openrouter"):
    api_key   khóa lấy ở openrouter.ai/keys (hoặc biến môi trường OPENROUTER_API_KEY, ưu tiên hơn)
    mo_hinh   (tùy chọn) mã mô hình hoặc danh sách mã, thử lần lượt. Bỏ trống: tự lấy danh sách mô hình ":free" hiện có
    timeout_giay (tùy chọn, mặc định 120)
Giới hạn của mô hình ":free": 20 lượt/phút và 50 lượt/ngày (1000 lượt/ngày nếu tài khoản đã nạp từ 10 credit trở lên).
Mỗi cuộc họp tốn vài chục lượt gọi, nên chương trình KHÔNG thử lại dồn dập: lỗi hết lượt trong ngày thì báo ngay.
"""
import json
import os
import time
import urllib.error
import urllib.request

URL_MAC_DINH = "https://openrouter.ai/api/v1"
UU_TIEN = ("nemotron-3-ultra", "nemotron-3.5-lightning", "nemotron", "qwen3", "qwen", "llama-3.3", "gpt-oss", "gemma", "deepseek", "mistral")     # tên chứa chuỗi này thì xếp trước
LOAI_BO = ("-vl", "coder", "embed", "guard", "image", "audio", "whisper", "vision", "toolcall", "lfm", "nano", "muse", "flint", "reasoning")
# muse/flint/reasoning: BẮT BUỘC suy luận (không tắt được), đốt hết max_tokens vào reasoning nên content rỗng; toolcall chỉ nhận tools; lfm/nano quá nhỏ
NGU_TOI_THIEU_CONTEXT = 32000
GIAY_GIUA_CAC_LAN_GOI = 3.2                   # trần 20 lượt/phút = 3 giây một lượt
SO_LAN_THU_TOI_DA = 5                         # mỗi lần sinh: thử tối đa chừng này yêu cầu (mỗi yêu cầu đều tính vào hạn mức ngày)


class LoiOpenRouter(Exception):
    """Không dùng được OpenRouter (thiếu/sai khóa, hết lượt, không kết nối, mọi mô hình đều lỗi...)."""


def doc_cau_hinh_openrouter(cau_hinh):
    oc = cau_hinh.get("openrouter") or {}
    khoa = (os.environ.get("OPENROUTER_API_KEY") or oc.get("api_key") or "").strip()
    url = (os.environ.get("OPENROUTER_BASE_URL") or oc.get("url") or URL_MAC_DINH).strip().rstrip("/")
    return khoa, url, oc


def _http(phuong_thuc, url, khoa, du_lieu=None, timeout=120):
    """Trả (mã HTTP, header, nội dung chữ). Lỗi HTTP (4xx/5xx) KHÔNG ném lỗi: nơi gọi tự xử lý; mất mạng thì ném LoiOpenRouter."""
    dau = {"User-Agent": "meeting-summarizer/1.0", "Accept": "application/json", "X-Title": "meeting-summarizer"}
    if khoa:
        dau["Authorization"] = "Bearer " + khoa
    than = None
    if du_lieu is not None:
        than = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        dau["Content-Type"] = "application/json; charset=utf-8"
    yeu_cau = urllib.request.Request(url, data=than, method=phuong_thuc, headers=dau)
    try:
        with urllib.request.urlopen(yeu_cau, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as loi:
        return loi.code, dict(loi.headers), loi.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as loi:
        raise LoiOpenRouter("không kết nối được OpenRouter (%s): kiểm tra Internet" % (getattr(loi, "reason", None) or loi))


def tim_mo_hinh_mien_phi(url=URL_MAC_DINH, khoa="", http=_http):
    """Danh sách mã mô hình ':free' đang có (văn bản, ngữ cảnh >= 32K), xếp họ Qwen/Llama... trước. Không cần khóa API."""
    ma_loi, _, nd = http("GET", url + "/models", khoa, timeout=20)
    if ma_loi != 200:
        raise LoiOpenRouter("không lấy được danh sách mô hình (mã %d)" % ma_loi)
    try:
        ds = json.loads(nd).get("data") or []
    except ValueError:
        raise LoiOpenRouter("danh sách mô hình không phải JSON")
    ung_vien = []
    for m in ds:
        ma = str(m.get("id") or "")
        thap = ma.lower()
        if not ma.endswith(":free") or any(k in thap for k in LOAI_BO):
            continue
        if (m.get("context_length") or 0) < NGU_TOI_THIEU_CONTEXT:
            continue
        kt = m.get("architecture") or {}
        if "text" not in (kt.get("output_modalities") or ["text"]) or "text" not in (kt.get("input_modalities") or ["text"]):
            continue
        hang = next((i for i, k in enumerate(UU_TIEN) if k in thap), len(UU_TIEN))
        ung_vien.append((hang, -(m.get("context_length") or 0), ma))
    return [ma for _, _, ma in sorted(ung_vien)]


def kiem_tra_san_sang(cau_hinh, http=_http):
    """Kiểm tra NHANH: có khóa, khóa đúng, có mô hình miễn phí. Lỗi thì ném LoiOpenRouter; ổn thì trả câu mô tả ngắn."""
    khoa, url, oc = doc_cau_hinh_openrouter(cau_hinh)
    if not khoa:
        raise LoiOpenRouter("chưa có API key: đặt openrouter.api_key trong data/cau_hinh_may/nlp_moi.json (hoặc biến môi trường OPENROUTER_API_KEY)")
    ma_loi, _, nd = http("GET", url + "/key", khoa, timeout=20)
    if ma_loi == 401:
        raise LoiOpenRouter("sai API key")
    if ma_loi != 200:
        raise LoiOpenRouter("kiểm tra khóa thất bại (mã %d)" % ma_loi)
    try:
        thong_tin = (json.loads(nd).get("data") or {})
    except ValueError:
        thong_tin = {}
    ds = oc.get("mo_hinh")
    ds = [ds] if isinstance(ds, str) else list(ds or [])
    if not ds:
        ds = tim_mo_hinh_mien_phi(url, khoa, http)
        if not ds:
            raise LoiOpenRouter("hiện không có mô hình miễn phí nào phù hợp: đặt openrouter.mo_hinh trong nlp_moi.json")
    han_muc = " (tài khoản chưa nạp credit: mô hình miễn phí chỉ 50 lượt/ngày)" if thong_tin.get("is_free_tier") else ""
    return "khóa hợp lệ, mô hình đầu tiên sẽ thử: %s%s" % (ds[0], han_muc)


class MoHinhOpenRouter:
    """Gọi như hàm sinh của mô hình thật: sinh(messages, max_new_tokens) -> chuỗi."""

    def __init__(self, khoa, url=URL_MAC_DINH, mo_hinh=None, timeout=120, bao=print, http=_http, ngu=time.sleep):
        if not khoa:
            raise LoiOpenRouter("chưa có API key OpenRouter")
        self.khoa, self.url, self.timeout, self.bao, self.http, self.ngu = khoa, url.rstrip("/"), timeout, bao, http, ngu
        self.mo_hinh = [mo_hinh] if isinstance(mo_hinh, str) else list(mo_hinh or [])
        self.so_lan_goi = 0            # số lần sinh (mỗi lần có thể gồm nhiều yêu cầu HTTP)
        self.so_yeu_cau = 0            # số yêu cầu HTTP thật đã gửi: số này mới tính vào hạn mức ngày
        self.ten_mo_hinh = None        # mô hình đã trả lời lần gần nhất
        self._lan_cuoi = 0.0
        self.hong = set()              # mô hình đã hỏng/quá tải trong lần chạy này: không thử lại ở các lần gọi sau (đỡ đốt hạn mức)

    def _ds_mo_hinh(self):
        if not self.mo_hinh:
            self.mo_hinh = tim_mo_hinh_mien_phi(self.url, self.khoa, self.http)
            if not self.mo_hinh:
                raise LoiOpenRouter("hiện không có mô hình miễn phí nào phù hợp: đặt openrouter.mo_hinh trong nlp_moi.json")
            self.bao("OpenRouter: sẽ thử các mô hình miễn phí theo thứ tự: " + ", ".join(self.mo_hinh[:4]))
        return self.mo_hinh

    @staticmethod
    def _lay_noi_dung(nd):
        try:
            obj = json.loads(nd)
        except ValueError:
            return None, "phản hồi không phải JSON"
        if isinstance(obj, dict) and obj.get("error"):
            e = obj["error"]
            return None, "mô hình báo lỗi: %s" % (e.get("message") if isinstance(e, dict) else e)
        try:
            noi_dung = obj["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return None, "phản hồi thiếu nội dung"
        if isinstance(noi_dung, list):            # một số mô hình trả content là danh sách các phần {"type": "text", "text": ...}
            noi_dung = "".join(p.get("text") or "" for p in noi_dung if isinstance(p, dict))
        if not isinstance(noi_dung, str):         # content = null: mô hình dùng hết lượt chữ để "suy nghĩ" hoặc từ chối trả lời -> coi như rỗng, thử mô hình kế
            noi_dung = ""
        return (noi_dung.strip() or None), "nội dung rỗng (mô hình dùng hết lượt chữ để 'suy nghĩ')"

    def __call__(self, messages, max_new_tokens=0):
        self.so_lan_goi += 1
        loi_cuoi, da_gui = "chưa gửi được yêu cầu nào", 0
        ds = [m for m in self._ds_mo_hinh() if m not in self.hong]
        if self.ten_mo_hinh in ds:                              # mô hình vừa trả lời tốt thì thử trước
            ds.remove(self.ten_mo_hinh)
            ds.insert(0, self.ten_mo_hinh)
        if not ds:
            raise LoiOpenRouter("mọi mô hình trong danh sách đều đã hỏng/quá tải trong lần chạy này (%s)" % ", ".join(sorted(self.hong)))
        for ma in ds:
            if da_gui >= SO_LAN_THU_TOI_DA:
                break
            than = {"model": ma, "messages": messages, "temperature": 0, "max_tokens": int(max_new_tokens) or 1500,
                    "reasoning": {"enabled": False}}            # Qwen3: tắt chế độ suy nghĩ (nhanh, đỡ tốn chữ); mô hình không hỗ trợ thì bỏ qua
            for lan_trong_mo_hinh in range(2):                  # lần 2 chỉ khi mô hình từ chối tham số reasoning (mã 400)
                cho = GIAY_GIUA_CAC_LAN_GOI - (time.time() - self._lan_cuoi)
                if cho > 0:
                    self.ngu(cho)
                self._lan_cuoi = time.time()
                da_gui += 1
                self.so_yeu_cau += 1
                try:
                    ma_http, dau, nd = self.http("POST", self.url + "/chat/completions", self.khoa, than, self.timeout)
                except LoiOpenRouter as loi:
                    loi_cuoi = str(loi)
                    break
                if ma_http == 200:
                    chu, ly_do = self._lay_noi_dung(nd)
                    if chu:
                        self.ten_mo_hinh = ma
                        return chu
                    loi_cuoi = "%s: %s" % (ma, ly_do)
                    self.hong.add(ma)
                    break
                if ma_http == 401:
                    raise LoiOpenRouter("sai API key")
                if ma_http == 402:
                    raise LoiOpenRouter("hết credit hoặc mô hình %s cần trả phí" % ma)
                thap = nd.lower()
                if ma_http == 429:
                    if "per-day" in thap or "per day" in thap or "daily" in thap:
                        raise LoiOpenRouter("hết lượt mô hình miễn phí trong ngày (50 lượt/ngày; nạp từ 10 credit để được 1000). Hạn mức đặt lại lúc 0 giờ UTC, tức 7 giờ sáng giờ Việt Nam")
                    giay = min(max(_so(dau.get("Retry-After"), 6), 3), 20)
                    loi_cuoi = "%s đang quá tải hoặc chạm giới hạn mỗi phút (mã 429)" % ma
                    self.bao("OpenRouter: %s, đợi %d giây rồi thử mô hình kế tiếp..." % (loi_cuoi, giay))
                    self.hong.add(ma)
                    self.ngu(giay)
                    break
                if ma_http == 400 and ("mandatory" in thap or "cannot be disabled" in thap):
                    loi_cuoi = "%s bắt buộc suy luận (không dùng được)" % ma
                    self.hong.add(ma)
                    break
                if ma_http == 400 and "reasoning" in than:
                    del than["reasoning"]
                    loi_cuoi = "%s không nhận tham số reasoning (mã 400)" % ma
                    continue
                loi_cuoi = "%s trả mã %d: %s" % (ma, ma_http, nd[:160].replace("\n", " "))
                break
        raise LoiOpenRouter("mọi mô hình đã thử đều không trả lời được (%s)" % loi_cuoi)


def _so(gia_tri, mac_dinh):
    try:
        return float(gia_tri)
    except (TypeError, ValueError):
        return mac_dinh
