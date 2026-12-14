# -*- coding: utf-8 -*-
"""Pipeline v1: the thong tin co bang chung -> tom tat co trich dan -> kiem chung (P2.6, P2.8, P3.1, P3.2, P4.1, P4.4).
`sinh(messages, max_new_tokens) -> str` truyen tu ben ngoai (de test duoc bang mo hinh gia).
Cac buoc: M0 doc va chuan hoa; M2 gop luot; chia cua so; trich the (IR) va trich viec rieng tung cua so;
M5 gop the trung va giu trang thai moi nhat; bu thieu cho luot quan trong chua duoc phu; viet tom tat tu the;
kiem chuoi va sua toi da `so_vong_sua` lan; bo cau/viec khong qua kiem.
"""
PHIEN_BAN = "p12"   # tang khi sua loi; notebook kiem tra de khong chay nham ma cu

import json
import re
import time
from pathlib import Path

import m0_dau_vao as m0
import m2_luot_noi as m2
import prompts
import prompts_pipeline as pp
import rut_gon_tom_tat
import viet_lai_tom_tat as vl
import kiem_chuoi as kc
import tinh_ngay
from so_doc_chu import tim_so
from phan_tich_dau_ra import tach_json, tach_hoac_cuu, chuan_ket_qua
from chay_baseline import _giong_viec

_TOKEN = re.compile(r"\w+", re.UNICODE)
THU_TU_LOAI = ["chu_de", "quyet_dinh", "ket_luan", "so_lieu", "y_chinh", "de_xuat", "y_kien", "van_de_mo", "lich_su_kien"]


def _jac(a, b):
    a, b = set(_TOKEN.findall(a.lower())), set(_TOKEN.findall(b.lower()))
    return len(a & b) / len(a | b) if (a or b) else 0.0


def chuan_the(obj, hop_le):
    """Tra (danh_sach_the, so_the_bo). The khong co stt hop le bi bo; loai/trang thai la bi dua ve gia tri an toan."""
    the, bo = [], 0
    for t in (obj.get("the") if isinstance(obj, dict) else None) or []:
        if not isinstance(t, dict) or not str(t.get("noi_dung", "")).strip():
            continue
        stt = []
        for x in t.get("stt") if isinstance(t.get("stt"), list) else [t.get("stt")]:
            try:
                s = int(x)
            except (TypeError, ValueError):
                continue
            if s in hop_le and s not in stt:
                stt.append(s)
        if not stt:
            bo += 1
            continue
        loai = str(t.get("loai", "")).strip()
        tt = str(t.get("trang_thai", "")).strip()
        the.append({"loai": loai if loai in pp.LOAI else "y_chinh",
                    "noi_dung": str(t["noi_dung"]).strip(),
                    "trang_thai": tt if tt in pp.TRANG_THAI else "chua_ket_luan",
                    "nguoi_noi": str(t.get("nguoi_noi") or "").strip(), "stt": sorted(stt)})
    return the, bo


def gop_the(cac_the, nguong=0.6):
    """M5: gop the cung loai co noi dung gan nhau; hop stt; lay trang thai cua the xuat hien muon nhat."""
    kq = []
    for t in cac_the:
        g = next((x for x in kq if x["loai"] == t["loai"] and _jac(x["noi_dung"], t["noi_dung"]) >= nguong), None)
        if g is None:
            kq.append(dict(t))
            continue
        moi_hon = max(t["stt"]) > max(g["stt"])
        if len(t["noi_dung"]) > len(g["noi_dung"]):
            g["noi_dung"] = t["noi_dung"]
        if moi_hon:
            g["trang_thai"] = t["trang_thai"]
        g["nguoi_noi"] = g["nguoi_noi"] or t["nguoi_noi"]
        g["stt"] = sorted(set(g["stt"]) | set(t["stt"]))
    return kq


def luot_chua_phu(luot, cac_the, viec=(), toi_da=12):
    """P4.4: luot chua co the nao tro toi va co tin hieu quan trong (so, cum thoi gian, tu nhan manh). Chi de goi hoi lai, khong de loc."""
    da_phu = {s for t in cac_the for s in t["stt"]} | {s for v in viec for s in v.get("stt", [])}
    DAU = ("quyết định", "thống nhất", "chốt", "phải", "cần", "từ ngày mai", "kết luận")
    ket = []
    for l in luot:
        if l.la_phan_hoi or da_phu & set(l.stt):
            continue
        t = l.text.lower()
        cum_co_nghia = [c for _, _, c in tinh_ngay.tim_cum(t) if c not in ("hôm nay", "ngày hôm nay")]
        if tim_so(l.text) or cum_co_nghia or any(d in t for d in DAU):
            ket.append(l)
    return ket[:toi_da]


