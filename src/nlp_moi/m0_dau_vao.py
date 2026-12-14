# -*- coding: utf-8 -*-
"""M0: kiem tra va chuan hoa dau vao (P2.1).

doc_cuoc_hop(duong_dan) -> CuocHop. Loi (chan chay) -> ngoai le LoiDauVao.
Canh bao (van chay) nam trong CuocHop.canh_bao.
- Chuan hoa Unicode ve NFC.
- Lay ngay hop tu ten file.
- Doi nhan speaker ve A, B, C... (giu nguyen neu da la mot chu cai), luu anh xa nguoc.
Khong sua noi dung loi ASR; goc/sach/tach_tu giu nguyen (chi chuan hoa Unicode).
"""
import json
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

from tinh_ngay import ngay_tu_ten_file

TRUONG = {"stt": int, "speaker": str, "start": (int, float), "end": (int, float),
          "goc": str, "sach": str, "tach_tu": str, "xa_giao": bool}


class LoiDauVao(Exception):
    def __init__(self, loi):
        self.loi = loi
        super().__init__("; ".join(loi[:5]) + (" ..." if len(loi) > 5 else ""))


@dataclass
class CuocHop:
    ten: str
    ngay_hop: Optional[date]
    cau: list
    canh_bao: list = field(default_factory=list)
    anh_xa_speaker: dict = field(default_factory=dict)      # nhan goc -> nhan ngan
    anh_xa_nguoc: dict = field(default_factory=dict)        # nhan ngan -> nhan goc


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def anh_xa_speaker(nhan_theo_thu_tu):
    """Nhan da la mot chu cai thi giu nguyen; con lai doi sang A, B, C... theo thu tu xuat hien lan dau."""
    duy_nhat = list(dict.fromkeys(nhan_theo_thu_tu))
    if all(len(x) == 1 and x.isalpha() and x.isupper() for x in duy_nhat):
        return {x: x for x in duy_nhat}
    kq = {}
    for i, x in enumerate(duy_nhat):
        kq[x] = chr(ord("A") + i) if i < 26 else "S%d" % (i + 1)
    return kq


def chuan_hoa_cuoc_hop(du_lieu, ten=""):
    loi, canh_bao = [], []
    if not isinstance(du_lieu, list) or not du_lieu:
        raise LoiDauVao(["goc JSON phai la danh sach khong rong"])
    cau = []
    for i, x in enumerate(du_lieu):
        if not isinstance(x, dict):
            loi.append("dong %d khong phai object" % i)
            continue
        thieu = [k for k in TRUONG if k not in x]
        if thieu:
            loi.append("dong %d thieu truong: %s" % (i, ",".join(thieu)))
            continue
        sai = []
        for k, t in TRUONG.items():
            v = x[k]
            ok = isinstance(v, t) and not (t is int and isinstance(v, bool))
            if k in ("start", "end") and isinstance(v, bool):
                ok = False
            if not ok:
                sai.append(k)
        if sai:
            loi.append("dong %d sai kieu truong: %s" % (i, ",".join(sai)))
            continue
        cau.append(dict(x))
    if loi:
        raise LoiDauVao(loi)
    if [x["stt"] for x in cau] != list(range(len(cau))):
        loi.append("stt khong lien tuc tu 0")
    n_sai_gio = sum(1 for x in cau if x["start"] >= x["end"])
    if n_sai_gio:
        loi.append("%d dong co start >= end" % n_sai_gio)
    if loi:
        raise LoiDauVao(loi)

    n_nfc = 0
    for x in cau:
        for k in ("goc", "sach", "tach_tu"):
            m = _nfc(x[k])
            if m != x[k]:
                n_nfc += 1
                x[k] = m
    if n_nfc:
        canh_bao.append("%d truong khong o dang NFC, da chuan hoa" % n_nfc)
    ngay = ngay_tu_ten_file(ten) if ten else None
    if ten and ngay is None:
        canh_bao.append("ten file khong co ngay hop dang YYYY-MM-DD_ten.json; deadline tuong doi se de chua giai")
    if sum(1 for x in cau if not x["sach"].strip()):
        canh_bao.append("co dong sach rong")
    if sum(1 for a, b in zip(cau, cau[1:]) if b["start"] < a["start"]):
        canh_bao.append("start khong tang dan")

    ax = anh_xa_speaker([x["speaker"] for x in cau])
    for x in cau:
        x["spk"] = ax[x["speaker"]]
    return CuocHop(ten=ten, ngay_hop=ngay, cau=cau, canh_bao=canh_bao,
                   anh_xa_speaker=ax, anh_xa_nguoc={v: k for k, v in ax.items()})


def doc_cuoc_hop(duong_dan):
    p = Path(duong_dan)
    try:
        du_lieu = json.loads(p.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise LoiDauVao(["khong doc duoc UTF-8"])
    except json.JSONDecodeError as e:
        raise LoiDauVao(["JSON loi: %s" % e])
    return chuan_hoa_cuoc_hop(du_lieu, p.name)
