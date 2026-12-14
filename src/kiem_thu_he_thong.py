# -*- coding: utf-8 -*-
"""
Kiểm thử nối cả hệ thống (src/chay_he_thong.py) và giao diện (src/giao_dien.py), không cần model nghe:
dùng một bản chép lời có sẵn, chạy tiếp làm sạch + tóm tắt, kiểm tra đủ file và đủ mục kết quả.
Chạy vài giây. File tạm được xóa sau khi chạy.

    python src/kiem_thu_he_thong.py
"""
import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

THU_MUC_SRC = Path(__file__).resolve().parent
# Không đụng cấu hình thật của máy (che_do = kaggle sẽ gửi lên Kaggle thật): dùng cấu hình tạm che_do = mo_phong.
_TAM_CH = Path(tempfile.mkdtemp(prefix="kt_he_thong_")) / "nlp_moi.json"
_TAM_CH.write_text(json.dumps({"che_do": "mo_phong"}), encoding="utf-8")
os.environ["NLP_MOI_CAU_HINH"] = str(_TAM_CH)
sys.path.insert(0, str(THU_MUC_SRC))
import chay_he_thong as he_thong  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

THU_MUC_GOC = he_thong.THU_MUC_GOC
TEN_TAM = "kiem_thu_he_thong_tam"
MAU = [
    {"speaker": "A", "start": 0.0, "end": 3.0, "text": "Hôm nay mình họp để chia việc cho tuần sau."},
    {"speaker": "B", "start": 3.2, "end": 7.5, "text": "Bạn Lan làm phần giao diện, hạn chót là thứ sáu."},
    {"speaker": "A", "start": 7.8, "end": 11.0, "text": "Mình đã chốt là dùng React cho phần giao diện."},
    {"speaker": "B", "start": 11.2, "end": 15.0, "text": "Buổi họp sau là tối thứ tư lúc 8 giờ trên Google Meet."},
]
CAC_TEP_TAM = [THU_MUC_GOC / "data" / "transcripts" / f"{TEN_TAM}.json",
               THU_MUC_GOC / "data" / "processed" / f"{TEN_TAM}.json",
               THU_MUC_GOC / "outputs" / f"{TEN_TAM}.json",
               THU_MUC_GOC / "outputs" / f"{TEN_TAM}.md",
               THU_MUC_GOC / "data" / "tam" / "hoi_thoai_sua" / f"{TEN_TAM}.json",
               THU_MUC_GOC / "data" / "tam" / "ban_sua" / f"{TEN_TAM}.json"]
CAC_CA = []


def ca(ham):
    CAC_CA.append(ham)
    return ham


def don_dep():
    for tep in CAC_TEP_TAM:
        tep.unlink(missing_ok=True)


@ca
def chay_ca_he_thong_tu_ban_chep_loi():
    tep = CAC_TEP_TAM[0]
    tep.parent.mkdir(parents=True, exist_ok=True)
    tep.write_text(json.dumps(MAU, ensure_ascii=False), encoding="utf-8")
    dong = []
    kq = he_thong.chay(tep, bao=dong.append, an_chi_tiet=True)
    for khoa in ("transcript", "van_ban_sach", "ket_qua_json", "ket_qua_md"):
        if not Path(kq[khoa]).exists():
            return f"thiếu file {khoa}: {kq[khoa]}"
    ket_qua = kq["ket_qua"]
    for khoa in ("summary", "decisions", "tasks", "next_meeting"):
        if khoa not in ket_qua:
            return f"kết quả thiếu mục {khoa}"
    if not ket_qua["summary"]:
        return "tóm tắt rỗng"
    sach = json.loads(Path(kq["van_ban_sach"]).read_text(encoding="utf-8"))
    if [c["speaker"] for c in sach] != ["A", "B", "A", "B"]:
        return f"làm sạch làm mất người nói: {[c.get('speaker') for c in sach]}"
    if dong[-1] != "Xong.":
        return f"báo tiến độ thiếu dòng cuối: {dong}"


