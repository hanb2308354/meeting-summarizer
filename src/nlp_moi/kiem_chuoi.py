# -*- coding: utf-8 -*-
"""Kiem chuoi (P4.1): doi chieu so, ngay, ten rieng trong dau ra voi van ban cua cac stt duoc trich dan.
Chay bang code, khong dung LLM. Chi bat duoc so/ngay/ten bi bia hoac sai; KHONG bat duoc loi dao nghia hay y kien thanh su that.
"""
import re
import unicodedata

from so_doc_chu import chuan_hoa
import tinh_ngay

CHUNG = {"nhóm", "tất cả", "mọi người", "cả nhóm", "toàn bộ", "chưa rõ", "tổ", "bộ phận", "phòng"}
_TOKEN = re.compile(r"[\w]+", re.UNICODE)
_SO = re.compile(r"\d[\d.,]*\d|\d")


def _nfc(s):
    return unicodedata.normalize("NFC", s or "")


_DON_VI_LON = {"triệu": 10 ** 6, "nghìn": 10 ** 3, "ngàn": 10 ** 3, "tỷ": 10 ** 9, "tỉ": 10 ** 9}
_SO_DON_VI = re.compile(r"(\d+(?:[.,]\d+)?)\s*(triệu|nghìn|ngàn|tỷ|tỉ)\b")


def _mo_rong_don_vi(text):
    """'2 triệu' -> '2000000', '3,5 triệu' -> '3500000' (de khop voi 'hai triệu' da duoc chuan hoa thanh 2000000)."""
    def thay(m):
        v = float(m.group(1).replace(",", "."))
        return str(int(round(v * _DON_VI_LON[m.group(2)])))
    return _SO_DON_VI.sub(thay, text)


def so_trong(text):
    """Tap chu so (bo dau cham, phay) trong van ban sau khi chuan hoa so doc bang chu."""
    t = _mo_rong_don_vi(chuan_hoa(_nfc(text))[0])
    return {m.replace(".", "").replace(",", "") for m in _SO.findall(t)}


def ten_rieng(text):
    """Tu viet hoa giua cau (khong tinh tu dau cau/dau muc) trong cau tom tat."""
    kq = set()
    ds = list(_TOKEN.finditer(_nfc(text)))
    for i, m in enumerate(ds):
        w = m.group()
        if not (w[0].isupper() and not w.isdigit()):
            continue
        truoc = _nfc(text)[:m.start()].rstrip()
        if i == 0 or truoc == "" or truoc[-1] in ".:;!?-–(\"“'":
            continue
        kq.add(w.lower())
    return kq


def bang_chung(van_ban, stt):
    return " ".join(van_ban.get(s, "") for s in stt)


_NGAY_THANG = re.compile(r"\b(\d{1,2})\s*/\s*(\d{1,2})\b")


def _ngay_thang_chu(s):
    """'30/4' -> '30 tháng 4': bản ghi ASR đọc 'ba mươi tháng tư' (đã chuẩn hóa thành '30 tháng 4') nhưng mô hình viết '30/4'; hai cách viết là một ngày."""
    return _NGAY_THANG.sub(r"\1 tháng \2", s)


def kiem_cau(text, stt, van_ban, ngay_hop=None):
    """Tra dict: so_sai, ten_la, ngay_la, hop_le."""
    bc = bang_chung(van_ban, stt)
    bc_tu = {w.lower() for w in _TOKEN.findall(_nfc(bc))}
    so_sai = sorted(so_trong(text) - so_trong(bc))
    ten_la = sorted(t for t in ten_rieng(text) if t not in bc_tu)
    ngay_la = []
    bc_chuan = _ngay_thang_chu(chuan_hoa(_nfc(bc).lower())[0])
    for _, _, cum in tinh_ngay.tim_cum(chuan_hoa(_nfc(text).lower())[0]):
        if _ngay_thang_chu(cum) not in bc_chuan:
            ngay_la.append(cum)
    return {"so_sai": so_sai, "ten_la": ten_la, "ngay_la": sorted(set(ngay_la)),
            "hop_le": not (so_sai or ten_la or ngay_la)}


def kiem_tom_tat(ket_qua, van_ban, ngay_hop=None):
    """Tra danh sach ket qua kiem theo thu tu cau. Cau khong co stt coi la khong hop le."""
    kq = []
    for c in (ket_qua.get("summary") or {}).get("cau", []):
        if not c.get("stt"):
            kq.append({"so_sai": [], "ten_la": [], "ngay_la": [], "hop_le": False, "khong_stt": True})
        else:
            kq.append(kiem_cau(c.get("text", ""), c["stt"], van_ban, ngay_hop))
    return kq


