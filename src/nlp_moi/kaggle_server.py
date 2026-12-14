# -*- coding: utf-8 -*-
"""Máy chủ NLP chạy TRONG notebook Kaggle (GPU, Internet bật). Nạp Qwen3-14B MỘT lần, rồi nhận cuộc họp từ máy của anh qua HTTP.

Chạy được cả trên Google Colab (GPU T4) làm máy chủ dự phòng: xem colab/Colab_may_chu_NLP.ipynb (tự nhận ra nền tảng, đọc secrets của Colab).

Cách chạy (mỗi buổi demo): Kaggle > notebook > Start Session (GPU T4) > dán vào MỘT ô code và chạy:
    import glob; exec(open(glob.glob("/kaggle/input/**/kaggle_server.py", recursive=True)[0], encoding="utf-8").read())
Để ô đó chạy mãi (ô đang chạy giữ phiên không bị tắt do rảnh). Khi xong nó in khung "MAY CHU SAN SANG" kèm URL.

Đổi mô hình: thêm TRƯỚC dòng exec:  import os; os.environ["MODEL"] = "Qwen/Qwen3-8B"   (mặc định Qwen/Qwen3-14B; luôn nạp 4-bit; GPU thiếu bộ nhớ thì dùng 8B).
Chọn Accelerator "GPU T4 x2": mô hình được chia đều cho cả hai GPU (còn nhiều chỗ cho cuộc họp dài).

Một lần duy nhất (Kaggle > Add-ons > Secrets, bật cho notebook):
    NLP_TOKEN        chuỗi bí mật tự đặt (cũng ghi vào data/cau_hinh_may/nlp_moi.json, khóa may_chu.token)
    NGROK_AUTHTOKEN  lấy ở dashboard.ngrok.com > Your Authtoken
    NGROK_DOMAIN     tên miền tĩnh miễn phí: dashboard.ngrok.com > Domains > Create Domain (dạng xxxx.ngrok-free.app)
Thiếu NGROK_* thì tự chuyển sang cloudflared (URL ngẫu nhiên, đổi mỗi phiên: phải dán lại vào nlp_moi.json).

Giao thức (client: src/chay_may_chu.py). Header X-Token bắt buộc ở mọi đường dẫn trừ /suc_khoe:
    GET  /suc_khoe          -> {"ok": true, "phien_ban": ..., "dang_xu_ly": 0|1, "dang_cho": n}
    POST /tom_tat           {"job_id", "du_lieu", "ten_file", "cach_viec", "toi_da_cau"} -> {"job_id", "trang_thai"} NGAY (không chờ NLP)
    GET  /ket_qua/<job_id>  -> {"trang_thai": cho|chay|xong|loi, "ket_qua": {"ket_qua":..., "nhat_ky":...} | "loi": "..."}
Chia thành gửi việc + hỏi kết quả vì đường hầm (tunnel) cắt kết nối chờ quá lâu, mà NLP mất vài phút.
"""
import glob
import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
import traceback
import zipfile

CONG = 8000
TREN_KAGGLE = os.path.isdir("/kaggle/working")                      # không phải Kaggle thì coi là Colab
THU_LAM = "/kaggle/working" if TREN_KAGGLE else "/content"          # nơi ghi tệp tạm: mã giải nén, nhật ký ngrok
THU_TAM = "/kaggle/temp" if TREN_KAGGLE else "/content"             # nơi lưu mô hình tải về (HF_HOME)
NEN_TANG = "kaggle" if TREN_KAGGLE else "colab"


class QuaTai(Exception):
    """Hết bộ nhớ GPU ở một lần gọi mô hình (đã thử giải phóng bộ nhớ và gọi lại một lần)."""


def tim_ma():
    """Thư mục chứa chay_pipeline.py (dataset để ở gốc, thư mục con, hoặc còn là .zip)."""
    def tim():
        r = glob.glob("/kaggle/input/**/chay_pipeline.py", recursive=True) + glob.glob(THU_LAM + "/ma_nlp/**/chay_pipeline.py", recursive=True)
        return os.path.dirname(r[0]) if r else None
    thu_muc = tim()
    if thu_muc is None:
        for i, z in enumerate(glob.glob("/kaggle/input/**/*.zip", recursive=True)):
            zipfile.ZipFile(z).extractall(THU_LAM + "/ma_nlp/%d" % i)
        thu_muc = tim()
    if thu_muc is None:
        raise SystemExit("Khong thay ma NLP (chay_pipeline.py) trong /kaggle/input: hay Add Input > dataset nlp-moi-code")
    return thu_muc