def _goi(sinh, msgs, n, nhat_ky, khoa, nhan=""):
    """Goi model, tach JSON; neu bi cat cut thi cuu cac doi tuong day du; luu van ban tho de debug."""
    nhat_ky["so_lan_goi"] += 1
    ra = sinh(msgs, n)
    obj, da_cuu = tach_hoac_cuu(ra, khoa)
    nhat_ky.setdefault("tho", []).append({"loai": nhan or khoa, "ra": ra})
    if obj is None:
        nhat_ky["json_loi"] += 1
    elif da_cuu:
        nhat_ky["json_da_cuu"] = nhat_ky.get("json_da_cuu", 0) + 1
    return obj


def xac_minh_viec(viec, van_ban, sinh, nk, co=20):
    """Mot luot LLM loc viec: giu nhung muc la cong viec that. Neu JSON hong thi giu nguyen lo do (khong xac minh)."""
    nk["viec_truoc_xac_minh"] = len(viec)
    if not viec:
        return viec
    giu = []
    for i in range(0, len(viec), co):
        lo = viec[i:i + co]
        obj = _goi(sinh, pp.lenh_xac_minh(lo, van_ban), 300, nk, "giu", "xac_minh")
        idx = obj.get("giu") if isinstance(obj, dict) else None
        if not isinstance(idx, list):
            nk["xac_minh_hong"] = nk.get("xac_minh_hong", 0) + 1
            giu += lo
            continue
        ok = {int(x) for x in idx if str(x).lstrip("-").isdigit()}
        giu += [v for j, v in enumerate(lo, 1) if j in ok]
    nk["viec_sau_xac_minh"] = len(giu)
    return giu


def chon_chu_de_the(cac_the):
    """Chủ đề lấy từ thẻ loại chu_de xuất hiện sớm nhất; None nếu không có."""
    ds = [t for t in cac_the if t.get("loai") == "chu_de" and t.get("noi_dung")]
    return min(ds, key=lambda t: min(t["stt"]))["noi_dung"] if ds else None


def tom_tat_du_phong(cac_the):
    """Khi viet tom tat bang LLM that bai: moi the thanh mot cau (noi_dung da co nguoi noi va trang thai), giu stt."""
    cau = []
    for t in cac_the:
        if t["loai"] in ("so_lieu",):
            continue
        tien_to = ""
        if t["loai"] in ("de_xuat", "y_kien") and t["trang_thai"] != "da_thong_nhat":
            tien_to = "Ý kiến/đề xuất (chưa chốt): "
        cau.append({"text": tien_to + t["noi_dung"], "stt": t["stt"]})
    return cau


GIOI_HAN_KY_TU_TOAN_VAN = 10000      # toan_van gui CA bien ban trong mot lan goi. Do thuc te: hop_that_02_01 (15.4k ky tu) lam tran GPU T4 15GB, hop_17 (7.7k) chay on


