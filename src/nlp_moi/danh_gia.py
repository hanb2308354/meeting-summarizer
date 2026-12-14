# -*- coding: utf-8 -*-
"""Bo danh gia tu dong (P1.2): so khop dau ra he thong voi nhan (key_points, tasks).

Dau ra he thong (JSON mot cuoc hop):
{
 "meeting": "2026-09-01_hop_11.json",
 "summary": {"cau": [{"text": "...", "stt": [5, 8]}, ...]},
 "tasks": [{"nguoi_thuc_hien": ["Lộc"], "noi_dung": "...", "deadline_goc": "...",
            "deadline_chuan_hoa": null, "trang_thai_giao_viec": "da_giao", "stt": [58, 60]}]
}
Cac chi so o day la xap xi co the kiem tra bang may; chung KHONG thay the danh gia nguoi.
 - Do phu theo stt: key point duoc xem la "phu" neu co cau tom tat trich dan it nhat mot stt cua key point.
 - So lieu: moi so trong key point so_lieu co trong van ban tom tat (sau chuan hoa so doc bang chu).
 - Trung thuc co ban: so trong cau tom tat co trong van ban cua cac stt duoc trich dan; cau khong co stt.
 - Cong viec: ghep 1-1 theo (nguoi thuc hien, trung stt, tu trung noi dung); P/R/F1, dung nguoi, dung han.
"""
import json
import re
import unicodedata
from pathlib import Path

try:
    from so_doc_chu import chuan_hoa
except ImportError:  # chay doc lap
    def chuan_hoa(s):
        return s, []

_HON = {"bạn", "anh", "chị", "em", "cô", "thầy", "ông", "bà", "đồng chí"}
_TOKEN = re.compile(r"\w+", re.UNICODE)


def _nfc(s):
    return unicodedata.normalize("NFC", s or "").lower()


def _tu(s):
    return set(_TOKEN.findall(_nfc(s)))


