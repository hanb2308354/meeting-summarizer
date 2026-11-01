# -*- coding: utf-8 -*-
"""
Kiểm thử nối cả hệ thống (src/chay_he_thong.py) và giao diện (src/giao_dien.py), không cần model nghe:
dùng một bản chép lời có sẵn, chạy tiếp làm sạch + tóm tắt, kiểm tra đủ file và đủ mục kết quả.
Chạy vài giây. File tạm được xóa sau khi chạy.

    python src/kiem_thu_he_thong.py
"""
import json
import sys
import traceback
from pathlib import Path

THU_MUC_SRC = Path(__file__).resolve().parent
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
               THU_MUC_GOC / "outputs" / f"{TEN_TAM}.md"]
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
    at.sidebar.radio[0].set_value("Xem lại cuộc họp đã làm").run()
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
    for muc in ("Nội dung chính", "Việc cần làm", "Quyết định", "Cuộc họp tiếp theo"):
        if muc not in trang:
            return f"biên bản thiếu mục {muc}"
    if "Người B" not in trang:
        return "lời thoại thiếu tên người nói"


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
