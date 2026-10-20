# -*- coding: utf-8 -*-
"""
Tạo bộ đánh giá từ MỘT bản ghi họp thật của nhóm + lời gốc gõ tay, để chấm bằng danh_gia_bo.py
như mọi bộ khác.

Lời gốc thường chỉ gõ cho một khúc (vd 10 phút) của buổi họp, nên script cắt đúng khúc đó ra
thành file WAV riêng rồi ghép với lời gốc. Khúc cắt nên bắt đầu và kết thúc ở chỗ ngừng nói,
và lời gốc phải khớp đúng khúc đó (không thừa, không thiếu câu ở hai đầu).

Kết quả (KHÔNG đưa lên git, data/bo_danh_gia/ đã nằm trong .gitignore):
    data/bo_danh_gia/<tên>/audio/<tên>_01.wav
    data/bo_danh_gia/<tên>/nhan.json

Cách dùng:
    python src/asr/tao_bo_hop_that.py data/audio/hop_that.m4a data/dap_an/hop_that.txt --tu 5:00 --den 15:00
    python src/asr/danh_gia_bo.py hop_that --goi-y khong --dem-im-lang --model models/phowhisper-medium-ct2 --gop-luot 20
"""
import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chuyen_giong_noi as asr  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

THU_MUC_BO = asr.THU_MUC_GOC / "data" / "bo_danh_gia"


def doc_giay(chuoi):
    """'5:00' -> 300, '1:02:03' -> 3723, '90' -> 90."""
    so = [float(p) for p in str(chuoi).strip().split(":")]
    giay = 0.0
    for p in so:
        giay = giay * 60 + p
    return giay


def tao_bo(tep_am_thanh, tep_dap_an, ten="hop_that", tu=0.0, den=None):
    tep_am_thanh, tep_dap_an = Path(tep_am_thanh), Path(tep_dap_an)
    if not tep_dap_an.exists():
        raise SystemExit(f"Không thấy file lời gốc: {tep_dap_an}")
    loi_goc = " ".join(tep_dap_an.read_text(encoding="utf-8-sig").split())
    if not loi_goc:
        raise SystemExit(f"File lời gốc rỗng: {tep_dap_an}")
    song_am = asr.doc_am_thanh(tep_am_thanh)
    tong = len(song_am) / asr.TAN_SO_MAU
    den = tong if den is None else min(den, tong)
    if not 0 <= tu < den:
        raise SystemExit(f"Khúc cắt không hợp lệ: từ {tu:g}s đến {den:g}s (file dài {tong:.0f}s)")
    khuc = song_am[int(tu * asr.TAN_SO_MAU):int(den * asr.TAN_SO_MAU)]

    thu_muc = THU_MUC_BO / ten
    (thu_muc / "audio").mkdir(parents=True, exist_ok=True)
    tep = Path("audio") / f"{ten}_01.wav"
    with wave.open(str(thu_muc / tep), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(asr.TAN_SO_MAU)
        f.writeframes((np.clip(khuc, -1, 1) * 32767).astype(np.int16).tobytes())
    nhan = [{"id": f"{ten}_01", "tep": tep.as_posix(), "text": loi_goc, "nhom": "hop_that",
             "nguon": tep_am_thanh.name, "row_idx": 0, "tu_giay": round(tu, 2), "den_giay": round(den, 2)}]
    (thu_muc / "nhan.json").write_text(json.dumps(nhan, ensure_ascii=False, indent=2), encoding="utf-8")
    # Kết quả cũ (nếu chạy lại với khúc / lời gốc khác) không còn đúng: xóa để chấm lại từ đầu
    for cu in thu_muc.glob("ket_qua__*.json"):
        cu.unlink()
    so_chu = len(loi_goc.split())
    phut = (den - tu) / 60
    print(f"Đã tạo bộ {ten}: khúc {tu:g}s → {den:g}s ({phut:.1f} phút), lời gốc {so_chu} chữ "
          f"(~{so_chu / max(phut, 0.01):.0f} chữ/phút)")
    if not 60 <= so_chu / max(phut, 0.01) <= 300:
        print("  ⚠ Số chữ mỗi phút bất thường (người nói thường 100-250 chữ/phút): kiểm tra lại "
              "khúc cắt có khớp lời gốc không")
    print(f"Chấm: python src/asr/danh_gia_bo.py {ten} --goi-y khong --dem-im-lang "
          "--model models/phowhisper-medium-ct2 --gop-luot 20")
    return thu_muc


def main():
    parser = argparse.ArgumentParser(description="Tạo bộ đánh giá từ bản ghi họp thật + lời gốc gõ tay.")
    parser.add_argument("am_thanh", help="File ghi âm buổi họp (mp3, m4a, wav, mp4...)")
    parser.add_argument("dap_an", help="File lời gốc (.txt, UTF-8) của đúng khúc --tu..--den")
    parser.add_argument("--tu", default="0", help="Đầu khúc đã gõ lời, vd 5:00 (mặc định 0)")
    parser.add_argument("--den", default=None, help="Cuối khúc đã gõ lời, vd 15:00 (mặc định hết file)")
    parser.add_argument("--ten", default="hop_that", help="Tên bộ (mặc định hop_that)")
    args = parser.parse_args()
    tao_bo(args.am_thanh, args.dap_an, args.ten, doc_giay(args.tu),
           None if args.den is None else doc_giay(args.den))


if __name__ == "__main__":
    main()