def doc_bi_mat(ten):
    """Biến môi trường, hoặc Kaggle Secrets, hoặc Colab Secrets (userdata); chuỗi rỗng nếu không có."""
    v = (os.environ.get(ten) or "").strip()
    if v:
        return v
    try:
        from kaggle_secrets import UserSecretsClient
        return (UserSecretsClient().get_secret(ten) or "").strip()
    except Exception:  # noqa: BLE001 - không có secret là bình thường
        pass
    try:
        from google.colab import userdata
        return (userdata.get(ten) or "").strip()
    except Exception:  # noqa: BLE001 - không phải Colab, hoặc secret chưa tạo/chưa bật Notebook access
        return ""


def tao_ung_dung(sinh, token, nap=None, do_gpu=None):
    """Dựng ứng dụng FastAPI. sinh(messages, max_new_tokens) -> str (mô hình thật, hoặc mô hình giả khi thử ở máy).
    nap() -> (m0_dau_vao, chay_pipeline); mặc định import thẳng (thư mục mã NLP đã nằm trong sys.path).
    do_gpu = (dat_lai, doc): đo bộ nhớ GPU đỉnh của từng việc (chỉ có trên Kaggle)."""
    from fastapi import FastAPI, Header, HTTPException, Request

    def nap_mac_dinh():
        import chay_pipeline
        import m0_dau_vao
        return m0_dau_vao, chay_pipeline

    nap = nap or nap_mac_dinh
    phien_ban = nap()[1].PHIEN_BAN
    app = FastAPI()
    hang, viec = queue.Queue(), {}

    def lam():
        while True:                                   # MỘT luồng làm việc: GPU chỉ chạy một cuộc họp tại một thời điểm
            ma_viec, nd = hang.get()
            v = viec[ma_viec]
            v["trang_thai"] = "chay"
            t0 = time.time()
            try:
                m0, cp = nap()
                ch = m0.chuan_hoa_cuoc_hop(nd["du_lieu"], nd["ten_file"])
                cach = nd.get("cach_viec") or "toan_van"
                thu = [cach] + (["cua_so"] if cach != "cua_so" else [])    # hết bộ nhớ ở chế độ toàn văn: làm lại theo cửa sổ (đầu vào mỗi lần gọi bị chặn trên)
                if do_gpu:
                    do_gpu[0]()
                for i, c in enumerate(thu):
                    try:
                        kq, nk = cp.pipeline(ch, sinh, cach_viec=c, toi_da_cau=nd.get("toi_da_cau"))
                        break
                    except QuaTai as loi:
                        if i == len(thu) - 1:
                            raise
                        print("[viec %s] het bo nho o che do %s (%s): lam lai theo cua so" % (ma_viec[:8], c, loi), flush=True)
                nk = dict(nk)
                nk.pop("tho", None)
                nk["cach_viec_da_chay"] = c
                nk["thoi_gian_may_chu_s"] = round(time.time() - t0)
                if i > 0:
                    nk["da_lam_lai_theo_cua_so"] = True
                if do_gpu:
                    nk["gpu_dinh_gb"] = do_gpu[1]()
                v["ket_qua"] = {"ket_qua": kq, "nhat_ky": nk}
                v["trang_thai"] = "xong"
            except Exception as loi:  # noqa: BLE001 - mọi lỗi đều phải báo về cho máy anh, không để luồng chết
                traceback.print_exc()
                v["loi"] = "%s: %s" % (type(loi).__name__, loi)
                v["trang_thai"] = "loi"
            print("[viec %s] %s sau %.0f giay" % (ma_viec[:8], v["trang_thai"], time.time() - v["bat_dau"]), flush=True)

    threading.Thread(target=lam, daemon=True).start()

    def kiem_token(x_token):
        if not secrets.compare_digest((x_token or "").encode("utf-8"), token.encode("utf-8")):
            raise HTTPException(status_code=401, detail="sai token")

    @app.get("/suc_khoe")
    def suc_khoe():
        return {"ok": True, "phien_ban": phien_ban, "mo_hinh": getattr(sinh, "ten_mo_hinh", None), "so_gpu": getattr(sinh, "so_gpu", None), "nen_tang": NEN_TANG, "dang_xu_ly": sum(1 for v in viec.values() if v["trang_thai"] == "chay"),
                "dang_cho": hang.qsize()}

    @app.post("/tom_tat")
    async def tom_tat(request: Request, x_token: str = Header(default="")):
        kiem_token(x_token)
        try:
            nd = await request.json()
            ma_viec = str(nd.get("job_id") or secrets.token_hex(8))
            if not isinstance(nd.get("du_lieu"), (list, dict)) or not nd.get("ten_file"):
                raise ValueError("thiếu du_lieu hoặc ten_file")
        except (ValueError, AttributeError) as loi:
            raise HTTPException(status_code=400, detail="yêu cầu không hợp lệ: %s" % loi)
        if ma_viec not in viec:                       # gửi lại cùng job_id (client thử lại khi mạng chập chờn) thì không chạy trùng
            viec[ma_viec] = {"trang_thai": "cho", "bat_dau": time.time()}
            hang.put((ma_viec, nd))
        return {"job_id": ma_viec, "trang_thai": viec[ma_viec]["trang_thai"]}

    @app.get("/ket_qua/{ma_viec}")
    def ket_qua(ma_viec: str, x_token: str = Header(default="")):
        kiem_token(x_token)
        v = viec.get(ma_viec)
        if v is None:
            raise HTTPException(status_code=404, detail="không có việc này (phiên Kaggle có thể đã khởi động lại)")
        return {k: v[k] for k in ("trang_thai", "ket_qua", "loi") if k in v}

    return app


