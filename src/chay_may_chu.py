# -*- coding: utf-8 -*-
"""Gọi máy chủ NLP đang chạy trên Kaggle (src/nlp_moi/kaggle_server.py) qua URL công khai.

Luồng: GET /suc_khoe (kiểm tra nhanh) -> POST /tom_tat (gửi việc, nhận job_id ngay) -> hỏi GET /ket_qua/<job_id> vài giây một lần
-> trả {'ket_qua': ..., 'nhat_ky': ...} giống chay_kaggle.chay. Chỉ dùng thư viện chuẩn (không cần cài thêm gì ở máy).
Cấu hình (data/cau_hinh_may/nlp_moi.json, khóa may_chu): url, token; biến môi trường NLP_MOI_URL, NLP_MOI_TOKEN ghi đè nếu có.
"""
import json
import os
import time
import urllib.error
import urllib.request
import uuid

SO_LAN_LOI_LIEN_TIEP_TOI_DA = 6        # mạng chập chờn khi đang hỏi kết quả: thử lại, quá số lần này mới báo lỗi


class LoiMayChu(Exception):
    """Không dùng được máy chủ Kaggle (chưa bật, sai URL/token, mất kết nối, NLP lỗi, hết thời gian...)."""


def doc_may_chu(cau_hinh):
    mc = cau_hinh.get("may_chu") or {}
    rieng = bool(mc.get("khong_dung_bien_moi_truong"))        # máy chủ dự phòng (Colab): không để NLP_MOI_URL/NLP_MOI_TOKEN của Kaggle ghi đè
    url = (("" if rieng else os.environ.get("NLP_MOI_URL")) or mc.get("url") or "").strip().rstrip("/")
    token = (("" if rieng else os.environ.get("NLP_MOI_TOKEN")) or mc.get("token") or "").strip()
    if not url:
        raise LoiMayChu("chưa có URL máy chủ: dán URL (xem khung MAY CHU SAN SANG trên Kaggle) vào may_chu.url trong data/cau_hinh_may/nlp_moi.json")
    if not url.startswith("http"):
        url = "https://" + url
    return url, token


