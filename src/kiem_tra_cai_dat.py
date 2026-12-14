# -*- coding: utf-8 -*-
"""Kiểm tra máy đã đủ thư viện và model để chạy cả hệ thống chưa; báo từng mục còn thiếu và cách sửa.

    python src/kiem_tra_cai_dat.py          chỉ kiểm tra
    python src/kiem_tra_cai_dat.py --sua    kiểm tra, rồi tự chuyển model PhoWhisper nếu chưa có (cần Internet, ~3 GB lần đầu)
"""
import importlib
import subprocess
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

THU_VIEN = [("faster_whisper", "nghe (faster-whisper)"), ("ctranslate2", "lõi chạy model nghe"), ("av", "đọc file ghi âm"),
            ("pyvi", "tách từ tiếng Việt"), ("torch", "tách người nói + chuyển model"), ("transformers", "chuyển model PhoWhisper"),
            ("pyannote.audio", "tách người nói"), ("huggingface_hub", "tải model"), ("streamlit", "giao diện"), ("kaggle", "chạy tóm tắt trên Kaggle")]


def main():
    sua = "--sua" in sys.argv[1:]
    thieu = []
    print("Python %s tại %s" % (sys.version.split()[0], sys.executable))
    if sys.version_info[:2] != (3, 11):
        print("⚠ Nên dùng Python 3.11 (README: 3.12, 3.13 lỗi thư viện).")
    for ten, vai_tro in THU_VIEN:
        try:
            importlib.import_module(ten)
            print("  OK    %-16s %s" % (ten, vai_tro))
        except Exception as loi:  # noqa: BLE001 - thiếu hoặc hỏng đều là chưa dùng được
            thieu.append(ten)
            print("  THIẾU %-16s %s  (%s: %s)" % (ten, vai_tro, type(loi).__name__, str(loi)[:80]))
    model = GOC / "models" / "phowhisper-medium-ct2" / "model.bin"
    print("  %s model PhoWhisper-medium (%s)" % ("OK   " if model.exists() else "THIẾU", model.parent))
    try:
        from huggingface_hub import get_token
        co_token = bool(get_token())
    except Exception:  # noqa: BLE001
        co_token = False
    print("  %s token Hugging Face (cần để tải mô hình tách người nói)" % ("OK   " if co_token else "THIẾU"))
    if not co_token:
        print("     -> Làm 2 việc: (1) mở https://huggingface.co/pyannote/speaker-diarization-community-1 và bấm đồng ý điều khoản;"
              "\n        (2) chạy:  venv\\Scripts\\hf auth login   rồi dán token loại Read.")
    if thieu:
        print("\nCòn thiếu thư viện: chạy Cai_dat_day_du.bat (hoặc: pip install -r requirements_day_du.txt).")
    if sua and not model.exists() and not {"torch", "transformers", "ctranslate2"} & set(thieu):
        print("\nĐang chuyển model PhoWhisper-medium (vài phút đến vài chục phút)...")
        subprocess.call([sys.executable, str(GOC / "src" / "asr" / "chuyen_doi_model.py")])
    elif sua and not model.exists():
        print("\nChưa chuyển được model vì còn thiếu thư viện ở trên; cài xong chạy lại.")
    return 1 if thieu else 0


if __name__ == "__main__":
    sys.exit(main())
