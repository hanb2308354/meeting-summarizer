# -*- coding: utf-8 -*-
"""
Giao diện hệ thống tóm tắt cuộc họp: tải file ghi âm -> bản tóm tắt, quyết định, việc cần làm, lịch họp sau,
cùng lời thoại có tên người nói. Chạy trên máy, không cần mạng (mô hình và phông chữ đã để sẵn trên máy).

    pip install -r requirements_giao_dien.txt
    streamlit run src/giao_dien.py

Giao diện chỉ gọi src/chay_he_thong.chay(), nên kết quả giống hệt chạy bằng dòng lệnh.
File bản chép lời (.json) có sẵn trong data/transcripts/ chạy ngay (bỏ bước nghe, vài giây):
dùng cho cuộc họp dài đã chạy trước, còn đoạn ngắn thì chạy trực tiếp trước mặt người xem.
"""
import html
import json
import re
import sys
import time
from pathlib import Path

import streamlit as st

THU_MUC_SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(THU_MUC_SRC))
import chay_he_thong as he_thong  # noqa: E402

THU_MUC_GOC = he_thong.THU_MUC_GOC
THU_MUC_AM_THANH = THU_MUC_GOC / "data" / "audio"
THU_MUC_CHEP_LOI = THU_MUC_GOC / "data" / "transcripts"
# Tên người nói và biên bản người dùng sửa tay, mỗi cuộc họp một file (giữ lại khi mở lại trang)
THU_MUC_BAN_SUA = THU_MUC_GOC / "data" / "tam" / "ban_sua"
# Hội thoại người dùng đã sửa chữ (bản gốc trong data/transcripts/ giữ nguyên, khôi phục được)
THU_MUC_HOI_THOAI_SUA = THU_MUC_GOC / "data" / "tam" / "hoi_thoai_sua"
SO_LUOT_CO_NUT_NGHE = 120   # lời thoại dài hơn thì không gắn nút nghe từng đoạn (trang chạy lại chậm)
DUOI_AM_THANH = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".webm"}
# Màu từng người nói: 8 màu dễ phân biệt, chữ màu đều đọc rõ trên nền trắng (độ tương phản >= 4,5:1)
MAU_NGUOI = ["#2459C7", "#C2410C", "#15803D", "#A21CAF", "#0E7490", "#A16207", "#BE123C", "#57534E"]
# Ước tính thời gian chạy (lần độ dài file), đo trên laptop 2 nhân của nhóm khi máy không chạy việc khác
HE_SO_NGHE = 2.9   # 01/11, 3 họp thật 5-20 phút: 2,5 / 3,2 / 2,9
HE_SO_TACH = 2.3   # 01/11, máy tự đoán số người trên họp 14-20 phút: 2,26 / 2,27
HE_SO_TACH_BIET_SO_NGUOI = 0.9
# Các giai đoạn xử lý hiện cho người dùng (theo đúng thứ tự hệ thống chạy)
GIAI_DOAN = {
    "chuan_bi": "Khởi động hệ thống",
    "nghe": "Chuyển giọng nói thành văn bản",
    "tach": "Nhận diện người nói",
    "lam_sach": "Chuẩn hoá văn bản",
    "tom_tat": "Tạo bản tóm tắt",
}
# Dòng báo của src/chay_he_thong.py -> giai đoạn tương ứng (None: bỏ qua, không hiện)
DONG_BAO_SANG_GIAI_DOAN = [
    ("Đang tải mô hình", "chuan_bi"),
    ("Bước 1/3: tách lại", "tach"),
    ("Bước 1/3", "nghe"),
    ("Bước 2/3", "lam_sach"),
    ("Bước 3/3", "tom_tat"),
]
NGUON = ["Tải lên tệp ghi âm", "Cuộc họp đã xử lý"]

