# -*- coding: utf-8 -*-
"""
Thử lọc ồn bằng mô hình học sâu (DeepFilterNet3) TRƯỚC khi nghe, để xem có giảm lỗi nghe trên họp thật không.

Vì sao thử: cách giảm tạp âm đang có (giam_tap_am, trừ phổ cổ điển) đã đo là tệ hơn trên họp thật (27,6% -> 30,8%).
DeepFilterNet là mô hình học sâu lọc ồn chạy được trên CPU; nó học từ dữ liệu nên có thể giữ giọng tốt hơn trừ phổ.

Thư viện deepfilternet cũ (2023), đòi numpy < 2 và torchaudio 2.0, xung đột với môi trường chính (pyannote 4,
torch mới). Vì vậy chạy trong một venv RIÊNG, chỉ để tạo bản âm thanh đã lọc; môi trường chính không đổi gì:

    py -3.11 -m venv venv_loc_on
    .\\venv_loc_on\\Scripts\\python -m pip install -r requirements_loc_on.txt
    .\\venv_loc_on\\Scripts\\python src/asr/loc_on_hoc_sau.py hop_that hop_va_dien_thoai

Kết quả: bộ mới data/bo_danh_gia/<bộ>_dfn (lọc hết mức) và <bộ>_dfn12 (chỉ giảm tối đa 12 dB, giữ chút nền để
giọng xa không bị nuốt), cùng nhan.json, cùng tên đoạn. Chấm như mọi bộ khác bằng danh_gia_bo.py (venv chính).
Chỉ đọc / ghi file WAV (thư viện chuẩn wave), không cần thư viện âm thanh khác.
"""
import argparse
import json
import shutil
import sys
import time
import wave
from pathlib import Path

import numpy as np

THU_MUC_BO = Path(__file__).resolve().parents[2] / "data" / "bo_danh_gia"
TAN_SO_RA = 16000
CAC_BAN = {"dfn": None, "dfn12": 12.0}   # tên hậu tố -> mức giảm tối đa (dB), None = lọc hết mức


def doc_wav(tep):
    with wave.open(str(tep)) as f:
        so_kenh, rong, tan_so, n = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()
        du_lieu = f.readframes(n)
    if rong != 2:
        raise ValueError(f"chỉ đọc WAV 16-bit, file này {rong * 8}-bit")
    song = np.frombuffer(du_lieu, dtype=np.int16).astype(np.float32) / 32768
    if so_kenh > 1:
        song = song.reshape(-1, so_kenh).mean(axis=1)
    return song, tan_so


def ghi_wav(tep, song, tan_so):
    tep.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(tep), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(tan_so)
        f.writeframes((np.clip(song, -1, 1) * 32767).astype(np.int16).tobytes())


def main():
    parser = argparse.ArgumentParser(description="Tạo bản âm thanh đã lọc ồn bằng DeepFilterNet3 cho các bộ đánh giá.")
    parser.add_argument("bo", nargs="+", help="Tên bộ trong data/bo_danh_gia/")
    args = parser.parse_args()

    import torch
    from torchaudio.functional import resample
    from df.enhance import enhance, init_df
    torch.set_num_threads(max(1, torch.get_num_threads()))
    mo_hinh, trang_thai, _ = init_df()   # DeepFilterNet3, tự tải lần đầu
    tan_so_mo_hinh = trang_thai.sr()

    for ten_bo in args.bo:
        nguon = THU_MUC_BO / ten_bo
        cac_muc = json.loads((nguon / "nhan.json").read_text(encoding="utf-8"))
        for hau_to, gioi_han in CAC_BAN.items():
            dich = THU_MUC_BO / f"{ten_bo}_{hau_to}"
            dich.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(nguon / "nhan.json", dich / "nhan.json")
            bd, tong_giay, bo_qua = time.time(), 0.0, 0
            for i, muc in enumerate(cac_muc, 1):
                tep_ra = dich / muc["tep"]
                if tep_ra.exists():
                    continue
                try:
                    song, tan_so = doc_wav(nguon / muc["tep"])
                except (ValueError, wave.Error, OSError) as loi:
                    print(f"  bỏ qua {muc['id']}: {loi}")
                    bo_qua += 1
                    continue
                am = torch.from_numpy(song).unsqueeze(0)
                if tan_so != tan_so_mo_hinh:
                    am = resample(am, tan_so, tan_so_mo_hinh)
                with torch.no_grad():
                    sach = enhance(mo_hinh, trang_thai, am, atten_lim_db=gioi_han)
                sach = resample(sach, tan_so_mo_hinh, TAN_SO_RA)
                ghi_wav(tep_ra, sach.squeeze(0).numpy(), TAN_SO_RA)
                tong_giay += len(song) / tan_so
                if i % 20 == 0 or i == len(cac_muc):
                    print(f"  {ten_bo}_{hau_to}: {i}/{len(cac_muc)}")
            if tong_giay:
                print(f"{ten_bo}_{hau_to}: lọc {tong_giay / 60:.1f} phút âm thanh trong {time.time() - bd:.0f} giây"
                      + (f", bỏ qua {bo_qua} đoạn" if bo_qua else ""))
            else:
                print(f"{ten_bo}_{hau_to}: đã có sẵn, không lọc lại")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
