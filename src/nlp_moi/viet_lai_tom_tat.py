# -*- coding: utf-8 -*-
"""Viết lại tóm tắt ngắn, mượt từ các thẻ thông tin (p10).

Vấn đề cũ: tóm tắt = nối các câu thẻ (nhiều câu là lời nói thô, mảnh số liệu cụt) rồi cắt bớt; lớp lọc "chép nguyên văn"
còn bỏ nhầm cả câu quan trọng. Cách mới:
  1. chon_the: giữ thẻ có nội dung (bỏ mảnh số liệu cụt, câu hỏi/đệm, nhận xét không phải quyết định).
  2. viet_gon: MỘT lần gọi mô hình viết chủ đề + một đoạn văn liền mạch (kèm lời nói gốc làm căn cứ); kiểm số, tên, ngày,
     độ dài, câu lặp; không đạt thì rơi về tom_tat_xac_dinh (ghép thẻ bằng luật, không gọi mô hình).
  3. loc_quyet_dinh: coi là quyết định khi có dấu hiệu chốt/cam kết, kể cả chốt ngầm (phân công/chỉ tiêu, hoặc người khác đáp
     "được rồi", "vâng"... ngay sau); nhận xét đưa vào phần ý kiến.
  4. viec_tu_nhan: người nói tự nhận việc có hạn ("em ... từ ngày mai") thì gán người thực hiện bằng chính người nói.
Mọi bước đều chạy bằng code hoặc một lần gọi mô hình; không cần dữ liệu ngoài.
"""
import re
import unicodedata

import kiem_chuoi as kc
import rut_gon_tom_tat
import tinh_ngay
from so_doc_chu import chuan_hoa

try:
    from phan_tich_dau_ra import tach_json
except ImportError:                                  # pragma: no cover
    tach_json = None

_TOKEN = re.compile(r"[\w]+", re.UNICODE)
_CHOT = re.compile(r"\b(sẽ|thống nhất|chốt|quyết định|áp dụng|phải|đồng ý|hỗ trợ|dời|hoãn|tổ chức|gửi tặng|bắt đầu|triển khai|phân công)\b", re.I)
_HOI = re.compile(r"ý kiến gì không|\bsao (em|bạn|anh|chị)\b|\bhay không\b|\bđúng không\b", re.I)
_HOI_NGAN = re.compile(r"\bcó\b.{0,40}\bkhông\b$", re.I)      # "bạn có ở đây không" (chỉ áp dụng cho câu ngắn)
_NGOI_THU_NHAT = re.compile(r"\b(em|mình|tôi|anh|chị)\b", re.I)
_TU_NHAN = re.compile(r"\b(em|mình|tôi)\b.{0,60}\b(sẽ|đã|xin|làm|công bố|áp dụng|gửi|chuẩn bị|hoàn thành|báo cáo|cập nhật)\b", re.I)
_KHONG_PHAI_VIEC = re.compile(r"xin nhường|xin phép|cho phép (tôi|em|mình)|mời (anh|chị|các|bạn|đồng chí)|nói về vấn đề|xin lỗi|em hiểu rồi|đúng không|ý kiến gì không|\bcó\b.{0,40}\bkhông\b$", re.I)
_HOM_NAY = {"hôm nay", "ngày hôm nay", "hôm đó", "ngày hôm đó"}
_TU_DOI = re.compile(r"\b(dời|hoãn|lùi|hủy|huỷ)\b", re.I)
_TU_DUNG = {"và", "của", "là", "có", "được", "sẽ", "này", "khi", "thì", "nếu", "vào", "cho", "với", "trong", "các", "những", "một", "để", "đã",
            "không", "như", "đến", "từ", "ra", "lên", "mà", "cũng", "rất", "nhiều", "hơn", "tại", "về", "theo", "bao", "gồm", "ngày", "tháng", "năm"}
MAX_TU = 130


def _nfc(s):
    return unicodedata.normalize("NFC", s or "")


def _so_tu(s):
    return len(_TOKEN.findall(_nfc(s)))


def _hoa(s):
    s = " ".join((s or "").split()).strip()
    return (s[:1].upper() + s[1:]) if s else s


def _cham(s):
    s = _hoa(s).rstrip(" .;,")
    return s + "." if s else s