CSS = """
<style>
:root { --muc: #3B2C85; --muc-nhat: #ECEAF6; --chu: #1F1D2B; --phu: #615E73; --vien: #E3E1EC; }
.block-container { padding-top: 2.2rem; max-width: 1180px; }
h1, h2, h3 { letter-spacing: -0.015em; }
.so-gio { font-variant-numeric: tabular-nums; }

/* Trang trống */
.trong h1 { font-size: 2.6rem; line-height: 1.1; margin: 0 0 .6rem; }
.trong .dan { font-size: 1.1rem; color: var(--phu); max-width: 58ch; margin: 0 0 2rem; line-height: 1.6; }
.cac-buoc { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0;
  border-top: 2px solid var(--muc); max-width: 900px; }
.cac-buoc > div { padding: 1rem 1.4rem 0 0; }
.cac-buoc b { display: block; font-size: 2rem; color: var(--muc); font-weight: 600; line-height: 1; margin-bottom: .5rem; }
.cac-buoc span { color: var(--phu); line-height: 1.55; }
.ghi-chu { color: var(--phu); font-size: .9rem; padding-top: 2.4rem; }

/* Đầu trang kết quả */
.dau h1 { font-size: 2.1rem; margin: 0; padding: 0; line-height: 1.15; word-break: break-word; }
.thong-so { display: flex; flex-wrap: wrap; gap: .4rem 1.6rem; margin: .5rem 0 1.4rem; color: var(--phu); }
.thong-so strong { color: var(--chu); font-weight: 600; }

/* Dải người nói: ai nói lúc nào trong cuộc họp */
.dai { position: relative; height: 34px; background: #F2F1F7; border-radius: 4px; overflow: hidden; }
.dai i { position: absolute; top: 0; bottom: 0; min-width: 2px; }
.truc { display: flex; justify-content: space-between; color: var(--phu); font-size: .8rem; margin-top: .3rem; }
.chu-giai { display: flex; flex-wrap: wrap; gap: .5rem 1.4rem; margin: .9rem 0 .2rem; font-size: .92rem; }
.chu-giai span { display: inline-flex; align-items: center; gap: .45rem; }
.chu-giai i { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
.chu-giai em { font-style: normal; color: var(--phu); }
.nhan-dai { font-weight: 600; margin: .4rem 0 .5rem; }
.chu-giai { margin-bottom: 1.4rem !important; }
.nhan-dai small { color: var(--phu); font-weight: 400; margin-left: .4rem; font-size: .88rem; }

/* Các giai đoạn xử lý */
.cac-giai-doan { list-style: none; padding: 0; margin: .2rem 0 .8rem; }
.cac-giai-doan li { display: flex; align-items: center; gap: .7rem; padding: .3rem 0; color: var(--phu); }
.cac-giai-doan li b { width: 1.5rem; height: 1.5rem; border-radius: 50%; display: inline-flex; align-items: center;
  justify-content: center; font-size: .78rem; font-weight: 600; border: 1.5px solid var(--vien); flex: none; }
.cac-giai-doan li.dang { color: var(--chu); font-weight: 600; }
.cac-giai-doan li.dang b { border-color: var(--muc); color: var(--muc); }
.cac-giai-doan li.xong b { background: var(--muc); border-color: var(--muc); color: #fff; }
.cac-giai-doan li.xong { color: var(--chu); }
.ly-do { color: var(--phu); font-size: .82rem; line-height: 1.5; margin: -.4rem 0 .9rem; }

/* Bản tóm tắt */
.tom-tat { font-size: 1.06rem; line-height: 1.7; max-width: 68ch; margin: 0 0 1.6rem; }
.muc { font-size: 1.05rem; font-weight: 600; margin: 1.6rem 0 .6rem; color: var(--chu); }
.muc:first-child { margin-top: 0; }
.muc small { color: var(--phu); font-weight: 400; margin-left: .4rem; }
.goi-y { color: var(--phu); font-size: .85rem; margin: -.3rem 0 .4rem; }
.viec { border-top: 1px solid var(--vien); padding: .75rem 0; display: grid; grid-template-columns: 3.4rem 1fr; gap: .2rem .8rem; }
.viec:last-child { border-bottom: 1px solid var(--vien); }
.viec .luc { color: var(--muc); font-size: .85rem; padding-top: .15rem; }
.viec .ten { font-weight: 500; line-height: 1.45; }
.viec .phu { grid-column: 2; display: flex; flex-wrap: wrap; gap: .3rem .5rem; font-size: .85rem; }
.the { background: var(--muc-nhat); color: var(--muc); padding: .1rem .55rem; border-radius: 999px; }
.the.chua-ro { background: transparent; color: var(--phu); border: 1px dashed var(--vien); }
.quyet { padding-left: 1rem; border-left: 3px solid var(--muc); margin: 0 0 .7rem; line-height: 1.55; }
.quyet .luc { color: var(--muc); font-size: .85rem; margin-right: .5rem; }
.hop-sau { background: var(--muc-nhat); border-radius: 6px; padding: .9rem 1.1rem; line-height: 1.7; }
.hop-sau span { color: var(--phu); display: inline-block; width: 5.5rem; }
.rong { color: var(--phu); font-size: .95rem; }

/* Lời thoại */
.luot { display: grid; grid-template-columns: 3.6rem 1fr; gap: .9rem; padding: .55rem 0; }
.luot .luc { color: var(--phu); font-size: .85rem; text-align: right; padding-top: .2rem; }
.luot .noi { border-left: 3px solid; padding-left: .85rem; max-width: 76ch; line-height: 1.6; }
.luot .ai { font-weight: 600; font-size: .9rem; display: block; margin-bottom: .1rem; }
.luot mark { background: #FDE68A; color: inherit; padding: 0 .1em; border-radius: 2px; }

/* Thanh bên */
section[data-testid="stSidebar"] .ten-ung-dung { font-size: 1.35rem; font-weight: 700; color: var(--muc); margin: 0; }
section[data-testid="stSidebar"] .mo-ta { color: var(--phu); font-size: .88rem; margin: .2rem 0 1.2rem; line-height: 1.5; }
section[data-testid="stSidebar"] .buoc { font-weight: 600; margin: 1.1rem 0 .3rem; }
section[data-testid="stSidebar"] .ly-do { font-size: .82rem; margin: -.4rem 0 1rem; }
section[data-testid="stSidebar"] .uoc-tinh { color: var(--phu); font-size: .88rem; margin: .4rem 0 .8rem; line-height: 1.5; }

/* Ô tải file: đổi chữ mặc định tiếng Anh sang tiếng Việt */
[data-testid="stFileUploaderDropzone"] button p { font-size: 0; }
[data-testid="stFileUploaderDropzone"] button p::after { content: "Chọn tệp"; font-size: .9rem; }
[data-testid="stFileUploaderDropzoneInstructions"] span { font-size: 0; }
[data-testid="stFileUploaderDropzoneInstructions"] span::after { content: "Hoặc kéo thả tệp vào đây, tối đa 1 GB"; font-size: .8rem; line-height: 1.4; }

/* Trình phát âm thanh dính trên đầu khi cuộn, để bấm mốc thời gian là nghe ngay */
div[data-testid="stElementContainer"]:has([data-testid="stAudio"]) {
  position: sticky; top: 3.4rem; z-index: 20; background: #FCFCFD; padding: .4rem 0; }
.st-key-sua_bien_ban_mo, .st-key-khoi_phuc { margin-top: .2rem; }
[class*="st-key-nghe_"] button { color: var(--muc); padding: 0 .2rem; min-height: 1.6rem;
  font-variant-numeric: tabular-nums; }
[class*="st-key-nghe_"] button p { font-size: .85rem; }
.viec-don { padding: .1rem 0 .2rem; }
[class*="st-key-nv_"] button { color: var(--phu); padding: 0; min-height: 1.4rem; margin: -.2rem 0 .5rem; }
[class*="st-key-nv_"] button p { font-size: .8rem; }
[class*="st-key-nv_"] button:hover { color: var(--muc); }
.viec-don .ten { font-weight: 500; line-height: 1.45; display: block; margin-bottom: .3rem; }
.viec-don .phu { display: flex; flex-wrap: wrap; gap: .3rem .5rem; font-size: .85rem; }
.quyet-don { padding-left: 1rem; border-left: 3px solid var(--muc); line-height: 1.55; margin: .15rem 0 .6rem; }
.da-sua { color: var(--phu); font-size: .88rem; }
.da-sua strong { color: var(--chu); }
.luc-tinh { color: var(--phu); font-size: .85rem; display: inline-block; padding-top: .45rem; }
[class*="st-key-sua_luot_"] button { color: var(--phu); padding: 0 .2rem; min-height: 1.6rem; }
[class*="st-key-sua_luot_"] button:hover { color: var(--muc); }

@media (max-width: 720px) {
  .block-container { padding-top: 3.2rem; }
  .cac-buoc { grid-template-columns: 1fr; }
  .trong h1 { font-size: 2rem; }
  .luot, .viec { grid-template-columns: 3rem 1fr; gap: .6rem; }
}
</style>
"""


def gio(giay):
    giay = int(giay or 0)
    return f"{giay // 3600}:{giay // 60 % 60:02d}:{giay % 60:02d}" if giay >= 3600 else f"{giay // 60:02d}:{giay % 60:02d}"


def phut_doc_du(giay):
    """Độ dài đầy đủ: '8 phút 42 giây'."""
    giay = int(giay or 0)
    if giay < 60:
        return f"{giay} giây"
    return (f"{giay // 3600} giờ " if giay >= 3600 else "") + f"{giay // 60 % 60} phút" + \
        (f" {giay % 60} giây" if giay % 60 else "")


def phut_doc(giay):
    """Thời lượng dạng dễ đọc: '45 giây', '12 phút', '1 giờ 05 phút'."""
    giay = int(giay or 0)
    if giay < 60:
        return f"{giay} giây"
    if giay < 3600:
        return f"{round(giay / 60)} phút"
    return f"{giay // 3600} giờ {giay // 60 % 60:02d} phút"


def chu(c):
    """Lời của một câu: file chép lời mới ghi 'text', file đã qua tiền xử lý ghi 'sach' / 'goc'."""
    return str(c.get("text") or c.get("sach") or c.get("goc") or "").strip()


def nhan_hien_thi(cac_cau):
    """Nhãn A, B, C theo thứ tự lên tiếng (file cũ ghi SPEAKER_00... cũng hiện thành A, B)."""
    bang = {}
    for c in cac_cau:
        n = str(c.get("speaker", "A"))
        if n not in bang:
            bang[n] = n if len(n) <= 3 else chr(ord("A") + len(bang))
    return bang


def bang_mau(nhan):
    return {n: MAU_NGUOI[i % len(MAU_NGUOI)] for i, n in enumerate(dict.fromkeys(nhan.values()))}


def cac_file_co_san():
    am_thanh = sorted(p for p in THU_MUC_AM_THANH.glob("*") if p.suffix.lower() in DUOI_AM_THANH) \
        if THU_MUC_AM_THANH.exists() else []
    # Mới chạy gần nhất lên đầu: thường là cuộc họp người dùng muốn xem
    chep_loi = sorted(THU_MUC_CHEP_LOI.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True) \
        if THU_MUC_CHEP_LOI.exists() else []
    return am_thanh, chep_loi


def tim_am_thanh(ten_goc):
    for p in THU_MUC_AM_THANH.glob(ten_goc + ".*") if THU_MUC_AM_THANH.exists() else []:
        if p.suffix.lower() in DUOI_AM_THANH:
            return p
    return None


def do_dai_am_thanh(duong_dan):
    try:
        import av
        with av.open(str(duong_dan)) as f:
            return float(f.duration or 0) / 1_000_000
    except Exception:
        return 0.0


def e(s):
    return html.escape(str(s))


def tep_ban_sua(kq):
    return THU_MUC_BAN_SUA / f"{Path(kq['transcript']).stem}.json"


def doc_ban_sua(kq):
    try:
        return json.loads(tep_ban_sua(kq).read_text(encoding="utf-8"))
    except Exception:
        return {}


