# -*- coding: utf-8 -*-
"""Baseline A (mot lan goi tren toan van) va B (chia cua so, tom tat roi gop) - P1.5, P1.6.
`sinh(messages, max_new_tokens) -> str` la ham sinh van ban cua mo hinh (truyen tu ben ngoai, de test duoc khong can GPU).
"""
import json
import time
from pathlib import Path

import m0_dau_vao as m0
import m2_luot_noi as m2
import prompts
from phan_tich_dau_ra import chuan_ket_qua, tach_json


def van_ban_tho(ch):
    return "\n".join("[%d] %s: %s" % (r["stt"], r["spk"], r["sach"]) for r in ch.cau)


def baseline_a(ch, sinh, max_new_tokens=1800, chat=False, kiem=False):
    t = time.perf_counter()
    ra = sinh((prompts.lenh_toan_van_chat if chat else prompts.lenh_toan_van)(van_ban_tho(ch)), max_new_tokens)
    hop_le = {r["stt"] for r in ch.cau}
    kq, loi = chuan_ket_qua(tach_json(ra), ch.ten, hop_le, ch.ngay_hop)
    if kiem:
        import kiem_chuoi as kc
        kq, tk = kc.loc_ket_qua(kq, {r["stt"]: r["sach"] for r in ch.cau}, ch.ngay_hop, nhan_speaker={r["spk"] for r in ch.cau})
        loi = dict(loi, cau_bo_sau_kiem=tk["cau_bo"], viec_bo_sau_kiem=tk["viec_bo"])
    return kq, {"cach": "A+" if (chat or kiem) else "A", "so_lan_goi": 1, "giay": round(time.perf_counter() - t, 1), "loi": loi,
                "json_hop_le": tach_json(ra) is not None}


def _giong_viec(a, b):
    ta, tb = set(a["noi_dung"].lower().split()), set(b["noi_dung"].lower().split())
    cung_nguoi = {x.lower() for x in a["nguoi_thuc_hien"]} == {x.lower() for x in b["nguoi_thuc_hien"]}
    return cung_nguoi and ta and tb and len(ta & tb) / len(ta | tb) >= 0.6


def baseline_b(ch, sinh, toi_da_tu=650, toi_da_cau_cuoi=25, max_new_tokens=1200):
    t = time.perf_counter()
    luot = m2.gop_luot(ch)
    cua_so = m2.chia_cua_so(luot, toi_da_tu=toi_da_tu)
    hop_le = {r["stt"] for r in ch.cau}
    cau, viec, loi_tong, json_loi, so_goi = [], [], {}, 0, 0
    for i, cs in enumerate(cua_so, 1):
        vb = "\n".join(l.dinh_dang() for l in cs["luot"])
        ra = sinh(prompts.lenh_cua_so(vb, i, len(cua_so)), max_new_tokens)
        so_goi += 1
        obj = tach_json(ra)
        json_loi += obj is None
        k, loi = chuan_ket_qua(obj, ch.ten, hop_le, ch.ngay_hop)
        for kk, vv in loi.items():
            loi_tong[kk] = loi_tong.get(kk, 0) + vv
        cau += k["summary"]["cau"]
        for v in k["tasks"]:
            if not any(_giong_viec(v, x) for x in viec):
                viec.append(v)
    if len(cau) > toi_da_cau_cuoi:
        ra = sinh(prompts.lenh_gop_tom_tat(cau, toi_da_cau_cuoi), max_new_tokens)
        so_goi += 1
        k, _ = chuan_ket_qua(tach_json(ra), ch.ten, hop_le, ch.ngay_hop)
        if k["summary"]["cau"]:
            cau = k["summary"]["cau"]
    kq = {"meeting": ch.ten, "summary": {"cau": cau}, "tasks": viec}
    return kq, {"cach": "B", "so_lan_goi": so_goi, "so_cua_so": len(cua_so), "giay": round(time.perf_counter() - t, 1),
                "loi": loi_tong, "cua_so_json_loi": json_loi}


def chay_thu_muc(thu_muc_du_lieu, ten_file, thu_muc_ra, sinh, cach="A", bo_qua_neu_co=True):
    """Chay cac file `ten_file`, ghi X.ket_qua.json va X.nhat_ky.json; bo qua file da co (chay lai duoc sau khi bi ngat)."""
    thu_muc_ra = Path(thu_muc_ra)
    thu_muc_ra.mkdir(parents=True, exist_ok=True)
    nhat_ky = []
    for ten in ten_file:
        goc = ten.replace(".json", "")
        f_kq = thu_muc_ra / (goc + ".ket_qua.json")
        if bo_qua_neu_co and f_kq.exists():
            continue
        ch = m0.doc_cuoc_hop(Path(thu_muc_du_lieu) / ten)
        kq, nk = (baseline_a(ch, sinh, chat=True, kiem=True) if cach == "A+" else baseline_a(ch, sinh) if cach == "A" else baseline_b(ch, sinh))
        f_kq.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
        (thu_muc_ra / (goc + ".nhat_ky.json")).write_text(json.dumps(nk, ensure_ascii=False, indent=1), encoding="utf-8")
        nhat_ky.append((ten, nk))
    return nhat_ky
