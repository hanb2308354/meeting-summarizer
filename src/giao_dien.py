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
DUOI_AM_THANH = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".webm"}
# Màu từng người nói: 8 màu dễ phân biệt, chữ màu đều đọc rõ trên nền trắng (độ tương phản >= 4,5:1)
MAU_NGUOI = ["#2459C7", "#C2410C", "#15803D", "#A21CAF", "#0E7490", "#A16207", "#BE123C", "#57534E"]
# Ước tính thời gian chạy (lần độ dài file), đo trên laptop 2 nhân của nhóm khi máy không chạy việc khác
HE_SO_NGHE = 2.9   # 01/11, 3 họp thật 5-20 phút: 2,5 / 3,2 / 2,9
HE_SO_TACH = 2.3   # 01/11, máy tự đoán số người trên họp 14-20 phút: 2,26 / 2,27
HE_SO_TACH_BIET_SO_NGUOI = 0.9
TEN_BUOC = {
    "nghe": "Nghe và chép lời",
    "segmentation": "Tách người nói: tìm chỗ có người nói",
    "speaker_counting": "Tách người nói: đếm số người",
    "embeddings": "Tách người nói: nhận đặc trưng giọng",
    "discrete_diarization": "Tách người nói: gán người",
}
NGUON = ["Tải file ghi âm lên", "File ghi âm có sẵn", "Kết quả đã chạy trước"]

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

/* Biên bản */
.tom-tat { font-size: 1.06rem; line-height: 1.7; max-width: 68ch; margin: 0 0 1.6rem; }
.muc { font-size: 1.05rem; font-weight: 600; margin: 1.6rem 0 .6rem; color: var(--chu); }
.muc:first-child { margin-top: 0; }
.muc small { color: var(--phu); font-weight: 400; margin-left: .4rem; }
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


# ======================================================================
# CHẠY
# ======================================================================
def chay_co_tien_do(duong_dan, so_nguoi, chi_tach_lai=False):
    khung = st.status("Đang tách lại người nói..." if chi_tach_lai else "Đang lập biên bản...", expanded=True)
    thanh = khung.progress(0.0, text="Chuẩn bị")
    bd = time.time()

    def bao(dong):
        khung.write(dong)

    def theo_doi(buoc, xong, tong):
        if not tong:
            return
        ty_le = min(max(float(xong) / float(tong), 0.0), 1.0)
        ten = TEN_BUOC.get(buoc, buoc)
        if buoc == "nghe":
            chu_tien_do = f"{ten}: {gio(xong)} / {gio(tong)} (đã chạy {gio(time.time() - bd)})"
        else:
            chu_tien_do = f"{ten}: {ty_le:.0%} (đã chạy {gio(time.time() - bd)})"
        thanh.progress(ty_le, text=chu_tien_do)

    try:
        kq = he_thong.chay(duong_dan, so_nguoi=so_nguoi or None, bao=bao, an_chi_tiet=True, theo_doi=theo_doi,
                           chi_tach_lai_nguoi=chi_tach_lai)
    except Exception as loi:
        khung.update(label=f"Không chạy được: {loi}", state="error")
        st.exception(loi)
        return None
    thanh.progress(1.0, text="Xong")
    khung.update(label=f"Đã xong sau {gio(time.time() - bd)}", state="complete", expanded=False)
    kq["tong_giay"] = time.time() - bd
    return kq


# ======================================================================
# HIỂN THỊ KẾT QUẢ
# ======================================================================
def hien_dai_nguoi_noi(cac_cau, nhan, mau, do_dai):
    """Dải ngang theo thời gian cuộc họp, mỗi đoạn tô màu người đang nói; dưới là phần trăm thời gian nói."""
    if do_dai <= 0:
        return
    doan, thoi_luong = [], {}
    for c in cac_cau:
        n = nhan[str(c.get("speaker", "A"))]
        dai = max(0.0, c["end"] - c["start"])
        thoi_luong[n] = thoi_luong.get(n, 0) + dai
        doan.append(f'<i style="left:{c["start"] / do_dai * 100:.3f}%;width:{dai / do_dai * 100:.3f}%;'
                    f'background:{mau[n]}" title="Người {e(n)}, {gio(c["start"])}"></i>')
    tong = sum(thoi_luong.values()) or 1
    chu_giai = "".join(
        f'<span><i style="background:{mau[n]}"></i>Người {e(n)} <em>{thoi_luong.get(n, 0) / tong:.0%}</em></span>'
        for n in mau)
    moc = "".join(f'<span class="so-gio">{gio(do_dai * k / 4)}</span>' for k in range(5))
    st.markdown(f'<div class="dai" role="img" aria-label="Thời gian nói của từng người">{"".join(doan)}</div>'
                f'<div class="truc">{moc}</div><div class="chu-giai">{chu_giai}</div>', unsafe_allow_html=True)