# ------------------------------------------------------------------ 1. chọn thẻ
# Câu chào/kết thúc cuộc họp ("chúng ta sẽ kết thúc cuộc họp ở đây") có chữ "sẽ" nên lọt _CHOT nhưng không phải quyết định (gặp ở hop_that_02_01).
_DONG_CUOC_HOP = re.compile(r"kết thúc (cuộc|buổi)|xin cảm ơn|cảm ơn (mọi|các|tất)|xin chào|hẹn gặp|xin (phép )?(dừng|tạm dừng)", re.I)


# p13: quyết định NGẦM ("A nêu phân công/chỉ tiêu, B đáp 'được rồi'") không có từ "chốt/thống nhất" nên trước đây bị loại hết
# (gặp ở hop-nhom tuần 8, tuần 10 và 2026-10-10_hop-nhom: mục Quyết định trống dù nội dung chính có nhắc quyết định).
# Nhận thêm khi: nội dung là phân công/chỉ tiêu/lịch/giữ nguyên/chia lại, hoặc bản ghi có câu đáp đồng ý ngắn ngay sau dòng bằng chứng.
_CHOT_NGAM = re.compile(r"\b(giao|nhận việc|phụ trách|đảm nhận|chịu trách nhiệm|mời|họp thêm|họp lại|giữ nguyên|chia nhỏ|chia lại|sửa lại|"
                        r"điều chỉnh|chỉ tiêu|mục tiêu|ít nhất|mỗi người|hoàn thành|lịch họp)\b", re.I)
# Nhận xét/đánh giá ("... là hợp lý", "chuẩn bị chu đáo") không phải quyết định dù mô hình gắn da_thong_nhat.
_NHAN_XET = re.compile(r"\b(là )?(hợp lý|chu đáo|tốt|ổn|hay|chưa rõ|rõ ràng|hiệu quả|tích cực)\s*\.?$", re.I)
_DONG_Y = re.compile(r"^\W*(?:dạ\s+|à\s+|thì\s+)?(được rồi|được|ờ đúng rồi|đúng rồi|vâng|ừ+|ok|oke|okay|đồng ý|nhất trí|thế nhé|vậy nhé|"
                     r"chốt|nhận việc|vào nhận việc|làm thôi)\b", re.I)
_HOI_LAI = re.compile(r"(\bkhông|\bchưa|\bà|\?)\s*$", re.I)      # "được không?", "được chưa" là hỏi lại, không phải đồng ý


def _co_dong_y(t, van_ban, sau=3):
    """Dòng bằng chứng hoặc tối đa `sau` dòng tiếp theo có câu đáp đồng ý ngắn (<= 12 từ)."""
    if not van_ban or not t.get("stt"):
        return False
    xet = set(t["stt"]) | {s + k for s in t["stt"] for k in range(1, sau + 1)}
    for s in sorted(xet):
        dong = _nfc(van_ban.get(s, "")).strip()
        if dong and _so_tu(dong) <= 12 and _DONG_Y.search(dong) and not _HOI_LAI.search(dong):
            return True
    return False


def la_quyet_dinh(t, van_ban=None):
    """Thẻ quyết định/kết luận đã thống nhất VÀ có dấu hiệu chốt (tường minh hoặc ngầm); không phải nhận xét hay câu chào/kết thúc cuộc họp.

    van_ban (tùy chọn): {stt: lời nói}; có thì nhận thêm quyết định ngầm dựa vào câu đáp đồng ý ngay sau dòng bằng chứng."""
    nd = _nfc(t.get("noi_dung", ""))
    if t.get("loai") not in ("quyet_dinh", "ket_luan") or t.get("trang_thai") != "da_thong_nhat" or _DONG_CUOC_HOP.search(nd):
        return False
    if _CHOT.search(nd):
        return True
    if _NHAN_XET.search(nd):
        return False
    if t.get("loai") == "quyet_dinh" and _CHOT_NGAM.search(nd):
        return True
    return _co_dong_y(t, van_ban)


def loc_quyet_dinh(the, van_ban=None):
    return [t for t in sorted(the, key=lambda x: min(x["stt"])) if la_quyet_dinh(t, van_ban)]