@ca
def giao_dien_mo_duoc_va_hien_ket_qua():
    try:
        from streamlit.testing.v1 import AppTest
    except ImportError:
        return None   # máy chưa cài streamlit (requirements_giao_dien.txt): bỏ qua
    tep = CAC_TEP_TAM[0]
    if not tep.exists():
        tep.write_text(json.dumps(MAU, ensure_ascii=False), encoding="utf-8")
    at = AppTest.from_file(str(THU_MUC_SRC / "giao_dien.py"), default_timeout=120).run()
    if at.exception:
        return f"mở trang lỗi: {at.exception}"
    at.sidebar.radio[0].set_value("Cuộc họp đã xử lý").run()
    chon = at.sidebar.selectbox[0]
    ten_hien = TEN_TAM.replace("_", " ")   # giao diện hiện tên cuộc họp không có dấu gạch dưới
    if ten_hien not in chon.options:
        return f"không thấy bản chép lời tạm trong danh sách: {chon.options}"
    chon.set_value(next(p for p in THU_MUC_GOC.joinpath("data", "transcripts").glob("*.json") if p.stem == TEN_TAM))
    at.sidebar.button[0].click().run()
    if at.exception:
        return f"chạy trên giao diện lỗi: {at.exception}"
    trang = "".join(str(m.value) for m in at.markdown)
    if 'data-so-nguoi="2"' not in trang:
        return "số người nói hiện sai (phải là 2)"
    for muc in ("Nội dung chính", "Phân công công việc", "Quyết định", "Cuộc họp tiếp theo"):
        if muc not in trang:
            return f"biên bản thiếu mục {muc}"
    if "Người nói B" not in trang:
        return "lời thoại thiếu tên người nói"


def mo_ket_qua_tam():
    """Mở giao diện, chọn bản chép lời tạm, bấm Mở biên bản. Trả AppTest đã có kết quả."""
    from streamlit.testing.v1 import AppTest
    tep = CAC_TEP_TAM[0]
    if not tep.exists():
        tep.write_text(json.dumps(MAU, ensure_ascii=False), encoding="utf-8")
    at = AppTest.from_file(str(THU_MUC_SRC / "giao_dien.py"), default_timeout=120).run()
    at.sidebar.radio[0].set_value("Cuộc họp đã xử lý").run()
    at.sidebar.selectbox[0].set_value(tep.resolve() if tep.resolve() in at.sidebar.selectbox[0].options else tep).run()
    at.sidebar.button[0].click().run()
    return at


@ca
def giao_dien_luu_ten_nguoi_noi_va_ban_sua():
    """Đặt tên người nói và sửa biên bản: lưu ra file, mở lại trang vẫn còn, khôi phục được bản máy làm."""
    try:
        import streamlit.testing.v1  # noqa: F401
    except ImportError:
        return None
    tep_sua = CAC_TEP_TAM[-1]
    tep_sua.unlink(missing_ok=True)
    at = mo_ket_qua_tam()
    if at.exception:
        return f"mở kết quả lỗi: {at.exception}"
    next(o for o in at.text_input if o.label == "Người nói B").set_value("Lan").run()
    if '"B": "Lan"' not in (tep_sua.read_text(encoding="utf-8") if tep_sua.exists() else ""):
        return "tên người nói không được lưu ra file"
    next(t for t in at.toggle if t.label == "Sửa bản tóm tắt").set_value(True).run()
    next(t for t in at.text_area if t.label == "Nội dung chính").set_value("Tóm tắt sửa tay.")
    next(b for b in at.button if b.label == "Lưu thay đổi").click().run()
    if at.exception:
        return f"lưu biên bản lỗi: {at.exception}"
    luu = json.loads(tep_sua.read_text(encoding="utf-8"))
    if luu.get("bien_ban", {}).get("summary") != "Tóm tắt sửa tay." or luu.get("ten_nguoi", {}).get("B") != "Lan":
        return f"file bản sửa sai: {luu}"
    if len(luu["bien_ban"]["tasks"]) != 1 or luu["bien_ban"]["tasks"][0]["start"] is None:
        return f"việc cần làm bị mất khi lưu: {luu['bien_ban']['tasks']}"

    at = mo_ket_qua_tam()   # mở lại như phiên mới
    trang = "".join(str(m.value) for m in at.markdown)
    if "Tóm tắt sửa tay." not in trang or "Lan" not in trang:
        return "mở lại trang không còn bản sửa hoặc tên người nói"
    next(b for b in at.button if b.label == "Khôi phục bản gốc").click().run()
    if "Tóm tắt sửa tay." in "".join(str(m.value) for m in at.markdown):
        return "khôi phục bản máy làm không được"


