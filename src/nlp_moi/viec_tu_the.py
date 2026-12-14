# -*- coding: utf-8 -*-
"""Rút việc cần làm từ các THẺ thông tin (p11), không gọi mô hình.

Vì sao có: họp đánh giá/phân công dự án thường nói việc dưới dạng "đề xuất ...", "cần ...", "nên ..." mà không nêu tên người.
Bước trích việc của mô hình (đã được dặn chặt) hay trả rỗng ở loại họp này, trong khi các thẻ (đã có bằng chứng stt và đã qua kiểm)
vẫn chứa những ý đó. Hàm này đưa các thẻ có dấu hiệu "cần làm + động từ hành động" thành việc GỢI Ý, đánh dấu rõ là đề xuất
nếu chưa được thống nhất, để người duyệt quyết định. Chỉ bổ sung, không thay việc mô hình đã trích.
"""
import re
import unicodedata

_TOKEN = re.compile(r"\w+", re.UNICODE)
_DONG_TU = re.compile(
    r"\b(rà soát|rà lại|cải thiện|bổ sung|thiết lập|phối hợp|tối ưu|triển khai|gửi|chuẩn bị|điều chỉnh|theo dõi|thực hiện|xây dựng|"
    r"cập nhật|tổ chức|kêu gọi|sử dụng|áp dụng|tăng cường|đa dạng hóa|lập|soạn|hoàn thiện|kiểm tra|liên hệ|thông báo|nhắc|đăng|"
    r"phân tích|dự trù|xem xét|làm rõ|thống kê|tổng hợp|báo cáo|đánh giá lại|sàng lọc|giám sát|truyền thông|khuyến khích|"
    r"thiết kế|viết|nhận lại|hỗ trợ|kết hợp|dành thêm|bố trí|dự toán)\b", re.I)
_CAN_LAM = re.compile(r"\b(đề xuất|cần|nên|phải|sẽ|thống nhất|hãy|nhờ|phụ trách|chịu trách nhiệm|cần phải)\b", re.I)
_HOI = re.compile(r"(\bkhông\b\s*\??$|\?$|ý kiến gì)", re.I)
_LOAI_XET = ("de_xuat", "quyet_dinh", "ket_luan", "y_kien")
_HOM_NAY = {"hôm nay", "ngày hôm nay", "hôm đó", "ngày hôm đó"}


def _nfc(s):
    return unicodedata.normalize("NFC", s or "")


def _jac(a, b):
    a, b = set(_TOKEN.findall(a.lower())), set(_TOKEN.findall(b.lower()))
    return len(a & b) / len(a | b) if (a or b) else 0.0


def _hoa(s):
    s = " ".join((s or "").split()).strip(" .;,")
    return (s[:1].upper() + s[1:]) if s else s


def la_viec_tu_the(t):
    nd = _nfc(t.get("noi_dung", ""))
    n = len(_TOKEN.findall(nd))
    return (t.get("loai") in _LOAI_XET and 5 <= n <= 45 and not _HOI.search(nd.strip())
            and bool(_CAN_LAM.search(nd)) and bool(_DONG_TU.search(nd)))


def viec_tu_the(the, viec_co_san=(), ngay_hop=None, toi_da=8, bo_dem=lambda s: s):
    """Trả danh sách việc cùng định dạng với tasks của pipeline (nguon='viec_tu_the'), không trùng việc đã có."""
    import tinh_ngay
    import viet_lai_tom_tat as vl
    from so_doc_chu import chuan_hoa
    kq = []
    for t in sorted(the or [], key=lambda x: min(x["stt"]) if x.get("stt") else 10 ** 9):
        if not t.get("stt") or not la_viec_tu_the(t):
            continue
        nd = bo_dem(_hoa(t["noi_dung"]))
        if any(set(t["stt"]) & set(v.get("stt") or []) or _jac(nd, v.get("noi_dung", "")) >= 0.5 for v in list(viec_co_san) + kq):
            continue
        cum = [c for _, _, c in tinh_ngay.tim_cum(chuan_hoa(_nfc(nd).lower())[0]) if c not in _HOM_NAY]
        da_chot = t.get("trang_thai") == "da_thong_nhat"
        kq.append({"nguoi_thuc_hien": [], "nguoi_giao": "", "noi_dung": nd,
                   "deadline_goc": cum[0] if cum else "", "deadline_chuan_hoa": vl._chuan_han(cum[0], ngay_hop) if cum else None,
                   "trang_thai_deadline": "tuong_doi_chua_giai" if cum else "khong_co",
                   "trang_thai_giao_viec": "chua_phan_cong" if da_chot else "de_xuat", "stt": sorted(t["stt"]), "nguon": "viec_tu_the"})
        if len(kq) >= toi_da:
            break
    return kq


# ---------------------------------------------------------------- p11b: quét thẳng các câu giao việc / đề xuất (không cần thẻ, không cần mô hình)
_DAI_TU = {"tôi", "em", "mình", "anh", "chị"}
_NHOM = {"mọi người", "nhóm", "cả nhóm", "các bạn", "chúng tôi", "chúng em", "chúng mình", "bọn tôi", "bọn em", "bọn mình"}   # "chúng tôi" là CẢ NHÓM, không phải một người nói
_TRANG_TU = {"cũng", "đều", "là", "sẽ", "thì", "sau", "đó", "nữa", "xíu"}
_KHONG_TEN = {"thì", "và", "nên", "bên", "cái", "đồng", "còn", "vậy", "nếu", "tôi", "em", "mình", "hôm", "một", "chúng", "về", "với",
              "đầu", "cuối", "ngoài", "đối", "cảm", "xin", "mọi", "các", "nhóm", "ok", "đồng thời"}