def chon_the(the, van_ban=None, toi_da=24):
    """Thẻ đáng đưa vào tóm tắt: đủ dài, không phải câu hỏi/đệm, số liệu phải nằm trong câu có nghĩa."""
    giu = []
    for t in the:
        nd = _nfc(t.get("noi_dung", "")).strip()
        if _so_tu(nd) < 5 or _HOI.search(nd) or (_so_tu(nd) <= 12 and _HOI_NGAN.search(nd)) or t.get("loai") == "chu_de":
            continue
        if t.get("loai") == "so_lieu" and not (kc.so_trong(nd) and _so_tu(nd) >= 6):
            continue                     # mảnh số liệu cụt ("mười năm") đã nằm trong thẻ quyết định chứa nó
        giu.append(t)
    giu.sort(key=lambda t: min(t["stt"]))
    return giu[:toi_da]


# ------------------------------------------------------------------ 2a. viết bằng luật (dự phòng, không gọi mô hình)
def tom_tat_xac_dinh(the):
    """Ghép thẻ thành đoạn ngắn bằng luật: nội dung đã chốt trước, ý kiến chưa chốt (ngắn) sau. Trả (văn bản, stt)."""
    chon = chon_the(the)
    chot = [t for t in chon if la_quyet_dinh(t)]
    id_chot = {id(t) for t in chot}
    y_kien = [t for t in chon if id(t) not in id_chot and t.get("loai") in ("y_kien", "de_xuat", "ket_luan", "van_de_mo")
              and _so_tu(t["noi_dung"]) <= 25 and not _NGOI_THU_NHAT.search(_nfc(t["noi_dung"]))][:3]
    cau, stt, tu = [], set(), 0
    for t in chot:
        if tu + _so_tu(t["noi_dung"]) > MAX_TU and cau:
            break
        cau.append(_cham(t["noi_dung"]))
        tu += _so_tu(t["noi_dung"])
        stt |= set(t["stt"])
    giu_yk = []
    for t in y_kien:
        if tu + _so_tu(t["noi_dung"]) + 4 <= MAX_TU:
            giu_yk.append(t)
            tu += _so_tu(t["noi_dung"])
    if giu_yk:
        cau.append("Ý kiến chưa chốt: " + "; ".join(_hoa(t["noi_dung"]).rstrip(" .") for t in giu_yk) + ".")
        for t in giu_yk:
            stt |= set(t["stt"])
    cau, _ = rut_gon_tom_tat.khu_trung_cau([{"text": c, "stt": []} for c in cau])
    return " ".join(c["text"] for c in cau), sorted(stt)


# ------------------------------------------------------------------ 2b. viết bằng mô hình (một lần gọi)
HE_THONG_GON = (
    "Bạn là trợ lý viết biên bản cuộc họp tiếng Việt từ bản ghi tự động (ASR) có thể chứa lỗi nghe nhầm. "
    "Chỉ dùng thông tin có trong các thẻ và lời nói gốc; không suy diễn, không bịa; giữ nguyên số liệu, tên riêng, "
    "điều kiện 'nếu...' và mức độ chắc chắn (đề xuất khác quyết định, ý kiến cá nhân khác kết luận chung); "
    "từ nghi bị nghe nhầm thì bỏ qua, không tự sửa. Chỉ trả về một đối tượng JSON hợp lệ, không giải thích, không dùng markdown."
)