def ghi_ban_sua(kq, **thay_doi):
    """Ghi đè từng phần (ten_nguoi, bien_ban); giá trị None là xoá phần đó."""
    du_lieu = doc_ban_sua(kq)
    for k, v in thay_doi.items():
        if v is None:
            du_lieu.pop(k, None)
        else:
            du_lieu[k] = v
    tep = tep_ban_sua(kq)
    tep.parent.mkdir(parents=True, exist_ok=True)
    tep.write_text(json.dumps(du_lieu, ensure_ascii=False, indent=1), encoding="utf-8")


def luu_tep_tai_len(thu_muc, ten, du_lieu):
    """Lưu file tải lên. Trùng tên mà khác nội dung thì đặt tên mới (họp.mp3 -> họp_2.mp3), không ghi đè
    file cũ; trùng cả nội dung thì dùng lại file đã có."""
    thu_muc.mkdir(parents=True, exist_ok=True)
    goc = Path(ten).name
    dich, i = thu_muc / goc, 2
    while dich.exists():
        if dich.stat().st_size == len(du_lieu) and dich.read_bytes() == bytes(du_lieu):
            return dich
        dich, i = thu_muc / f"{Path(goc).stem}_{i}{Path(goc).suffix}", i + 1
    dich.write_bytes(du_lieu)
    return dich


def doc_gio(chu_gio):
    """'05:49' hoặc '1:05:49' -> số giây; ô trống hoặc viết sai -> None."""
    try:
        so = [int(x) for x in str(chu_gio).strip().split(":")]
    except ValueError:
        return None
    if not 2 <= len(so) <= 3:
        return None
    giay = 0
    for x in so:
        giay = giay * 60 + x
    return giay


def ten_cuoc_hop(duong_dan):
    return Path(duong_dan).stem.replace("_", " ")


def khoa_ten(kq, n):
    return f"ten_nguoi::{Path(kq['transcript']).stem}::{n}"


def ten_nguoi(kq, n):
    """Tên người dùng đặt cho người nói n (mục 'Đặt tên người nói'), chưa đặt thì 'Người nói A'."""
    return (st.session_state.get(khoa_ten(kq, n)) or "").strip() or f"Người nói {n}"


def tep_hoi_thoai_sua(kq):
    return THU_MUC_HOI_THOAI_SUA / f"{Path(kq['transcript']).stem}.json"


def ban_goc(kq):
    """Bản ghi hội thoại gốc của hệ thống (data/transcripts/), dù kq đang trỏ tới bản đã sửa."""
    return THU_MUC_CHEP_LOI / f"{Path(kq['transcript']).stem}.json"


def ghi_hoi_thoai_sua(kq, cac_cau, cau_moi):
    """Ghi bản hội thoại đã sửa chữ. cau_moi: {chỉ số câu: nội dung mới}. Ghi dạng 4 trường (speaker, start, end,
    text) để bước chuẩn hoá văn bản làm lại từ chữ đã sửa."""
    ra = []
    for i, c in enumerate(cac_cau):
        ra.append({"speaker": c.get("speaker", "A"), "start": c["start"], "end": c["end"],
                   "text": cau_moi[i].strip() if i in cau_moi else chu(c)})
    tep = tep_hoi_thoai_sua(kq)
    tep.parent.mkdir(parents=True, exist_ok=True)
    tep.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding="utf-8")
    return tep


def bo_hoi_thoai_sua(kq):
    tep_hoi_thoai_sua(kq).unlink(missing_ok=True)
    ghi_ban_sua(kq, hoi_thoai_chua_cap_nhat=None)


def nghe_tu(giay):
    giay = int(giay or 0)
    # Bấm lại đúng mốc đang phát: lùi 1 giây để trình phát nhận là mốc mới và tua lại
    st.session_state["nghe_tu"] = max(0, giay - 1) if st.session_state.get("nghe_tu") == giay else giay
    st.session_state["tu_phat"] = True


def nut_nghe(giay, khoa):
    """Nút nhỏ ghi mốc thời gian; bấm là trình phát trên đầu trang chạy từ mốc đó."""
    st.button(gio(giay), key=f"nghe_{khoa}", type="tertiary", icon=":material/play_arrow:",
              help=f"Nghe lại từ {gio(giay)}", on_click=nghe_tu, args=(giay,), disabled=not st.session_state.get("co_am_thanh"))


def mo_sua_luot(i, giay):
    st.session_state["dang_sua_luot"] = i
    st.session_state.pop("nguyen_van_mo", None)   # chỉ mở một ô sửa một lúc (tránh trùng khoá ô nhập)
    if st.session_state.get("co_am_thanh"):
        nghe_tu(giay)


def mo_nguyen_van(muc, giay):
    """Bấm 'Xem nguyên văn' cạnh một công việc / quyết định: mở (hoặc đóng) đoạn gốc ngay bên dưới và phát lại."""
    if st.session_state.get("nguyen_van_mo") == muc:
        st.session_state.pop("nguyen_van_mo", None)
        return
    st.session_state["nguyen_van_mo"] = muc
    st.session_state.pop("dang_sua_luot", None)
    if st.session_state.get("co_am_thanh") and giay is not None:
        nghe_tu(giay)


def tim_luot(luot, giay):
    """Chỉ số đoạn hội thoại chứa mốc giay (không có thì đoạn bắt đầu gần nhất)."""
    for j, l in enumerate(luot):
        if l["start"] <= giay <= l["end"]:
            return j
    return min(range(len(luot)), key=lambda j: abs(luot[j]["start"] - giay)) if luot else None


def gop_luot(cac_cau, nhan):
    """Gộp các câu liền nhau của cùng một người thành một đoạn (tối đa ~40 giây cho dễ đọc)."""
    luot = []
    for i, c in enumerate(cac_cau):
        n = nhan[str(c.get("speaker", "A"))]
        if luot and luot[-1]["nguoi"] == n and c["start"] - luot[-1]["end"] < 2 \
                and c["end"] - luot[-1]["start"] < 40:
            luot[-1]["text"] += " " + chu(c)
            luot[-1]["end"] = c["end"]
            luot[-1]["cau"].append(i)
        else:
            luot.append({"nguoi": n, "start": c["start"], "end": c["end"], "text": chu(c), "cau": [i]})
    return luot


def van_ban_bien_ban(kq, ket_qua, cac_cau, nhan, do_dai):
    """Biên bản dạng chữ thường: mở được bằng Notepad, Word, Zalo... không cần biết định dạng file."""
    d = [f"BẢN TÓM TẮT CUỘC HỌP: {ten_cuoc_hop(kq['transcript'])}",
         f"Thời lượng: {phut_doc_du(do_dai)}",
         "Người tham gia phát biểu: " + ", ".join(ten_nguoi(kq, n) for n in dict.fromkeys(nhan.values())),
         "", "1. NỘI DUNG CHÍNH", ket_qua.get("summary") or "(Không có)", "", "2. QUYẾT ĐỊNH"]
    d += [f"- [{gio(q.get('start'))}] {q.get('text', '')}" for q in ket_qua.get("decisions") or []] or ["(Không có)"]
    d += ["", "3. PHÂN CÔNG CÔNG VIỆC"]
    d += [f"- {v.get('task', '')}\n  Người phụ trách: {v.get('owner') or 'chưa xác định'}. "
          f"Thời hạn: {v.get('deadline') or 'chưa xác định'}. Mốc thời gian: {gio(v.get('start'))}."
          for v in ket_qua.get("tasks") or []] or ["(Không có)"]
    hop = ket_qua.get("next_meeting") or {}
    d += ["", "4. CUỘC HỌP TIẾP THEO",
          f"Thời gian: {hop.get('time') or 'chưa xác định'}. Địa điểm: {hop.get('place') or 'chưa xác định'}."
          if hop.get("time") or hop.get("place") else "(Không đề cập)"]
    return "\n".join(d) + "\n"


def van_ban_loi_thoai(kq, cac_cau, nhan):
    d = [f"BẢN GHI LỜI THOẠI: {ten_cuoc_hop(kq['transcript'])}", ""]
    d += [f"[{gio(l['start'])}] {ten_nguoi(kq, l['nguoi'])}: {l['text']}" for l in gop_luot(cac_cau, nhan)]
    return "\n".join(d) + "\n"