def hien_bien_ban(ket_qua):
    trai, phai = st.columns([3, 2], gap="large")
    with trai:
        st.markdown('<div class="muc">Nội dung chính</div>', unsafe_allow_html=True)
        tom_tat = ket_qua.get("summary")
        st.markdown(f'<p class="tom-tat">{e(tom_tat)}</p>' if tom_tat
                    else '<p class="rong">Chưa tóm tắt được nội dung.</p>', unsafe_allow_html=True)

        quyet = ket_qua.get("decisions") or []
        khoi = [f'<div class="muc">Quyết định<small>{len(quyet)}</small></div>' if quyet
                else '<div class="muc">Quyết định</div>']
        khoi += [f'<div class="quyet"><span class="luc so-gio">{gio(q.get("start"))}</span>{e(q.get("text", ""))}</div>'
                 for q in quyet] or ['<p class="rong">Cuộc họp không có quyết định nào được chốt rõ.</p>']
        st.markdown("".join(khoi), unsafe_allow_html=True)

    with phai:
        viec = ket_qua.get("tasks") or []
        khoi = [f'<div class="muc">Việc cần làm<small>{len(viec)}</small></div>']
        for v in viec:
            ai = v.get("owner")
            han = v.get("deadline")
            khoi.append(
                f'<div class="viec"><span class="luc so-gio">{gio(v.get("start"))}</span>'
                f'<span class="ten">{e(v.get("task", ""))}</span><span class="phu">'
                + (f'<span class="the">{e(ai)}</span>' if ai else '<span class="the chua-ro">Chưa rõ ai làm</span>')
                + (f'<span class="the">Hạn {e(han)}</span>' if han else '<span class="the chua-ro">Chưa có hạn</span>')
                + '</span></div>')
        if not viec:
            khoi.append('<p class="rong">Không có việc nào được giao.</p>')

        hop = ket_qua.get("next_meeting") or {}
        khoi.append('<div class="muc">Cuộc họp tiếp theo</div>')
        if hop.get("time") or hop.get("place"):
            khoi.append(f'<div class="hop-sau"><span>Thời gian</span>{e(hop.get("time") or "Chưa rõ")}<br>'
                        f'<span>Địa điểm</span>{e(hop.get("place") or "Chưa rõ")}</div>')
        else:
            khoi.append('<p class="rong">Không hẹn buổi họp sau.</p>')
        st.markdown("".join(khoi), unsafe_allow_html=True)


def hien_loi_thoai(cac_cau, nhan, mau):
    # Gộp các câu liền nhau của cùng một người thành một đoạn (tối đa ~40 giây cho dễ đọc)
    luot = []
    for c in cac_cau:
        n = nhan[str(c.get("speaker", "A"))]
        if luot and luot[-1]["nguoi"] == n and c["start"] - luot[-1]["end"] < 2 \
                and c["end"] - luot[-1]["start"] < 40:
            luot[-1]["text"] += " " + chu(c)
            luot[-1]["end"] = c["end"]
        else:
            luot.append({"nguoi": n, "start": c["start"], "end": c["end"], "text": chu(c)})

    c1, c2 = st.columns([2, 3], gap="medium")
    tim = c1.text_input("Tìm trong lời thoại", placeholder="Ví dụ: hạn chót, báo cáo", key="tim_loi_thoai").strip()
    chon = c2.pills("Người nói", list(mau), default=list(mau), selection_mode="multi",
                    format_func=lambda n: f"Người {n}", key="loc_nguoi") or []

    mau_tim = re.compile(re.escape(tim), re.IGNORECASE) if tim else None
    khoi = []
    for l in luot:
        if l["nguoi"] not in chon or (mau_tim and not mau_tim.search(l["text"])):
            continue
        noi_dung = e(l["text"])
        if mau_tim:
            noi_dung = re.sub(re.escape(e(tim)), lambda m: f"<mark>{m.group(0)}</mark>", noi_dung, flags=re.IGNORECASE)
        m = mau[l["nguoi"]]
        khoi.append(f'<div class="luot"><span class="luc so-gio">{gio(l["start"])}</span>'
                    f'<div class="noi" style="border-color:{m}"><span class="ai" style="color:{m}">'
                    f'Người {e(l["nguoi"])}</span>{noi_dung}</div></div>')
    if tim:
        st.caption(f"{len(khoi)} đoạn có “{tim}”." if khoi else f"Không đoạn nào có “{tim}”. Thử từ khác.")
    elif not khoi:
        st.caption("Chọn ít nhất một người nói để xem lời thoại.")
    st.markdown("".join(khoi), unsafe_allow_html=True)


