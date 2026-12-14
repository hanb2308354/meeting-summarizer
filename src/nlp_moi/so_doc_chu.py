# -*- coding: utf-8 -*-
"""Chuyen so doc bang chu tieng Viet sang chu so (xac dinh, khong dung LLM).

Nguyen tac:
  - Giu nguyen van ban goc: ham tim_so() tra ve tung cum so kem vi tri, dang goc va gia tri.
  - Chi chuyen khi du chac chan: cum >= 2 tu so, hoac 1 tu so dung truoc don vi/danh tu dem duoc.
    "thu nam", "thu tu" (thu trong tuan), "nam nay", "mot so", "mot vai"... KHONG bi chuyen.
  - chuan_hoa() thay cum so bang chu so, "phan tram" -> "%", tra ve cung danh sach cum da doi.
Chi dung thu vien chuan cua Python 3.
"""
import re
import unicodedata
from dataclasses import dataclass

CHU_SO = {
    "không": 0, "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5,
    "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9,
}
CAP = {"nghìn": 1000, "ngàn": 1000, "triệu": 1_000_000, "tỷ": 1_000_000_000, "tỉ": 1_000_000_000}
TU_SO = set(CHU_SO) | set(CAP) | {"mười", "mươi", "trăm", "linh", "lẻ", "rưỡi"}
TU_THAP_PHAN = {"chấm", "phẩy"}
# Don vi / danh tu dem duoc: sau chng, mot tu so don le moi duoc chuyen thanh so
DON_VI = {
    "phần", "%", "đồng", "đô", "usd", "người", "bạn", "cái", "chiếc", "bản", "file", "trang", "giờ",
    "tiếng", "phút", "giây", "ngày", "tuần", "tháng", "năm", "quý", "lần", "lượt", "đợt", "mục", "bước",
    "slide", "module", "con", "khách", "đơn", "sản", "kg", "km", "mét", "ký", "lít", "điểm", "ca",
    "bộ", "gói", "hộp", "thùng", "chai", "ly", "tờ", "phòng", "tầng", "nhóm", "thành", "viên", "buổi",
    "sprint", "task", "việc", "ý", "câu", "dòng", "cột", "hàng", "phiên", "vòng", "tỷ", "triệu", "nghìn",
}
TRUOC_DUOC = {"ngày", "tháng", "quý", "lúc", "khoảng", "hơn", "gần", "tầm", "mức", "đến", "tới", "từ", "sprint", "bước", "mục", "slide", "trang", "phòng", "tầng"}
DON_VI_MANH = {"phần", "%", "triệu", "nghìn", "ngàn", "tỷ", "đô", "usd", "giờ", "tiếng", "phút", "giây", "ngày",
               "tuần", "tháng", "quý", "kg", "km", "mét", "lít", "ký", "tầng", "phòng"}
KHONG_CHUYEN_SAU = {"thứ"}   # "thứ năm", "thứ tư": thu trong tuan, de cho bo tinh ngay


@dataclass
class CumSo:
    bat_dau: int      # vi tri ky tu trong van ban
    ket_thuc: int
    goc: str          # dang goc
    gia_tri: float    # gia tri
    chuoi: str        # dang chu so, vd "2500000", "2.5", "0934"
    phan_tram: bool = False


def _chuan(t):
    return unicodedata.normalize("NFC", t).lower()


def _phan_nhom(tokens):
    """Doc nhom < 1000 tu danh sach token. Tra (gia_tri) hoac None neu sai ngu phap."""
    i, n, v = 0, len(tokens), 0
    # hang tram
    if n >= 2 and tokens[0] in CHU_SO and tokens[1] == "trăm":
        v += CHU_SO[tokens[0]] * 100
        i = 2
    elif n >= 1 and tokens[0] == "trăm":
        return None
    rest = tokens[i:]
    if not rest:
        return v if i else None
    if rest[0] in ("linh", "lẻ"):
        if len(rest) == 2 and rest[1] in CHU_SO and i:
            return v + CHU_SO[rest[1]]
        return None
    if rest[0] == "mười":
        if len(rest) == 1:
            return v + 10
        if len(rest) == 2 and rest[1] in CHU_SO and rest[1] not in ("không", "một", "mốt", "tư"):
            return v + 10 + CHU_SO[rest[1]]
        if len(rest) == 2 and rest[1] == "một":
            return v + 11
        if len(rest) == 2 and rest[1] == "tư":
            return v + 14
        return None
    if rest[0] in CHU_SO and rest[0] != "không":
        if len(rest) == 1:
            return v + CHU_SO[rest[0]]
        if rest[1] == "mươi":
            t = CHU_SO[rest[0]] * 10
            if len(rest) == 2:
                return v + t
            if len(rest) == 3 and rest[2] in CHU_SO and rest[2] != "không":
                return v + t + CHU_SO[rest[2]]
        # "hai tram nam" (tram + chu so le, noi tat): hai tram nam = 250 -> khong xu ly, tra None
        return None
    return None