def lenh_viet_gon(chon, van_ban, toi_da_tu=MAX_TU, phan_hoi=None):
    dong = []
    for t in chon:
        goc = " ".join(van_ban.get(s, "") for s in t["stt"] if s in van_ban)
        goc = " ".join(goc.split()[:90])
        dong.append("- (%s, %s%s) %s | lời gốc [%s]: %s" % (
            t["loai"], t["trang_thai"], (", người nói " + t["nguoi_noi"]) if t.get("nguoi_noi") else "",
            t["noi_dung"], ",".join(str(s) for s in t["stt"]), goc))
    return [
        {"role": "system", "content": HE_THONG_GON},
        {"role": "user", "content": (
            "NHIỆM VỤ: VIẾT TÓM TẮT GỌN\n"
            "Từ các thẻ thông tin (kèm lời nói gốc) bên dưới, viết:\n"
            "1. chu_de: một câu ngắn (tối đa 15 từ) nêu cuộc họp bàn về việc gì; KHÔNG lấy một ý kiến cá nhân làm chủ đề.\n"
            "2. tom_tat: MỘT đoạn văn liền mạch, tối đa %d từ, ngôi thứ ba, văn phong biên bản (không dùng 'em', 'tôi', 'mình', 'dạ'), "
            "gom các ý cùng chủ đề, nêu kết luận quan trọng nhất trước, không lặp ý. Giữ nguyên mọi con số, tên riêng và điều kiện 'nếu...'. "
            "Ý kiến chưa được chấp nhận phải nêu rõ là ý kiến/đề xuất và chưa chốt. Không thêm thông tin ngoài các thẻ và lời gốc.\n"
            "Quy tắc thêm: (a) khi thẻ và lời gốc khác nhau thì theo LỜI GỐC; (b) nếu lời gốc có dời/hoãn/lùi/hủy/thay đổi kế hoạch thì phải nêu đúng thay đổi đó, "
            "không viết như kế hoạch cũ vẫn giữ nguyên; (c) con số nghi nghe nhầm (vd 'thứ hai' thay cho 'mười hai') thì bỏ cả cụm, không đoán số; "
            "(d) không nhắc nhãn người nói (A, B, C...); (f) cấu trúc \"việc X của Y\" nghĩa là Y phụ trách việc X (tên người đứng SAU chữ \'của\'), bản ghi ASR hay liệt kê liền nhau nên đừng gán tên đứng trước \'của\' cho việc đứng sau nó; nếu không chắc ai phụ trách việc nào thì nêu danh sách việc và danh sách người, không ghép cặp; (e) câu đầu nêu cuộc họp bàn về những vấn đề nào, không lấy nhận định của một người làm mục tiêu cuộc họp.\n"
            "Chỉ trả về JSON: {\"chu_de\": \"...\", \"tom_tat\": \"...\"}\n" % toi_da_tu)
         + (("LƯU Ý: bản nháp trước bị loại vì: %s. Viết lại, sửa hoặc bỏ phần sai đó.\n" % phan_hoi) if phan_hoi else "")
         + "\nCÁC THẺ:\n" + "\n".join(dong)},
    ]


def _cau_cua(doan):
    return [c.strip() for c in re.split(r"(?<=[.!?])\s+", doan.strip()) if c.strip()]


def _tu_noi_dung(text):
    return {w for w in _TOKEN.findall(_nfc(text).lower()) if len(w) >= 2 and w not in _TU_DUNG and not w.isdigit()}


def _cau_bo_sot_doi(cau, chon, van_ban, nguong=5):
    """Lời gốc có dời/hoãn/lùi/hủy mà câu nói về cùng việc (trùng ≥ nguong từ nội dung) lại không nhắc: dễ là viết như kế hoạch cũ còn nguyên.
    Luật đơn giản, chỉ bắt kiểu đảo nghĩa này; KHÔNG bắt được mọi đảo nghĩa."""
    if _TU_DOI.search(_nfc(cau).lower()):
        return False
    tu_cau = _tu_noi_dung(cau)
    for t in chon:
        for s in t["stt"]:
            goc = _nfc(van_ban.get(s, "")).lower()
            if _TU_DOI.search(goc) and len(tu_cau & _tu_noi_dung(goc)) >= nguong:
                return True
    return False


def kiem_doan(doan, chon, van_ban, toi_da_tu=MAX_TU):
    """Trả danh sách lý do không đạt (rỗng = đạt)."""
    loi = []
    if not doan or _so_tu(doan) < 15:
        return ["quá ngắn hoặc rỗng"]
    if _so_tu(doan) > toi_da_tu * 1.25:
        loi.append("quá dài (%d từ)" % _so_tu(doan))
    stt = sorted({s for t in chon for s in t["stt"]})
    k = kc.kiem_cau(doan, stt, van_ban)
    nhan_noi = {str(t.get("nguoi_noi") or "").strip().lower() for t in chon} - {""}
    k = dict(k, ten_la=[w for w in k.get("ten_la", []) if w not in nhan_noi and len(w) > 1])      # nhãn người nói (A, B...) không phải tên bịa
    for khoa, nhan in (("so_sai", "số không có trong căn cứ"), ("ten_la", "tên không có trong căn cứ"), ("ngay_la", "cụm thời gian không có trong căn cứ")):
        if k.get(khoa):
            loi.append("%s: %s" % (nhan, ", ".join(k[khoa])))
    for c in _cau_cua(doan):
        if _cau_bo_sot_doi(c, chon, van_ban):
            loi.append("bỏ sót dời/hoãn: %s" % c[:70])
    cau = [{"text": c, "stt": []} for c in _cau_cua(doan)]
    if rut_gon_tom_tat.khu_trung_cau(cau)[1]:
        loi.append("có câu lặp")
    if re.match(r"^(dạ|vâng|thưa)\b", _nfc(doan).strip().lower()):
        loi.append("mở đầu bằng lời đáp")
    return loi