def hien_tai_ve(kq):
    for nhan, mo_ta, khoa, kieu in (
            ("Biên bản (.md)", "Mở được bằng mọi trình soạn thảo, dán thẳng vào báo cáo.", "ket_qua_md", "text/markdown"),
            ("Biên bản (.json)", "Dữ liệu có cấu trúc cho chương trình khác đọc.", "ket_qua_json", "application/json"),
            ("Lời thoại có người nói (.json)", "Từng câu kèm người nói và mốc thời gian.", "transcript", "application/json")):
        tep = Path(kq[khoa])
        if tep.exists():
            c1, c2 = st.columns([2, 3], vertical_alignment="center")
            c1.download_button(nhan, tep.read_bytes(), file_name=tep.name, mime=kieu, key=khoa, width="stretch")
            c2.caption(mo_ta)
    if kq.get("thoi_gian"):
        st.caption("Thời gian từng bước: " + ", ".join(f"{k} {gio(v)}" for k, v in kq["thoi_gian"].items()))


def hien_ket_qua(kq):
    cac_cau = json.loads(Path(kq["transcript"]).read_text(encoding="utf-8"))
    ket_qua = kq["ket_qua"]
    nhan = nhan_hien_thi(cac_cau)
    mau = bang_mau(nhan)
    so_nguoi = len(mau)
    do_dai = max((c["end"] for c in cac_cau), default=0)
    so_viec = len(ket_qua.get("tasks") or [])

    thong_so = [f"<span>Dài <strong class='so-gio'>{gio(do_dai)}</strong></span>",
                f"<span><strong>{so_nguoi}</strong> người nói</span>",
                f"<span><strong>{so_viec}</strong> việc cần làm</span>"]
    if kq.get("tong_giay"):
        thong_so.append(f"<span>Xử lý trong <strong>{phut_doc(kq['tong_giay'])}</strong></span>")
    st.markdown(f'<div class="dau"><h1>{e(Path(kq["transcript"]).stem.replace("_", " "))}</h1></div>'
                f'<div class="thong-so" data-so-nguoi="{so_nguoi}">{"".join(thong_so)}</div>',
                unsafe_allow_html=True)

    hien_dai_nguoi_noi(cac_cau, nhan, mau, do_dai)

    am_thanh = kq.get("am_thanh")
    if am_thanh and Path(am_thanh).exists():
        import chuyen_giong_noi as asr
        if asr.tep_chu_da_nghe(am_thanh).exists():
            with st.expander(f"Máy nhận ra {so_nguoi} người. Chưa đúng? Tách lại người nói"):
                c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
                so_moi = c1.number_input("Số người có nói", min_value=1, max_value=30,
                                         value=max(1, int(so_nguoi)), step=1, key="so_nguoi_tach_lai")
                bam = c2.button("Tách lại người nói", key="nut_tach_lai")
                st.caption(f"Chỉ chạy lại phần tách người nói, không nghe lại: khoảng "
                           f"{phut_doc(do_dai * HE_SO_TACH_BIET_SO_NGUOI)}.")
                if bam:
                    moi = chay_co_tien_do(am_thanh, int(so_moi), chi_tach_lai=True)
                    if moi is not None:
                        moi["am_thanh"] = am_thanh
                        st.session_state["ket_qua"] = moi
                        st.rerun()
        st.audio(str(am_thanh))

    tab1, tab2, tab3 = st.tabs(["Biên bản", "Lời thoại", "Tải về"])
    with tab1:
        hien_bien_ban(ket_qua)
    with tab2:
        hien_loi_thoai(cac_cau, nhan, mau)
    with tab3:
        hien_tai_ve(kq)


