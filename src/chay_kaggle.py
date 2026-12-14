# -*- coding: utf-8 -*-
"""Chạy NLP mới trên Kaggle (GPU miễn phí) bằng công cụ dòng lệnh `kaggle`.

Luồng: tạo thư mục kernel (script + kernel-metadata.json, nhúng sẵn bản ghi đã tiền xử lý) -> `kaggle kernels push`
-> hỏi `kaggle kernels status` đến khi xong -> `kaggle kernels output` -> đọc ket_qua.json.
Cần làm MỘT LẦN (xem docs/ghep_nlp_moi.md): cài `pip install kaggle`, đặt kaggle.json, tạo dataset mã NLP trên Kaggle.
LƯU Ý: bản này chưa được chạy thử trên Kaggle thật (chỉ thử với công cụ `kaggle` giả); có thể cần chỉnh nhỏ khi chạy thật.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


class LoiKaggle(Exception):
    """Không chạy được trên Kaggle (thiếu công cụ, thiếu khóa, kernel lỗi, hết thời gian...). Người gọi nên dùng dự phòng."""


MAU_KERNEL = r'''# -*- coding: utf-8 -*-
# Tạo tự động bởi chay_kaggle.py. Chạy NLP mới (Qwen3-14B 4-bit) trên một cuộc họp.
import base64, glob, json, os, subprocess, sys, zipfile


def _tim_ma():
    """Thư mục chứa chay_pipeline.py: dataset có thể để file ở gốc, trong thư mục con nlp_moi, hoặc còn là file .zip chưa giải nén."""
    def tim():
        r = glob.glob("/kaggle/input/**/chay_pipeline.py", recursive=True) + glob.glob("/kaggle/working/ma_nlp/**/chay_pipeline.py", recursive=True)
        return os.path.dirname(r[0]) if r else None
    thu_muc = tim()
    if thu_muc is None:
        for i, z in enumerate(glob.glob("/kaggle/input/**/*.zip", recursive=True)):
            zipfile.ZipFile(z).extractall("/kaggle/working/ma_nlp/%d" % i)
        thu_muc = tim()
    if thu_muc is None:
        for goc, _, tep in list(os.walk("/kaggle/input"))[:40]:
            print("INPUT:", goc, tep[:8])
        raise SystemExit("Khong thay ma NLP (chay_pipeline.py) trong /kaggle/input: xem danh sach INPUT o tren")
    return thu_muc


sys.path.insert(0, _tim_ma())
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers>=4.51", "accelerate", "bitsandbytes"], check=True)
import torch
import m0_dau_vao, chay_pipeline
du_lieu = json.loads(base64.b64decode("__DU_LIEU_B64__").decode("utf-8"))
ch = m0_dau_vao.chuan_hoa_cuoc_hop(du_lieu, "__TEN_FILE__")
os.environ["HF_HOME"] = "/kaggle/temp/hf"
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
MODEL = "Qwen/Qwen3-14B"
tok = AutoTokenizer.from_pretrained(MODEL)
cfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=cfg, device_map="auto", torch_dtype=torch.float16).eval()

def sinh(messages, max_new_tokens):
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    inp = tok(prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=max_new_tokens, do_sample=False)
    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)

kq, nk = chay_pipeline.pipeline(ch, sinh, cach_viec="__CACH_VIEC__", toi_da_cau=__TOI_DA_CAU__)
tho = nk.pop("tho", [])
json.dump({"ket_qua": kq, "nhat_ky": nk}, open("/kaggle/working/ket_qua.json", "w", encoding="utf-8"), ensure_ascii=False)
json.dump(tho, open("/kaggle/working/tho.json", "w", encoding="utf-8"), ensure_ascii=False)
print("XONG")
'''


def tao_thu_muc_kernel(du_lieu, ten_file, cau_hinh_kaggle, cach_viec, thu_muc, toi_da_cau=None):
    """Ghi script và kernel-metadata.json vào `thu_muc`. Trả về mã kernel 'tai_khoan/ten'."""
    nguoi_dung = (cau_hinh_kaggle.get("ten_dang_nhap") or doc_ten_dang_nhap()).strip()
    if not nguoi_dung:
        raise LoiKaggle("không biết tên đăng nhập Kaggle: chạy Cai_dat_demo_mot_lan.bat hoặc đặt file kaggle.json")
    slug = cau_hinh_kaggle.get("ten_kernel") or "nlp-moi-chay"
    ma_kernel = "%s/%s" % (nguoi_dung, slug)
    b64 = base64.b64encode(json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")).decode("ascii")
    ma = MAU_KERNEL.replace("__DU_LIEU_B64__", b64).replace("__TEN_FILE__", ten_file).replace("__CACH_VIEC__", cach_viec).replace("__TOI_DA_CAU__", str(int(toi_da_cau)) if toi_da_cau else "None")
    thu_muc = Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    (thu_muc / "chay_tren_kaggle.py").write_text(ma, encoding="utf-8")
    meta = {"id": ma_kernel, "title": slug, "code_file": "chay_tren_kaggle.py", "language": "python", "kernel_type": "script",
            "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
            "dataset_sources": ["%s/%s" % (nguoi_dung, cau_hinh_kaggle.get("dataset_ma") or "nlp-moi-code")],
            "competition_sources": [], "kernel_sources": []}
    (thu_muc / "kernel-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return ma_kernel


def _tim_kaggle(python=None):
    """Đường dẫn công cụ kaggle: trên PATH, hoặc cùng thư mục với Python đang chạy (Windows: ...\\Scripts\\kaggle.exe,
    thư mục này thường KHÔNG nằm trong PATH sau khi pip install). None nếu không thấy."""
    duong = shutil.which("kaggle")
    if duong:
        return duong
    cha = Path(python or sys.executable).resolve().parent
    for ung_vien in (cha / "kaggle.exe", cha / "kaggle", cha / "Scripts" / "kaggle.exe", cha / "Scripts" / "kaggle"):
        if ung_vien.exists():
            return str(ung_vien)
    return None


def _kaggle(*doi, timeout=300):
    cong_cu = _tim_kaggle()
    if cong_cu is None:
        raise LoiKaggle("chưa cài công cụ kaggle (pip install kaggle)")
    try:
        r = subprocess.run([cong_cu, *doi], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise LoiKaggle("chưa cài công cụ kaggle (pip install kaggle)")
    except subprocess.TimeoutExpired:
        raise LoiKaggle("lệnh kaggle %s quá thời gian" % " ".join(doi[:2]))
    if r.returncode != 0:
        raise LoiKaggle("kaggle %s lỗi: %s" % (" ".join(doi[:2]), (r.stderr or r.stdout).strip()[:300]))
    return (r.stdout or "") + (r.stderr or "")


def doc_ten_dang_nhap():
    """Tên đăng nhập Kaggle từ biến môi trường hoặc file kaggle.json; chuỗi rỗng nếu không có."""
    ten = (os.environ.get("KAGGLE_USERNAME") or "").strip()
    if ten:
        return ten
    tep = Path.home() / ".kaggle" / "kaggle.json"
    try:
        return str(json.loads(tep.read_text(encoding="utf-8")).get("username") or "").strip()
    except (OSError, ValueError):
        return ""


def kiem_tra_moi_truong():
    if _tim_kaggle() is None:
        raise LoiKaggle("chưa cài công cụ kaggle (pip install kaggle)")
    co_khoa = (os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY")) or (Path.home() / ".kaggle" / "kaggle.json").exists()
    if not co_khoa:
        raise LoiKaggle("chưa có khóa Kaggle (đặt file kaggle.json trong thư mục .kaggle của người dùng, hoặc biến KAGGLE_USERNAME và KAGGLE_KEY)")


def kiem_tra_san_sang(cau_hinh, kaggle=None):
    """Kiểm tra NHANH (vài giây) trước khi bắt đầu xử lý lâu: có công cụ, có khóa, có dataset mã NLP trên tài khoản.
    Lỗi thì ném LoiKaggle với câu nói rõ cách sửa; ổn thì trả mã dataset 'tai_khoan/ten'."""
    kiem_tra_moi_truong()
    kg = cau_hinh.get("kaggle", {})
    nguoi_dung = (kg.get("ten_dang_nhap") or doc_ten_dang_nhap()).strip()
    if not nguoi_dung:
        raise LoiKaggle("không biết tên đăng nhập Kaggle: chạy Cai_dat_demo_mot_lan.bat")
    ma_dataset = "%s/%s" % (nguoi_dung, kg.get("dataset_ma") or "nlp-moi-code")
    try:
        (kaggle or _kaggle)("datasets", "status", ma_dataset, timeout=60)
    except LoiKaggle as loi:
        raise LoiKaggle("chưa có dataset mã NLP %s trên Kaggle (chạy Cai_dat_demo_mot_lan.bat). Chi tiết: %s" % (ma_dataset, loi))
    return ma_dataset


def chay(du_lieu, ten_file, cau_hinh, bao=print, ngu=time.sleep):
    """Chạy một cuộc họp trên Kaggle. du_lieu: nội dung JSON đã tiền xử lý. Trả về dict {'ket_qua': ..., 'nhat_ky': ...}."""
    kiem_tra_moi_truong()
    kg = cau_hinh.get("kaggle", {})
    cho_toi_da = float(kg.get("cho_toi_da_phut", 60)) * 60
    nhip = float(kg.get("giay_giua_cac_lan_hoi", 20))
    cho_hang = float(kg.get("cho_xep_hang_toi_da_phut", 5)) * 60      # xếp hàng chờ GPU quá lâu thì bỏ để báo lỗi sớm, không treo cả buổi demo
    with tempfile.TemporaryDirectory() as tam:
        ma_kernel = tao_thu_muc_kernel(du_lieu, ten_file, kg, cau_hinh.get("cach_viec", "toan_van"), Path(tam) / "kernel", cau_hinh.get("toi_da_cau"))
        bao("Kaggle: đang gửi cuộc họp lên chạy (%s)..." % ma_kernel)
        _kaggle("kernels", "push", "-p", str(Path(tam) / "kernel"))
        bd, lan = time.time(), 0
        while True:
            ngu(nhip)
            lan += 1
            tt = _kaggle("kernels", "status", ma_kernel).lower()
            if "error" in tt or "cancel" in tt or "fail" in tt:           # kiểm tra lỗi trước, rồi mới đến hoàn tất
                raise LoiKaggle("kernel Kaggle kết thúc không thành công: " + tt.strip()[:200])
            if "complete" in tt:
                break
            xep_hang = "queue" in tt
            if xep_hang and time.time() - bd > cho_hang:
                raise LoiKaggle("Kaggle đang xếp hàng chờ GPU quá %d phút (kernel vẫn nằm trong hàng đợi trên Kaggle)" % (cho_hang // 60))
            if time.time() - bd > cho_toi_da:
                raise LoiKaggle("hết thời gian chờ Kaggle (%d phút)" % (cho_toi_da // 60))
            if lan % 3 == 0:
                bao("Kaggle: %s... (%d phút)" % ("đang xếp hàng chờ GPU" if xep_hang else "đang chạy", (time.time() - bd) // 60))
        ra = Path(tam) / "ra"
        _kaggle("kernels", "output", ma_kernel, "-p", str(ra))
        tep = ra / "ket_qua.json"
        if not tep.exists():
            raise LoiKaggle("Kaggle chạy xong nhưng không có ket_qua.json")
        try:
            kq = json.loads(tep.read_text(encoding="utf-8"))
        except json.JSONDecodeError as loi:
            raise LoiKaggle("ket_qua.json từ Kaggle không đọc được: %s" % loi)
        if not isinstance(kq, dict) or not isinstance(kq.get("ket_qua"), dict):
            raise LoiKaggle("ket_qua.json từ Kaggle thiếu phần 'ket_qua'")
        return kq