# ======================================================================
# CHẠY
# ======================================================================
def dat_tieu_de_tab(o, chu):
    """Đổi tiêu đề tab trình duyệt (người dùng chuyển sang tab khác vẫn thấy tiến độ, thấy lúc xong)."""
    import streamlit.components.v1 as components
    with o.container():
        components.html(f"<script>parent.document.title = {json.dumps(chu)};</script>", height=0)


def chay_co_tien_do(duong_dan, so_nguoi, chi_tach_lai=False, uoc_tinh=0.0, do_dai=0.0):
    """Chạy hệ thống, hiện các giai đoạn xử lý, thanh tiến độ và thời gian còn lại.
    uoc_tinh: số giây dự kiến cả lượt (0 = không biết). do_dai: độ dài âm thanh (giây), để ước tính lại theo
    tốc độ thực tế của máy trong lúc chạy."""
    mo_lai = Path(duong_dan).suffix.lower() == ".json"
    thu_tu = (["lam_sach", "tom_tat"] if mo_lai else
              ["chuan_bi", "tach", "lam_sach", "tom_tat"] if chi_tach_lai else list(GIAI_DOAN))
    khung = st.status("Đang mở bản tóm tắt..." if mo_lai else
                      "Đang nhận diện lại người nói..." if chi_tach_lai else "Đang xử lý bản ghi âm...", expanded=True)
    if uoc_tinh > 120:
        khung.markdown(f'<p class="ly-do">Thời gian dự kiến khoảng {phut_doc(uoc_tinh)}. Bạn có thể chuyển sang '
                       f'việc khác; tiêu đề thẻ trình duyệt sẽ báo khi hoàn tất. Vui lòng không đóng trang này.</p>',
                       unsafe_allow_html=True)
    o_giai_doan = khung.empty()
    thanh = khung.progress(0.0, text="Đang khởi động...")
    o_tieu_de = st.empty()
    bd = time.time()
    tt = {"giai_doan": thu_tu[0], "bd_giai_doan": bd, "phan_tram": -1}

    def ve_giai_doan():
        dang = thu_tu.index(tt["giai_doan"]) if tt["giai_doan"] in thu_tu else -1
        dong = []
        for k, ten in enumerate(thu_tu):
            lop = "xong" if k < dang else "dang" if k == dang else ""
            dau = "✓" if k < dang else str(k + 1)
            dong.append(f'<li class="{lop}"><b>{dau}</b>{GIAI_DOAN[ten]}</li>')
        o_giai_doan.markdown(f'<ol class="cac-giai-doan">{"".join(dong)}</ol>', unsafe_allow_html=True)

    def sang_giai_doan(ten):
        if ten != tt["giai_doan"] and ten in thu_tu and thu_tu.index(ten) > thu_tu.index(tt["giai_doan"]):
            tt["giai_doan"], tt["bd_giai_doan"] = ten, time.time()
            ve_giai_doan()
            if ten in ("lam_sach", "tom_tat"):
                thanh.progress(1.0 if ten == "tom_tat" else 0.95, text=GIAI_DOAN[ten] + "...")

    def bao(dong):
        if dong.startswith("⚠"):
            khung.caption(dong.lstrip("⚠ ").strip())
            return
        for dau, ten in DONG_BAO_SANG_GIAI_DOAN:
            if dong.startswith(dau):
                sang_giai_doan(ten)
                return

    def con_lai(ty_le):
        """Ước tính lại theo tốc độ thực tế của giai đoạn đang chạy, cộng phần ước tính của các giai đoạn sau."""
        da_chay = time.time() - tt["bd_giai_doan"]
        if tt["giai_doan"] == "nghe" and do_dai:
            con = (da_chay / ty_le * (1 - ty_le) if ty_le > 0.05 else do_dai * HE_SO_NGHE * (1 - ty_le)) \
                + do_dai * (HE_SO_TACH_BIET_SO_NGUOI if so_nguoi else HE_SO_TACH)
        elif tt["giai_doan"] == "tach" and do_dai:
            con = do_dai * (HE_SO_TACH_BIET_SO_NGUOI if (so_nguoi or chi_tach_lai) else HE_SO_TACH) - da_chay
        elif uoc_tinh:
            con = uoc_tinh - (time.time() - bd)
        else:
            return ""
        return f"Còn khoảng {phut_doc(con)}." if con > 60 else "Sắp hoàn tất."

    def theo_doi(buoc, xong, tong):
        if not tong:
            return
        sang_giai_doan("nghe" if buoc == "nghe" else "tach")
        ty_le = min(max(float(xong) / float(tong), 0.0), 1.0)
        if buoc == "nghe":
            chu = f"Đã xử lý {gio(xong)} / {gio(tong)} của bản ghi âm. {con_lai(ty_le)}"
        else:
            chu = f"{GIAI_DOAN['tach']}: {ty_le:.0%}. {con_lai(ty_le)}"
        thanh.progress(ty_le, text=chu)
        phan_tram = int(ty_le * 100) // 5 * 5
        if phan_tram != tt["phan_tram"]:   # đổi tiêu đề tab mỗi 5%, không gửi quá nhiều
            tt["phan_tram"] = phan_tram
            dat_tieu_de_tab(o_tieu_de, f"{phan_tram}% {GIAI_DOAN[tt['giai_doan']]} | Tóm tắt cuộc họp")

    ve_giai_doan()
    try:
        kq = he_thong.chay(duong_dan, so_nguoi=so_nguoi or None, bao=bao, an_chi_tiet=True, theo_doi=theo_doi,
                           chi_tach_lai_nguoi=chi_tach_lai)
    except Exception as loi:
        khung.update(label="Không thể xử lý bản ghi âm", state="error", expanded=True)
        dat_tieu_de_tab(o_tieu_de, "Lỗi xử lý | Tóm tắt cuộc họp")
        st.error("Hệ thống gặp lỗi khi xử lý tệp này. Vui lòng kiểm tra tệp phát được bình thường, đóng bớt các "
                 "ứng dụng đang chạy rồi thử lại. Nếu lỗi vẫn tiếp diễn, gửi nội dung chi tiết bên dưới cho bộ phận "
                 "hỗ trợ.")
        with st.expander("Chi tiết kỹ thuật"):
            st.exception(loi)
        return None
    tt["giai_doan"] = "xong"
    khung.update(label=("Đã mở bản tóm tắt" if mo_lai else f"Hoàn tất sau {phut_doc(time.time() - bd)}"),
                 state="complete", expanded=False)
    if not mo_lai:
        dat_tieu_de_tab(o_tieu_de, "✓ Hoàn tất | Tóm tắt cuộc họp")
        st.toast("Đã tạo xong bản tóm tắt cuộc họp.")
    kq["tong_giay"] = time.time() - bd
    return kq


# ======================================================================
# HIỂN THỊ KẾT QUẢ
# ======================================================================
def hien_dai_nguoi_noi(kq, cac_cau, nhan, mau, do_dai):
    """Dải ngang theo thời gian cuộc họp, mỗi đoạn tô màu người đang nói; dưới là phần trăm thời gian nói."""
    if do_dai <= 0:
        return
    doan, thoi_luong = [], {}
    for c in cac_cau:
        n = nhan[str(c.get("speaker", "A"))]
        dai = max(0.0, c["end"] - c["start"])
        thoi_luong[n] = thoi_luong.get(n, 0) + dai
        doan.append(f'<i style="left:{c["start"] / do_dai * 100:.3f}%;width:{dai / do_dai * 100:.3f}%;'
                    f'background:{mau[n]}" title="{e(ten_nguoi(kq, n))}, {gio(c["start"])}"></i>')
    tong = sum(thoi_luong.values()) or 1
    chu_giai = "".join(
        f'<span title="{e(ten_nguoi(kq, n))}: {thoi_luong.get(n, 0) / tong:.0%} thời lượng phát biểu">'
        f'<i style="background:{mau[n]}"></i>{e(ten_nguoi(kq, n))} <em>{thoi_luong.get(n, 0) / tong:.0%}</em></span>'
        for n in mau)
    moc = "".join(f'<span class="so-gio">{gio(do_dai * k / 4)}</span>' for k in range(5))
    st.markdown(f'<p class="nhan-dai">Diễn biến phát biểu<small>mỗi màu tương ứng một người nói, tỉ lệ phần trăm là '
                f'thời lượng phát biểu</small></p><div class="dai" role="img" aria-label="Diễn biến phát biểu">{"".join(doan)}</div>'
                f'<div class="truc">{moc}</div><div class="chu-giai">{chu_giai}</div>', unsafe_allow_html=True)


