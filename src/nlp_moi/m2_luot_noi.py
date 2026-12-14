# -*- coding: utf-8 -*-
"""M2: gop cac khoi ASR thanh luot noi va chia cua so ngu canh (P2.2).

Du lieu ASR la cac khoi ~9 giay, khong phai cau: khoang 1/3 khoi bi cat giua cau; co khoi 1-3 tu voi nhan speaker nhieu.
Quy tac:
 - Cung nguoi noi, khoang lang <= khoang_lang -> gop. Neu khoi truoc chua ket thuc cau, cho phep khoang lang den khoang_lang_cat.
 - Khoi "phan hoi" (da, vang, uh, duoc, dung roi...) luon la luot rieng, KHONG gop: day la tin hieu xac nhan.
 - Khoi 1-3 tu khong ket thuc cau, khac nguoi noi, ngay sau khoi chua ket thuc cau: coi la phan noi tiep bi nhan nham,
   gop vao luot truoc va danh dau nhieu_speaker (stt goc van giu).
 - Khong bo khoi nao vi ngan; moi stt xuat hien dung mot lan trong cac luot.
"""
import re
from dataclasses import dataclass, field
from typing import List

KET_CAU = (".", "?", "!", "…")
PHAN_HOI = {"dạ", "vâng", "ừ", "ừm", "ờ", "ok", "oke", "okay", "được", "đúng", "rồi", "đúng rồi", "dạ vâng",
            "dạ đúng", "vâng ạ", "dạ rồi", "ừ được", "được rồi", "đồng ý", "dạ được", "vâng đúng rồi", "ờ được",
            "dạ em hiểu rồi", "em hiểu rồi", "hiểu rồi"}
_TOKEN = re.compile(r"\w+", re.UNICODE)


def _tu(s):
    return _TOKEN.findall(s.lower())


def la_phan_hoi(text):
    t = " ".join(_tu(text))
    return bool(t) and (t in PHAN_HOI or (len(t.split()) <= 3 and all(w in {"dạ", "vâng", "ừ", "ừm", "ờ", "ok", "được", "đúng", "rồi", "ạ", "nhé", "nha", "em", "hiểu"} for w in t.split())))


def ket_cau(text):
    return text.rstrip().endswith(KET_CAU)


@dataclass
class Luot:
    id: int
    spk: str
    start: float
    end: float
    cau: List = field(default_factory=list)     # [(stt, text)]
    la_phan_hoi: bool = False
    nhieu_speaker: bool = False
    xa_giao: int = 0

    @property
    def stt(self):
        return [s for s, _ in self.cau]

    @property
    def text(self):
        return " ".join(t for _, t in self.cau)

    @property
    def so_tu(self):
        return sum(len(t.split()) for _, t in self.cau)

    def dinh_dang(self):
        """'A: [12] noi dung [13] noi dung' - giu stt tung khoi de co the trich dan chinh xac."""
        return "%s: %s" % (self.spk, " ".join("[%d] %s" % (s, t) for s, t in self.cau))


def gop_luot(cuoc_hop, khoang_lang=2.0, khoang_lang_cat=6.0, toi_da_tu=220):
    luot: List[Luot] = []
    cur = None
    for r in cuoc_hop.cau:
        text = r["sach"].strip()
        ph = la_phan_hoi(text)
        so_tu_r = len(text.split())
        manh_vun = so_tu_r <= 3 and not ket_cau(text)
        gop = False
        nhieu = False
        if cur is not None and not cur.la_phan_hoi and not ph:
            gap = r["start"] - cur.end
            truoc_ket = ket_cau(cur.cau[-1][1])
            if r["spk"] == cur.spk:
                gioi_han = khoang_lang if truoc_ket else khoang_lang_cat
                gop = gap <= gioi_han
                if gop and cur.so_tu + so_tu_r > toi_da_tu:
                    # vuot nguong mem: cat o cho ket cau hoac co khoang lang; vuot nguong cung (2x): cat bat ke dau cau
                    if truoc_ket or gap > khoang_lang or cur.so_tu + so_tu_r > 2 * toi_da_tu:
                        gop = False
            elif manh_vun and not truoc_ket and gap <= khoang_lang:
                gop, nhieu = True, True
        if gop:
            cur.cau.append((r["stt"], text))
            cur.end = max(cur.end, r["end"])
            cur.xa_giao += 1 if r["xa_giao"] else 0
            cur.nhieu_speaker = cur.nhieu_speaker or nhieu
        else:
            cur = Luot(id=len(luot), spk=r["spk"], start=r["start"], end=r["end"], cau=[(r["stt"], text)],
                       la_phan_hoi=ph, xa_giao=1 if r["xa_giao"] else 0)
            luot.append(cur)
    return luot


def chia_cua_so(luot, toi_da_tu=650, chong_lan=2):
    """Chia danh sach luot thanh cac cua so ~toi_da_tu tu, chong lan `chong_lan` luot de giu ngu canh.
    Moi cua so: {'luot': [Luot], 'stt_min', 'stt_max', 'moi': so luot moi (khong tinh phan chong lan)}."""
    cua_so, i, n = [], 0, len(luot)
    while i < n:
        j, tu = i, 0
        while j < n and (j == i or tu + luot[j].so_tu <= toi_da_tu):
            tu += luot[j].so_tu
            j += 1
        bat_dau = max(0, i - chong_lan) if cua_so else 0
        phan = luot[bat_dau:j]
        stts = [s for l in phan for s in l.stt]
        cua_so.append({"luot": phan, "stt_min": min(stts), "stt_max": max(stts), "moi": j - i})
        i = j
    return cua_so