def doc_so_nguyen(tokens):
    """Doc mot day token thanh so nguyen. None neu khong hop le."""
    if not tokens:
        return None
    if list(tokens) == ["không"]:
        return "0"
    # day toan chu so don (>= 3) doc tung chu so: "khong chin ba bon" -> 0934
    if len(tokens) >= 3 and all(t in CHU_SO and t not in ("mốt", "lăm") for t in tokens):
        return "".join(str(CHU_SO[t]) for t in tokens)
    tong, cur, last_cap = 0, [], None
    toks = list(tokens)
    half = False
    if toks and toks[-1] == "rưỡi":
        half = True
        toks = toks[:-1]
        if not toks or toks[-1] not in CAP and toks[-1] != "trăm":
            return None
    i = 0
    while i < len(toks):
        if toks[i] in CAP:
            if not cur:
                return None
            g = _phan_nhom(cur)
            if g is None:
                return None
            cap = CAP[toks[i]]
            if last_cap is not None and cap >= last_cap:
                return None
            tong += g * cap
            last_cap, cur = cap, []
        else:
            cur.append(toks[i])
        i += 1
    if cur:
        g = _phan_nhom(cur)
        if g is None:
            return None
        tong += g
    elif last_cap is None:
        return None
    if half:
        base = last_cap if last_cap else 100
        tong += base // 2
    return str(tong)


def doc_thap_phan(phan_nguyen, phan_le):
    if not phan_le or any(t not in CHU_SO or t in ("mốt", "lăm") for t in phan_le):
        return None
    return f"{phan_nguyen}.{''.join(str(CHU_SO[t]) for t in phan_le)}"


KHONG_SO_LE = {"giờ", "phút", "tháng"}   # "chín giờ không tám" -> 9 giờ 08
_TOKEN = re.compile(r"\S+")


def _lam_sach_token(tok):
    return re.sub(r"^[^\wÀ-ỹ%]+|[^\wÀ-ỹ%]+$", "", _chuan(tok))


def tim_so(van_ban):
    """Tim cac cum so doc bang chu. Tra danh sach CumSo theo thu tu xuat hien."""
    van_ban = unicodedata.normalize("NFC", van_ban)
    toks = [(m.start(), m.end(), _lam_sach_token(m.group())) for m in _TOKEN.finditer(van_ban)]
    ket_qua, i, n = [], 0, len(toks)
    while i < n:
        t = toks[i][2]
        if t == "không" and i > 0 and toks[i - 1][2] in KHONG_SO_LE and i + 1 < n \
                and toks[i + 1][2] in CHU_SO and toks[i + 1][2] not in ("không", "mốt", "lăm", "tư"):
            ket_qua.append(CumSo(toks[i][0], toks[i + 1][1], van_ban[toks[i][0]:toks[i + 1][1]], float(CHU_SO[toks[i + 1][2]]),
                                 "0%d" % CHU_SO[toks[i + 1][2]], False))
            i += 2
            continue
        if t not in TU_SO:
            i += 1
            continue
        j = i
        while j < n and (toks[j][2] in TU_SO or toks[j][2] in TU_THAP_PHAN):
            j += 1
        # thu day dai nhat hop le, giam dan tu cuoi
        dung = None
        for k in range(j, i, -1):
            seg = [x[2] for x in toks[i:k]]
            # thap phan?
            tp = None
            for p, x in enumerate(seg):
                if x in TU_THAP_PHAN:
                    nguyen = doc_so_nguyen(seg[:p]) if p else None
                    tp = doc_thap_phan(nguyen, seg[p + 1:]) if nguyen is not None else None
                    break
            if tp is not None:
                dung = (k, tp)
                break
            if any(x in TU_THAP_PHAN for x in seg):
                continue
            s = doc_so_nguyen(seg)
            if s is not None:
                dung = (k, s)
                break
        if not dung:
            i += 1
            continue
        k, chuoi = dung
        so_tu = k - i
        truoc = toks[i - 1][2] if i > 0 else ""
        sau = toks[k][2] if k < n else ""
        don_le = so_tu == 1
        chuyen = True
        if truoc in KHONG_CHUYEN_SAU:
            chuyen = False
        elif don_le:
            tu = toks[i][2]
            if tu == "không":
                chuyen = False            # "khong dong nghia", "khong co": phu dinh, khong phai so 0
            elif tu == "một":
                chuyen = sau in DON_VI_MANH or truoc in TRUOC_DUOC   # "mot lan", "mot y": mao tu, giu nguyen
            else:
                chuyen = sau in DON_VI or truoc in TRUOC_DUOC
            # "mot nam", "ba nam" ok; "nam nay/ngoai" khong phai so dem: do sau khong nam trong DON_VI
        if toks[i][2] in ("rưỡi", "linh", "lẻ", "mươi", "trăm") and so_tu == 1:
            chuyen = False
        if chuyen:
            phan_tram = False
            end = toks[k - 1][1]
            if sau == "phần" and k + 1 < n and toks[k + 1][2] == "trăm":
                phan_tram = True
                end = toks[k + 1][1]
            ket_qua.append(CumSo(toks[i][0], end, van_ban[toks[i][0]:end], float(chuoi), chuoi, phan_tram))
            i = k + (2 if phan_tram else 0)
        else:
            i = k
    return ket_qua


def chuan_hoa(van_ban):
    """Thay cac cum so doc bang chu bang chu so. Tra (van_ban_moi, danh_sach_cum)."""
    van_ban = unicodedata.normalize("NFC", van_ban)
    cum = tim_so(van_ban)
    kq, vt = [], 0
    for c in cum:
        kq.append(van_ban[vt:c.bat_dau])
        kq.append(c.chuoi + ("%" if c.phan_tram else ""))
        vt = c.ket_thuc
    kq.append(van_ban[vt:])
    return "".join(kq), cum
