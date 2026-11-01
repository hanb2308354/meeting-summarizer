# -*- coding: utf-8 -*-
"""
Giao diện demo: chọn / tải file ghi âm cuộc họp -> bản chép lời có người nói + tóm tắt, quyết định,
việc cần làm, lịch họp sau. Chạy trên máy, không cần mạng (các mô hình đã tải sẵn về máy).

    pip install -r requirements_giao_dien.txt
    streamlit run src/giao_dien.py

Giao diện chỉ gọi src/chay_he_thong.chay(), nên kết quả giống hệt chạy bằng dòng lệnh.
File bản chép lời (.json) có sẵn trong data/transcripts/ chạy ngay (bỏ bước nghe, vài giây):
dùng cho cuộc họp dài đã chạy trước, còn đoạn ngắn thì chạy trực tiếp trước mặt người xem.
"""
import html
import json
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
MAU_NGUOI = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#db2777", "#0891b2", "#65a30d"]
# Ước tính thời gian chạy (lần độ dài file), đo trên laptop 2 nhân của nhóm khi máy không chạy việc khác
# (27/10, họp thật 5,4 phút, cả hệ thống 1.108 giây): nghe 2,5 lần; tách người nói 1,8 lần, còn 0,9 lần khi
# nhập số người (bước riêng đã qua phép kiểm trên 9 hội thoại).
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


def gio(giay):
    giay = int(giay or 0)
    return f"{giay // 3600}:{giay // 60 % 60:02d}:{giay % 60:02d}" if giay >= 3600 else f"{giay // 60:02d}:{giay % 60:02d}"


def nhan_hien_thi(cac_cau):
    """Nhãn A, B, C theo thứ tự lên tiếng (file cũ ghi SPEAKER_00... cũng hiện thành A, B)."""
    bang = {}
    for c in cac_cau:
        n = str(c.get("speaker", "A"))
        if n not in bang:
            bang[n] = n if len(n) <= 3 else chr(ord("A") + len(bang))
    return bang


def cac_file_co_san():
    am_thanh = sorted(p for p in THU_MUC_AM_THANH.glob("*") if p.suffix.lower() in DUOI_AM_THANH) \
        if THU_MUC_AM_THANH.exists() else []
    chep_loi = sorted(THU_MUC_CHEP_LOI.glob("*.json")) if THU_MUC_CHEP_LOI.exists() else []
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


# ======================================================================
# CHẠY
# ======================================================================
def chay_co_tien_do(duong_dan, so_nguoi, chi_tach_lai=False):
    khung = st.status("Đang xử lý...", expanded=True)
    thanh = khung.progress(0.0, text="Chuẩn bị")
    bd = time.time()
    dong_bao = []

    def bao(dong):
        dong_bao.append(dong)
        khung.write(dong)

    def theo_doi(buoc, xong, tong):
        if not tong:
            return
        ty_le = min(max(float(xong) / float(tong), 0.0), 1.0)
        ten = TEN_BUOC.get(buoc, buoc)
        if buoc == "nghe":
            chu = f"{ten}: {gio(xong)} / {gio(tong)} (đã chạy {gio(time.time() - bd)})"
        else:
            chu = f"{ten}: {ty_le:.0%} (đã chạy {gio(time.time() - bd)})"
        thanh.progress(ty_le, text=chu)

    try:
        kq = he_thong.chay(duong_dan, so_nguoi=so_nguoi or None, bao=bao, an_chi_tiet=True, theo_doi=theo_doi,
                           chi_tach_lai_nguoi=chi_tach_lai)
    except Exception as loi:
        khung.update(label=f"Lỗi: {loi}", state="error")
        st.exception(loi)
        return None
    thanh.progress(1.0, text="Xong")
    khung.update(label=f"Xong sau {gio(time.time() - bd)}", state="complete", expanded=False)
    kq["tong_giay"] = time.time() - bd
    return kq