def _jac(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if (a or b) else 0.0


def _ten(x):
    t = _nfc(x).strip()
    for h in sorted(_HON, key=len, reverse=True):
        if t.startswith(h + " "):
            t = t[len(h) + 1:]
    return t


def _nguoi(task):
    v = task.get("nguoi_thuc_hien") or []
    if isinstance(v, str):
        v = [v]
    return {_ten(x) for x in v if x}


def _so(text):
    """Cac nhom chu so trong van ban sau khi chuan hoa so doc bang chu, bo dau cham ngan cach hang nghin."""
    t = chuan_hoa(text)[0]
    return {m.replace(".", "").replace(",", "") for m in re.findall(r"\d[\d.,]*\d|\d", t)}


def doc_van_ban(duong_dan):
    rows = json.loads(Path(duong_dan).read_text(encoding="utf-8"))
    return {x["stt"]: x["sach"] for x in rows}


def danh_gia_tom_tat(nhan, ket_qua, van_ban):
    cau = (ket_qua.get("summary") or {}).get("cau") or []
    stt_tt = set()
    for c in cau:
        stt_tt |= set(c.get("stt") or [])
    text_tt = " ".join(c.get("text", "") for c in cau)
    bang = ket_qua.get("bang_so_lieu") or []
    for b in bang:
        stt_tt |= set(b.get("stt") or [])
    so_tt = _so(text_tt + " " + " ".join(b.get("text", "") for b in bang))
    kps = nhan.get("key_points", [])
    bb = [k for k in kps if k.get("bat_buoc")]
    phu = [k for k in bb if set(k["stt"]) & stt_tt]
    # do phu CHAT: cau phai trich dan tap trung (it nhat 30% stt cua cau thuoc key point). Chong viec trich dan rong de "phu" tat ca.
    cau_chat = [set(c.get("stt") or []) for c in cau] + [set(b.get("stt") or []) for b in bang]
    def phu_chat(k):
        K = set(k["stt"])
        return any(S and len(S & K) >= 1 and len(S & K) / len(S) >= 0.3 for S in cau_chat)
    phu_c = [k for k in bb if phu_chat(k)]
    rong = [len(S) for S in cau_chat if S]
    sl = [k for k in bb if k["loai"] == "so_lieu"]
    sl_dung = [k for k in sl if _so(k["noi_dung"]) <= so_tt]
    # trung thuc co ban
    khong_stt = sum(1 for c in cau if not c.get("stt"))
    ngoai = 0
    so_sai = 0
    for c in cau:
        stt = c.get("stt") or []
        if any(s not in van_ban for s in stt):
            ngoai += 1
        bc = " ".join(van_ban.get(s, "") for s in stt)
        if _so(c.get("text", "")) - _so(bc):
            so_sai += 1
    tu_tt = len(text_tt.split())
    tu_goc = sum(len(v.split()) for v in van_ban.values()) or 1
    return {
        "bat_buoc": len(bb), "phu_theo_stt": len(phu),
        "do_phu_bat_buoc": len(phu) / len(bb) if bb else None,
        "do_phu_chat": len(phu_c) / len(bb) if bb else None,
        "chieu_rong_trich_dan_tb": sum(rong) / len(rong) if rong else None,
        "so_lieu_bat_buoc": len(sl), "so_lieu_giu_dung": len(sl_dung),
        "so_lieu_recall": len(sl_dung) / len(sl) if sl else None,
        "cau": len(cau), "cau_khong_stt": khong_stt, "cau_stt_ngoai_pham_vi": ngoai,
        "cau_co_so_khong_co_trong_bang_chung": so_sai,
        "ti_le_cau_so_sai": so_sai / len(cau) if cau else None,
        "ti_le_nen": tu_tt / tu_goc,
    }


def _diem_ghep(g, p):
    sg, sp = set(g.get("stt") or []), set(p.get("stt") or [])
    ng, np_ = _nguoi(g), _nguoi(p)
    ten_khop = bool(ng & np_) or (not ng and not np_)
    ten_lech = bool(ng) and bool(np_) and not (ng & np_)
    if ten_lech:
        return 0.0
    j_stt = _jac(sg, sp) if (sg and sp) else 0.0
    j_txt = _jac(_tu(g.get("noi_dung", "")), _tu(p.get("noi_dung", "")))
    if not (sg & sp) and j_txt < 0.4:
        return 0.0
    return 2 * j_stt + j_txt + (0.5 if ten_khop and ng else 0.0)


def ghep_cong_viec(gold, pred):
    cap = sorted(((_diem_ghep(g, p), i, j) for i, g in enumerate(gold) for j, p in enumerate(pred)), reverse=True)
    dg, dp, kq = set(), set(), []
    for diem, i, j in cap:
        if diem <= 0 or i in dg or j in dp:
            continue
        dg.add(i); dp.add(j); kq.append((i, j))
    return kq


def danh_gia_cong_viec(nhan, ket_qua, van_ban):
    gold = nhan.get("tasks", [])
    pred = ket_qua.get("tasks", [])
    ghep = ghep_cong_viec(gold, pred)
    khop_g = {i for i, _ in ghep}
    khop_p = {j for _, j in ghep}
    quan_trong = [i for i, g in enumerate(gold) if g.get("quan_trong", True)]
    tp_qt = [i for i in quan_trong if i in khop_g]
    dung_nguoi = dung_han = 0
    for i, j in ghep:
        g, p = gold[i], pred[j]
        if _nguoi(g) == _nguoi(p):
            dung_nguoi += 1
        if (g.get("trang_thai_deadline") == p.get("trang_thai_deadline") or
                (not g.get("deadline_goc") and not p.get("deadline_goc"))) and \
                (g.get("deadline_chuan_hoa") or None) == (p.get("deadline_chuan_hoa") or None):
            dung_han += 1
    # bay: viec du doan trung stt voi "khong_phai_viec" ma khong ghep duoc voi viec that
    bay = set()
    for j, p in enumerate(pred):
        if j in khop_p:
            continue
        sp = set(p.get("stt") or [])
        if any(sp & set(k["stt"]) for k in nhan.get("khong_phai_viec", [])):
            bay.add(j)
    khong_stt = sum(1 for p in pred if not p.get("stt"))
    ngoai = sum(1 for p in pred if any(s not in van_ban for s in (p.get("stt") or [])))
    co_viec_chinh = bool(nhan.get("co_giao_viec"))
    return {
        "gold": len(gold), "gold_quan_trong": len(quan_trong), "pred": len(pred), "ghep": len(ghep),
        "precision": len(khop_p) / len(pred) if pred else (1.0 if not gold else 0.0),
        "recall_tat_ca": len(khop_g) / len(gold) if gold else None,
        "recall_quan_trong": len(tp_qt) / len(quan_trong) if quan_trong else None,
        "dung_nguoi": dung_nguoi / len(ghep) if ghep else None,
        "dung_han": dung_han / len(ghep) if ghep else None,
        "du_doan_khong_stt": khong_stt, "du_doan_stt_ngoai_pham_vi": ngoai,
        "du_doan_trung_bay": len(bay),
        "du_doan_thua_o_hop_khong_giao_viec": (len(pred) - len(khop_p)) if not co_viec_chinh else 0,
    }


def f1(p, r):
    return 2 * p * r / (p + r) if (p + r) else 0.0


def danh_gia_mot(nhan, ket_qua, van_ban):
    tt = danh_gia_tom_tat(nhan, ket_qua, van_ban)
    cv = danh_gia_cong_viec(nhan, ket_qua, van_ban)
    r = cv["recall_quan_trong"]
    cv["f1_quan_trong"] = f1(cv["precision"], r) if r is not None else None
    return {"meeting": nhan.get("meeting"), "tom_tat": tt, "cong_viec": cv}


def trung_binh(kq):
    """Trung binh vi mo cho cac chi so ti le (bo qua None). kq: danh sach ket qua danh_gia_mot."""
    def tb(nhom, khoa):
        v = [k[nhom][khoa] for k in kq if k[nhom].get(khoa) is not None]
        return sum(v) / len(v) if v else None
    return {
        "so_cuoc_hop": len(kq),
        "do_phu_bat_buoc": tb("tom_tat", "do_phu_bat_buoc"),
        "do_phu_chat": tb("tom_tat", "do_phu_chat"),
        "chieu_rong_trich_dan_tb": tb("tom_tat", "chieu_rong_trich_dan_tb"),
        "so_lieu_recall": tb("tom_tat", "so_lieu_recall"),
        "ti_le_cau_so_sai": tb("tom_tat", "ti_le_cau_so_sai"),
        "ti_le_nen": tb("tom_tat", "ti_le_nen"),
        "cv_precision": tb("cong_viec", "precision"),
        "cv_recall_quan_trong": tb("cong_viec", "recall_quan_trong"),
        "cv_f1_quan_trong": tb("cong_viec", "f1_quan_trong"),
        "cv_dung_nguoi": tb("cong_viec", "dung_nguoi"),
        "cv_dung_han": tb("cong_viec", "dung_han"),
    }


def danh_gia_thu_muc(thu_muc_nhan, thu_muc_ket_qua, thu_muc_du_lieu):
    """Danh gia moi cap (X.nhan.json, X.ket_qua.json). Tra (danh_sach_ket_qua, trung_binh)."""
    kq = []
    for p in sorted(Path(thu_muc_nhan).glob("*.nhan.json")):
        nhan = json.loads(p.read_text(encoding="utf-8"))
        ten = nhan["meeting"].replace(".json", "")
        f_kq = Path(thu_muc_ket_qua) / (ten + ".ket_qua.json")
        if not f_kq.exists():
            continue
        van_ban = doc_van_ban(Path(thu_muc_du_lieu) / nhan["meeting"])
        kq.append(danh_gia_mot(nhan, json.loads(f_kq.read_text(encoding="utf-8")), van_ban))
    return kq, trung_binh(kq)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 4:
        print("Dung: python danh_gia.py THU_MUC_NHAN THU_MUC_KET_QUA THU_MUC_DU_LIEU")
        sys.exit(1)
    kq, tb = danh_gia_thu_muc(*sys.argv[1:4])
    print(json.dumps({"trung_binh": tb, "tung_cuoc_hop": kq}, ensure_ascii=False, indent=1))
