# -*- coding: utf-8 -*-
"""Nối NLP mới (src/nlp_moi) vào hệ thống thay cho NLP luật cũ (src/nlp). Chỉ thay bước 3 của chay_he_thong.py.

chay_nlp_moi(tep_sach) trả về đúng bộ ba như chay_nlp cũ: (ket_qua, tep_json, tep_md), ket_qua có các khóa mà giao diện đã dùng:
  summary (chuỗi), decisions [{text, start}], tasks [{task, owner, deadline, start}], next_meeting (luôn None, đã bỏ)
  và khóa mới: topic (chủ đề, chuỗi hoặc None).
Cấu hình: data/cau_hinh_may/nlp_moi.json, che_do = "da_chay_san" | "kaggle" | "may_chu" | "openrouter" | "tai_may" | "mo_phong".
Biến môi trường NLP_MOI_CHE_DO (nếu có) ghi đè che_do trong file, chỉ cho tiến trình đang chạy (giao diện dùng để chọn "chạy tại máy").
Không có cách chạy dự phòng âm thầm: lỗi thì báo lỗi. Ngoại lệ DUY NHẤT do người dùng bật: che_do = "may_chu" thì thử lần lượt
máy chủ Kaggle (khóa may_chu) -> máy chủ Colab (khóa may_chu_colab, chỉ khi có url) -> OpenRouter (chỉ khi du_phong_openrouter = true).
Mỗi lần chuyển đều in cảnh báo rõ trên màn hình; kết quả ghi nlp.may_chu = "Kaggle" | "Colab", hoặc nlp.che_do = "openrouter" nếu phải dùng OpenRouter.
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

THU_MUC_SRC = Path(__file__).resolve().parent
THU_MUC_GOC = THU_MUC_SRC.parent
TEP_CAU_HINH = THU_MUC_GOC / "data" / "cau_hinh_may" / "nlp_moi.json"
THU_MUC_DA_CHAY = THU_MUC_GOC / "data" / "ket_qua_nlp_moi"
THU_MUC_KET_QUA = THU_MUC_GOC / "outputs"
MAC_DINH = {"che_do": "da_chay_san", "cach_viec": "toan_van", "dung_lai_ket_qua": True, "toi_da_cau": 8, "ngay_hop": None, "du_phong_openrouter": False,
            "openrouter": {"api_key": "", "mo_hinh": [], "timeout_giay": 120},
            "kaggle": {"ten_dang_nhap": "", "dataset_ma": "nlp-moi-code", "ten_kernel": "nlp-moi-chay",
                       "cho_toi_da_phut": 60, "giay_giua_cac_lan_hoi": 20},
            "may_chu": {"url": "", "token": "", "cho_toi_da_phut": 40, "giay_giua_cac_lan_hoi": 5, "timeout_ket_noi_giay": 15},
            "may_chu_colab": {"url": "", "token": ""}}      # dự phòng thứ nhất sau Kaggle; url rỗng = không dùng; token rỗng = dùng chung token với Kaggle


class NlpMoiKhongSanSang(Exception):
    """NLP mới chưa chạy được (chưa cấu hình, không có mạng, Kaggle lỗi, chưa có kết quả chạy sẵn...)."""


def doc_cau_hinh(tep=None):
    cau_hinh = json.loads(json.dumps(MAC_DINH))
    tep = Path(tep) if tep else Path(os.environ.get("NLP_MOI_CAU_HINH") or TEP_CAU_HINH)      # biến môi trường: để test không đụng cấu hình thật của máy
    if tep.exists():
        try:
            rieng = json.loads(tep.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as loi:
            raise NlpMoiKhongSanSang("file cấu hình %s không đọc được: %s" % (tep.name, loi))
        for khoa, gia_tri in rieng.items():
            if isinstance(gia_tri, dict) and isinstance(cau_hinh.get(khoa), dict):
                cau_hinh[khoa].update(gia_tri)
            else:
                cau_hinh[khoa] = gia_tri
    che_do_ep = (os.environ.get("NLP_MOI_CHE_DO") or "").strip()
    if che_do_ep:                                    # giao diện / chay_tai_may.py chọn cách chạy cho lần này, không sửa file cấu hình
        cau_hinh["che_do"] = che_do_ep
    return cau_hinh


def _nap_nlp_moi():
    thu_muc = str(THU_MUC_SRC / "nlp_moi")
    if thu_muc not in sys.path:
        sys.path.append(thu_muc)           # cuối danh sách: không che tên module của phần khác
    import m0_dau_vao, chay_pipeline, kiem_chuoi  # noqa: F401
    return m0_dau_vao, chay_pipeline, kiem_chuoi


def _nap_anh_em(ten):
    """Nạp module cùng thư mục src (mo_phong_nlp, chay_kaggle) theo đường dẫn, không phụ thuộc sys.path."""
    spec = importlib.util.spec_from_file_location("kn_" + ten, THU_MUC_SRC / (ten + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["kn_" + ten] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- đổi định dạng
def _gio(ch):
    return {r["stt"]: float(r["start"]) for r in ch.cau}


def chon_chu_de(cac_the):
    ds = [t for t in cac_the if t.get("loai") == "chu_de" and t.get("noi_dung")]
    return min(ds, key=lambda t: min(t["stt"]))["noi_dung"] if ds else None


def _cau_dau_lam_chu_de(cau):
    """Kết quả chạy cũ chưa có chủ đề riêng: prompt viết tóm tắt yêu cầu câu đầu nêu chủ đề nên dùng tạm câu đó (nếu ngắn)."""
    return cau[0]["text"].strip() if cau and len(cau[0]["text"].split()) <= 30 else None


def dinh_dang_han(viec):
    goc = (viec.get("deadline_goc") or "").strip()
    chuan = viec.get("deadline_chuan_hoa")
    if chuan:
        try:
            ngay = date.fromisoformat(chuan).strftime("%d/%m/%Y")
            return "%s (%s)" % (goc, ngay) if goc else ngay
        except ValueError:
            pass
    return goc or None


_NHAN_MAY = re.compile(r"^(?:[A-Z]\d*|S\d+|SPEAKER[_ ]?\d+)$")
# Người nói TỰ NHẬN việc bằng đại từ ngôi thứ nhất ("mình sẽ gửi", "em nhận phần này", "để tôi làm")
_TU_CAM_KET = re.compile(r"\b(?:tôi|mình|em|tớ)\s+(?:sẽ|xin|nhận|đảm\s+nhận|phụ\s+trách|chịu\s+trách\s+nhiệm|cố\s+gắng)\b"
                         r"|\bđể\s+(?:tôi|mình|em|tớ)\b", re.I)


def ten_nguoi_noi(ch, nhan_ngan):
    """Tên hiển thị của người nói có nhãn ngắn A, B... (nhãn m0 đặt). Họp đã nhận ra tên thật (file chép lời ghi
    speaker = 'Mạnh') thì hiện tên thật; chưa có tên thì 'Người nói A'."""
    goc = ((getattr(ch, "anh_xa_nguoc", None) or {}).get(nhan_ngan) or nhan_ngan).strip()
    if _NHAN_MAY.match(goc):
        return "Người nói " + (goc if len(goc) == 1 else nhan_ngan)
    return goc


def gan_chu_nhan_ngoi_nhat(tasks, van_ban, nguoi_cua_stt, nhieu_nguoi):
    """Việc chưa có người phụ trách mà câu nguồn là lời TỰ CAM KẾT ("mình sẽ...", "để em...") thì người phụ trách chính là
    người nói câu đó. Chỉ làm khi đã tách được nhiều người nói (một người thì nhãn không có nghĩa)."""
    if not nhieu_nguoi:
        return 0
    dem = 0
    for v in tasks:
        if v.get("nguoi_thuc_hien") or not v.get("stt"):
            continue
        for s in sorted(v["stt"]):
            nguoi = nguoi_cua_stt.get(s)
            if nguoi and _TU_CAM_KET.search(van_ban.get(s, "")):
                v["nguoi_thuc_hien"] = [nguoi]
                if v.get("trang_thai_giao_viec") in ("de_xuat", "chua_phan_cong", None, ""):
                    v["trang_thai_giao_viec"] = "tu_nhan"
                dem += 1
                break
    return dem


def doi_dinh_dang(kq_moi, ch, che_do=""):
    """Kết quả của chay_pipeline.pipeline -> định dạng mà giao diện đang dùng (+ topic)."""
    _, chay_pipeline, kiem_chuoi = _nap_nlp_moi()
    bat_dau = _gio(ch)
    nhan = {r["spk"] for r in ch.cau}
    import rut_gon_tom_tat, viet_lai_tom_tat as vl, tinh_ngay            # có sẵn trong sys.path sau _nap_nlp_moi()
    van_ban = {r["stt"]: r["sach"] for r in ch.cau}
    nguoi_cua_stt = {r["stt"]: r["spk"] for r in ch.cau}
    the = kq_moi.get("the") or []
    kq_moi, sc = kiem_chuoi.loc_sao_chep(kq_moi, van_ban)                  # bỏ VIỆC chép nguyên văn lời nói (không áp cho đoạn tóm tắt viết lại)
    ngay_hop = ch.ngay_hop or tinh_ngay.ngay_tu_ten_file(kq_moi.get("meeting") or "")
    so_trung = 0

    if kq_moi.get("tom_tat_gon"):                       # kết quả p10: mô hình đã viết sẵn một đoạn gọn
        tom_tat = kq_moi["tom_tat_gon"].strip()
    else:                                               # kết quả chạy sẵn cũ: ghép lại từ thẻ bằng luật (không cần chạy lại mô hình)
        tom_tat, _ = vl.tom_tat_xac_dinh(the)
        if not tom_tat:
            cau = (kq_moi.get("summary") or {}).get("cau") or []
            cau, so_trung = rut_gon_tom_tat.khu_trung_cau(cau)
            tom_tat = " ".join(c["text"].strip() for c in cau if c.get("text")).strip()

    quyet_dinh = [{"text": thay_ngoi_thu_nhat(bo_dem_dau(t["noi_dung"]), (t.get("nguoi_noi") or nguoi_cua_stt.get(min(t["stt"])) or "") if len(nhan) > 1 else "", ten_nguoi_noi(ch, (t.get("nguoi_noi") or nguoi_cua_stt.get(min(t["stt"])) or "")) if len(nhan) > 1 else None),
                   "start": bat_dau.get(min(t["stt"]))} for t in vl.loc_quyet_dinh(the, van_ban)]   # p13: truyền bản ghi để bắt quyết định ngầm ("được rồi", "vâng")

    tasks, viec_khong_that = vl.loc_viec_that(list(kq_moi.get("tasks") or []))
    sc["viec_khong_that_bo"] = viec_khong_that
    if not any(v.get("nguon") == "viec_tu_nhan" for v in tasks):              # kết quả cũ chưa có việc tự nhận
        tasks += [v for v in vl.viec_tu_nhan(the, van_ban, nguoi_cua_stt, ngay_hop)
                  if not any(set(v["stt"]) & set(x.get("stt") or []) for x in tasks)]
    # p11: việc đề xuất mà bước trích việc đã tách riêng (trước đây bị ẩn), và việc rút từ thẻ khi mô hình bỏ sót
    viec_llm = len(tasks)
    de_xuat = [v for v in (kq_moi.get("viec_de_xuat") or []) if v.get("stt")]
    tasks += [v for v in de_xuat if not any(set(v["stt"]) & set(x.get("stt") or []) for x in tasks)]
    import viec_tu_the as vtt
    tu_the = vtt.viec_tu_the(the, tasks, ngay_hop, bo_dem=bo_dem_dau)
    tasks += tu_the
    tu_cau = vtt.viec_tu_cau(ch.cau, tasks, ngay_hop, nhan)           # quét thẳng câu "X sẽ ...", "đề xuất/cần ..." khi mô hình và thẻ bỏ sót
    tasks += tu_cau
    gan_chu_nhan_ngoi_nhat(tasks, van_ban, nguoi_cua_stt, len(nhan) > 1)
    mot_nguoi_noi = len(nhan) <= 1                   # chỉ có một nhãn người nói = chưa tách được người nói: nhãn "A" không có nghĩa
    viec = []
    for v in tasks:
        chua_chot = v.get("trang_thai_giao_viec") == "de_xuat"
        ten = ", ".join(dict.fromkeys(ten_nguoi_noi(ch, n) if n in nhan else n for n in (v.get("nguoi_thuc_hien") or [])
                                      if not (n in nhan and mot_nguoi_noi)))
        nd = bo_dem_dau(v["noi_dung"])
        viec.append({"task": ("[Đề xuất] " if chua_chot and not nd.lower().startswith("đề xuất") else "") + nd, "owner": ten or None, "deadline": dinh_dang_han(v),
                     "start": bat_dau.get(min(v["stt"])) if v.get("stt") else None})
    viec.sort(key=lambda x: (x["start"] is None, x["start"] or 0))

    return {"source": ch.ten, "topic": kq_moi.get("chu_de") or chon_chu_de(the), "summary": tom_tat,
            "decisions": quyet_dinh, "tasks": viec, "next_meeting": None,
            "nlp": {"ten": "nlp_moi", "che_do": che_do, "phien_ban": chay_pipeline.PHIEN_BAN,
                    "cau_trung_bo": so_trung, **sc, "canh_bao": list(ch.canh_bao), "viec_de_xuat": kq_moi.get("viec_de_xuat") or [],
                    "viec_tu_mo_hinh": viec_llm, "viec_tu_de_xuat": len(de_xuat), "viec_tu_the": len(tu_the), "viec_tu_cau": len(tu_cau),
                    "chan_doan_viec": kq_moi.get("chan_doan_viec")}}


_DEM_DAU = re.compile(r"^\s*(?:(?:dạ|vâng|ừ|ờ|à|ạ|thưa sếp|thưa giám đốc)\b[\s,.]*)+", re.I)


def bo_dem_dau(s):
    """Bỏ tiếng đệm đầu câu ('Dạ', 'Vâng', ...) ở quyết định/việc cho gọn, viết hoa chữ đầu. Chỉ đổi cách hiển thị, không đổi ý."""
    goc = s or ""
    m = _DEM_DAU.sub("", goc, count=1).strip()
    if not m or m == goc.strip():                    # không có tiếng đệm để bỏ (hoặc câu chỉ toàn tiếng đệm): giữ nguyên, không đụng chữ hoa/thường
        return goc
    return m[:1].upper() + m[1:]


_TOI = re.compile(r"\b(tôi|em|mình)\b", re.I)


def thay_ngoi_thu_nhat(s, nhan, ten=None):
    """Quyết định lấy từ thẻ còn đại từ ngôi thứ nhất ("Tôi phân tích hệ thống"): đổi thành tên người nói (hoặc "Người nói X")
    cho khớp cột người phụ trách và đoạn tóm tắt. Chỉ đổi khi có nhiều người nói (một nhãn duy nhất không có nghĩa) và biết nhãn."""
    if not nhan or not s:
        return s
    if ten and not ten.startswith("Người nói"):       # đã biết tên thật: viết nguyên tên, không đổi hoa/thường
        return _TOI.sub(lambda m: ten, s)
    return _TOI.sub(lambda m: ("Người nói " if m.start() == 0 else "người nói ") + nhan, s)


def tao_markdown(ket_qua):
    dong = ["# Tóm tắt cuộc họp", "", "Nguồn: %s" % ket_qua.get("source", ""), ""]
    che_do = (ket_qua.get("nlp") or {}).get("che_do")
    if che_do == "mo_phong":
        dong += ["> **Kết quả MÔ PHỎNG** (không phải mô hình thật), chỉ để thử đường ống.", ""]
    dong += ["## Chủ đề", "", ket_qua.get("topic") or "Chưa xác định được chủ đề.", "",
             "## Nội dung chính", "", ket_qua.get("summary") or "Chưa có nội dung.", "", "## Quyết định", ""]
    dong += ["- %s" % q["text"] for q in ket_qua.get("decisions", [])] or ["Chưa ghi nhận quyết định."]
    dong += ["", "## Phân công công việc", ""]
    if ket_qua.get("tasks"):
        dong += ["| Người phụ trách | Công việc | Hạn hoàn thành |", "|---|---|---|"]
        dong += ["| %s | %s | %s |" % (v.get("owner") or "Chưa xác định", v["task"], v.get("deadline") or "Chưa xác định")
                 for v in ket_qua["tasks"]]
    else:
        dong += ["Không có công việc được giao."]
    return "\n".join(dong) + "\n"


def _tuong_doi(p):
    """Giống chay_nlp cũ: đường dẫn tương đối so với thư mục gốc dự án (nếu nằm trong đó)."""
    try:
        return Path(p).relative_to(THU_MUC_GOC)
    except ValueError:
        return Path(p)


# ---------------------------------------------------------------- các cách chạy
def _chay_mo_phong(ch, cau_hinh, bao):
    _, chay_pipeline, _ = _nap_nlp_moi()
    mo_hinh = _nap_anh_em("mo_phong_nlp").MoHinhMoPhong()
    bao("NLP mới: chế độ MÔ PHỎNG (không dùng mô hình thật).")
    kq, _ = chay_pipeline.pipeline(ch, mo_hinh, cach_viec=cau_hinh.get("cach_viec", "toan_van"), toi_da_cau=cau_hinh.get("toi_da_cau"))
    return kq


def _chay_openrouter(ch, cau_hinh, bao):
    """Chạy pipeline NGAY TẠI MÁY, mỗi lần gọi mô hình đi qua OpenRouter (mô hình miễn phí). Xem src/chay_openrouter.py."""
    _, chay_pipeline, _ = _nap_nlp_moi()
    orr = _nap_anh_em("chay_openrouter")
    try:
        khoa, url, oc = orr.doc_cau_hinh_openrouter(cau_hinh)
        mo_hinh = orr.MoHinhOpenRouter(khoa, url, oc.get("mo_hinh"), timeout=float(oc.get("timeout_giay", 120)), bao=bao)
        bao("NLP mới: chạy bằng OpenRouter (mô hình miễn phí; phần văn bản được gửi lên Internet).")
        kq, nk = chay_pipeline.pipeline(ch, mo_hinh, cach_viec=cau_hinh.get("cach_viec", "toan_van"), toi_da_cau=cau_hinh.get("toi_da_cau"))
    except orr.LoiOpenRouter as loi:
        raise NlpMoiKhongSanSang("OpenRouter: %s" % loi)
    bao("OpenRouter: xong, %d lần gọi mô hình (%d yêu cầu HTTP), mô hình %s." % (nk.get("so_lan_goi", mo_hinh.so_lan_goi), mo_hinh.so_yeu_cau, mo_hinh.ten_mo_hinh))
    return kq


def _chay_tai_may(ch, cau_hinh, bao):
    """Chạy pipeline và mô hình NGAY TẠI MÁY (Ollama), không gửi gì ra ngoài. Xem src/chay_tai_may.py."""
    _, chay_pipeline, _ = _nap_nlp_moi()
    tm = _nap_anh_em("chay_tai_may")
    cach = cau_hinh.get("cach_viec", "toan_van")
    try:
        tm.kiem_tra_san_sang(cau_hinh)
        mo_hinh = tm.MoHinhTaiMay(cau_hinh, bao=bao)
        bao("NLP mới: chạy trên máy này bằng %s." % mo_hinh.ten_mo_hinh)
        try:
            kq, _ = chay_pipeline.pipeline(ch, mo_hinh, cach_viec=cach, toi_da_cau=cau_hinh.get("toi_da_cau"))
        except tm.QuaDai as loi:
            if cach == "cua_so":
                raise
            bao("⚠ Cuộc họp dài (%s): làm lại theo cửa sổ." % loi)
            kq, _ = chay_pipeline.pipeline(ch, mo_hinh, cach_viec="cua_so", toi_da_cau=cau_hinh.get("toi_da_cau"))
    except tm.LoiTaiMay as loi:
        raise NlpMoiKhongSanSang("mô hình trên máy: %s" % loi)
    return kq


def _chay_da_chay_san(ten_goc):
    tep = THU_MUC_DA_CHAY / (ten_goc + ".ket_qua.json")
    if not tep.exists():
        raise NlpMoiKhongSanSang("chưa có kết quả chạy sẵn: %s" % tep)
    return json.loads(tep.read_text(encoding="utf-8"))


def _chay_kaggle(du_lieu, ten_cho_nlp, cau_hinh, bao):
    kg = _nap_anh_em("chay_kaggle")
    try:
        return kg.chay(du_lieu, ten_cho_nlp, cau_hinh, bao=bao)["ket_qua"]
    except kg.LoiKaggle as loi:
        raise NlpMoiKhongSanSang("Kaggle: %s" % loi)


def cac_may_chu(cau_hinh):
    """Danh sách (tên, cấu hình con) các máy chủ NLP theo thứ tự thử: Kaggle (khóa may_chu), rồi Colab (khóa may_chu_colab, chỉ khi có url).
    Cấu hình con có khóa may_chu trỏ tới đúng máy đó, nên chay_may_chu.chay / kiem_tra_san_sang dùng được nguyên như cũ."""
    ds = [("Kaggle", cau_hinh)]
    colab = cau_hinh.get("may_chu_colab") or {}
    if (colab.get("url") or "").strip():
        may = dict(cau_hinh.get("may_chu") or {})
        may.update({k: v for k, v in colab.items() if v not in (None, "")})      # token rỗng thì giữ token của Kaggle
        may["khong_dung_bien_moi_truong"] = True
        con = dict(cau_hinh)
        con["may_chu"] = may
        ds.append(("Colab", con))
    return ds


def _chay_may_chu(du_lieu, ten_cho_nlp, cau_hinh, bao):
    """Thử lần lượt Kaggle -> Colab. Mỗi máy kiểm tra NHANH trước (vài giây) rồi mới gửi việc; máy chết giữa chừng thì sang máy kế tiếp.
    Trả (kết quả, tên máy đã chạy). Hết máy thì ném NlpMoiKhongSanSang (nơi gọi sẽ chuyển sang OpenRouter nếu người dùng đã bật)."""
    mc = _nap_anh_em("chay_may_chu")
    ds = cac_may_chu(cau_hinh)
    loi_tung_may = []
    for i, (ten, con) in enumerate(ds):
        try:
            mc.kiem_tra_san_sang(con)
            return mc.chay(du_lieu, ten_cho_nlp, con, bao=bao)["ket_qua"], ten
        except mc.LoiMayChu as loi:
            loi_tung_may.append("Máy chủ %s: %s" % (ten, loi))
            if i + 1 < len(ds):
                bao("⚠ Máy chủ %s không dùng được (%s). Thử tiếp máy chủ %s..." % (ten, loi, ds[i + 1][0]))
    raise NlpMoiKhongSanSang("; ".join(loi_tung_may))


def chay_nlp_moi(tep_sach, bao=print, cau_hinh=None, thu_muc_ra=None):
    """Bước 3 mới. tep_sach: file JSON đã tiền xử lý (data/processed/...)."""
    tep_sach = Path(tep_sach)
    cau_hinh = cau_hinh or doc_cau_hinh()
    thu_muc_ra = Path(thu_muc_ra) if thu_muc_ra else THU_MUC_KET_QUA
    m0, _, _ = _nap_nlp_moi()
    try:
        du_lieu = json.loads(tep_sach.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as loi:
        raise NlpMoiKhongSanSang("không đọc được %s: %s" % (tep_sach.name, loi))
    ngay = (cau_hinh.get("ngay_hop") or "").strip()
    ten_nlp = "%s_%s.json" % (ngay, tep_sach.stem) if ngay else tep_sach.name     # ngày họp = mốc tính hạn tương đối
    try:
        ch = m0.chuan_hoa_cuoc_hop(du_lieu, ten_nlp)
    except m0.LoiDauVao as loi:
        raise NlpMoiKhongSanSang("bản ghi không đúng hợp đồng đầu vào của NLP mới: %s" % loi)
    if ch.ngay_hop is None:
        bao("Lưu ý: chưa biết ngày họp nên hạn tương đối (như 'thứ Sáu', 'ngày mai') được giữ nguyên chữ, không đổi thành ngày.")

    che_do = cau_hinh.get("che_do", "kaggle")
    may_dung = None                                  # tên máy chủ đã thật sự chạy (Kaggle/Colab), chỉ có khi che_do = may_chu
    # Kết quả MÔ PHỎNG ghi ra tên riêng (.mo_phong) để không bao giờ đè lên kết quả thật của cùng cuộc họp
    ten_ra = tep_sach.stem + (".mo_phong" if che_do == "mo_phong" else "")
    tep_json = thu_muc_ra / (ten_ra + ".json")
    tep_md = thu_muc_ra / (ten_ra + ".md")
    _, chay_pipeline, _ = _nap_nlp_moi()
    mo_hinh_may = ("|tai_may|%s" % (cau_hinh.get("tai_may") or {}).get("mo_hinh")) if che_do == "tai_may" else ""
    dau = hashlib.sha1(tep_sach.read_bytes() + ("|%s|%s|%s|%s" % (cau_hinh.get("cach_viec"), cau_hinh.get("toi_da_cau"), ngay, chay_pipeline.PHIEN_BAN) + "|noi_v3" + mo_hinh_may).encode("utf-8")).hexdigest()
    if che_do != "mo_phong" and cau_hinh.get("dung_lai_ket_qua", True) and tep_json.exists() and tep_md.exists():
        try:                                # bản ghi không đổi thì dùng lại, khỏi chạy lại NLP (trên Kaggle mất nhiều phút)
            cu = json.loads(tep_json.read_text(encoding="utf-8"))
            cu_do = (cu.get("nlp") or {}).get("che_do")
            # kết quả do OpenRouter dự phòng tạo ra thì chỉ dùng lại khi đang chủ động chạy che_do = "openrouter"; còn lại thử lại Kaggle để lấy bản tốt hơn
            if (os.environ.get("TOM_TAT_CHAY_LAI_THAT") != "1" and (cu.get("nlp") or {}).get("bam") == dau and cu_do != "mo_phong"
                    and not (cu_do == "openrouter" and che_do != "openrouter")):
                bao("NLP mới: bản ghi không đổi, dùng lại kết quả đã chạy trước đó.")
                return cu, _tuong_doi(tep_json), _tuong_doi(tep_md)
        except (OSError, json.JSONDecodeError, KeyError):
            pass
    if che_do == "mo_phong":
        kq_moi = _chay_mo_phong(ch, cau_hinh, bao)
    elif che_do == "da_chay_san":
        kq_moi = _chay_da_chay_san(tep_sach.stem)
    elif che_do in ("kaggle", "may_chu"):
        try:
            if che_do == "kaggle":
                kq_moi = _chay_kaggle(du_lieu, ten_nlp, cau_hinh, bao)
            else:
                kq_moi, may_dung = _chay_may_chu(du_lieu, ten_nlp, cau_hinh, bao)
        except NlpMoiKhongSanSang as loi:
            if not cau_hinh.get("du_phong_openrouter"):
                raise
            bao("⚠ %s" % loi)
            bao("⚠ CHUYỂN SANG OPENROUTER (dự phòng): kết quả lần này do mô hình miễn phí trên OpenRouter tạo, không phải Qwen3 trên Kaggle/Colab.")
            kq_moi = _chay_openrouter(ch, cau_hinh, bao)
            che_do = "openrouter"
    elif che_do == "openrouter":
        kq_moi = _chay_openrouter(ch, cau_hinh, bao)
    elif che_do == "tai_may":
        kq_moi = _chay_tai_may(ch, cau_hinh, bao)
    else:
        raise NlpMoiKhongSanSang("che_do không hợp lệ: %r (tai_may, may_chu, kaggle, openrouter, da_chay_san hoặc mo_phong)" % che_do)

    ket_qua = doi_dinh_dang(kq_moi, ch, che_do)
    ket_qua["nlp"]["bam"] = dau
    if may_dung:
        ket_qua["nlp"]["may_chu"] = may_dung
    thu_muc_ra.mkdir(parents=True, exist_ok=True)
    tep_json.write_text(json.dumps(ket_qua, ensure_ascii=False, indent=2), encoding="utf-8")
    tep_md.write_text(tao_markdown(ket_qua), encoding="utf-8")
    return ket_qua, _tuong_doi(tep_json), _tuong_doi(tep_md)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Dùng: python src/ket_noi_nlp_moi.py data/processed/<tên>.json")
        sys.exit(1)
    kq, tep_json, tep_md = chay_nlp_moi(sys.argv[1])
    print("Chủ đề:", kq.get("topic") or "(chưa xác định)")
    print("Nội dung chính:", kq["summary"])
    print("Việc cần làm:", len(kq["tasks"]))
    print("Đã lưu:", tep_json, tep_md)