# ======================================================================
# HIỂN THỊ
# ======================================================================
def hien_tom_tat(ket_qua, cac_cau):
    st.subheader("Nội dung chính")
    st.write(ket_qua.get("summary") or "_(không có)_")

    st.subheader("Quyết định")
    if ket_qua.get("decisions"):
        for q in ket_qua["decisions"]:
            st.markdown(f"- `{gio(q.get('start'))}` {q['text']}")
    else:
        st.caption("Không tìm thấy quyết định nào.")

    st.subheader("Việc cần làm")
    if ket_qua.get("tasks"):
        st.dataframe(
            [{"Lúc": gio(v.get("start")), "Việc": v.get("task"), "Người phụ trách": v.get("owner") or "Chưa rõ",
              "Hạn chót": v.get("deadline") or "Chưa rõ"} for v in ket_qua["tasks"]],
            hide_index=True, width="stretch")
    else:
        st.caption("Không tìm thấy việc cần làm nào.")

    st.subheader("Cuộc họp tiếp theo")
    hop = ket_qua.get("next_meeting") or {}
    if hop.get("time") or hop.get("place"):
        st.markdown(f"- Thời gian: {hop.get('time') or 'Chưa rõ'}\n- Địa điểm: {hop.get('place') or 'Chưa rõ'}")
    else:
        st.caption("Không nhắc tới cuộc họp tiếp theo.")


def hien_chep_loi(cac_cau):
    bang = nhan_hien_thi(cac_cau)
    mau = {n: MAU_NGUOI[i % len(MAU_NGUOI)] for i, n in enumerate(dict.fromkeys(bang.values()))}
    # Gộp các câu liền nhau của cùng một người thành một đoạn (tối đa ~40 giây)
    luot = []
    for c in cac_cau:
        n = bang[str(c.get("speaker", "A"))]
        if luot and luot[-1]["nguoi"] == n and c["start"] - luot[-1]["end"] < 2 \
                and c["end"] - luot[-1]["start"] < 40:   # lượt dài quá thì xuống đoạn mới cho dễ đọc
            luot[-1]["text"] += " " + c["text"].strip()
            luot[-1]["end"] = c["end"]
        else:
            luot.append({"nguoi": n, "start": c["start"], "end": c["end"], "text": c["text"].strip()})
    loc = st.multiselect("Chỉ xem người", list(mau), default=list(mau))
    khoi = []
    for l in luot:
        if l["nguoi"] not in loc:
            continue
        m = mau[l["nguoi"]]
        khoi.append(
            f'<div style="display:flex;gap:12px;margin:0 0 10px 0">'
            f'<div style="min-width:64px;text-align:right;color:#6b7280;font-size:0.85em;padding-top:2px">'
            f'{gio(l["start"])}</div>'
            f'<div style="border-left:4px solid {m};padding-left:10px">'
            f'<span style="color:{m};font-weight:600">Người {l["nguoi"]}</span><br>'
            f'{html.escape(l["text"])}</div></div>')
    st.markdown("".join(khoi) or "_(không có câu nào)_", unsafe_allow_html=True)


def hien_ket_qua(kq):
    cac_cau = json.loads(Path(kq["transcript"]).read_text(encoding="utf-8"))
    ket_qua = kq["ket_qua"]
    so_nguoi = len(set(nhan_hien_thi(cac_cau).values()))
    do_dai = max((c["end"] for c in cac_cau), default=0)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Độ dài", gio(do_dai))
    c2.metric("Số người nói", so_nguoi)
    c3.metric("Việc cần làm", len(ket_qua.get("tasks") or []))
    c4.metric("Thời gian xử lý", gio(kq.get("tong_giay", 0)))

    am_thanh = kq.get("am_thanh")
    if am_thanh and Path(am_thanh).exists():
        st.audio(str(am_thanh))
        import chuyen_giong_noi as asr
        if asr.tep_chu_da_nghe(am_thanh).exists():
            with st.expander(f"Máy tách ra {so_nguoi} người. Chưa đúng? Tách lại người nói"):
                so_moi = st.number_input("Số người có nói", min_value=1, max_value=30,
                                         value=max(1, int(so_nguoi)), step=1, key="so_nguoi_tach_lai")
                st.caption("Chỉ chạy lại phần tách người nói (khoảng 1 lần độ dài file), không phải nghe lại.")
                if st.button("Tách lại", key="nut_tach_lai"):
                    moi = chay_co_tien_do(am_thanh, int(so_moi), chi_tach_lai=True)
                    if moi is not None:
                        moi["am_thanh"] = am_thanh
                        st.session_state["ket_qua"] = moi
                        st.rerun()

    tab1, tab2, tab3 = st.tabs(["Tóm tắt", "Bản chép lời", "Tải về"])
    with tab1:
        hien_tom_tat(ket_qua, cac_cau)
    with tab2:
        hien_chep_loi(cac_cau)
    with tab3:
        for nhan, khoa, kieu in (("Bản tóm tắt (.md)", "ket_qua_md", "text/markdown"),
                                 ("Bản tóm tắt (.json)", "ket_qua_json", "application/json"),
                                 ("Bản chép lời có người nói (.json)", "transcript", "application/json")):
            tep = Path(kq[khoa])
            if tep.exists():
                st.download_button(nhan, tep.read_bytes(), file_name=tep.name, mime=kieu, key=khoa)
        if kq.get("thoi_gian"):
            st.caption("Thời gian từng bước: " + ", ".join(f"{k} {gio(v)}" for k, v in kq["thoi_gian"].items()))