def sua_doan(doan, chon, van_ban, toi_da_tu=MAX_TU):
    """Bỏ từng câu không qua kiểm (số/tên/ngày lạ, bỏ sót dời/hoãn, lặp) thay vì bỏ cả đoạn. Trả (đoạn mới, [câu bị bỏ]) hoặc (None, bỏ)
    nếu phần còn lại quá ít (dưới 2 câu hoặc dưới 40% số từ)."""
    stt = sorted({s for t in chon for s in t["stt"]})
    giu, bo = [], []
    for c in _cau_cua(doan):
        k = kc.kiem_cau(c, stt, van_ban)
        nhan_noi = {str(t.get("nguoi_noi") or "").strip().lower() for t in chon} - {""}
        k_ten = [w for w in k.get("ten_la", []) if w not in nhan_noi and len(w) > 1]
        if k.get("so_sai") or k_ten or k.get("ngay_la") or _cau_bo_sot_doi(c, chon, van_ban):
            bo.append(c)
        else:
            giu.append({"text": c, "stt": []})
    giu, _ = rut_gon_tom_tat.khu_trung_cau(giu)
    moi = " ".join(c["text"] for c in giu)
    if len(giu) < 2 or _so_tu(moi) < 0.4 * _so_tu(doan) or kiem_doan(moi, chon, van_ban, toi_da_tu):
        return None, bo
    return moi, bo


def viet_gon(sinh, the, van_ban, toi_da_tu=MAX_TU, nhat_ky=None):
    """Trả dict {chu_de, tom_tat, stt, cach, ly_do, ban_nhap}. cach: 'mo_hinh' (đạt kiểm), 'mo_hinh_da_loc' (đã bỏ câu không qua kiểm,
    liệt kê ở 'da_bo') hoặc 'luat' (dự phòng, ghép thẻ bằng luật). Lần gọi thứ hai có kèm lý do bản nháp trước bị loại."""
    nk = nhat_ky if nhat_ky is not None else {}
    chon = chon_the(the, van_ban)
    if not chon:
        return {"chu_de": None, "tom_tat": "", "stt": [], "cach": "khong_co_the"}
    stt_chon = sorted({s for t in chon for s in t["stt"]})
    ly_do, ban_nhap, chu_de, phan_hoi = [], [], None, None
    for lan in range(2):
        nk["so_lan_goi"] = nk.get("so_lan_goi", 0) + 1
        ra = sinh(lenh_viet_gon(chon, van_ban, toi_da_tu, phan_hoi), 700)
        obj = tach_json(ra) if tach_json else None
        if isinstance(obj, dict) and isinstance(obj.get("tom_tat"), str):
            doan = " ".join(obj["tom_tat"].split())
            ct = " ".join(str(obj.get("chu_de") or "").split())
            if ct and _so_tu(ct) <= 20:
                chu_de = ct
            loi = kiem_doan(doan, chon, van_ban, toi_da_tu)
            ban_nhap.append({"doan": doan, "loi": loi})
            if not loi:
                return {"chu_de": chu_de, "tom_tat": doan, "stt": stt_chon, "cach": "mo_hinh", "ly_do": [], "ban_nhap": ban_nhap}
            moi, bo = sua_doan(doan, chon, van_ban, toi_da_tu)
            if moi:                                           # bỏ câu sai còn lại đoạn tốt: dùng luôn, không gọi lại
                return {"chu_de": chu_de, "tom_tat": moi, "stt": stt_chon, "cach": "mo_hinh_da_loc", "da_bo": bo, "ly_do": ["đã bỏ %d câu không qua kiểm" % len(bo)],
                        "ban_nhap": ban_nhap}
            ly_do.append("lần %d: %s" % (lan + 1, "; ".join(loi)))
            phan_hoi = "; ".join(loi)[:300]
        else:
            ly_do.append("lần %d: mô hình không trả JSON hợp lệ" % (lan + 1))
            ban_nhap.append({"doan": (ra or "")[:1500], "loi": ["không phải JSON hợp lệ"]})
            phan_hoi = "đầu ra không phải JSON hợp lệ"
    van, stt = tom_tat_xac_dinh(the)
    return {"chu_de": chu_de, "tom_tat": van, "stt": stt, "cach": "luat", "ly_do": ly_do, "ban_nhap": ban_nhap}


