# -*- coding: utf-8 -*-
"""Chạy trong MỘT ô notebook Kaggle (GPU T4, Internet bật): viết lại tóm tắt + chủ đề cho các kết quả đã có.

Cần 2 dataset gắn vào notebook:
  (1) thư mục `nlp_moi` (mã, bản mới có viet_lai_tom_tat.py);
  (2) các file `<tên>.ket_qua.json` (từ data/ket_qua_nlp_moi) và `<tên>.json` (từ data/processed) của họp cần làm.
Mỗi họp chỉ MỘT lần gọi mô hình (khoảng 1 phút, chưa kể nạp mô hình). Ghi kết quả vào /kaggle/working/viet_lai/.
Đổi mô hình: đặt biến môi trường MODEL (mặc định Qwen/Qwen3-14B; GPU thiếu bộ nhớ thì dùng Qwen/Qwen3-8B).
Trước khi dùng: pip install -q -U transformers accelerate bitsandbytes
"""
import glob
import json
import os
import subprocess
import sys

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers>=4.51", "accelerate", "bitsandbytes"], check=True)
import torch

ung_vien = glob.glob("/kaggle/input/**/nlp_moi/viet_lai_tom_tat.py", recursive=True)
assert ung_vien, "Khong thay nlp_moi/viet_lai_tom_tat.py trong /kaggle/input (can ban ma moi)"
sys.path.insert(0, os.path.dirname(ung_vien[0]))
import m0_dau_vao
import viet_lai_tom_tat as vl

os.environ["HF_HOME"] = "/kaggle/temp/hf"
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

MODEL = os.environ.get("MODEL", "Qwen/Qwen3-14B")
tok = AutoTokenizer.from_pretrained(MODEL)
cfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=cfg, device_map="auto", torch_dtype=torch.float16).eval()


def sinh(messages, max_new_tokens):
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    inp = tok(prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=max_new_tokens, do_sample=False, repetition_penalty=1.1)
    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)


ra = "/kaggle/working/viet_lai"
os.makedirs(ra, exist_ok=True)
for f in sorted(glob.glob("/kaggle/input/**/*.ket_qua.json", recursive=True)):
    ten = os.path.basename(f).replace(".ket_qua.json", "")
    goc = glob.glob("/kaggle/input/**/%s.json" % ten, recursive=True)
    if not goc:
        print("BO QUA (thieu ban ghi da tien xu ly):", ten)
        continue
    kq = json.load(open(f, encoding="utf-8"))
    ch = m0_dau_vao.chuan_hoa_cuoc_hop(json.load(open(goc[0], encoding="utf-8-sig")), kq.get("meeting") or ten + ".json")
    nk = {}
    moi = vl.viet_lai_ket_qua(kq, {r["stt"]: r["sach"] for r in ch.cau}, sinh, nk)
    json.dump(moi, open("%s/%s.ket_qua.json" % (ra, ten), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(ten, "|", moi["tom_tat_cach"], "|", moi.get("tom_tat_ly_do"), "\n  CHU DE:", moi.get("chu_de"), "\n  TOM TAT:", moi.get("tom_tat_gon"))
    for i, b in enumerate(moi.get("tom_tat_ban_nhap", []), 1):
        print("  BAN NHAP MO HINH %d | loi: %s\n    %s" % (i, b["loi"], b["doan"]))
print("XONG: tai thu muc", ra, "va chep vao data/ket_qua_nlp_moi/ (de nguyen ten file)")