def pipeline(ch, sinh, toi_da_tu=900, so_vong_sua=2, bu_thieu=True, cach_viec="cua_so", toi_da_cau=None, tom_tat_gon=True,
             toi_da_ky_tu_toan_van=GIOI_HAN_KY_TU_TOAN_VAN):
    """cach_viec: 'cua_so' = trich viec tung cua so roi xac minh (p5); 'toan_van' = mot lan goi tren toan van, khong xac minh (hybrid p6)."""
    t0 = time.perf_counter()
    nk = {"so_lan_goi": 0, "json_loi": 0, "the_bo_khong_stt": 0, "vong_sua": 0}
    hop_le = {r["stt"] for r in ch.cau}
    van_ban = {r["stt"]: r["sach"] for r in ch.cau}
    luot = m2.gop_luot(ch)
    cua_so = m2.chia_cua_so(luot, toi_da_tu=toi_da_tu)
    if cach_viec == "toan_van":
        n_ky_tu = sum(len(l.dinh_dang()) + 1 for l in luot)
        if n_ky_tu > toi_da_ky_tu_toan_van:                   # cuoc hop dai: trich viec theo cua so (moi lan goi bi chan tren)
            cach_viec = "cua_so"
            nk["toan_van_doi_sang_cua_so"] = n_ky_tu

    the, viec = [], []
    for i, cs in enumerate(cua_so, 1):
        vb = "\n".join(l.dinh_dang() for l in cs["luot"])
        t, bo = chuan_the(_goi(sinh, pp.lenh_the(vb, i, len(cua_so)), 2400, nk, "the", "the"), hop_le)
        the += t
        nk["the_bo_khong_stt"] += bo
        if cach_viec == "cua_so":
            k, _ = chuan_ket_qua(_goi(sinh, pp.lenh_viec(vb, i, len(cua_so)), 800, nk, "tasks", "viec"), ch.ten, hop_le, ch.ngay_hop)
            for v in k["tasks"]:
                if not any(_giong_viec(v, x) for x in viec):
                    viec.append(v)
    if cach_viec == "toan_van":
        toan = "\n".join(l.dinh_dang() for l in luot)
        k, _ = chuan_ket_qua(_goi(sinh, pp.lenh_viec(toan, 1, 1), 1600, nk, "tasks", "viec_toan_van"), ch.ten, hop_le, ch.ngay_hop)
        viec = list(k["tasks"])
        nk["viec_truoc_xac_minh"] = nk["viec_sau_xac_minh"] = len(viec)
        if not viec:                      # p11: toan van khong ra viec nao thi thu lai theo cua so (khong qua buoc xac minh, buoc nay hay loai het de xuat)
            nk["viec_toan_van_rong_thu_cua_so"] = True
            for i, cs in enumerate(cua_so, 1):
                vb = "\n".join(l.dinh_dang() for l in cs["luot"])
                k, _ = chuan_ket_qua(_goi(sinh, pp.lenh_viec(vb, i, len(cua_so)), 800, nk, "tasks", "viec_thu_lai"), ch.ten, hop_le, ch.ngay_hop)
                for v in k["tasks"]:
                    if not any(_giong_viec(v, x) for x in viec):
                        viec.append(v)
            nk["viec_sau_thu_lai"] = len(viec)
            nk["viec_sau_xac_minh"] = len(viec)
    else:
        viec = xac_minh_viec(viec, van_ban, sinh, nk)
    nk["viec_llm_tho"] = len(viec)
    viec_de_xuat = [v for v in viec if v.get("trang_thai_giao_viec") == "de_xuat"]
    viec = [v for v in viec if v.get("trang_thai_giao_viec") != "de_xuat"]
    the = gop_the(the)

    if bu_thieu:
        chua = luot_chua_phu(luot, the, viec)
        nk["luot_chua_phu_goi_lai"] = len(chua)
        if chua:
            t, bo = chuan_the(_goi(sinh, pp.lenh_bo_sung("\n".join(l.dinh_dang() for l in chua)), 700, nk, "the", "bo_sung"), hop_le)
            nk["the_bo_khong_stt"] += bo
            the = gop_the(the + t)

    the.sort(key=lambda t: (THU_TU_LOAI.index(t["loai"]) if t["loai"] in THU_TU_LOAI else 99, min(t["stt"])))
    gon = vl.viet_gon(sinh, the, van_ban, nhat_ky=nk) if (tom_tat_gon and the) else None
    cau = []
    if gon is not None:                 # p10: một đoạn văn gọn viết từ thẻ (thay cho viết-gộp-sửa nhiều lần gọi)
        cau = [{"text": c, "stt": gon["stt"]} for c in vl._cau_cua(gon["tom_tat"])]
        nk["tom_tat_cach"], nk["tom_tat_ly_do"] = gon["cach"], gon.get("ly_do", [])
    else:
        cau = []
        if the:
            k, _ = chuan_ket_qua(_goi(sinh, pp.lenh_viet(the), 1500, nk, "cau", "viet"), ch.ten, hop_le, ch.ngay_hop)
            cau = k["summary"]["cau"]
            if not cau:
                cau = tom_tat_du_phong(the)
                nk["tom_tat_du_phong"] = True

        cau, so_trung = rut_gon_tom_tat.khu_trung_cau(cau)          # mo hinh nho doi khi lap mot mau cau nhieu lan
        nk["cau_trung_bo"] = so_trung

        # rut gon: neu qua nhieu cau thi nho model gop lai (tom tat qua dai khong con la tom tat)
        if toi_da_cau and len(cau) > toi_da_cau:
            k, _ = chuan_ket_qua(_goi(sinh, prompts.lenh_gop_tom_tat(cau, toi_da_cau), 1000, nk, "cau", "gop"), ch.ten, hop_le, ch.ngay_hop)
            nk["cau_truoc_gop"] = len(cau)
            if k["summary"]["cau"]:
                cau = k["summary"]["cau"]

        # kiem chuoi va sua
        for vong in range(so_vong_sua):
            kt = kc.kiem_tom_tat({"summary": {"cau": cau}}, van_ban, ch.ngay_hop)
            loi = []
            for c, k in zip(cau, kt):
                if k["hop_le"]:
                    continue
                vd = []
                if k.get("so_sai"):
                    vd.append("số không có trong bằng chứng: " + ", ".join(k["so_sai"]))
                if k.get("ten_la"):
                    vd.append("tên không có trong bằng chứng: " + ", ".join(k["ten_la"]))
                if k.get("ngay_la"):
                    vd.append("cụm thời gian không có trong bằng chứng: " + ", ".join(k["ngay_la"]))
                if vd:
                    loi.append(dict(c, van_de="; ".join(vd)))
            if not loi:
                break
            nk["vong_sua"] += 1
            bc = "\n".join("[%d] %s" % (s, van_ban[s]) for c in loi for s in c["stt"] if s in van_ban)
            k, _ = chuan_ket_qua(_goi(sinh, pp.lenh_sua(loi, bc), 900, nk, "cau", "sua"), ch.ten, hop_le, ch.ngay_hop)
            da_sua = {tuple(c["stt"]) for c in loi}
            cau = [c for c in cau if tuple(c["stt"]) not in da_sua] + k["summary"]["cau"]

    chu_de = (gon or {}).get("chu_de") or chon_chu_de_the(the)
    if chu_de is None and cau:
        obj = _goi(sinh, pp.lenh_chu_de(cau[:12]), 120, nk, "chu_de", "chu_de")
        t = str(obj.get("chu_de") or "").strip() if isinstance(obj, dict) else ""
        if t and len(t.split()) <= 30:
            chu_de = t
    kq = {"meeting": ch.ten, "chu_de": chu_de, "summary": {"cau": cau}, "tasks": viec,
          "bang_so_lieu": [{"text": t["noi_dung"], "stt": t["stt"]} for t in the if t["loai"] == "so_lieu"],
          "the": the}
    moi, tk = kc.loc_ket_qua(kq, van_ban, ch.ngay_hop, nhan_speaker={r["spk"] for r in ch.cau}, giu_viec_sua=True)
    cau_gon = moi["summary"]["cau"]
    moi, sc = kc.loc_sao_chep(moi, van_ban)          # bo cau/viec chep nguyen van loi noi
    if gon is not None:                              # đoạn viết lại không bị lọc "chép nguyên văn" (từng bỏ nhầm câu quan trọng)
        moi["summary"] = dict(moi["summary"], cau=cau_gon)
        moi["tom_tat_gon"] = gon["tom_tat"]
        tu_nhan = vl.viec_tu_nhan(the, van_ban, {r["stt"]: r["spk"] for r in ch.cau}, ch.ngay_hop)
        moi["tasks"], sc["viec_khong_that_bo"] = vl.loc_viec_that(list(moi["tasks"]))
        moi["tasks"] = list(moi["tasks"]) + [v for v in tu_nhan if not any(set(v["stt"]) & set(x["stt"]) for x in moi["tasks"])]
        sc["cau_sao_chep_bo"] = 0
    nk.update(sc)
    moi["bang_so_lieu"] = kq["bang_so_lieu"]
    moi["the"] = the
    moi["viec_de_xuat"] = viec_de_xuat
    moi["chan_doan_viec"] = {                         # p11: de biet viec bi mat o buoc nao (server khong tra nhat_ky day du ve may)
        "viec_llm_tho": nk.get("viec_llm_tho"), "viec_de_xuat": len(viec_de_xuat), "viec_bo_sau_kiem": tk["viec_bo"],
        "viec_sua_sau_kiem": tk.get("viec_sua", 0), "thu_lai_cua_so": bool(nk.get("viec_toan_van_rong_thu_cua_so")),
        "viec_sau_xac_minh": nk.get("viec_sau_xac_minh"), "cach_viec": cach_viec,
        "tra_loi_tho": [t["ra"][:1200] for t in nk.get("tho", []) if str(t.get("loai", "")).startswith("viec")][:4]}
    moi["chu_de"] = chu_de
    nk.update({"cach": "P", "so_cua_so": len(cua_so), "so_the": len(the), "cau_bo_sau_kiem": tk["cau_bo"],
               "viec_bo_sau_kiem": tk["viec_bo"], "giay": round(time.perf_counter() - t0, 1)})
    return moi, nk


def chay_thu_muc(thu_muc_du_lieu, ten_file, thu_muc_ra, sinh, bo_qua_neu_co=True, **kw):
    thu_muc_ra = Path(thu_muc_ra)
    thu_muc_ra.mkdir(parents=True, exist_ok=True)
    nhat_ky = []
    for ten in ten_file:
        goc = ten.replace(".json", "")
        f = thu_muc_ra / (goc + ".ket_qua.json")
        if bo_qua_neu_co and f.exists():
            continue
        ch = m0.doc_cuoc_hop(Path(thu_muc_du_lieu) / ten)
        kq, nk = pipeline(ch, sinh, **kw)
        tho = nk.pop("tho", [])
        (thu_muc_ra / (goc + ".tho.json")).write_text(json.dumps(tho, ensure_ascii=False, indent=1), encoding="utf-8")
        f.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
        (thu_muc_ra / (goc + ".nhat_ky.json")).write_text(json.dumps(nk, ensure_ascii=False, indent=1), encoding="utf-8")
        nhat_ky.append((ten, nk))
    return nhat_ky