def viet_lai_tu_ban_nhap(kq, van_ban):
    """Không gọi mô hình: lấy bản nháp tốt nhất đã lưu trong kết quả (tom_tat_ban_nhap), bỏ các câu không qua kiểm, ghi lại vào kết quả."""
    chon = chon_the(kq.get("the") or [], van_ban)
    for b in kq.get("tom_tat_ban_nhap") or []:
        if not b.get("loi") or not b.get("doan") or b["doan"].lstrip().startswith("{"):
            continue
        moi, bo = sua_doan(b["doan"], chon, van_ban)
        if moi:
            r = dict(kq, tom_tat_gon=moi, tom_tat_cach="mo_hinh_da_loc", tom_tat_da_bo=bo)
            r["tom_tat_ly_do"] = ["đã bỏ %d câu không qua kiểm" % len(bo)]
            return r
    return kq


# ------------------------------------------------------------------ 3. việc tự nhận
def viec_tu_nhan(the, van_ban, nguoi_noi_cua_stt, ngay_hop=None):
    """Thẻ quyết định mà chính người nói cam kết làm và có hạn (vd. 'em ... áp dụng chính sách từ ngày mai') -> một việc.

    nguoi_noi_cua_stt: {stt: nhãn người nói}. Người thực hiện = nhãn người nói của dòng (không đoán tên).
    Trả danh sách việc cùng định dạng với tasks của pipeline (cần người duyệt)."""
    viec = []
    for t in the:
        if t.get("loai") not in ("quyet_dinh", "ket_luan") or t.get("trang_thai") != "da_thong_nhat":
            continue
        for s in t["stt"]:
            goc = _nfc(van_ban.get(s, ""))
            nguoi = nguoi_noi_cua_stt.get(s)
            cum = [c for _, _, c in tinh_ngay.tim_cum(chuan_hoa(goc.lower())[0]) if c not in _HOM_NAY]
            if nguoi and cum and _TU_NHAN.search(goc):
                viec.append({"nguoi_thuc_hien": [nguoi], "nguoi_giao": "", "noi_dung": _hoa(t["noi_dung"]),
                             "deadline_goc": cum[0], "deadline_chuan_hoa": _chuan_han(cum[0], ngay_hop),
                             "trang_thai_deadline": "ro" if _chuan_han(cum[0], ngay_hop) else "tuong_doi_chua_giai", "trang_thai_giao_viec": "tu_nhan",
                             "stt": sorted(t["stt"]), "nguon": "viec_tu_nhan"})
                break
    return viec


def _chuan_han(cum, ngay_hop):
    """Cụm hạn -> 'YYYY-MM-DD' nếu giải được chắc chắn, ngược lại None (giữ nguyên chữ)."""
    if not ngay_hop:
        return None
    try:
        r = tinh_ngay.giai(chuan_hoa(cum)[0], ngay_hop, "tuong_lai")
        return r.tu.isoformat() if r.kieu == "ngay" and not r.can_nguoi_duyet else None
    except Exception:                                # noqa: BLE001 - không tính được thì để trống
        return None