def ap_ban_sua(ket_qua, bien_ban):
    """Biên bản đang hiện: bản người dùng sửa (nếu có) đè lên bản máy làm."""
    if not bien_ban:
        return ket_qua
    return {**ket_qua, **{k: bien_ban[k] for k in ("summary", "decisions", "tasks", "next_meeting") if k in bien_ban}}


def ap_thay_doi_bang(goc, thay_doi):
    """Áp các thay đổi của st.data_editor (sửa, thêm, xoá dòng) lên danh sách dòng gốc."""
    dong = [dict(d) for d in goc]
    for i, cot in (thay_doi.get("edited_rows") or {}).items():
        dong[int(i)].update(cot)
    them = [dict(d) for d in thay_doi.get("added_rows") or []]
    xoa = {int(i) for i in thay_doi.get("deleted_rows") or []}
    return [d for i, d in enumerate(dong) if i not in xoa] + them


def form_sua_bien_ban(kq, ket_qua):
    viec_goc = [{"Công việc": v.get("task") or "", "Người phụ trách": v.get("owner") or "",
                 "Thời hạn": v.get("deadline") or "", "Mốc thời gian": gio(v.get("start")) if v.get("start") is not None else ""}
                for v in ket_qua.get("tasks") or []]
    quyet_goc = [{"Quyết định": q.get("text") or "",
                  "Mốc thời gian": gio(q.get("start")) if q.get("start") is not None else ""}
                 for q in ket_qua.get("decisions") or []]
    hop = ket_qua.get("next_meeting") or {}
    cot_chu = st.column_config.TextColumn
    with st.form("form_sua_bien_ban", border=False):
        tom_tat = st.text_area("Nội dung chính", ket_qua.get("summary") or "", height=180)
        st.markdown('<div class="muc">Phân công công việc</div>', unsafe_allow_html=True)
        st.caption("Nhấn vào ô để chỉnh sửa. Thêm công việc ở dòng trống cuối bảng; để xoá, chọn ô đầu dòng rồi "
                   "nhấn biểu tượng thùng rác. Mốc thời gian có dạng phút:giây, có thể để trống.")
        st.data_editor(viec_goc, key="sua_viec", num_rows="dynamic", width="stretch", column_config={
            "Công việc": cot_chu(width="large", required=True), "Người phụ trách": cot_chu(), "Thời hạn": cot_chu(),
            "Mốc thời gian": cot_chu(width="small")},
            column_order=["Công việc", "Người phụ trách", "Thời hạn", "Mốc thời gian"])
        st.markdown('<div class="muc">Quyết định</div>', unsafe_allow_html=True)
        st.data_editor(quyet_goc, key="sua_quyet", num_rows="dynamic", width="stretch", column_config={
            "Quyết định": cot_chu(width="large", required=True), "Mốc thời gian": cot_chu(width="small")},
            column_order=["Quyết định", "Mốc thời gian"])
        st.markdown('<div class="muc">Cuộc họp tiếp theo</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        thoi_gian = c1.text_input("Thời gian", hop.get("time") or "", placeholder="Ví dụ: 20 giờ thứ Tư")
        dia_diem = c2.text_input("Địa điểm", hop.get("place") or "", placeholder="Ví dụ: Google Meet")
        c1, c2, _ = st.columns([1, 1, 3])
        luu = c1.form_submit_button("Lưu thay đổi", type="primary", width="stretch")
        huy = c2.form_submit_button("Huỷ", width="stretch")
    if luu:
        viec = [{"task": d["Công việc"].strip(), "owner": (d.get("Người phụ trách") or "").strip() or None,
                 "deadline": (d.get("Thời hạn") or "").strip() or None, "start": doc_gio(d.get("Mốc thời gian"))}
                for d in ap_thay_doi_bang(viec_goc, st.session_state.get("sua_viec") or {})
                if (d.get("Công việc") or "").strip()]
        quyet = [{"text": d["Quyết định"].strip(), "start": doc_gio(d.get("Mốc thời gian"))}
                 for d in ap_thay_doi_bang(quyet_goc, st.session_state.get("sua_quyet") or {})
                 if (d.get("Quyết định") or "").strip()]
        ghi_ban_sua(kq, bien_ban={"summary": tom_tat.strip(), "tasks": viec, "decisions": quyet,
                                  "next_meeting": {"time": thoi_gian.strip() or None,
                                                   "place": dia_diem.strip() or None}})
        st.session_state["tat_sua"] = True
        st.toast("Đã lưu thay đổi.")
        st.rerun()
    if huy:
        st.session_state["tat_sua"] = True
        st.rerun()


def nut_nguyen_van(kq, cac_cau, luot, muc, giay):
    """Nút 'Xem nguyên văn' dưới một công việc / quyết định; khi mở, hiện ô sửa đoạn gốc ngay tại chỗ."""
    if giay is None or not luot:
        return
    dang_mo = st.session_state.get("nguyen_van_mo") == muc
    st.button("Ẩn nguyên văn" if dang_mo else "Xem nguyên văn", key=f"nv_{muc}", type="tertiary",
              icon=":material/expand_less:" if dang_mo else ":material/subject:",
              help="Xem và sửa đoạn hội thoại gốc mà ý này được tạo ra từ đó",
              on_click=mo_nguyen_van, args=(muc, giay))
    if dang_mo:
        j = tim_luot(luot, giay)
        l = luot[j]
        hien_o_sua_luot(kq, cac_cau, l, j, tien_to=f"tt_{muc}_",
                        loi_dan=f"Nguyên văn: {ten_nguoi(kq, l['nguoi'])}, {gio(l['start'])}. Nếu hệ thống nghe sai "
                                f"chữ, sửa rồi nhấn Lưu, sau đó Cập nhật bản tóm tắt.")


def hien_bien_ban(kq, ket_qua, da_sua, cac_cau=None, nhan=None):
    luot = gop_luot(cac_cau, nhan) if cac_cau and nhan else []
    if st.session_state.pop("tat_sua", False):
        st.session_state["sua_bien_ban_mo"] = False
    c1, c2, c3 = st.columns([3, 2, 1.3], vertical_alignment="center")
    if da_sua:
        c1.markdown('<span class="da-sua">Bạn đang xem bản tóm tắt đã chỉnh sửa. Tệp tải xuống sẽ dùng bản này.</span>',
                    unsafe_allow_html=True)
        if c2.button("Khôi phục bản gốc", key="khoi_phuc", type="tertiary", icon=":material/undo:"):
            ghi_ban_sua(kq, bien_ban=None)
            st.rerun()
    dang_sua = c3.toggle("Sửa bản tóm tắt", key="sua_bien_ban_mo")
    if dang_sua:
        form_sua_bien_ban(kq, ket_qua)
        return

    trai, phai = st.columns([3, 2], gap="large")
    with trai:
        st.markdown('<div class="muc">Nội dung chính</div>', unsafe_allow_html=True)
        tom_tat = ket_qua.get("summary")
        st.markdown(f'<p class="tom-tat">{e(tom_tat)}</p>' if tom_tat
                    else '<p class="rong">Không có nội dung tóm tắt.</p>', unsafe_allow_html=True)

        quyet = ket_qua.get("decisions") or []
        st.markdown(f'<div class="muc">Quyết định<small>{len(quyet)}</small></div>' if quyet
                    else '<div class="muc">Quyết định</div>', unsafe_allow_html=True)
        if not quyet:
            st.markdown('<p class="rong">Không có quyết định nào được ghi nhận.</p>', unsafe_allow_html=True)
        for i, q in enumerate(quyet):
            a, b = st.columns([1, 6], gap="small")
            with a:
                if q.get("start") is not None:
                    nut_nghe(q["start"], f"quyet_{i}")
            with b:
                st.markdown(f'<div class="quyet-don">{e(q.get("text", ""))}</div>', unsafe_allow_html=True)
                nut_nguyen_van(kq, cac_cau, luot, f"quyet_{i}", q.get("start"))

    with phai:
        viec = ket_qua.get("tasks") or []
        st.markdown(f'<div class="muc">Phân công công việc<small>{len(viec)}</small></div>', unsafe_allow_html=True)
        if viec:
            st.markdown('<p class="goi-y">' + ("Ý nào đáng ngờ: nhấn mốc thời gian để nghe lại, hoặc Xem nguyên văn "
                        "để sửa chữ hệ thống nghe sai." if st.session_state.get("co_am_thanh") else
                        "Ý nào đáng ngờ: nhấn Xem nguyên văn để đối chiếu và sửa chữ hệ thống nghe sai.") + '</p>',
                        unsafe_allow_html=True)
        elif not viec:
            st.markdown('<p class="rong">Không có công việc nào được phân công.</p>', unsafe_allow_html=True)
        for i, v in enumerate(viec):
            a, b = st.columns([1, 3.2], gap="small")
            with a:
                if v.get("start") is not None:
                    nut_nghe(v["start"], f"viec_{i}")
            ai, han = v.get("owner"), v.get("deadline")
            with b:
                st.markdown(
                    f'<div class="viec-don"><span class="ten">{e(v.get("task", ""))}</span><span class="phu">'
                    + (f'<span class="the">{e(ai)}</span>' if ai else '<span class="the chua-ro">Chưa xác định người phụ trách</span>')
                    + (f'<span class="the">Thời hạn: {e(han)}</span>' if han else '<span class="the chua-ro">Chưa có thời hạn</span>')
                    + '</span></div>', unsafe_allow_html=True)
                nut_nguyen_van(kq, cac_cau, luot, f"viec_{i}", v.get("start"))

        hop = ket_qua.get("next_meeting") or {}
        st.markdown('<div class="muc">Cuộc họp tiếp theo</div>' + (
            f'<div class="hop-sau"><span>Thời gian</span>{e(hop.get("time") or "Chưa xác định")}<br>'
            f'<span>Địa điểm</span>{e(hop.get("place") or "Chưa xác định")}</div>'
            if hop.get("time") or hop.get("place") else '<p class="rong">Không đề cập đến cuộc họp tiếp theo.</p>'),
            unsafe_allow_html=True)


def chay_lai_tom_tat(kq, tep):
    """Chuẩn hoá và tóm tắt lại từ một bản hội thoại (vài giây), giữ tệp âm thanh, trả kq mới hoặc None."""
    moi = chay_co_tien_do(tep, 0)
    if moi is not None:
        moi["am_thanh"] = kq.get("am_thanh")
    return moi


def hien_thanh_sua_hoi_thoai(kq, cac_cau, o_tab_tom_tat=False):
    """Báo hội thoại đã sửa nhưng bản tóm tắt chưa cập nhật; nút cập nhật và nút khôi phục bản gốc.
    o_tab_tom_tat: hiện ở tab Tóm tắt (chỉ khi bản tóm tắt chưa cập nhật, không có nút khôi phục)."""
    da_sua = tep_hoi_thoai_sua(kq).exists()
    if not da_sua or (o_tab_tom_tat and not doc_ban_sua(kq).get("hoi_thoai_chua_cap_nhat")):
        return
    hau_to = "_tt" if o_tab_tom_tat else ""
    chua_cap_nhat = doc_ban_sua(kq).get("hoi_thoai_chua_cap_nhat")
    c1, c2, c3 = st.columns([3.2, 1.6, 1.4], vertical_alignment="center")
    if chua_cap_nhat:
        c1.markdown('<span class="da-sua"><strong>Hội thoại đã được chỉnh sửa.</strong> Nhấn Cập nhật bản tóm tắt để '
                    'tạo lại bản tóm tắt từ nội dung đã sửa (vài giây).</span>', unsafe_allow_html=True)
        if c2.button("Cập nhật bản tóm tắt", key="cap_nhat_tom_tat" + hau_to, type="primary", width="stretch"):
            co_sua_tay = bool(doc_ban_sua(kq).get("bien_ban"))
            moi = chay_lai_tom_tat(kq, tep_hoi_thoai_sua(kq))
            if moi is not None:
                ghi_ban_sua(moi, hoi_thoai_chua_cap_nhat=None, bien_ban=None)
                st.session_state["ket_qua"] = moi
                st.session_state["thong_bao"] = ("Đã cập nhật bản tóm tắt theo hội thoại đã sửa."
                                                 + (" Các chỉnh sửa tay trước đó trên bản tóm tắt đã được thay bằng "
                                                    "bản mới." if co_sua_tay else ""))
                st.rerun()
    else:
        c1.markdown('<span class="da-sua">Bạn đang xem hội thoại đã chỉnh sửa; bản tóm tắt đã được tạo từ nội dung '
                    'này.</span>', unsafe_allow_html=True)
    if not o_tab_tom_tat and c3.button("Khôi phục hội thoại gốc", key="khoi_phuc_hoi_thoai", type="tertiary",
                                       icon=":material/undo:"):
        bo_hoi_thoai_sua(kq)
        moi = chay_lai_tom_tat(kq, ban_goc(kq))
        if moi is not None:
            ghi_ban_sua(moi, bien_ban=None)
            st.session_state["ket_qua"] = moi
            st.session_state["thong_bao"] = "Đã khôi phục hội thoại gốc và bản tóm tắt tương ứng."
            st.rerun()


def hien_o_sua_luot(kq, cac_cau, l, i, tien_to="", loi_dan=""):
    """Ô sửa các câu của một đoạn; lưu là ghi ngay bản hội thoại đã sửa.
    tien_to: phân biệt khoá khi ô sửa mở từ tab Tóm tắt (Xem nguyên văn) hay tab Hội thoại."""
    with st.form(f"form_sua_luot_{tien_to}{i}", border=True):
        st.caption(loi_dan or f"{ten_nguoi(kq, l['nguoi'])}, {gio(l['start'])}. Nghe lại đoạn này trên trình phát, "
                              f"sửa chữ chưa đúng rồi nhấn Lưu.")
        moi = {k: st.text_area(f"Câu {so + 1}", chu(cac_cau[k]), key=f"cau_{tien_to}{k}", height=110 if tien_to else 68,
                               label_visibility="collapsed" if len(l["cau"]) == 1 else "visible")
               for so, k in enumerate(l["cau"])}
        a, b, _ = st.columns([1, 1, 0.01] if tien_to else [1, 1, 4])   # ô hẹp (cột phải tab Tóm tắt): nút chia đôi
        luu = a.form_submit_button("Lưu", type="primary", width="stretch")
        huy = b.form_submit_button("Huỷ", width="stretch")
    if luu:
        doi = {k: v for k, v in moi.items() if v.strip() and v.strip() != chu(cac_cau[k])}
        if doi:
            ghi_hoi_thoai_sua(kq, cac_cau, doi)
            ghi_ban_sua(kq, hoi_thoai_chua_cap_nhat=True)
            st.session_state["thong_bao"] = "Đã lưu nguyên văn đã sửa. Nhấn Cập nhật bản tóm tắt để áp dụng."
        st.session_state.pop("dang_sua_luot", None)
        st.session_state.pop("nguyen_van_mo", None)
        st.rerun()
    if huy:
        st.session_state.pop("dang_sua_luot", None)
        st.session_state.pop("nguyen_van_mo", None)
        st.rerun()


def hien_loi_thoai(kq, cac_cau, nhan, mau):
    luot = gop_luot(cac_cau, nhan)
    hien_thanh_sua_hoi_thoai(kq, cac_cau)

    c1, c2 = st.columns([2, 3], gap="medium")
    tim = c1.text_input("Tìm kiếm trong hội thoại", placeholder="Nhập từ khoá, ví dụ: báo cáo",
                        key="tim_loi_thoai").strip()
    chon = c2.pills("Lọc theo người nói", list(mau), default=list(mau), selection_mode="multi",
                    format_func=lambda n: ten_nguoi(kq, n), key="loc_nguoi") or []

    mau_tim = re.compile(re.escape(tim), re.IGNORECASE) if tim else None
    hien = [(i, l) for i, l in enumerate(luot)
            if l["nguoi"] in chon and not (mau_tim and not mau_tim.search(l["text"]))]
    co_nut = len(hien) <= SO_LUOT_CO_NUT_NGHE
    co_am_thanh = st.session_state.get("co_am_thanh")
    if tim:
        st.caption(f"Tìm thấy {len(hien)} đoạn chứa “{tim}”." if hien
                   else f"Không tìm thấy đoạn nào chứa “{tim}”.")
    elif not hien:
        st.caption("Chọn ít nhất một người nói để hiển thị hội thoại.")
    elif not co_nut:
        st.caption("Để nghe lại hoặc chỉnh sửa một đoạn, tìm theo từ khoá hoặc lọc theo người nói để thu gọn danh sách.")
    else:
        st.caption("Đây là nguyên văn hệ thống nhận dạng được từ bản ghi âm. Thấy chữ chưa đúng? Nhấn biểu tượng bút "
                   + ("để nghe lại và sửa nguyên văn đoạn đó" if co_am_thanh else "để sửa nguyên văn đoạn đó")
                   + ", rồi cập nhật để bản tóm tắt được tạo lại từ nội dung đã sửa.")

    def khoi_luot(l, co_gio):
        noi_dung = e(l["text"])
        if mau_tim:
            noi_dung = re.sub(re.escape(e(tim)), lambda m: f"<mark>{m.group(0)}</mark>", noi_dung, flags=re.IGNORECASE)
        m = mau[l["nguoi"]]
        return ((f'<div class="luot"><span class="luc so-gio">{gio(l["start"])}</span>' if co_gio
                 else '<div class="luot" style="grid-template-columns:1fr">')
                + f'<div class="noi" style="border-color:{m}"><span class="ai" style="color:{m}">'
                f'{e(ten_nguoi(kq, l["nguoi"]))}</span>{noi_dung}</div></div>')

    if co_nut:
        dang_sua = st.session_state.get("dang_sua_luot")
        for i, l in hien:
            a, b, c = st.columns([1.1, 0.4, 8.5], gap="small")
            with a:
                if co_am_thanh:
                    nut_nghe(l["start"], f"luot_{i}")
                else:
                    st.markdown(f'<span class="luc-tinh so-gio">{gio(l["start"])}</span>', unsafe_allow_html=True)
            b.button("", key=f"sua_luot_{i}", type="tertiary", icon=":material/edit:", help="Sửa nguyên văn đoạn này",
                     on_click=mo_sua_luot, args=(i, l["start"]))
            with c:
                if dang_sua == i:
                    hien_o_sua_luot(kq, cac_cau, l, i)
                else:
                    st.markdown(khoi_luot(l, False), unsafe_allow_html=True)
    else:
        st.markdown("".join(khoi_luot(l, True) for _, l in hien), unsafe_allow_html=True)


def hien_tai_ve(kq, ket_qua, cac_cau, nhan, do_dai):
    ten = Path(kq["transcript"]).stem
    for nhan_nut, mo_ta, noi_dung, ten_tep in (
            ("Tải bản tóm tắt", "Nội dung chính, quyết định, phân công công việc và cuộc họp tiếp theo. Mở được "
             "bằng Word hoặc Notepad.", van_ban_bien_ban(kq, ket_qua, cac_cau, nhan, do_dai), f"tom_tat_{ten}.txt"),
            ("Tải bản ghi hội thoại", "Toàn bộ hội thoại kèm người nói và mốc thời gian.",
             van_ban_loi_thoai(kq, cac_cau, nhan), f"loi_thoai_{ten}.txt")):
        c1, c2 = st.columns([2, 3], vertical_alignment="center")
        c1.download_button(nhan_nut, noi_dung.encode("utf-8-sig"), file_name=ten_tep, mime="text/plain",
                           key=ten_tep, width="stretch", type="primary" if nhan_nut == "Tải bản tóm tắt" else "secondary")
        c2.caption(mo_ta)
    with st.expander("Tệp dữ liệu dành cho nhà phát triển"):
        for nhan_nut, khoa, kieu in (("Bản tóm tắt (.md)", "ket_qua_md", "text/markdown"),
                                     ("Bản tóm tắt (.json)", "ket_qua_json", "application/json"),
                                     ("Bản ghi hội thoại (.json)", "transcript", "application/json")):
            tep = Path(kq[khoa])
            if tep.exists():
                st.download_button(nhan_nut, tep.read_bytes(), file_name=tep.name, mime=kieu, key=khoa)
        if kq.get("thoi_gian"):
            st.caption("Thời gian từng bước: " + ", ".join(f"{k} {gio(v)}" for k, v in kq["thoi_gian"].items()))


def luu_ten_nguoi(kq, cac_nhan):
    ghi_ban_sua(kq, ten_nguoi={n: (st.session_state.get(khoa_ten(kq, n)) or "").strip() for n in cac_nhan})


def hien_ket_qua(kq):
    if st.session_state.get("thong_bao"):
        st.toast(st.session_state.pop("thong_bao"))
    # Hội thoại đã sửa nhưng chưa cập nhật bản tóm tắt: vẫn hiện chữ đã sửa
    tep_sua = tep_hoi_thoai_sua(kq)
    cac_cau = json.loads((tep_sua if tep_sua.exists() else Path(kq["transcript"])).read_text(encoding="utf-8"))
    nhan = nhan_hien_thi(cac_cau)
    mau = bang_mau(nhan)
    ban_sua = doc_ban_sua(kq)
    ket_qua = ap_ban_sua(kq["ket_qua"], ban_sua.get("bien_ban"))
    for n in mau:   # tên người nói đã đặt lần trước
        if khoa_ten(kq, n) not in st.session_state:
            st.session_state[khoa_ten(kq, n)] = (ban_sua.get("ten_nguoi") or {}).get(n, "")
    am_thanh = kq.get("am_thanh")
    st.session_state["co_am_thanh"] = bool(am_thanh and Path(am_thanh).exists())
    so_nguoi = len(mau)
    do_dai = max((c["end"] for c in cac_cau), default=0)
    so_viec = len(ket_qua.get("tasks") or [])

    thong_so = [f"<span>Thời lượng <strong>{phut_doc_du(do_dai)}</strong></span>",
                f"<span><strong>{so_nguoi}</strong> người nói</span>",
                f"<span><strong>{so_viec}</strong> công việc được phân công</span>"]
    if kq.get("tong_giay", 0) >= 5:   # mở lại kết quả cũ chỉ mất vài giây: không hiện cho đỡ gây hiểu nhầm
        thong_so.append(f"<span>Thời gian xử lý <strong>{phut_doc(kq['tong_giay'])}</strong></span>")
    st.markdown(f'<div class="dau"><h1>{e(ten_cuoc_hop(kq["transcript"]))}</h1></div>'
                f'<div class="thong-so" data-so-nguoi="{so_nguoi}">{"".join(thong_so)}</div>',
                unsafe_allow_html=True)

    if st.session_state["co_am_thanh"]:
        # autoplay giữ nguyên sau lần bấm đầu: trình phát không bị dựng lại (và không dừng) khi gõ tên, đổi tab...
        st.audio(str(am_thanh), start_time=st.session_state.get("nghe_tu", 0),
                 autoplay=st.session_state.get("tu_phat", False))

    # Chức năng phụ gói trong một mục đóng sẵn; key giữ mục đang mở sau mỗi lần gõ tên
    with st.expander("Đặt tên và điều chỉnh người nói", icon=":material/badge:", key="mo_cong_cu"):
        st.markdown('<div class="muc">Đặt tên người nói</div>', unsafe_allow_html=True)
        st.caption("Nhập tên thật để thay cho Người nói A, B... Tên được lưu tự động và áp dụng cho hội thoại và "
                   "tệp tải xuống.")
        cot = st.columns(min(4, len(mau)) or 1)
        for i, n in enumerate(mau):
            cot[i % len(cot)].text_input(f"Người nói {n}", key=khoa_ten(kq, n), placeholder=f"Người nói {n}",
                                         on_change=luu_ten_nguoi, args=(kq, list(mau)))
        if st.session_state["co_am_thanh"]:
            import chuyen_giong_noi as asr
            if asr.tep_chu_da_nghe(am_thanh).exists():
                st.markdown(f'<div class="muc">Điều chỉnh số người nói<small>hệ thống nhận diện được {so_nguoi}</small></div>',
                            unsafe_allow_html=True)
                c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
                so_moi = c1.number_input("Số người nói thực tế", min_value=1, max_value=30,
                                         value=max(1, int(so_nguoi)), step=1, key="so_nguoi_tach_lai")
                bam = c2.button("Nhận diện lại", key="nut_tach_lai")
                st.caption(f"Chỉ dùng khi số người nói chưa đúng. Hệ thống phân chia lại câu cho từng người mà không "
                           f"cần chuyển giọng nói lại, mất khoảng {phut_doc(do_dai * HE_SO_TACH_BIET_SO_NGUOI)}."
                           + (" Lưu ý: các chỉnh sửa hội thoại sẽ không được giữ lại." if tep_sua.exists() else ""))
                if bam:
                    moi = chay_co_tien_do(am_thanh, int(so_moi), chi_tach_lai=True,
                                          uoc_tinh=do_dai * HE_SO_TACH_BIET_SO_NGUOI, do_dai=do_dai)
                    if moi is not None:
                        moi["am_thanh"] = am_thanh
                        ghi_ban_sua(moi, ten_nguoi=None)   # chia lại thì Người A, B... đã đổi, tên cũ không còn đúng
                        bo_hoi_thoai_sua(moi)
                        for n in mau:
                            st.session_state.pop(khoa_ten(kq, n), None)
                        st.session_state["ket_qua"] = moi
                        st.rerun()

    # key: bấm nút nghe trong tab Lời thoại thì trang chạy lại nhưng vẫn ở tab đó
    tab1, tab2, tab3 = st.tabs(["Tóm tắt", "Hội thoại", "Tải xuống"], key="tab_ket_qua")
    with tab1:
        hien_thanh_sua_hoi_thoai(kq, cac_cau, o_tab_tom_tat=True)
        hien_bien_ban(kq, ket_qua, bool(ban_sua.get("bien_ban")), cac_cau, nhan)
    with tab2:
        hien_dai_nguoi_noi(kq, cac_cau, nhan, mau, do_dai)
        hien_loi_thoai(kq, cac_cau, nhan, mau)
    with tab3:
        hien_tai_ve(kq, ket_qua, cac_cau, nhan, do_dai)


def hien_trang_trong():
    st.markdown(
        '<div class="trong"><h1>Tóm tắt cuộc họp từ bản ghi âm</h1>'
        '<p class="dan">Tải lên bản ghi âm cuộc họp tiếng Việt. Hệ thống chuyển giọng nói thành văn bản, nhận diện '
        'người nói và tạo bản tóm tắt gồm nội dung chính, các quyết định, phân công công việc và lịch họp tiếp theo.</p>'
        '<div class="cac-buoc">'
        '<div><b>1</b><span>Tải lên tệp ghi âm ở khung bên trái.</span></div>'
        '<div><b>2</b><span>Nhấn <strong>Tóm tắt cuộc họp</strong> và theo dõi tiến độ xử lý.</span></div>'
        '<div><b>3</b><span>Xem, chỉnh sửa và tải bản tóm tắt về máy.</span></div>'
        '</div>'
        '<div class="ghi-chu">Toàn bộ dữ liệu được xử lý trên máy tính này, không gửi lên Internet.</div></div>',
        unsafe_allow_html=True)


# ======================================================================
# TRANG
# ======================================================================
def main():
    st.set_page_config(page_title="Tóm tắt cuộc họp", page_icon="📝", layout="wide", initial_sidebar_state="expanded")
    st.markdown(CSS, unsafe_allow_html=True)

    _, chep_loi = cac_file_co_san()
    with st.sidebar:
        st.markdown('<p class="ten-ung-dung">Tóm tắt cuộc họp</p>'
                    '<p class="mo-ta">Từ bản ghi âm cuộc họp tiếng Việt đến bản tóm tắt có phân biệt người nói.</p>', unsafe_allow_html=True)
        st.markdown('<p class="buoc">Cuộc họp</p>', unsafe_allow_html=True)
        nguon = st.radio("Lấy từ đâu", NGUON, label_visibility="collapsed")
        duong_dan = None
        if nguon == NGUON[0]:
            tep = st.file_uploader("Tệp ghi âm", type=[d.strip(".") for d in DUOI_AM_THANH],
                                   label_visibility="collapsed")
            if tep is not None:
                da_luu = st.session_state.setdefault("tep_da_luu", {})
                if tep.file_id not in da_luu or not Path(da_luu[tep.file_id]).exists():
                    da_luu[tep.file_id] = luu_tep_tai_len(THU_MUC_AM_THANH, tep.name, tep.getbuffer())
                duong_dan = Path(da_luu[tep.file_id])
                if duong_dan.name != Path(tep.name).name:
                    st.caption(f"Đã có tệp khác cùng tên; tệp này được lưu với tên {duong_dan.name}.")
        else:
            if chep_loi:
                duong_dan = st.selectbox("Chọn cuộc họp", chep_loi, format_func=ten_cuoc_hop,
                                         help="Sắp xếp theo thời gian xử lý, mới nhất ở trên cùng.")
            else:
                st.caption("Chưa có cuộc họp nào được xử lý. Tải lên tệp ghi âm để bắt đầu.")

        # Số người nói: máy tự đếm (đúng 97-99% trên họp thật). Đếm sai thì sửa ở trang kết quả.
        so_nguoi, uoc_tinh, giay = 0, 0.0, 0.0
        if nguon == NGUON[0]:
            if duong_dan is not None:
                giay = do_dai_am_thanh(duong_dan)
                if giay:
                    uoc_tinh = giay * (HE_SO_NGHE + HE_SO_TACH)
                    st.markdown(f'<p class="uoc-tinh">Thời lượng {phut_doc_du(giay)}. Thời gian xử lý dự kiến khoảng '
                                f'{phut_doc(uoc_tinh)}.</p><p class="ly-do">Toàn bộ xử lý diễn ra trên máy tính này '
                                f'để bảo mật nội dung cuộc họp, nên thời gian phụ thuộc cấu hình máy.</p>',
                                unsafe_allow_html=True)
        bam = st.button("Xem bản tóm tắt" if nguon == NGUON[1] else "Tóm tắt cuộc họp", type="primary",
                        disabled=duong_dan is None, width="stretch")

    if bam and duong_dan is not None:
        tep_sua = THU_MUC_HOI_THOAI_SUA / f"{Path(duong_dan).stem}.json"
        if Path(duong_dan).suffix.lower() == ".json":
            if tep_sua.exists():
                duong_dan = tep_sua
        else:
            tep_sua.unlink(missing_ok=True)   # xử lý lại từ âm thanh: hội thoại mới, bỏ chỉnh sửa cũ
        kq = chay_co_tien_do(duong_dan, int(so_nguoi), uoc_tinh=uoc_tinh, do_dai=giay)
        if kq is not None:
            kq["am_thanh"] = duong_dan if Path(duong_dan).suffix.lower() in DUOI_AM_THANH \
                else tim_am_thanh(Path(duong_dan).stem)
            st.session_state["ket_qua"] = kq
            st.session_state["nghe_tu"] = 0
            st.session_state["tu_phat"] = False

    if "ket_qua" in st.session_state:
        hien_ket_qua(st.session_state["ket_qua"])
    else:
        hien_trang_trong()


if __name__ == "__main__":
    main()