# ---------------------------------------------------------------- phần chỉ chạy trên Kaggle
def nap_mo_hinh():
    import torch
    os.environ["HF_HOME"] = THU_TAM + "/hf"
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    ten = os.environ.get("MODEL", "Qwen/Qwen3-14B")
    tok = AutoTokenizer.from_pretrained(ten)
    so_gpu = torch.cuda.device_count()
    cfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(ten, quantization_config=cfg, device_map="balanced" if so_gpu > 1 else "auto",
                                                 torch_dtype=torch.float16).eval()      # 2 GPU: chia đều lớp, mỗi GPU còn nhiều chỗ cho KV cache
    print("Da nap %s tren %d GPU, trong so chiem (GB): %s" % (ten, so_gpu, [round(torch.cuda.memory_allocated(i) / 2**30, 1) for i in range(so_gpu)]), flush=True)

    def sinh(messages, max_new_tokens):
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        inp = tok(prompt, return_tensors="pt").to(model.device)
        try:
            for lan in range(2):                       # tràn bộ nhớ: giải phóng bộ nhớ đệm rồi gọi lại một lần
                try:
                    with torch.no_grad():
                        out = model.generate(**inp, max_new_tokens=max_new_tokens, do_sample=False)
                    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)
                except torch.cuda.OutOfMemoryError as loi:
                    torch.cuda.empty_cache()
                    if lan == 1:
                        raise QuaTai("het bo nho GPU voi dau vao %d token" % inp["input_ids"].shape[1]) from loi
        finally:
            torch.cuda.empty_cache()
    sinh.ten_mo_hinh, sinh.so_gpu = ten, so_gpu
    return sinh


def theo_doi_gpu():
    import torch

    def dat_lai():
        for i in range(torch.cuda.device_count()):
            torch.cuda.reset_peak_memory_stats(i)

    def doc():
        return [round(torch.cuda.max_memory_allocated(i) / 2**30, 1) for i in range(torch.cuda.device_count())]
    return dat_lai, doc


def _san_sang(url, han=45):
    """Chờ URL công khai trả được /suc_khoe, tức là đường hầm thông THẬT (không chỉ tiến trình đã chạy)."""
    import urllib.request
    kt = time.time() + han
    while time.time() < kt:
        try:
            yc = urllib.request.Request(url + "/suc_khoe", headers={"ngrok-skip-browser-warning": "1", "User-Agent": "meeting-summarizer/1.0"})
            with urllib.request.urlopen(yc, timeout=8) as r:
                if json.loads(r.read().decode("utf-8")).get("ok"):
                    return True
        except Exception:  # noqa: BLE001 - chưa thông thì thử lại
            pass
        time.sleep(2)
    return False


