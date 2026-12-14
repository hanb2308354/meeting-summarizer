# -*- coding: utf-8 -*-
"""Tạo gói chạy máy chủ NLP dự phòng trên Google Colab từ mã hiện tại trong src/nlp_moi:
    python src/tao_goi_colab.py
Ra hai tệp trong thư mục colab/:
  nlp_moi.zip                 các tệp .py của src/nlp_moi (giống bộ tệp trong dataset Kaggle nlp-moi-code; không có tests)
  Colab_may_chu_NLP.ipynb     notebook MỘT TỆP: mã đã nhúng sẵn bên trong, mở lên là chạy, không phải tải zip lên
Chạy lại lệnh này mỗi khi sửa mã trong src/nlp_moi để notebook luôn khớp mã mới nhất.
"""
import base64
import io
import json
import zipfile
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
NGUON = GOC / "src" / "nlp_moi"
RA = GOC / "colab"


def tao_zip():
    bo = io.BytesIO()
    with zipfile.ZipFile(bo, "w", zipfile.ZIP_DEFLATED) as z:
        for tep in sorted(NGUON.glob("*.py")):
            z.write(tep, tep.name)
    return bo.getvalue()


def o_code(dong):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": dong.strip("\n").splitlines(True)}


def o_chu(dong):
    return {"cell_type": "markdown", "metadata": {}, "source": dong.strip("\n").splitlines(True)}


def tao_notebook(du_lieu_zip):
    b64 = base64.b64encode(du_lieu_zip).decode("ascii")
    khung = [b64[i:i + 100] for i in range(0, len(b64), 100)]
    o = [
        o_chu("""
# Máy chủ NLP dự phòng trên Colab (Kaggle -> Colab -> OpenRouter)

**Làm một lần:** Runtime -> Change runtime type -> **T4 GPU**. Ở biểu tượng chìa khóa bên trái thêm 3 Secrets và bật *Notebook access*:

| Secret | Giá trị |
|---|---|
| `NLP_TOKEN` | giống bên Kaggle (để `nlp_moi.json` không phải đổi token) |
| `NGROK_AUTHTOKEN` | authtoken của tài khoản ngrok **thứ hai** (xem lưu ý) |
| `NGROK_DOMAIN` | tên miền tĩnh miễn phí của tài khoản ngrok thứ hai |

**Lưu ý ngrok:** một tài khoản ngrok miễn phí chỉ có một tên miền tĩnh, và một tên miền không chạy hai nơi cùng lúc. Muốn Colab **chạy sẵn song song** với Kaggle thì dùng tài khoản ngrok khác cho Colab. Không có tài khoản thứ hai: bỏ trống `NGROK_*`, máy chủ tự dùng cloudflared (URL ngẫu nhiên, **đổi mỗi phiên**, phải dán lại vào `may_chu_colab.url`).

**Trước buổi demo:** bấm *Runtime -> Run all*, chờ khung `MAY CHU SAN SANG` (nạp mô hình vài phút), chép URL vào `data/cau_hinh_may/nlp_moi.json` (khóa `may_chu_colab.url`) rồi để tab mở. Ô cuối chạy mãi để giữ phiên.
"""),
        o_code("""
# 1) Kiểm tra GPU
!nvidia-smi -L
"""),
        o_code("""
# 2) Giải nén mã NLP đã nhúng sẵn (không cần tải tệp zip lên)
import base64, io, os, zipfile
MA_NHUNG = (
""" + "\n".join("    %r" % d for d in khung) + """
)
os.makedirs("/content/ma_nlp", exist_ok=True)
zipfile.ZipFile(io.BytesIO(base64.b64decode("".join(MA_NHUNG)))).extractall("/content/ma_nlp")
print("Da giai nen:", sorted(os.listdir("/content/ma_nlp")))
"""),
        o_code("""
# 3) Chạy máy chủ (ô này chạy mãi, giữ nguyên). Secrets đọc thẳng từ Colab; kaggle_server.py tự nhận ra đang ở Colab.
import os
os.environ["MODEL"] = "Qwen/Qwen3-14B"      # cùng cỡ với Kaggle; tràn bộ nhớ T4 thì đổi thành "Qwen/Qwen3-8B"
exec(open("/content/ma_nlp/kaggle_server.py", encoding="utf-8").read())
"""),
    ]
    return {"cells": o, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                     "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 0}


def main():
    RA.mkdir(exist_ok=True)
    du_lieu = tao_zip()
    (RA / "nlp_moi.zip").write_bytes(du_lieu)
    nb = tao_notebook(du_lieu)
    (RA / "Colab_may_chu_NLP.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Da tao colab/nlp_moi.zip (%d byte) va colab/Colab_may_chu_NLP.ipynb" % len(du_lieu))


if __name__ == "__main__":
    main()