# ======================================================================
# TRANG
# ======================================================================
def main():
    st.set_page_config(page_title="Tóm tắt cuộc họp", page_icon="📝", layout="wide")
    st.title("Tóm tắt cuộc họp")
    st.caption("Ghi âm cuộc họp tiếng Việt → bản chép lời có người nói → tóm tắt, quyết định, việc cần làm.")

    am_thanh, chep_loi = cac_file_co_san()
    with st.sidebar:
        st.header("Đầu vào")
        nguon = st.radio("Nguồn", ["Tải file ghi âm lên", "File ghi âm có sẵn", "Kết quả đã chạy trước"],
                         help="“Kết quả đã chạy trước”: dùng bản chép lời đã có, chỉ chạy lại phần tóm tắt (vài giây).")
        duong_dan = None
        if nguon == "Tải file ghi âm lên":
            tep = st.file_uploader("File ghi âm", type=[d.strip(".") for d in DUOI_AM_THANH])
            if tep is not None:
                THU_MUC_AM_THANH.mkdir(parents=True, exist_ok=True)
                duong_dan = THU_MUC_AM_THANH / Path(tep.name).name
                if not duong_dan.exists() or duong_dan.stat().st_size != tep.size:
                    duong_dan.write_bytes(tep.getbuffer())
        elif nguon == "File ghi âm có sẵn":
            if am_thanh:
                duong_dan = st.selectbox("File", am_thanh, format_func=lambda p: p.name)
            else:
                st.info("Chưa có file nào trong data/audio/.")
        else:
            if chep_loi:
                duong_dan = st.selectbox("Bản chép lời", chep_loi, format_func=lambda p: p.stem)
            else:
                st.info("Chưa có bản chép lời nào trong data/transcripts/.")

        so_nguoi = 0
        if nguon != "Kết quả đã chạy trước":
            st.caption("Máy tự đoán số người nói (đo trên 3 cuộc họp thật: 97–99% chữ gán đúng người).")
            with st.expander("Nâng cao: ép đúng số người nói"):
                so_nguoi = st.number_input("Số người có nói", min_value=0, max_value=30, value=0, step=1,
                                           help="0 = để máy tự đoán (khuyên dùng). Chỉ nhập khi chắc chắn và mọi "
                                                "người đều nói khá nhiều: người chỉ nói một hai câu thì ép số người "
                                                "có thể làm máy tách đôi một người nói nhiều.")
            if duong_dan is not None:
                giay = do_dai_am_thanh(duong_dan)
                if giay:
                    import tach_nguoi_noi as tnn
                    he_so_tach = HE_SO_TACH_BIET_SO_NGUOI if (so_nguoi and tnn.doc_toc_do_may().get(
                        "buoc_biet_so_nguoi")) else HE_SO_TACH
                    st.caption(f"Độ dài {gio(giay)}, ước tính chạy khoảng "
                               f"{gio(giay * (HE_SO_NGHE + he_so_tach))}.")
        bam = st.button("Chạy", type="primary", disabled=duong_dan is None, width="stretch")

    if bam and duong_dan is not None:
        kq = chay_co_tien_do(duong_dan, int(so_nguoi))
        if kq is not None:
            kq["am_thanh"] = duong_dan if Path(duong_dan).suffix.lower() in DUOI_AM_THANH \
                else tim_am_thanh(Path(duong_dan).stem)
            st.session_state["ket_qua"] = kq

    if "ket_qua" in st.session_state:
        hien_ket_qua(st.session_state["ket_qua"])
    else:
        st.info("Chọn file ở cột bên trái rồi bấm **Chạy**.")


if __name__ == "__main__":
    main()