_CUOI_NOI = re.compile(r"(?:\s+(?:và|hoặc|hay|của|là|thì|để|cho|với|những|các|mà|nhưng))+[\s.,]*$", re.I)
_DAN_BUOI_HOP = re.compile(r"^(?:theo dõi|thực hiện|xem)\b.{0,30}\bphân công\b", re.I)
_BO_DAU = re.compile(r"^(?:(?:là người|là|cũng|sẽ|cố gắng|tập trung|cần phải|cần|nên|thêm|phải)\s+)+", re.I)


def _ten_truoc(tu):
    """Các từ đứng trước 'sẽ' -> (loại, tên). loại: 'ten' | 'toi' | 'nhom' | None."""
    i = len(tu)
    while i > 0 and tu[i - 1].lower() in _TRANG_TU:
        i -= 1
    if i == 0:
        return None, ""
    gan = " ".join(w.lower() for w in tu[max(0, i - 2):i])
    if any(gan.endswith(n) for n in _NHOM):
        return "nhom", ""
    if tu[i - 1].lower() in _DAI_TU:
        return "toi", ""
    ten = []
    j = i
    while j > 0 and tu[j - 1][:1].isupper() and tu[j - 1].lower() not in _KHONG_TEN and len(ten) < 3:
        ten.insert(0, tu[j - 1])
        j -= 1
    return ("ten", " ".join(ten)) if ten else (None, "")


def viec_tu_cau(cau, viec_co_san=(), ngay_hop=None, nhan_nguoi_noi=(), toi_da=20):
    """cau: danh sách {stt, spk, sach}. Quét từng câu tìm: '<Tên|tôi|mọi người> sẽ <động từ hành động> ...' (việc được giao/tự nhận),
    '(tôi) đề xuất/cần <động từ hành động> ...' (việc đề xuất, chưa có người). Trả việc cùng định dạng tasks, nguon='viec_tu_cau'."""
    import tinh_ngay
    import viet_lai_tom_tat as vl
    from so_doc_chu import chuan_hoa
    kq = []
    mot_nguoi = len(set(nhan_nguoi_noi)) <= 1
    for idx, r in enumerate(cau):
        for c in re.split(r"(?<=[.!?])\s+", _nfc(r.get("sach", "")).strip()):
            if not c or c.rstrip().endswith("?"):
                continue
            tu = c.replace(",", " ").split()
            thu = None
            for i, w in enumerate(tu):
                wl = w.lower()
                if wl == "sẽ":
                    loai, ten = _ten_truoc(tu[:i])
                    if loai:
                        thu = ("giao", loai, ten, " ".join(tu[i + 1:]))
                        break
                elif wl == "đề" and i + 1 < len(tu) and tu[i + 1].lower() == "xuất":
                    thu = ("de_xuat", None, "", " ".join(tu[i + 2:]))
                    break
                elif wl == "cần" and not (i and tu[i - 1].lower() in ("rất", "thực")):
                    thu = ("de_xuat", None, "", " ".join(tu[i + 1:]))
                    break
            if not thu:
                continue
            kieu, loai, ten, phan = thu
            phan = _BO_DAU.sub("", phan.strip())
            phan = _CUOI_NOI.sub("", phan).strip()                  # ASR cắt giữa câu ("...công việc và"): bỏ từ nối treo ở cuối
            if _DAN_BUOI_HOP.search(phan):                           # "chúng tôi sẽ theo dõi/thực hiện (những) phân công ..." là câu dẫn buổi họp, không phải một việc
                continue
            if len(phan.split()) < 3 and idx + 1 < len(cau):          # ASR ngắt dòng giữa câu ("đề xuất cân nhắc." / "Kết hợp thêm..."): nối dòng sau
                phan = (phan.rstrip(" .") + " " + _nfc(cau[idx + 1].get("sach", "")).strip())
            if len(phan.split()) < 3 or phan.lower().startswith("được "):
                continue
            dau = " ".join(phan.split()[:8])
            if not _DONG_TU.search(dau):
                continue
            phan = re.split(r"\s+(?:cũng như|đồng thời|nhằm|thì|và cho)\s+", phan, maxsplit=1)[0] if len(phan.split()) > 8 else phan
            nd = _hoa(" ".join(phan.split()[:20]))
            if any(r["stt"] in (v.get("stt") or []) and _jac(nd, v.get("noi_dung", "")) >= 0.3 or _jac(nd, v.get("noi_dung", "")) >= 0.5 for v in list(viec_co_san) + kq):
                continue
            if kieu == "giao":
                nguoi = [ten] if loai == "ten" else ["Mọi người"] if loai == "nhom" else ([] if mot_nguoi else [r.get("spk")])
                tt = "da_giao" if loai == "ten" else "tu_nhan" if loai == "toi" else "chua_phan_cong"
            else:
                nguoi, tt = [], "de_xuat"
            cum = [x for _, _, x in tinh_ngay.tim_cum(chuan_hoa(c.lower())[0]) if x not in _HOM_NAY]
            kq.append({"nguoi_thuc_hien": [n for n in nguoi if n], "nguoi_giao": "", "noi_dung": nd, "deadline_goc": cum[0] if cum else "",
                       "deadline_chuan_hoa": vl._chuan_han(cum[0], ngay_hop) if cum else None,
                       "trang_thai_deadline": "tuong_doi_chua_giai" if cum else "khong_co", "trang_thai_giao_viec": tt,
                       "stt": [r["stt"]], "nguon": "viec_tu_cau"})
    return kq[:toi_da]