def _goi(phuong_thuc, url, token, du_lieu=None, timeout=15):
    dau = {"X-Token": token, "User-Agent": "meeting-summarizer/1.0", "ngrok-skip-browser-warning": "1", "Accept": "application/json"}
    than = None
    if du_lieu is not None:
        than = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        dau["Content-Type"] = "application/json; charset=utf-8"
    yeu_cau = urllib.request.Request(url, data=than, method=phuong_thuc, headers=dau)
    try:
        with urllib.request.urlopen(yeu_cau, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as loi:
        nd = loi.read().decode("utf-8", "replace")[:200].replace("\n", " ")
        if loi.code == 401:
            raise LoiMayChu("sai token (so với secret NLP_TOKEN trên Kaggle)")
        if loi.code == 404 and ("ngrok" in nd.lower() or "tunnel" in nd.lower()):
            raise LoiMayChu("máy chủ Kaggle chưa chạy (đường hầm không có phiên nào): bật lại ô server trên Kaggle")
        raise LoiMayChu("máy chủ trả mã %d: %s" % (loi.code, nd))
    except (urllib.error.URLError, TimeoutError, OSError) as loi:
        raise LoiMayChu("không kết nối được máy chủ Kaggle (%s): kiểm tra URL, Internet, phiên Kaggle còn sống" % (getattr(loi, "reason", None) or loi))
    except ValueError:
        raise LoiMayChu("máy chủ trả dữ liệu không phải JSON (URL sai hoặc đường hầm đang lỗi)")


def kiem_tra_san_sang(cau_hinh, goi=_goi):
    """Kiểm tra NHANH (vài giây). Lỗi thì ném LoiMayChu có câu nói cách sửa; ổn thì trả URL."""
    url, token = doc_may_chu(cau_hinh)
    kq = goi("GET", url + "/suc_khoe", token, timeout=int((cau_hinh.get("may_chu") or {}).get("timeout_ket_noi_giay", 15)))
    if not isinstance(kq, dict) or not kq.get("ok"):
        raise LoiMayChu("máy chủ không báo sẵn sàng: %r" % (kq,))
    return url


def chay(du_lieu, ten_file, cau_hinh, bao=print, ngu=time.sleep, goi=_goi):
    """Chạy một cuộc họp trên máy chủ Kaggle. Trả dict {'ket_qua': ..., 'nhat_ky': ...}."""
    url, token = doc_may_chu(cau_hinh)
    mc = cau_hinh.get("may_chu") or {}
    cho_toi_da = float(mc.get("cho_toi_da_phut", 40)) * 60
    nhip = float(mc.get("giay_giua_cac_lan_hoi", 5))
    ma_viec = uuid.uuid4().hex                        # server bỏ qua việc trùng job_id: gửi lại khi mạng chập chờn không chạy hai lần
    nd = {"job_id": ma_viec, "du_lieu": du_lieu, "ten_file": ten_file,
          "cach_viec": cau_hinh.get("cach_viec", "toan_van"), "toi_da_cau": cau_hinh.get("toi_da_cau")}
    bao("Kaggle: đang gửi cuộc họp lên máy chủ...")
    for lan in range(3):
        try:
            goi("POST", url + "/tom_tat", token, nd, timeout=60)
            break
        except LoiMayChu as loi:
            if "sai token" in str(loi) or lan == 2:
                raise
            ngu(2)
    bd, loi_lien_tiep, lan_hoi, trang_thai_cu = time.time(), 0, 0, None
    while True:
        ngu(nhip)
        lan_hoi += 1
        try:
            r = goi("GET", "%s/ket_qua/%s" % (url, ma_viec), token, timeout=30)
            loi_lien_tiep = 0
        except LoiMayChu as loi:
            if "sai token" in str(loi) or "không có việc này" in str(loi) or "mã 404" in str(loi):
                raise LoiMayChu("máy chủ mất công việc này (phiên Kaggle có thể đã khởi động lại): %s" % loi)
            loi_lien_tiep += 1
            if loi_lien_tiep > SO_LAN_LOI_LIEN_TIEP_TOI_DA:
                raise
            continue
        tt = r.get("trang_thai")
        if tt == "xong":
            kq = r.get("ket_qua")
            if not isinstance(kq, dict) or not isinstance(kq.get("ket_qua"), dict):
                raise LoiMayChu("máy chủ báo xong nhưng thiếu phần 'ket_qua'")
            nk = kq.get("nhat_ky") or {}
            if nk.get("gpu_dinh_gb") is not None:
                bao("Kaggle: xong, cách chạy %s, %s giây trên máy chủ, bộ nhớ GPU đỉnh %s GB%s." % (
                    "cua_so" if (nk.get("toan_van_doi_sang_cua_so") or nk.get("da_lam_lai_theo_cua_so")) else nk.get("cach_viec_da_chay", "?"), nk.get("thoi_gian_may_chu_s", "?"), nk["gpu_dinh_gb"],
                    "; ĐÃ TỰ CHUYỂN sang chạy theo cửa sổ vì cuộc họp dài" if nk.get("toan_van_doi_sang_cua_so") or nk.get("da_lam_lai_theo_cua_so") else ""))
            return kq
        if tt == "loi":
            raise LoiMayChu("NLP trên Kaggle lỗi: %s" % (r.get("loi") or "(không rõ)"))
        if time.time() - bd > cho_toi_da:
            raise LoiMayChu("hết thời gian chờ máy chủ Kaggle (%d phút)" % (cho_toi_da // 60))
        if tt != trang_thai_cu or lan_hoi % 6 == 0:
            bao("Kaggle: %s... (%d giây)" % ("đang xếp hàng trong máy chủ" if tt == "cho" else "đang chạy mô hình", time.time() - bd))
            trang_thai_cu = tt
