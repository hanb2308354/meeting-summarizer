# -*- coding: utf-8 -*-
"""
Giao diện demo: chọn / tải file ghi âm cuộc họp -> biên bản: tóm tắt, việc cần làm, quyết định, lịch họp sau,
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
SO_LUOT_CO_NUT_NGHE = 120   # lời thoại dài hơn thì không gắn nút nghe từng đoạn (trang chạy lại chậm)
DUOI_AM_THANH = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".webm"}
# Màu từng người nói: 8 màu dễ phân biệt, chữ màu đều đọc rõ trên nền trắng (độ tương phản >= 4,5:1)
MAU_NGUOI = ["#2459C7", "#C2410C", "#15803D", "#A21CAF", "#0E7490", "#A16207", "#BE123C", "#57534E"]
# Ước tính thời gian chạy (lần độ dài file), đo trên laptop 2 nhân của nhóm khi máy không chạy việc khác
HE_SO_NGHE = 2.9   # 01/11, 3 họp thật 5-20 phút: 2,5 / 3,2 / 2,9
HE_SO_TACH = 2.3   # 01/11, máy tự đoán số người trên họp 14-20 phút: 2,26 / 2,27
HE_SO_TACH_BIET_SO_NGUOI = 0.9
TEN_BUOC = {
    "nghe": "Đang nghe và ghi lại lời nói",
    "segmentation": "Đang tìm những đoạn có người nói",
    "speaker_counting": "Đang đếm số người nói",
    "embeddings": "Đang nhận giọng từng người",
    "discrete_diarization": "Đang ghép câu với người nói",
}
# Dòng báo tiến độ của hệ thống, đổi sang lời người không chuyên đọc hiểu (None = không hiện)
LOI_DE_HIEU = [
    ("Đang tải mô hình nghe", "Đang chuẩn bị phần nghe tiếng Việt..."),
    ("Đang tải mô hình tách người nói", "Đang chuẩn bị phần nhận giọng người nói..."),
    ("Dùng bản chép lời có sẵn", "Mở lời thoại đã có, không cần nghe lại."),
    ("Bước 1/3: tách lại", "Bước 1/3: chia lại câu cho từng người nói (không nghe lại)..."),
    ("Bước 1/3", "Bước 1/3: nghe và nhận ra ai nói câu nào. Đây là bước lâu nhất."),
    ("Bước 2/3", "Bước 2/3: sửa lỗi chính tả, bỏ từ đệm..."),
    ("Bước 3/3", "Bước 3/3: viết biên bản..."),
    ("Xong", None),
    ("  (", None),
]
NGUON = ["Tải file ghi âm mới", "File đã tải lên trước đây", "Xem lại cuộc họp đã làm"]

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
.nhan-dai { font-weight: 600; margin: 0 0 .5rem; }
.nhan-dai small { color: var(--phu); font-weight: 400; margin-left: .4rem; font-size: .88rem; }

/* Biên bản */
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
section[data-testid="stSidebar"] .uoc-tinh { color: var(--phu); font-size: .88rem; margin: .4rem 0 .8rem; line-height: 1.5; }

/* Ô tải file: đổi chữ mặc định tiếng Anh sang tiếng Việt */
[data-testid="stFileUploaderDropzone"] button p { font-size: 0; }
[data-testid="stFileUploaderDropzone"] button p::after { content: "Chọn file"; font-size: .9rem; }
[data-testid="stFileUploaderDropzoneInstructions"] span { font-size: 0; }
[data-testid="stFileUploaderDropzoneInstructions"] span::after { content: "Hoặc kéo thả vào đây, tối đa 1 GB"; font-size: .8rem; line-height: 1.4; }

/* Trình phát âm thanh dính trên đầu khi cuộn, để bấm mốc thời gian là nghe ngay */
div[data-testid="stElementContainer"]:has([data-testid="stAudio"]) {
  position: sticky; top: 3.4rem; z-index: 20; background: #FCFCFD; padding: .4rem 0; }
.st-key-sua_bien_ban_mo, .st-key-khoi_phuc { margin-top: .2rem; }
[class*="st-key-nghe_"] button { color: var(--muc); padding: 0 .2rem; min-height: 1.6rem;
  font-variant-numeric: tabular-nums; }
[class*="st-key-nghe_"] button p { font-size: .85rem; }
.viec-don { padding: .1rem 0 .7rem; border-bottom: 1px solid var(--vien); }
.viec-don .ten { font-weight: 500; line-height: 1.45; display: block; margin-bottom: .3rem; }
.viec-don .phu { display: flex; flex-wrap: wrap; gap: .3rem .5rem; font-size: .85rem; }
.quyet-don { padding-left: 1rem; border-left: 3px solid var(--muc); line-height: 1.55; margin: .15rem 0 .6rem; }
.da-sua { color: var(--phu); font-size: .88rem; }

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
    """Tên người dùng đặt cho người nói n (ô 'Đặt tên người nói'), chưa đặt thì 'Người A'."""
    return (st.session_state.get(khoa_ten(kq, n)) or "").strip() or f"Người {n}"


def nghe_tu(giay):
    giay = int(giay or 0)
    # Bấm lại đúng mốc đang phát: lùi 1 giây để trình phát nhận là mốc mới và tua lại
    st.session_state["nghe_tu"] = max(0, giay - 1) if st.session_state.get("nghe_tu") == giay else giay
    st.session_state["tu_phat"] = True


def nut_nghe(giay, khoa):
    """Nút nhỏ ghi mốc thời gian; bấm là trình phát trên đầu trang chạy từ mốc đó."""
    st.button(gio(giay), key=f"nghe_{khoa}", type="tertiary", icon=":material/play_arrow:",
              help=f"Nghe từ {gio(giay)}", on_click=nghe_tu, args=(giay,), disabled=not st.session_state.get("co_am_thanh"))


def gop_luot(cac_cau, nhan):
    """Gộp các câu liền nhau của cùng một người thành một đoạn (tối đa ~40 giây cho dễ đọc)."""
    luot = []
    for c in cac_cau:
        n = nhan[str(c.get("speaker", "A"))]
        if luot and luot[-1]["nguoi"] == n and c["start"] - luot[-1]["end"] < 2 \
                and c["end"] - luot[-1]["start"] < 40:
            luot[-1]["text"] += " " + chu(c)
            luot[-1]["end"] = c["end"]
        else:
            luot.append({"nguoi": n, "start": c["start"], "end": c["end"], "text": chu(c)})
    return luot


def van_ban_bien_ban(kq, ket_qua, cac_cau, nhan, do_dai):
    """Biên bản dạng chữ thường: mở được bằng Notepad, Word, Zalo... không cần biết định dạng file."""
    d = [f"BIÊN BẢN HỌP: {ten_cuoc_hop(kq['transcript'])}",
         f"Độ dài: {phut_doc_du(do_dai)}. Người nói: " + ", ".join(ten_nguoi(kq, n) for n in dict.fromkeys(nhan.values())),
         "", "NỘI DUNG CHÍNH", ket_qua.get("summary") or "(chưa tóm tắt được)", "", "QUYẾT ĐỊNH"]
    d += [f"- [{gio(q.get('start'))}] {q.get('text', '')}" for q in ket_qua.get("decisions") or []] or ["(không có)"]
    d += ["", "VIỆC CẦN LÀM"]
    d += [f"- {v.get('task', '')} | Người làm: {v.get('owner') or 'chưa rõ'} | Hạn: {v.get('deadline') or 'chưa có'}"
          f" | Nhắc tới lúc {gio(v.get('start'))}" for v in ket_qua.get("tasks") or []] or ["(không có)"]
    hop = ket_qua.get("next_meeting") or {}
    d += ["", "CUỘC HỌP TIẾP THEO",
          f"Thời gian: {hop.get('time') or 'chưa rõ'}. Địa điểm: {hop.get('place') or 'chưa rõ'}."
          if hop.get("time") or hop.get("place") else "(không hẹn)"]
    return "\n".join(d) + "\n"


def van_ban_loi_thoai(kq, cac_cau, nhan):
    d = [f"LỜI THOẠI: {ten_cuoc_hop(kq['transcript'])}", ""]
    d += [f"[{gio(l['start'])}] {ten_nguoi(kq, l['nguoi'])}: {l['text']}" for l in gop_luot(cac_cau, nhan)]
    return "\n".join(d) + "\n"


# ======================================================================
# CHẠY
# ======================================================================
def chay_co_tien_do(duong_dan, so_nguoi, chi_tach_lai=False, uoc_tinh=0.0):
    """uoc_tinh: số giây dự kiến cả lượt chạy (0 = không biết), để báo 'còn khoảng ... phút'."""
    khung = st.status("Đang chia lại câu cho từng người nói..." if chi_tach_lai else "Đang lập biên bản...",
                      expanded=True)
    if uoc_tinh > 120:
        khung.caption(f"Mất khoảng {phut_doc(uoc_tinh)}. Có thể làm việc khác, nhưng đừng đóng cửa sổ này.")
    thanh = khung.progress(0.0, text="Đang chuẩn bị...")
    bd = time.time()

    def bao(dong):
        for dau, thay in LOI_DE_HIEU:
            if dong.startswith(dau):
                if thay:
                    khung.write(thay)
                return
        khung.write(dong)

    def con_lai():
        if not uoc_tinh:
            return f"đã chạy {phut_doc(time.time() - bd)}"
        con = uoc_tinh - (time.time() - bd)
        return f"còn khoảng {phut_doc(con)}" if con > 60 else "sắp xong"

    def theo_doi(buoc, xong, tong):
        if not tong:
            return
        ty_le = min(max(float(xong) / float(tong), 0.0), 1.0)
        ten = TEN_BUOC.get(buoc, buoc)
        if buoc == "nghe":
            chu_tien_do = f"{ten}: đã nghe {gio(xong)} trên {gio(tong)} ({con_lai()})"
        else:
            chu_tien_do = f"{ten}: {ty_le:.0%} ({con_lai()})"
        thanh.progress(ty_le, text=chu_tien_do)

    try:
        kq = he_thong.chay(duong_dan, so_nguoi=so_nguoi or None, bao=bao, an_chi_tiet=True, theo_doi=theo_doi,
                           chi_tach_lai_nguoi=chi_tach_lai)
    except Exception as loi:
        khung.update(label="Chưa lập được biên bản", state="error", expanded=True)
        st.error("Máy gặp lỗi khi xử lý file này. Thử lại: kiểm tra file nghe được bình thường, đóng bớt "
                 "chương trình khác rồi bấm lại. Nếu vẫn lỗi, gửi phần chi tiết bên dưới cho người hỗ trợ.")
        with st.expander("Chi tiết lỗi (dành cho người hỗ trợ)"):
            st.exception(loi)
        return None
    thanh.progress(1.0, text="Xong")
    khung.update(label=f"Đã xong sau {phut_doc(time.time() - bd)}", state="complete", expanded=False)
    st.toast("Biên bản đã xong.")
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
                    f'background:{mau[n]}" title="{e(ten_nguoi(kq, n))}, lúc {gio(c["start"])}"></i>')
    tong = sum(thoi_luong.values()) or 1
    chu_giai = "".join(
        f'<span title="{e(ten_nguoi(kq, n))} nói {thoi_luong.get(n, 0) / tong:.0%} thời gian">'
        f'<i style="background:{mau[n]}"></i>{e(ten_nguoi(kq, n))} <em>{thoi_luong.get(n, 0) / tong:.0%}</em></span>'
        for n in mau)
    moc = "".join(f'<span class="so-gio">{gio(do_dai * k / 4)}</span>' for k in range(5))
    st.markdown(f'<p class="nhan-dai">Ai nói lúc nào<small>mỗi màu là một người, số % là phần thời gian người đó '
                f'nói</small></p><div class="dai" role="img" aria-label="Thời gian nói của từng người">{"".join(doan)}</div>'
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
    viec_goc = [{"Việc": v.get("task") or "", "Người làm": v.get("owner") or "", "Hạn": v.get("deadline") or "",
                 "Lúc": gio(v.get("start")) if v.get("start") is not None else ""}
                for v in ket_qua.get("tasks") or []]
    quyet_goc = [{"Quyết định": q.get("text") or "", "Lúc": gio(q.get("start")) if q.get("start") is not None else ""}
                 for q in ket_qua.get("decisions") or []]
    hop = ket_qua.get("next_meeting") or {}
    cot_chu = st.column_config.TextColumn
    with st.form("form_sua_bien_ban", border=False):
        tom_tat = st.text_area("Nội dung chính", ket_qua.get("summary") or "", height=180)
        st.markdown('<div class="muc">Việc cần làm</div>', unsafe_allow_html=True)
        st.caption("Bấm vào ô để sửa. Thêm việc ở dòng trống cuối bảng. Xoá: chọn ô vuông đầu dòng rồi bấm "
                   "thùng rác. Cột Lúc ghi phút:giây được nhắc tới, để trống cũng được.")
        st.data_editor(viec_goc, key="sua_viec", num_rows="dynamic", width="stretch", column_config={
            "Việc": cot_chu(width="large", required=True), "Người làm": cot_chu(), "Hạn": cot_chu(),
            "Lúc": cot_chu(width="small")}, column_order=["Việc", "Người làm", "Hạn", "Lúc"])
        st.markdown('<div class="muc">Quyết định</div>', unsafe_allow_html=True)
        st.data_editor(quyet_goc, key="sua_quyet", num_rows="dynamic", width="stretch", column_config={
            "Quyết định": cot_chu(width="large", required=True), "Lúc": cot_chu(width="small")},
            column_order=["Quyết định", "Lúc"])
        st.markdown('<div class="muc">Cuộc họp tiếp theo</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        thoi_gian = c1.text_input("Thời gian", hop.get("time") or "", placeholder="Ví dụ: 8 giờ tối thứ Tư")
        dia_diem = c2.text_input("Địa điểm", hop.get("place") or "", placeholder="Ví dụ: Google Meet")
        c1, c2, _ = st.columns([1, 1, 3])
        luu = c1.form_submit_button("Lưu biên bản", type="primary", width="stretch")
        huy = c2.form_submit_button("Huỷ", width="stretch")
    if luu:
        viec = [{"task": d["Việc"].strip(), "owner": (d.get("Người làm") or "").strip() or None,
                 "deadline": (d.get("Hạn") or "").strip() or None, "start": doc_gio(d.get("Lúc"))}
                for d in ap_thay_doi_bang(viec_goc, st.session_state.get("sua_viec") or {})
                if (d.get("Việc") or "").strip()]
        quyet = [{"text": d["Quyết định"].strip(), "start": doc_gio(d.get("Lúc"))}
                 for d in ap_thay_doi_bang(quyet_goc, st.session_state.get("sua_quyet") or {})
                 if (d.get("Quyết định") or "").strip()]
        ghi_ban_sua(kq, bien_ban={"summary": tom_tat.strip(), "tasks": viec, "decisions": quyet,
                                  "next_meeting": {"time": thoi_gian.strip() or None,
                                                   "place": dia_diem.strip() or None}})
        st.session_state["tat_sua"] = True
        st.toast("Đã lưu biên bản.")
        st.rerun()
    if huy:
        st.session_state["tat_sua"] = True
        st.rerun()


def hien_bien_ban(kq, ket_qua, da_sua):
    if st.session_state.pop("tat_sua", False):
        st.session_state["sua_bien_ban_mo"] = False
    c1, c2, c3 = st.columns([3, 2, 1.3], vertical_alignment="center")
    if da_sua:
        c1.markdown('<span class="da-sua">Đang hiện biên bản bạn đã sửa. Tải về cũng là bản này.</span>',
                    unsafe_allow_html=True)
        if c2.button("Khôi phục bản máy làm", key="khoi_phuc", type="tertiary", icon=":material/undo:"):
            ghi_ban_sua(kq, bien_ban=None)
            st.rerun()
    dang_sua = c3.toggle("Sửa biên bản", key="sua_bien_ban_mo")
    if dang_sua:
        form_sua_bien_ban(kq, ket_qua)
        return

    trai, phai = st.columns([3, 2], gap="large")
    with trai:
        st.markdown('<div class="muc">Nội dung chính</div>', unsafe_allow_html=True)
        tom_tat = ket_qua.get("summary")
        st.markdown(f'<p class="tom-tat">{e(tom_tat)}</p>' if tom_tat
                    else '<p class="rong">Chưa tóm tắt được nội dung.</p>', unsafe_allow_html=True)

        quyet = ket_qua.get("decisions") or []
        st.markdown(f'<div class="muc">Quyết định<small>{len(quyet)}</small></div>' if quyet
                    else '<div class="muc">Quyết định</div>', unsafe_allow_html=True)
        if not quyet:
            st.markdown('<p class="rong">Cuộc họp không có quyết định nào được chốt rõ.</p>', unsafe_allow_html=True)
        for i, q in enumerate(quyet):
            a, b = st.columns([1, 6], gap="small")
            with a:
                if q.get("start") is not None:
                    nut_nghe(q["start"], f"quyet_{i}")
            b.markdown(f'<div class="quyet-don">{e(q.get("text", ""))}</div>', unsafe_allow_html=True)

    with phai:
        viec = ket_qua.get("tasks") or []
        st.markdown(f'<div class="muc">Việc cần làm<small>{len(viec)}</small></div>', unsafe_allow_html=True)
        if viec:
            st.markdown('<p class="goi-y">Bấm mốc thời gian để nghe lại lúc việc đó được nhắc tới.</p>',
                        unsafe_allow_html=True)
        else:
            st.markdown('<p class="rong">Không có việc nào được giao.</p>', unsafe_allow_html=True)
        for i, v in enumerate(viec):
            a, b = st.columns([1, 3.2], gap="small")
            with a:
                if v.get("start") is not None:
                    nut_nghe(v["start"], f"viec_{i}")
            ai, han = v.get("owner"), v.get("deadline")
            b.markdown(
                f'<div class="viec-don"><span class="ten">{e(v.get("task", ""))}</span><span class="phu">'
                + (f'<span class="the">{e(ai)}</span>' if ai else '<span class="the chua-ro">Chưa rõ ai làm</span>')
                + (f'<span class="the">Hạn {e(han)}</span>' if han else '<span class="the chua-ro">Chưa có hạn</span>')
                + '</span></div>', unsafe_allow_html=True)

        hop = ket_qua.get("next_meeting") or {}
        st.markdown('<div class="muc">Cuộc họp tiếp theo</div>' + (
            f'<div class="hop-sau"><span>Thời gian</span>{e(hop.get("time") or "Chưa rõ")}<br>'
            f'<span>Địa điểm</span>{e(hop.get("place") or "Chưa rõ")}</div>'
            if hop.get("time") or hop.get("place") else '<p class="rong">Không hẹn buổi họp sau.</p>'),
            unsafe_allow_html=True)


def hien_loi_thoai(kq, cac_cau, nhan, mau):
    luot = gop_luot(cac_cau, nhan)

    c1, c2 = st.columns([2, 3], gap="medium")
    tim = c1.text_input("Tìm trong lời thoại", placeholder="Ví dụ: hạn chót, báo cáo", key="tim_loi_thoai").strip()
    chon = c2.pills("Người nói", list(mau), default=list(mau), selection_mode="multi",
                    format_func=lambda n: ten_nguoi(kq, n), key="loc_nguoi") or []

    mau_tim = re.compile(re.escape(tim), re.IGNORECASE) if tim else None
    hien = [(i, l) for i, l in enumerate(luot)
            if l["nguoi"] in chon and not (mau_tim and not mau_tim.search(l["text"]))]
    co_nut = st.session_state.get("co_am_thanh") and len(hien) <= SO_LUOT_CO_NUT_NGHE
    if tim:
        st.caption(f"{len(hien)} đoạn có “{tim}”." if hien else f"Không đoạn nào có “{tim}”. Thử từ khác.")
    elif not hien:
        st.caption("Bấm vào tên ít nhất một người nói để xem lời thoại.")
    elif st.session_state.get("co_am_thanh") and not co_nut:
        st.caption("Muốn nghe lại một đoạn: gõ một từ trong đoạn đó vào ô tìm, hoặc chỉ chọn một người nói, "
                   "rồi bấm mốc thời gian.")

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
        for i, l in hien:
            a, b = st.columns([1, 9], gap="small")
            with a:
                nut_nghe(l["start"], f"luot_{i}")
            b.markdown(khoi_luot(l, False), unsafe_allow_html=True)
    else:
        st.markdown("".join(khoi_luot(l, True) for _, l in hien), unsafe_allow_html=True)


def hien_tai_ve(kq, ket_qua, cac_cau, nhan, do_dai):
    ten = Path(kq["transcript"]).stem
    for nhan_nut, mo_ta, noi_dung, ten_tep in (
            ("Tải biên bản", "Nội dung chính, quyết định, việc cần làm. Mở bằng Notepad hoặc Word, dán vào "
             "Zalo, email.", van_ban_bien_ban(kq, ket_qua, cac_cau, nhan, do_dai), f"bien_ban_{ten}.txt"),
            ("Tải lời thoại", "Toàn bộ lời nói kèm tên người nói và thời điểm.",
             van_ban_loi_thoai(kq, cac_cau, nhan), f"loi_thoai_{ten}.txt")):
        c1, c2 = st.columns([2, 3], vertical_alignment="center")
        c1.download_button(nhan_nut, noi_dung.encode("utf-8-sig"), file_name=ten_tep, mime="text/plain",
                           key=ten_tep, width="stretch", type="primary" if nhan_nut == "Tải biên bản" else "secondary")
        c2.caption(mo_ta)
    with st.expander("File cho lập trình viên"):
        for nhan_nut, khoa, kieu in (("Biên bản (.md)", "ket_qua_md", "text/markdown"),
                                     ("Biên bản (.json)", "ket_qua_json", "application/json"),
                                     ("Lời thoại có người nói (.json)", "transcript", "application/json")):
            tep = Path(kq[khoa])
            if tep.exists():
                st.download_button(nhan_nut, tep.read_bytes(), file_name=tep.name, mime=kieu, key=khoa)
        if kq.get("thoi_gian"):
            st.caption("Thời gian từng bước: " + ", ".join(f"{k} {gio(v)}" for k, v in kq["thoi_gian"].items()))


def luu_ten_nguoi(kq, cac_nhan):
    ghi_ban_sua(kq, ten_nguoi={n: (st.session_state.get(khoa_ten(kq, n)) or "").strip() for n in cac_nhan})


def hien_ket_qua(kq):
    cac_cau = json.loads(Path(kq["transcript"]).read_text(encoding="utf-8"))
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

    thong_so = [f"<span>Dài <strong>{phut_doc_du(do_dai)}</strong></span>",
                f"<span><strong>{so_nguoi}</strong> người nói</span>",
                f"<span><strong>{so_viec}</strong> việc cần làm</span>"]
    if kq.get("tong_giay", 0) >= 5:   # mở lại kết quả cũ chỉ mất vài giây: không hiện cho đỡ gây hiểu nhầm
        thong_so.append(f"<span>Xử lý trong <strong>{phut_doc(kq['tong_giay'])}</strong></span>")
    st.markdown(f'<div class="dau"><h1>{e(ten_cuoc_hop(kq["transcript"]))}</h1></div>'
                f'<div class="thong-so" data-so-nguoi="{so_nguoi}">{"".join(thong_so)}</div>',
                unsafe_allow_html=True)

    hien_dai_nguoi_noi(kq, cac_cau, nhan, mau, do_dai)

    # key: giữ ô đang mở sau mỗi lần gõ tên (không có key thì trang chạy lại sẽ đóng ô)
    with st.expander("Đặt tên người nói", icon=":material/badge:", key="mo_dat_ten"):
        st.caption("Nghe lại vài câu rồi gõ tên thật (ví dụ Lan, thầy Minh). Tên tự lưu, hiện trong lời thoại "
                   "và file tải về.")
        cot = st.columns(min(4, len(mau)) or 1)
        for i, n in enumerate(mau):
            cot[i % len(cot)].text_input(f"Người {n}", key=khoa_ten(kq, n), placeholder=f"Người {n}",
                                         on_change=luu_ten_nguoi, args=(kq, list(mau)))

    if st.session_state["co_am_thanh"]:
        import chuyen_giong_noi as asr
        if asr.tep_chu_da_nghe(am_thanh).exists():
            with st.expander(f"Máy nhận ra {so_nguoi} người nói. Sai số người? Sửa ở đây",
                             icon=":material/group:", key="mo_chia_lai"):
                c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
                so_moi = c1.number_input("Số người có nói", min_value=1, max_value=30,
                                         value=max(1, int(so_nguoi)), step=1, key="so_nguoi_tach_lai")
                bam = c2.button("Chia lại người nói", key="nut_tach_lai")
                st.caption(f"Nhập đúng số người có nói trong cuộc họp. Máy chia lại câu cho từng người, không "
                           f"nghe lại từ đầu: mất khoảng {phut_doc(do_dai * HE_SO_TACH_BIET_SO_NGUOI)}.")
                if bam:
                    moi = chay_co_tien_do(am_thanh, int(so_moi), chi_tach_lai=True,
                                          uoc_tinh=do_dai * HE_SO_TACH_BIET_SO_NGUOI)
                    if moi is not None:
                        moi["am_thanh"] = am_thanh
                        ghi_ban_sua(moi, ten_nguoi=None)   # chia lại thì Người A, B... đã đổi, tên cũ không còn đúng
                        for n in mau:
                            st.session_state.pop(khoa_ten(kq, n), None)
                        st.session_state["ket_qua"] = moi
                        st.rerun()
        # autoplay giữ nguyên sau lần bấm đầu: trình phát không bị dựng lại (và không dừng) khi gõ tên, đổi tab...
        st.audio(str(am_thanh), start_time=st.session_state.get("nghe_tu", 0),
                 autoplay=st.session_state.get("tu_phat", False))

    # key: bấm nút nghe trong tab Lời thoại thì trang chạy lại nhưng vẫn ở tab đó
    tab1, tab2, tab3 = st.tabs(["Biên bản", "Lời thoại", "Tải về"], key="tab_ket_qua")
    with tab1:
        hien_bien_ban(kq, ket_qua, bool(ban_sua.get("bien_ban")))
    with tab2:
        hien_loi_thoai(kq, cac_cau, nhan, mau)
    with tab3:
        hien_tai_ve(kq, ket_qua, cac_cau, nhan, do_dai)


def hien_trang_trong():
    st.markdown(
        '<div class="trong"><h1>Biên bản họp từ file ghi âm</h1>'
        '<p class="dan">Đưa vào file ghi âm cuộc họp tiếng Việt. Máy nghe, nhận ra ai nói câu nào, rồi lập biên bản: '
        'nội dung chính, quyết định, việc cần làm và lịch họp sau.</p>'
        '<div class="cac-buoc">'
        '<div><b>1</b><span>Chọn file ghi âm ở cột bên trái, hoặc xem lại một cuộc họp đã làm.</span></div>'
        '<div><b>2</b><span>Bấm <strong>Lập biên bản</strong>. Máy báo đang làm gì và còn bao lâu.</span></div>'
        '<div><b>3</b><span>Đọc biên bản, nghe lại, tìm trong lời thoại và tải file về.</span></div>'
        '</div>'
        '<div class="ghi-chu">Mọi thứ chạy trên máy này, không gửi âm thanh đi đâu và không cần mạng.</div></div>',
        unsafe_allow_html=True)


# ======================================================================
# TRANG
# ======================================================================
def main():
    st.set_page_config(page_title="Biên bản họp", page_icon="📝", layout="wide", initial_sidebar_state="expanded")
    st.markdown(CSS, unsafe_allow_html=True)

    am_thanh, chep_loi = cac_file_co_san()
    with st.sidebar:
        st.markdown('<p class="ten-ung-dung">Biên bản họp</p>'
                    '<p class="mo-ta">Ghi âm tiếng Việt thành biên bản có tên người nói.</p>', unsafe_allow_html=True)
        st.markdown('<p class="buoc">Cuộc họp</p>', unsafe_allow_html=True)
        nguon = st.radio("Lấy từ đâu", NGUON, label_visibility="collapsed")
        duong_dan = None
        if nguon == NGUON[0]:
            tep = st.file_uploader("File ghi âm", type=[d.strip(".") for d in DUOI_AM_THANH],
                                   label_visibility="collapsed")
            if tep is not None:
                da_luu = st.session_state.setdefault("tep_da_luu", {})
                if tep.file_id not in da_luu or not Path(da_luu[tep.file_id]).exists():
                    da_luu[tep.file_id] = luu_tep_tai_len(THU_MUC_AM_THANH, tep.name, tep.getbuffer())
                duong_dan = Path(da_luu[tep.file_id])
                if duong_dan.name != Path(tep.name).name:
                    st.caption(f"Đã có file khác cùng tên, file này được lưu thành {duong_dan.name}.")
        elif nguon == NGUON[1]:
            if am_thanh:
                duong_dan = st.selectbox("File", am_thanh, format_func=lambda p: p.name)
            else:
                st.caption("Chưa có file nào. Chọn “Tải file ghi âm mới” để thêm.")
        else:
            if chep_loi:
                duong_dan = st.selectbox("Chọn cuộc họp", chep_loi, format_func=ten_cuoc_hop,
                                         help="Mới làm gần nhất ở trên cùng. Mở ra chỉ mất vài giây.")
            else:
                st.caption("Chưa có cuộc họp nào. Tải một file ghi âm lên để bắt đầu.")

        so_nguoi, uoc_tinh = 0, 0.0
        if nguon != NGUON[2]:
            with st.expander("Tuỳ chọn: số người nói"):
                so_nguoi = st.number_input("Số người có nói (0 = máy tự đếm)", min_value=0, max_value=30, value=0,
                                           step=1)
                st.caption("Nên để 0: máy tự đếm đúng trên các cuộc họp thật đã thử. Chỉ nhập khi biết chắc và "
                           "ai cũng nói nhiều. Nếu có người chỉ nói một hai câu, nhập số dễ làm máy chia sai.")
            if duong_dan is not None:
                giay = do_dai_am_thanh(duong_dan)
                if giay:
                    import tach_nguoi_noi as tnn
                    he_so_tach = HE_SO_TACH_BIET_SO_NGUOI if (so_nguoi and tnn.doc_toc_do_may().get(
                        "buoc_biet_so_nguoi")) else HE_SO_TACH
                    uoc_tinh = giay * (HE_SO_NGHE + he_so_tach)
                    st.markdown(f'<p class="uoc-tinh">File dài {phut_doc_du(giay)}. Lập biên bản mất khoảng '
                                f'{phut_doc(uoc_tinh)}.</p>', unsafe_allow_html=True)
        bam = st.button("Mở biên bản" if nguon == NGUON[2] else "Lập biên bản", type="primary",
                        disabled=duong_dan is None, width="stretch")

    if bam and duong_dan is not None:
        kq = chay_co_tien_do(duong_dan, int(so_nguoi), uoc_tinh=uoc_tinh)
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
