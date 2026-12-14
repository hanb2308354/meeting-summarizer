# -*- coding: utf-8 -*-
"""Bo tinh ngay xac dinh cho cum thoi gian tieng Viet (khong dung LLM).

Moc tinh: ngay hop D lay tu ten file (YYYY-MM-DD_ten.json). Tuan bat dau tu thu Hai.
LLM chi trich cum thoi gian va gan HUONG ("tuong_lai" | "qua_khu" | None); viec tinh ngay o day.
Nguyen tac: khong chac thi tra "chua_giai", khong doan. Ket qua nao phai suy ra (vd "thu Sau"
tro tran) duoc gan suy_ra=True. Ket qua mau thuan voi huong (vd han chot da qua) gan can_nguoi_duyet.

Nguoi goi cat bo cac tu dan nhu "truoc", "den", "vao" truoc khi dua cum vao giai().
Dau vao nen la van ban da qua so_doc_chu.chuan_hoa() ("ngay hai muoi thang muoi" -> "ngay 20 thang 10").
"""
import calendar
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

THU = {"hai": 0, "2": 0, "ba": 1, "3": 1, "tư": 2, "4": 2, "năm": 3, "5": 3, "sáu": 4, "6": 4, "bảy": 5, "7": 5}
_THU_RE = r"(?:thứ (?P<thu>hai|ba|tư|năm|sáu|bảy|[2-7])|(?P<cn>chủ nhật))"
_FILE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})_")


@dataclass
class KetQuaNgay:
    cum_goc: str
    kieu: str                      # "ngay" | "khoang" | "chua_giai"
    tu: Optional[date] = None
    den: Optional[date] = None
    quy_tac: str = ""
    suy_ra: bool = False
    can_nguoi_duyet: bool = False
    ly_do: str = ""

    def la_ngay(self):
        return self.kieu == "ngay"

    def to_dict(self):
        return {"cum_goc": self.cum_goc, "kieu": self.kieu,
                "tu": self.tu.isoformat() if self.tu else None,
                "den": self.den.isoformat() if self.den else None,
                "quy_tac": self.quy_tac, "suy_ra": self.suy_ra,
                "can_nguoi_duyet": self.can_nguoi_duyet, "ly_do": self.ly_do}


def ngay_tu_ten_file(ten):
    """Lay ngay hop tu ten file; None neu khong co hoac khong hop le."""
    m = _FILE_RE.match(ten.split("/")[-1].split("\\")[-1])
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _thu_hai(d):
    return d - timedelta(days=d.weekday())


def _chuan(cum):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", cum).lower()).strip()


def _ngay(cum, d, quy_tac, suy_ra=False):
    return KetQuaNgay(cum, "ngay", d, d, quy_tac, suy_ra)


def _khoang(cum, a, b, quy_tac, suy_ra=False):
    return KetQuaNgay(cum, "khoang", a, b, quy_tac, suy_ra)


def _chua(cum, ly_do):
    return KetQuaNgay(cum, "chua_giai", quy_tac="chua_giai", ly_do=ly_do)