def kiem_viec(viec, van_ban, nhan_speaker=()):
    """Kiem mot cong viec: nguoi thuc hien va cum han chot phai co trong bang chung; noi dung phai co tu chung voi bang chung."""
    bc = bang_chung(van_ban, viec.get("stt") or [])
    bc_l = _nfc(bc).lower()
    bc_tu = {w.lower() for w in _TOKEN.findall(bc_l)}
    nguoi_la = []
    for n in viec.get("nguoi_thuc_hien") or []:
        n_l = _nfc(n).lower().strip()
        if not n_l or n_l in CHUNG or n.strip() in nhan_speaker or n.strip().upper() in nhan_speaker:
            continue
        if not all(w in bc_tu for w in _TOKEN.findall(n_l)):
            nguoi_la.append(n)
    dl = _nfc(viec.get("deadline_goc") or "").lower().strip()
    han_la = bool(dl) and dl not in bc_l and chuan_hoa(dl)[0] not in chuan_hoa(bc_l)[0]
    tu_viec = {w for w in _TOKEN.findall(_nfc(viec.get("noi_dung", "")).lower()) if len(w) > 1}
    chung = len(tu_viec & bc_tu) / len(tu_viec) if tu_viec else 0.0
    khong_can_cu = chung < 0.2
    return {"nguoi_la": nguoi_la, "han_la": han_la, "noi_dung_it_trung": khong_can_cu,
            "hop_le": not (nguoi_la or han_la or khong_can_cu)}


def loc_ket_qua(ket_qua, van_ban, ngay_hop=None, nhan_speaker=(), giu_viec_sua=False):
    """Bo cac cau khong qua kiem chuoi va cac viec khong co can cu. Tra (ket_qua_moi, thong_ke).
    giu_viec_sua=True: viec chi sai NGUOI hoac HAN (noi dung van co can cu) thi KHONG bo ca viec: xoa phan sai
    (nguoi -> chua phan cong, han -> khong co) va danh dau can_duyet. Mac dinh False = hanh vi cu."""
    kt = kiem_tom_tat(ket_qua, van_ban, ngay_hop)
    cau = [c for c, k in zip((ket_qua.get("summary") or {}).get("cau", []), kt) if k["hop_le"]]
    viec_tot, viec_bo, viec_sua = [], 0, 0
    for v in ket_qua.get("tasks", []):
        k = kiem_viec(v, van_ban, nhan_speaker)
        if k["hop_le"]:
            viec_tot.append(v)
        elif giu_viec_sua and not k["noi_dung_it_trung"]:
            v = dict(v)
            if k["nguoi_la"]:
                v["nguoi_thuc_hien"] = [n for n in (v.get("nguoi_thuc_hien") or []) if n not in k["nguoi_la"]]
                if not v["nguoi_thuc_hien"]:
                    v["trang_thai_giao_viec"] = "chua_phan_cong"
            if k["han_la"]:
                v.update(deadline_goc="", deadline_chuan_hoa=None, trang_thai_deadline="khong_co")
            v["can_duyet"] = True
            viec_tot.append(v)
            viec_sua += 1
        else:
            viec_bo += 1
    moi = dict(ket_qua)
    moi["summary"] = dict(ket_qua.get("summary") or {}, cau=cau)
    moi["tasks"] = viec_tot
    return moi, {"cau_bo": len(kt) - len(cau), "viec_bo": viec_bo, "viec_sua": viec_sua}


def la_sao_chep(text, stt, van_ban, so_tu_toi_thieu=18, nguong=0.9):
    """Câu hoặc việc dài mà gần như toàn bộ từ đều lấy nguyên từ các dòng được trích dẫn: chép lại lời nói, không phải tóm tắt."""
    tu = [w for w in _TOKEN.findall(_nfc(text).lower())]
    if len(tu) < so_tu_toi_thieu:
        return False
    bc = {w for w in _TOKEN.findall(_nfc(bang_chung(van_ban, stt)).lower())}
    return sum(1 for w in tu if w in bc) / len(tu) >= nguong


_TU_DAP = {"dạ", "vâng", "ừ", "ờ", "thưa", "xin"}


def la_loi_dap(noi_dung):
    """Công việc là một hành động viết lại ngắn gọn; nếu mở đầu bằng từ đáp/thưa gửi (dạ, vâng, thưa...) thì là câu nói chép lại."""
    tu = _TOKEN.findall(_nfc(noi_dung).lower())
    return bool(tu) and tu[0] in _TU_DAP


def loc_sao_chep(ket_qua, van_ban, **kw):
    """Bỏ câu tóm tắt và việc chép nguyên văn lời nói (hoặc việc mở đầu bằng từ đáp như "dạ vâng"). Trả (ket_qua_moi, thống kê)."""
    cau = (ket_qua.get("summary") or {}).get("cau", [])
    cau_tot = [c for c in cau if not la_sao_chep(c.get("text", ""), c.get("stt") or [], van_ban, **kw)]
    viec_tot = [v for v in ket_qua.get("tasks", []) if not la_sao_chep(v.get("noi_dung", ""), v.get("stt") or [], van_ban, **kw)
                and not la_loi_dap(v.get("noi_dung", ""))]
    moi = dict(ket_qua)
    moi["summary"] = dict(ket_qua.get("summary") or {}, cau=cau_tot)
    moi["tasks"] = viec_tot
    return moi, {"cau_sao_chep_bo": len(cau) - len(cau_tot), "viec_sao_chep_bo": len(ket_qua.get("tasks", [])) - len(viec_tot)}