def hien_trang_trong():
    st.markdown(
        '<div class="trong"><h1>Biên bản họp từ file ghi âm</h1>'
        '<p class="dan">Đưa vào file ghi âm cuộc họp tiếng Việt. Máy nghe, nhận ra ai nói câu nào, rồi lập biên bản: '
        'nội dung chính, quyết định, việc cần làm và lịch họp sau.</p>'
        '<div class="cac-buoc">'
        '<div><b>1</b><span>Chọn file ghi âm ở cột bên trái, hoặc mở một kết quả đã chạy trước.</span></div>'
        '<div><b>2</b><span>Bấm <strong>Lập biên bản</strong>. Máy báo tiến độ từng bước trong lúc chạy.</span></div>'
        '<div><b>3</b><span>Đọc biên bản, nghe lại, tìm trong lời thoại và tải file về.</span></div>'
        '</div>'
        '<div class="ghi-chu">Mọi thứ chạy trên máy này, không gửi âm thanh đi đâu và không cần mạng.</div></div>',
        unsafe_allow_html=True)


# ======================================================================
# TRANG
# ======================================================================
def main():
    st.set_page_config(page_title="Biên bản họp", page_icon="📝", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)

    am_thanh, chep_loi = cac_file_co_san()
    with st.sidebar:
        st.markdown('<p class="ten-ung-dung">Biên bản họp</p>'
                    '<p class="mo-ta">Ghi âm tiếng Việt thành biên bản có tên người nói.</p>', unsafe_allow_html=True)
        st.markdown('<p class="buoc">Cuộc họp</p>', unsafe_allow_html=True)
        nguon = st.radio("Lấy từ đâu", NGUON, label_visibility="collapsed",
                         help="“Kết quả đã chạy trước”: dùng lời thoại đã có, chỉ lập lại biên bản (vài giây).")
        duong_dan = None
        if nguon == NGUON[0]:
            tep = st.file_uploader("File ghi âm", type=[d.strip(".") for d in DUOI_AM_THANH],
                                   label_visibility="collapsed")
            if tep is not None:
                THU_MUC_AM_THANH.mkdir(parents=True, exist_ok=True)
                duong_dan = THU_MUC_AM_THANH / Path(tep.name).name
                if not duong_dan.exists() or duong_dan.stat().st_size != tep.size:
                    duong_dan.write_bytes(tep.getbuffer())
        elif nguon == NGUON[1]:
            if am_thanh:
                duong_dan = st.selectbox("File", am_thanh, format_func=lambda p: p.name)
            else:
                st.caption("Chưa có file nào trong data/audio/. Chọn “Tải file ghi âm lên” để thêm.")
        else:
            if chep_loi:
                duong_dan = st.selectbox("Cuộc họp đã chạy", chep_loi, format_func=lambda p: p.stem)
            else:
                st.caption("Chưa có kết quả nào. Chạy một file ghi âm trước.")

        so_nguoi = 0
        if nguon != NGUON[2]:
            with st.expander("Ép đúng số người nói"):
                so_nguoi = st.number_input(
                    "Số người có nói", min_value=0, max_value=30, value=0, step=1,
                    help="Để 0 thì máy tự đếm (khuyên dùng: đúng 97–99% trên 3 cuộc họp thật). Chỉ nhập khi chắc "
                         "chắn và ai cũng nói khá nhiều: có người chỉ nói một hai câu thì ép số người dễ làm máy tách "
                         "đôi một người nói nhiều.")
            if duong_dan is not None:
                giay = do_dai_am_thanh(duong_dan)
                if giay:
                    import tach_nguoi_noi as tnn
                    he_so_tach = HE_SO_TACH_BIET_SO_NGUOI if (so_nguoi and tnn.doc_toc_do_may().get(
                        "buoc_biet_so_nguoi")) else HE_SO_TACH
                    st.markdown(f'<p class="uoc-tinh">File dài {gio(giay)}. Lập biên bản mất khoảng '
                                f'{phut_doc(giay * (HE_SO_NGHE + he_so_tach))}.</p>', unsafe_allow_html=True)
        bam = st.button("Mở kết quả" if nguon == NGUON[2] else "Lập biên bản", type="primary",
                        disabled=duong_dan is None, width="stretch")

    if bam and duong_dan is not None:
        kq = chay_co_tien_do(duong_dan, int(so_nguoi))
        if kq is not None:
            kq["am_thanh"] = duong_dan if Path(duong_dan).suffix.lower() in DUOI_AM_THANH \
                else tim_am_thanh(Path(duong_dan).stem)
            st.session_state["ket_qua"] = kq

    if "ket_qua" in st.session_state:
        hien_ket_qua(st.session_state["ket_qua"])
    else:
        hien_trang_trong()


if __name__ == "__main__":
    main()