def _ngay_hop_le(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _gan_nhat(moc, thang, ngay, huong):
    """Ngay (thang, ngay) khong co nam: lan gan nhat tu moc tro di (tuong_lai) hoac tro ve truoc (qua_khu)."""
    ung_vien = [x for x in (_ngay_hop_le(y, thang, ngay) for y in (moc.year - 1, moc.year, moc.year + 1)) if x]
    if huong == "tuong_lai":
        c = [x for x in ung_vien if x >= moc]
        return min(c) if c else None
    if huong == "qua_khu":
        c = [x for x in ung_vien if x <= moc]
        return max(c) if c else None
    return None


def _kiem_huong(kq, moc, huong):
    """Gan can_nguoi_duyet khi ngay tinh duoc nguoc huong da cho."""
    if kq.kieu == "ngay" and huong == "tuong_lai" and kq.tu < moc:
        kq.can_nguoi_duyet = True
        kq.ly_do = "han chot da qua so voi ngay hop"
    elif kq.kieu == "ngay" and huong == "qua_khu" and kq.tu > moc:
        kq.can_nguoi_duyet = True
        kq.ly_do = "moc qua khu nhung tinh ra sau ngay hop"
    return kq


def giai(cum, moc, huong=None):
    """Giai mot cum thoi gian theo moc `moc` (date). Tra KetQuaNgay."""
    goc = cum
    c = _chuan(cum)
    c = re.sub(r"^(vào|trước|đến|tới|khoảng|hạn là|hạn)\s+", "", c)

    # cac cum co dinh
    co_dinh = {"hôm nay": 0, "ngày hôm nay": 0, "ngày mai": 1, "mai": 1, "ngày kia": 2, "ngày mốt": 2,
               "hôm qua": -1, "ngày hôm qua": -1, "hôm kia": -2, "hôm trước": None}
    if c in co_dinh and co_dinh[c] is not None:
        return _kiem_huong(_ngay(goc, moc + timedelta(days=co_dinh[c]), "tuong_doi_ngay"), moc, huong)

    m = re.fullmatch(r"(\d{1,3}) (?:ngày|hôm) (nữa|tới|sau|trước)", c)
    if m:
        n = int(m.group(1)) * (-1 if m.group(2) == "trước" else 1)
        return _kiem_huong(_ngay(goc, moc + timedelta(days=n), "cong_so_ngay"), moc, huong)

    # tuan
    m = re.fullmatch(r"(?P<dau>đầu |cuối )?tuần (?P<k>này|sau|tới|trước|rồi|vừa rồi|vừa qua)?", c + (" " if re.fullmatch(r"(đầu |cuối )?tuần", c) else ""))
    if m or re.fullmatch(r"(đầu |cuối )?tuần (này|sau|tới|trước|rồi|vừa rồi|vừa qua)", c) or c in ("cuối tuần", "đầu tuần"):
        mm = re.fullmatch(r"(?P<dau>đầu |cuối )?tuần ?(?P<k>này|sau|tới|trước|rồi|vừa rồi|vừa qua)?", c)
        dau, k = (mm.group("dau") or "").strip(), mm.group("k")
        d0 = _thu_hai(moc) + timedelta(days=7 * (1 if k in ("sau", "tới") else -1 if k in ("trước", "rồi", "vừa rồi", "vừa qua") else 0))
        if k is None and dau:
            return _chua(goc, "'%s tuan' khong ro tuan nao" % dau)
        if not dau:
            return _khoang(goc, d0, d0 + timedelta(days=6), "tuan")
        if dau == "cuối":
            return _khoang(goc, d0 + timedelta(days=5), d0 + timedelta(days=6), "cuoi_tuan", suy_ra=True)
        return _khoang(goc, d0, d0 + timedelta(days=1), "dau_tuan", suy_ra=True)

    # thang
    m = re.fullmatch(r"(?P<dau>đầu |cuối )?tháng (?P<k>này|sau|tới|trước|rồi)", c)
    if m:
        k = m.group("k")
        delta = 1 if k in ("sau", "tới") else -1 if k in ("trước", "rồi") else 0
        y, mo = moc.year, moc.month + delta
        while mo > 12:
            y, mo = y + 1, mo - 12
        while mo < 1:
            y, mo = y - 1, mo + 12
        cuoi = calendar.monthrange(y, mo)[1]
        dau = (m.group("dau") or "").strip()
        if dau == "cuối":
            return _ngay(goc, date(y, mo, cuoi), "cuoi_thang", suy_ra=True)
        if dau == "đầu":
            return _khoang(goc, date(y, mo, 1), date(y, mo, 7), "dau_thang", suy_ra=True)
        return _khoang(goc, date(y, mo, 1), date(y, mo, cuoi), "thang")

    # thu trong tuan
    m = re.fullmatch(_THU_RE + r"(?: (?P<q>tuần này|tuần sau|tuần tới|tuần trước|tuần rồi|tuần vừa rồi|tới|sau|này|trước|vừa rồi|vừa qua))?", c)
    if m:
        idx = 6 if m.group("cn") else THU[m.group("thu")]
        q = m.group("q")
        if q in ("tuần này", "tuần sau", "tuần tới", "tuần trước", "tuần rồi", "tuần vừa rồi"):
            off = 7 if q in ("tuần sau", "tuần tới") else 0 if q == "tuần này" else -7
            return _kiem_huong(_ngay(goc, _thu_hai(moc) + timedelta(days=off + idx), "thu_trong_tuan_chi_dinh"), moc, huong)
        diff = (idx - moc.weekday()) % 7
        if q in ("tới", "sau"):
            return _ngay(goc, moc + timedelta(days=diff if diff else 7), "thu_gan_nhat_sau", suy_ra=True)
        if q in ("trước", "vừa rồi", "vừa qua"):
            lui = (moc.weekday() - idx) % 7
            return _ngay(goc, moc - timedelta(days=lui if lui else 7), "thu_gan_nhat_truoc", suy_ra=True)
        if huong == "tuong_lai":
            if diff == 0:
                return _chua(goc, "trung thu cua ngay hop: khong ro hom nay hay tuan sau")
            return _ngay(goc, moc + timedelta(days=diff), "thu_gan_nhat_sau", suy_ra=True)
        if huong == "qua_khu":
            lui = (moc.weekday() - idx) % 7
            if lui == 0:
                return _chua(goc, "trung thu cua ngay hop: khong ro hom nay hay tuan truoc")
            return _ngay(goc, moc - timedelta(days=lui), "thu_gan_nhat_truoc", suy_ra=True)
        return _chua(goc, "thieu huong (tuong lai hay qua khu)")

    # ngay thang cu the
    m = re.fullmatch(r"(?:ngày )?(?P<d>\d{1,2}) ?(?:tháng |/)(?P<m>\d{1,2})(?: ?(?:năm |/)(?P<y>\d{4}))?", c)
    if m:
        d_, mo, y = int(m.group("d")), int(m.group("m")), m.group("y")
        if y:
            x = _ngay_hop_le(int(y), mo, d_)
            return _ngay(goc, x, "ngay_thang_nam") if x else _chua(goc, "ngay khong ton tai")
        if huong is None:
            return _chua(goc, "ngay thang khong co nam va thieu huong")
        x = _gan_nhat(moc, mo, d_, huong)
        return _ngay(goc, x, "ngay_thang_gan_nhat", suy_ra=True) if x else _chua(goc, "ngay khong ton tai")
    m = re.fullmatch(r"ngày (?P<d>\d{1,2})", c)
    if m:
        d_ = int(m.group("d"))
        if huong is None:
            return _chua(goc, "thieu huong")
        ung_vien = []
        for dm in (-1, 0, 1):
            mo = moc.month + dm
            y = moc.year + (mo - 1) // 12
            mo = (mo - 1) % 12 + 1
            x = _ngay_hop_le(y, mo, d_)
            if x:
                ung_vien.append(x)
        c2 = [x for x in ung_vien if (x >= moc if huong == "tuong_lai" else x <= moc)]
        if not c2:
            return _chua(goc, "ngay khong ton tai")
        return _ngay(goc, min(c2) if huong == "tuong_lai" else max(c2), "ngay_trong_thang_gan_nhat", suy_ra=True)

    return _chua(goc, "khong nhan dang duoc cum thoi gian")


_PHAT_HIEN = re.compile(
    r"(?:ngày hôm nay|hôm nay|ngày mai|ngày kia|ngày mốt|hôm qua|hôm kia|\d{1,3} (?:ngày|hôm) (?:nữa|tới|sau|trước)|"
    r"(?:đầu |cuối )?tuần (?:này|sau|tới|trước|rồi|vừa rồi)|(?:đầu |cuối )?tháng (?:này|sau|tới|trước|rồi)|"
    r"(?:thứ (?:hai|ba|tư|năm|sáu|bảy|[2-7])|chủ nhật)(?: (?:tuần này|tuần sau|tuần tới|tuần trước|tuần rồi|tuần vừa rồi|tới|sau|này|trước|vừa rồi))?|"
    r"(?:ngày )?\d{1,2} ?(?:tháng |/)\d{1,2}(?: ?(?:năm |/)\d{4})?|ngày \d{1,2}(?! ?(?:tháng|/)))"
)


def tim_cum(van_ban):
    """Tim cac cum thoi gian trong van ban (nen da qua so_doc_chu.chuan_hoa). Tra [(bat_dau, ket_thuc, cum)]."""
    van_ban = unicodedata.normalize("NFC", van_ban).lower()
    return [(m.start(), m.end(), m.group()) for m in _PHAT_HIEN.finditer(van_ban)]


def kiem_cheo_thu_ngay(thu, ngay, thang, nam):
    """Kiem tra cap (thu, ngay thang nam) co khop khong. thu: 'sáu', '6', 'chủ nhật'... Tra True/False/None."""
    x = _ngay_hop_le(nam, thang, ngay)
    if not x:
        return None
    thu = _chuan(thu)
    idx = 6 if thu == "chủ nhật" else THU.get(thu.replace("thứ ", ""))
    return None if idx is None else x.weekday() == idx


_HOM_NAY = re.compile(r"hôm nay (?:là )?(?:thứ (?P<thu>hai|ba|tư|năm|sáu|bảy|[2-7])|(?P<cn>chủ nhật))?,? ?(?:ngày )?(?P<d>\d{1,2}) tháng (?P<m>\d{1,2})(?: năm (?P<y>\d{4}))?")


def phat_hien_ngay_hien_tai(van_ban):
    """Tim cau noi ro ngay hien tai ('hom nay la thu sau ngay 9 thang 10'). Tra dict hoac None."""
    m = _HOM_NAY.search(unicodedata.normalize("NFC", van_ban).lower())
    if not m:
        return None
    return {"ngay": int(m.group("d")), "thang": int(m.group("m")),
            "nam": int(m.group("y")) if m.group("y") else None,
            "thu": "chủ nhật" if m.group("cn") else m.group("thu")}


def doi_chieu_moc(moc, van_ban):
    """So ngay hop (tu ten file) voi cau 'hom nay la ...' trong loi noi. Tra (khop, ghi_chu) hoac (None, '') neu khong co cau."""
    t = phat_hien_ngay_hien_tai(van_ban)
    if not t:
        return None, ""
    nam = t["nam"] or moc.year
    if (t["ngay"], t["thang"]) != (moc.day, moc.month) or nam != moc.year:
        return False, "loi noi ghi hom nay la %d/%d, ten file ghi %s" % (t["ngay"], t["thang"], moc.isoformat())
    if t["thu"] and kiem_cheo_thu_ngay(t["thu"], t["ngay"], t["thang"], nam) is False:
        return False, "thu va ngay trong loi noi khong khop lich"
    return True, ""