# Một việc thật phải có HÀNH ĐỘNG được giao/nhận (hoặc có hạn). Câu chỉ nêu số liệu/hiện trạng ("Dashboard cho thấy...", "Mức chiết khấu 10% áp dụng...")
# mà mô hình gán cho một người nói không phải là việc: đo trên hop_17 và hop_that_03_01, mọi "việc" ra đều là câu nêu thông tin.
_HANH_DONG_VIEC = re.compile(r"phụ trách|chịu trách nhiệm|được giao|giao cho|nhiệm vụ|hoàn thành|hoàn tất|chuẩn bị|\bgửi\b|cập nhật|báo cáo|rà soát|kiểm tra lại|"
                             r"liên hệ|xác nhận với|phản hồi|triển khai|thực hiện|soạn|lên kế hoạch|đảm nhận|theo dõi|bổ sung|trình (duyệt|lên)|"
                             r"lập trình|lập kế hoạch|thiết kế|phân tích|hỗ trợ|kiểm soát|kiểm thử|thử nghiệm|phân công|\bviết\b|hiện thực|phát triển|xây dựng", re.I)
# p12: danh từ hóa hành động ("lập trình sản phẩm", "thiết kế giao diện", "phân tích hệ thống") là cách tả việc rất thường gặp trong họp phân công;
# danh sách động từ cũ thiếu chúng nên loại nhầm 7/8 việc mô hình đã trích đúng (chỉ còn "cập nhật ...").
_NHAN_NGUOI_NOI = re.compile(r"^(?:[A-Z]|SPEAKER[_ ]?\d+|Người nói .+)$")


_CO_HAN = re.compile(r"\d|thứ|ngày|tuần|tháng|quý|năm|ngày mai|hôm|sáng|chiều|tối|cuối|đầu|trước|sau|hạn|sớm", re.I)
_KHONG_CO_HAN = re.compile(r"chưa|không|n/?a|null|none|unknown|tbd", re.I)


def _co_han_that(v):
    """Hạn đã chuẩn hóa được, hoặc chữ hạn có từ chỉ thời gian. Mô hình hay điền 'chưa xác định' vào deadline_goc: không tính là có hạn."""
    if v.get("deadline_chuan_hoa"):
        return True
    goc = _nfc(str(v.get("deadline_goc") or "")).strip()
    return bool(goc) and not _KHONG_CO_HAN.search(goc) and bool(_CO_HAN.search(goc))


def _giao_cho_ten_rieng(v):
    """Mô hình ghi rõ GIAO/NHẬN cho một người có TÊN (không phải nhãn người nói A, B...): chắc chắn là việc, không cần động từ trong danh sách."""
    if v.get("trang_thai_giao_viec") not in ("da_giao", "tu_nhan"):
        return False
    return any(n and not _NHAN_NGUOI_NOI.match(str(n).strip()) for n in (v.get("nguoi_thuc_hien") or []))


def la_viec_that(v):
    nd = _nfc(v.get("noi_dung", ""))
    if _KHONG_PHAI_VIEC.search(nd):
        return False
    return _co_han_that(v) or bool(_HANH_DONG_VIEC.search(nd)) or _giao_cho_ten_rieng(v)


def loc_viec_that(viec):
    """Bỏ 'việc' thực ra là chuyển lượt nói, xin lỗi, đáp lời, câu hỏi, hoặc câu chỉ nêu thông tin (không có hành động/hạn). Trả (danh sách giữ, số bị bỏ)."""
    giu = [v for v in viec if la_viec_that(v)]
    return giu, len(viec) - len(giu)


def viet_lai_ket_qua(kq, van_ban, sinh, nhat_ky=None):
    """Viết lại tóm tắt + chủ đề từ CÁC THẺ đã lưu trong một kết quả cũ (một lần gọi mô hình, không chạy lại cả đường ống)."""
    gon = viet_gon(sinh, kq.get("the") or [], van_ban, nhat_ky=nhat_ky)
    moi = dict(kq)
    if gon["tom_tat"]:
        moi["tom_tat_gon"] = gon["tom_tat"]
    if gon.get("chu_de"):
        moi["chu_de"] = gon["chu_de"]
    moi["tom_tat_cach"], moi["tom_tat_ly_do"] = gon["cach"], gon.get("ly_do", [])
    moi["tom_tat_ban_nhap"] = gon.get("ban_nhap", [])          # bản mô hình viết kể cả khi bị loại, để người đọc xét
    return moi