def mo_ngrok():
    """Chạy thẳng chương trình ngrok (pyngrok chỉ dùng để tải về), không qua pyngrok.connect: tùy chọn domain của nó đổi theo phiên bản
    ngrok và đã báo lỗi 'field domain not found'. Thử --url (cách mới), không được thì --domain (cách cũ); mỗi lần đều kiểm tra URL công khai."""
    tok = doc_bi_mat("NGROK_AUTHTOKEN")
    if not tok:
        raise RuntimeError("không có secret NGROK_AUTHTOKEN")
    from pyngrok import conf, ngrok
    duong = conf.get_default().ngrok_path
    if not os.path.exists(duong):
        ngrok.install_ngrok()
    subprocess.run([duong, "config", "add-authtoken", tok], check=True, capture_output=True)
    mien = doc_bi_mat("NGROK_DOMAIN").replace("https://", "").replace("http://", "").strip("/")
    nhat_ky = THU_LAM + "/ngrok.log"
    if not mien:                                     # không có tên miền cố định: lấy URL ngẫu nhiên từ API cục bộ của ngrok
        import urllib.request
        p = subprocess.Popen([duong, "http", str(CONG), "--log", "stdout"], stdout=open(nhat_ky, "w"), stderr=subprocess.STDOUT)
        for _ in range(30):
            time.sleep(1)
            try:
                with urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels", timeout=3) as r:
                    ds = json.loads(r.read().decode("utf-8")).get("tunnels") or []
                if ds:
                    return ds[0]["public_url"].replace("http://", "https://"), "ngrok (URL ngẫu nhiên: thiếu NGROK_DOMAIN, phải dán lại vào nlp_moi.json)"
            except Exception:  # noqa: BLE001
                pass
        p.terminate()
        raise RuntimeError("ngrok không cho URL (xem %s)" % nhat_ky)
    url = "https://" + mien
    for co, gia_tri in (("--url", url), ("--domain", mien)):
        p = subprocess.Popen([duong, "http", str(CONG), co, gia_tri, "--log", "stdout"], stdout=open(nhat_ky, "w"), stderr=subprocess.STDOUT)
        if _san_sang(url):
            return url, "ngrok (tên miền cố định)"
        p.terminate()
        try:
            print("ngrok %s không thông. Cuối nhật ký:\n%s" % (co, "".join(open(nhat_ky, encoding="utf-8", errors="replace").readlines()[-6:])), flush=True)
        except OSError:
            pass
    raise RuntimeError("ngrok mở không được với tên miền %s (xem %s)" % (mien, nhat_ky))


def mo_cloudflared():
    import re
    subprocess.run("wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared && chmod +x cloudflared",
                   shell=True, check=True)
    p = subprocess.Popen(["./cloudflared", "tunnel", "--url", "http://localhost:%d" % CONG], stderr=subprocess.PIPE, text=True)
    han = time.time() + 60
    for dong in p.stderr:
        m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", dong)
        if m:
            threading.Thread(target=lambda: [None for _ in p.stderr], daemon=True).start()     # tiếp tục đọc để ống không đầy
            return m.group(0), "cloudflared (URL ĐỔI mỗi phiên: dán lại vào nlp_moi.json)"
        if time.time() > han:
            break
    raise RuntimeError("cloudflared không cho URL sau 60 giây")


def mo_duong_ham():
    try:
        return mo_ngrok()
    except Exception as loi:  # noqa: BLE001
        print("ngrok không dùng được (%s), thử cloudflared..." % loi, flush=True)
        return mo_cloudflared()


def main():
    sys.path.insert(0, tim_ma())                      # tìm mã TRƯỚC khi cài thư viện: lỗi thì dừng sớm
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers>=4.51", "accelerate", "bitsandbytes",
                    "fastapi", "uvicorn", "pyngrok"], check=True)
    token = doc_bi_mat("NLP_TOKEN")
    if not token:
        token = secrets.token_urlsafe(12)
        print("CHƯA đặt secret NLP_TOKEN: dùng tạm token ngẫu nhiên %s (phải ghi vào nlp_moi.json mỗi phiên)" % token, flush=True)
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")        # giảm phân mảnh bộ nhớ GPU
    print("Dang nap mo hinh (vai phut)...", flush=True)
    sinh = nap_mo_hinh()
    import uvicorn
    cau_hinh = uvicorn.Config(tao_ung_dung(sinh, token, do_gpu=theo_doi_gpu()), host="127.0.0.1", port=CONG, log_level="warning")
    may_chu = uvicorn.Server(cau_hinh)
    threading.Thread(target=may_chu.run, daemon=True).start()
    while not may_chu.started:
        time.sleep(0.5)
    url, cach = mo_duong_ham()
    thong = _san_sang(url, 30)
    print("\n" + "=" * 60 + "\nMAY CHU SAN SANG\n  URL  : %s\n  Cach : %s\n  Token: %s\n" % (url, cach, "(secret NLP_TOKEN)" if doc_bi_mat("NLP_TOKEN") else token)
          + "  Goi tu ngoai duoc: %s\n" % ("CO" if thong else "CHUA (doi vai chuc giay roi mo URL/suc_khoe tren trinh duyet)")
          + "Dan URL vao data/cau_hinh_may/nlp_moi.json (may_chu.url) neu URL moi. GIU o nay chay.\n" + "=" * 60, flush=True)
    lan = 0
    while True:
        time.sleep(60)
        lan += 1
        if lan % 10 == 0:
            print("[van song] %d phut" % lan, flush=True)


if __name__ == "__main__":
    main()