@ca
def giao_dien_sua_hoi_thoai_roi_cap_nhat_tom_tat():
    """Sửa chữ một đoạn hội thoại -> lưu bản sửa (bản gốc giữ nguyên) -> cập nhật bản tóm tắt -> khôi phục."""
    try:
        import streamlit.testing.v1  # noqa: F401
    except ImportError:
        return None
    tep_sua = CAC_TEP_TAM[-2]
    tep_sua.unlink(missing_ok=True)
    CAC_TEP_TAM[-1].unlink(missing_ok=True)
    at = mo_ket_qua_tam()
    at.button(key="sua_luot_0").click().run()
    at.text_area(key="cau_0").set_value("Hôm nay mình họp để chia việc cho tháng sau.")
    next(b for b in at.button if b.label == "Lưu").click().run()
    if at.exception:
        return f"lưu chỉnh sửa lỗi: {at.exception}"
    if not tep_sua.exists() or "tháng sau" not in tep_sua.read_text(encoding="utf-8"):
        return "không ghi bản hội thoại đã sửa"
    if "tuần sau" not in CAC_TEP_TAM[0].read_text(encoding="utf-8"):
        return "bản hội thoại gốc bị thay đổi"
    if "tháng sau" not in "".join(str(m.value) for m in at.markdown):
        return "giao diện không hiện chữ đã sửa"
    at.button(key="cap_nhat_tom_tat").click().run()
    if at.exception:
        return f"cập nhật bản tóm tắt lỗi: {at.exception}"
    kq = at.session_state["ket_qua"]
    if Path(kq["transcript"]) != tep_sua or "tháng sau" not in Path(kq["van_ban_sach"]).read_text(encoding="utf-8"):
        return "bản tóm tắt không được tạo lại từ hội thoại đã sửa"
    at.button(key="khoi_phuc_hoi_thoai").click().run()
    if tep_sua.exists() or Path(at.session_state["ket_qua"]["transcript"]) != CAC_TEP_TAM[0].resolve():
        return "khôi phục hội thoại gốc không được"


@ca
def giao_dien_xem_va_sua_nguyen_van_tu_tab_tom_tat():
    """Nút Xem nguyên văn dưới công việc: mở đúng đoạn gốc, sửa, lưu thành bản hội thoại đã sửa."""
    try:
        import streamlit.testing.v1  # noqa: F401
    except ImportError:
        return None
    tep_sua = CAC_TEP_TAM[-2]
    tep_sua.unlink(missing_ok=True)
    CAC_TEP_TAM[-1].unlink(missing_ok=True)
    at = mo_ket_qua_tam()
    nut = [b for b in at.button if b.key and b.key.startswith("nv_viec_")]
    if not nut:
        return "không có nút Xem nguyên văn dưới công việc"
    nut[0].click().run()
    o = [t for t in at.text_area if t.key and t.key.startswith("cau_tt_viec_")]
    if not o:
        return "không mở được đoạn nguyên văn"
    if "Lan" not in o[0].value:
        return f"mở sai đoạn nguyên văn: {o[0].value}"
    o[0].set_value("Bạn Lan làm phần giao diện, hạn chót là thứ bảy.")
    next(b for b in at.button if b.label == "Lưu").click().run()
    if at.exception:
        return f"lưu lỗi: {at.exception}"
    if "thứ bảy" not in (tep_sua.read_text(encoding="utf-8") if tep_sua.exists() else ""):
        return "không lưu được nguyên văn đã sửa"
    if "thứ sáu" not in CAC_TEP_TAM[0].read_text(encoding="utf-8"):
        return "bản gốc bị thay đổi"
    tep_sua.unlink(missing_ok=True)
    CAC_TEP_TAM[-1].unlink(missing_ok=True)


