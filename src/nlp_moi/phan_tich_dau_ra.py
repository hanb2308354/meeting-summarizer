# -*- coding: utf-8 -*-
"""Phan tich va chuan hoa dau ra LLM thanh ket_qua JSON (dung cho danh_gia.py).
 - tach_json: lay doi tuong JSON dau tien trong van ban (bo <think>, hang rao ```).
 - chuan_ket_qua: ep ve luoc do, bo stt khong hop le, tinh deadline_chuan_hoa bang bo tinh ngay xac dinh.
"""
import json
import re

from so_doc_chu import chuan_hoa
import tinh_ngay

TRANG_THAI = {"da_giao", "tu_nhan", "de_xuat", "chua_phan_cong"}


def tach_json(text):
    """Tra dict/list hoac None neu khong tach duoc."""
    if not text:
        return None
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, flags=re.S)
    if m:
        t = m.group(1).strip()
    bd = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    if bd < 0:
        return None
    dong = {"{": "}", "[": "]"}[t[bd]]
    sau, trong_chuoi, escape, stack = 0, False, False, []
    for i in range(bd, len(t)):
        c = t[i]
        if trong_chuoi:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                trong_chuoi = False
            continue
        if c == '"':
            trong_chuoi = True
        elif c in "{[":
            stack.append("}" if c == "{" else "]")
        elif c in "}]":
            if stack:
                stack.pop()
            if not stack:
                doan = t[bd:i + 1]
                for thu in (doan, re.sub(r",\s*([}\]])", r"\1", doan)):
                    try:
                        return json.loads(thu)
                    except json.JSONDecodeError:
                        pass
                return None
    return None


def _stt(v, hop_le):
    kq = []
    for x in (v if isinstance(v, list) else [v] if v is not None else []):
        try:
            s = int(x)
        except (TypeError, ValueError):
            continue
        if s in hop_le and s not in kq:
            kq.append(s)
    return kq


def _nguoi(v):
    if isinstance(v, str):
        v = [v] if v.strip() else []
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def chuan_ket_qua(obj, ten, hop_le, ngay_hop=None):
    """obj: dict tu LLM (co the sai luoc do). hop_le: tap stt hop le. Tra (ket_qua, thong_ke_loi)."""
    loi = {"khong_phai_dict": 0, "cau_bo_vi_khong_co_stt": 0, "cau_stt_khong_hop_le": 0,
           "viec_bo_vi_khong_co_stt": 0, "viec_stt_khong_hop_le": 0}
    kq = {"meeting": ten, "summary": {"cau": []}, "tasks": []}
    if not isinstance(obj, dict):
        loi["khong_phai_dict"] = 1
        return kq, loi
    for c in (obj.get("summary") or {}).get("cau") or []:
        if not isinstance(c, dict) or not str(c.get("text", "")).strip():
            continue
        goc = c.get("stt")
        stt = _stt(goc, hop_le)
        if not stt:
            loi["cau_bo_vi_khong_co_stt" if not goc else "cau_stt_khong_hop_le"] += 1
            continue
        if goc and len(stt) < len(goc if isinstance(goc, list) else [goc]):
            loi["cau_stt_khong_hop_le"] += 1
        kq["summary"]["cau"].append({"text": str(c["text"]).strip(), "stt": stt})
    for t in obj.get("tasks") or []:
        if not isinstance(t, dict) or not str(t.get("noi_dung", "")).strip():
            continue
        goc = t.get("stt")
        stt = _stt(goc, hop_le)
        if not stt:
            loi["viec_bo_vi_khong_co_stt" if not goc else "viec_stt_khong_hop_le"] += 1
            continue
        tt = str(t.get("trang_thai_giao_viec", "")).strip()
        dl_goc = str(t.get("deadline_goc") or "").strip()
        dl_chuan, tt_dl = None, "khong_co"
        if dl_goc:
            tt_dl = "tuong_doi_chua_giai"
            if ngay_hop:
                cum = tinh_ngay.tim_cum(chuan_hoa(dl_goc)[0])
                if cum:
                    r = tinh_ngay.giai(cum[0][2], ngay_hop, "tuong_lai")
                    if r.kieu == "ngay" and not r.can_nguoi_duyet:
                        dl_chuan, tt_dl = r.tu.isoformat(), "ro"
        kq["tasks"].append({
            "nguoi_thuc_hien": _nguoi(t.get("nguoi_thuc_hien")), "nguoi_giao": str(t.get("nguoi_giao") or "").strip(),
            "noi_dung": str(t["noi_dung"]).strip(), "deadline_goc": dl_goc, "deadline_chuan_hoa": dl_chuan,
            "trang_thai_deadline": tt_dl, "trang_thai_giao_viec": tt if tt in TRANG_THAI else "chua_phan_cong", "stt": stt})
    return kq, loi


def cuu_mang(text, khoa):
    """Khi JSON bi cat cut (het token): lay cac doi tuong day du trong mang `khoa`. Tra list (co the rong)."""
    if not text:
        return []
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r'"%s"\s*:\s*\[' % re.escape(khoa), t)
    if not m:
        return []
    dec, i, kq = json.JSONDecoder(), m.end(), []
    while i < len(t):
        while i < len(t) and t[i] in " \n\r\t,":
            i += 1
        if i >= len(t) or t[i] != "{":
            break
        try:
            obj, j = dec.raw_decode(t, i)
        except json.JSONDecodeError:
            break
        kq.append(obj)
        i = j
    return kq


def tach_hoac_cuu(text, khoa):
    """Tra (obj, da_cuu). Thu tach_json truoc; neu hong thi cuu mang `khoa`; obj None neu khong lay duoc gi."""
    obj = tach_json(text)
    if obj is not None:
        return obj, False
    mang = cuu_mang(text, khoa)
    if mang:
        goc = {"cau": {"summary": {"cau": mang}}}.get(khoa, {khoa: mang})
        return goc, True
    return None, False