@ca
def cac_ham_nho_cua_giao_dien():
    import tempfile
    import giao_dien as gd
    with tempfile.TemporaryDirectory() as tm:
        tm = Path(tm)
        a = gd.luu_tep_tai_len(tm, "hop.wav", b"aaa")
        b = gd.luu_tep_tai_len(tm, "hop.wav", b"bbbb")   # trùng tên, khác nội dung
        c = gd.luu_tep_tai_len(tm, "hop.wav", b"bbbb")   # tải lại đúng file đó
        ten = gd.ten_tep_chuan("hop.wav")                    # dạng YYYY-MM-DD_hop.wav
        if (a.name, b.name, c.name) != (ten, ten.replace(".wav", "_2.wav"), ten.replace(".wav", "_2.wav")) or a.read_bytes() != b"aaa":
            return f"tải lên trùng tên sai: {a.name}, {b.name}, {c.name}"
    if [gd.doc_gio(x) for x in ("05:49", "1:05:49", "", "abc", "5")] != [349, 3949, None, None, None]:
        return "đọc mốc thời gian sai"
    goc = [{"x": 1}, {"x": 2}, {"x": 3}]
    moi = gd.ap_thay_doi_bang(goc, {"edited_rows": {"0": {"x": 9}}, "deleted_rows": [1], "added_rows": [{"x": 4}]})
    if moi != [{"x": 9}, {"x": 3}, {"x": 4}] or goc[0]["x"] != 1:
        return f"áp thay đổi bảng sai: {moi}"
    if gd.ap_ban_sua({"summary": "a", "tasks": [1]}, {"summary": "b"}) != {"summary": "b", "tasks": [1]}:
        return "áp bản sửa sai"


@ca
def chay_lien_tiep_mot_file_loi_khong_dung_ca_luot():
    """Thử độ ổn định: file lỗi được ghi lại, các file sau vẫn chạy; file kết quả tạo ra được dọn sạch."""
    import contextlib
    import io
    import tempfile
    import wave

    import numpy as np
    import thu_chay_lien_tiep as tlt
    goc_chay, goc_argv = he_thong.chay, list(sys.argv)
    with tempfile.TemporaryDirectory() as tm:
        tm = Path(tm)
        t = np.arange(32000) / 16000
        for ten in ("a1", "a2", "a3"):
            with wave.open(str(tm / f"{ten}.wav"), "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(16000)
                f.writeframes((np.sin(2 * np.pi * 200 * t) * 8000).astype(np.int16).tobytes())
        da_chay = []

        def chay_gia(tep, **k):
            da_chay.append(Path(tep).name)
            if "a2" in str(tep):
                raise RuntimeError("hỏng")
            ra = tm / f"kq_{Path(tep).stem}.json"
            ra.write_text("{}", encoding="utf-8")
            return {"transcript": ra, "van_ban_sach": ra, "ket_qua_json": ra, "ket_qua_md": ra}
        try:
            he_thong.chay = chay_gia
            sys.argv = ["x", str(tm / "a*.wav")]
            with contextlib.redirect_stdout(io.StringIO()) as ra, contextlib.redirect_stderr(io.StringIO()):
                tlt.main()
        finally:
            he_thong.chay, sys.argv = goc_chay, goc_argv
        if da_chay != ["a1.wav", "a2.wav", "a3.wav"]:
            return f"file lỗi không được làm dừng các file sau: {da_chay}"
        if "Lỗi: 1/3 file" not in ra.getvalue():
            return f"phải báo đúng số file lỗi: {ra.getvalue()[-300:]}"
        if list(tm.glob("kq_*.json")):
            return "phải dọn file kết quả tạo ra"


if __name__ == "__main__":
    so_dat = 0
    try:
        for ham in CAC_CA:
            try:
                loi = ham()
            except Exception:
                loi = traceback.format_exc(limit=3)
            print(f"KHÔNG ĐẠT | {ham.__name__}: {loi}" if loi else f"ĐẠT       | {ham.__name__}")
            so_dat += not loi
    finally:
        don_dep()
    print(f"\nTổng kết: {so_dat}/{len(CAC_CA)} ca ĐẠT")
    sys.exit(0 if so_dat == len(CAC_CA) else 1)