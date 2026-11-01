# -*- coding: utf-8 -*-
"""
Chấm phần tách người nói (tach_nguoi_noi.py) bằng hai cách.

1. hoi_thoai_gia: hội thoại tiếng Việt GIẢ, biết chính xác ai nói lúc nào.
   Bộ họp đang dùng để chấm nhận dạng không có thông tin người nói, nên lấy ViMD (giọng 63 tỉnh,
   có mã người nói, CC BY-NC-ND 4.0, chỉ dùng để đánh giá, không phát tán lại). Ghép các câu của
   2-5 người CÙNG một tỉnh (giọng gần nhau, giống một nhóm họp) thành các cuộc nói chuyện khoảng
   2 phút, xen kẽ người nói, khoảng lặng 0,2-1 giây. Chấm bằng DER (tỉ lệ lỗi tách người nói, thước
   đo chuẩn, pyannote.metrics), tách ra 3 phần: nhầm người, bỏ sót tiếng nói, báo nhầm tiếng nói.
   Hạn chế (ghi khi báo cáo): không có nói chồng, mỗi người ghi bằng micro riêng nên DỄ hơn họp thật.
   So các cấu hình định sẵn trong một lần chạy (không chỉnh thêm theo kết quả):
       community-1, không biết số người   |   community-1, biết số người   |   bản cũ 3.1 (nếu tải được)

2. hop_that: buổi họp thật của nhóm, lời gốc có ghi người nói (xem tao_bo_hop_that.py). Không có
   mốc thời gian của lời gốc nên không tính được DER; thay vào đó so từng chữ máy nghe với lời gốc
   rồi tính TỈ LỆ CHỮ GÁN ĐÚNG NGƯỜI (ghép nhãn A/B của máy với tên thật theo cách khớp nhiều chữ nhất).

Cách dùng:
    pip install -r requirements_tach_nguoi.txt
    python src/asr/danh_gia_tach_nguoi.py hoi_thoai_gia                 (lần đầu tải ViMD ~450 MB)
    python src/asr/chuyen_giong_noi.py data/bo_danh_gia/hop_that/audio/hop_that_01.wav --so-nguoi 3 --ghi-de
    python src/asr/danh_gia_tach_nguoi.py hop_that
    python src/asr/danh_gia_tach_nguoi.py toc_do      (so tốc độ các cấu hình tách người nói + lỗi nghe theo người)
"""
import argparse
import contextlib
import io
import os
import json
import random
import sys
import time
import warnings
import wave
from collections import Counter, defaultdict
from pathlib import Path

import jiwer
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chuyen_giong_noi as asr  # noqa: E402
import tach_nguoi_noi as tnn  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SR = asr.TAN_SO_MAU
THU_MUC_BO = asr.THU_MUC_GOC / "data" / "bo_danh_gia"
THU_MUC_HOI_THOAI = THU_MUC_BO / "tach_nguoi_hoi_thoai"
SO_HOI_THOAI = 12
SO_NGUOI_MOI_HOI_THOAI = (2, 3, 4, 5)   # lần lượt, đủ các cỡ nhóm họp
DO_DAI_HOI_THOAI = 120.0                # giây
KHOANG_LANG = (0.2, 1.0)                # giây giữa hai câu
SO_CAU_TOI_THIEU_MOI_NGUOI = 5
HAT_GIONG = 2026
VIEN_DER = 0.5   # bỏ 0,25 giây mỗi bên ranh giới khi tính DER (mốc ranh giới của lời gốc ghép không chính xác tuyệt đối)
CAU_HINH = [
    # (tên in ra, mô hình, có cho biết số người không)
    ("community-1, không biết số người", tnn.MO_HINH_MAC_DINH, False),
    ("community-1, biết số người", tnn.MO_HINH_MAC_DINH, True),
]
# (Bản cũ pyannote/speaker-diarization-3.1 đã bỏ khỏi phép so: cần bấm đồng ý điều khoản riêng, và
# community-1 là bản kế nhiệm do chính pyannote khuyên dùng.)


# ======================================================================
# 1. HỘI THOẠI GIẢ TỪ ViMD
# ======================================================================
def ghi_wav(duong_dan, song_am):
    with wave.open(str(duong_dan), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(song_am, -1, 1) * 32767).astype(np.int16).tobytes())


def doc_wav(duong_dan):
    with wave.open(str(duong_dan)) as f:
        return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32) / 32767


def khoang_co_tieng(song_am):
    """Đầu và cuối phần có tiếng nói trong một câu (bỏ im lặng ở hai đầu file gốc). None nếu không có."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    moc = get_speech_timestamps(song_am, VadOptions(min_silence_duration_ms=1000, speech_pad_ms=0))
    if not moc:
        return None
    return moc[0]["start"] / SR, moc[-1]["end"] / SR


NGUNG_TRONG_CAU_MS = 300   # lời gốc chi tiết: chỗ ngừng >= 0,3 giây trong một câu không tính là đang nói


def khoang_noi_trong_cau(song_am, bat_dau, ket_thuc):
    """Các khoảng thật sự có tiếng nói trong một câu [bat_dau, ket_thuc] (giây) của hội thoại ghép.
    Lời gốc cũ lấy nguyên từ đầu tới cuối câu, nên chỗ người đọc ngừng giữa câu cũng bị tính là "đang
    nói" -> máy không báo nói ở đó bị tính là bỏ sót, dù máy đúng. Bản này tách theo chỗ ngừng."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    tu = max(int(bat_dau * SR), 0)
    den = min(int(ket_thuc * SR), len(song_am))
    if den <= tu:
        return []
    moc = get_speech_timestamps(song_am[tu:den], VadOptions(min_silence_duration_ms=NGUNG_TRONG_CAU_MS,
                                                             speech_pad_ms=30))
    ra = [(max(bat_dau, (tu + m["start"]) / SR), min(ket_thuc, (tu + m["end"]) / SR)) for m in moc]
    # VAD dò hụt (chỉ thấy một mẩu nhỏ của câu đọc) thì không tin, giữ nguyên câu như lời gốc cũ
    if sum(k - b for b, k in ra) < 0.5 * (ket_thuc - bat_dau):
        return [(bat_dau, ket_thuc)]
    return ra


def loi_goc_chi_tiet(m, song_am, goc):
    """Lời gốc chi tiết (theo chỗ ngừng) của một hội thoại, tính một lần rồi lưu cạnh file gốc."""
    tep = THU_MUC_HOI_THOAI / f"{m['id']}_chi_tiet.json"
    if tep.exists() and tep.stat().st_mtime >= (THU_MUC_HOI_THOAI / f"{m['id']}.json").stat().st_mtime:
        return [tuple(k) for k in json.loads(tep.read_text(encoding="utf-8"))]
    ra = [(round(b, 3), round(k, 3), g["nguoi"])
          for g in goc for b, k in khoang_noi_trong_cau(song_am, g["start"], g["end"]) if k > b]
    tep.write_text(json.dumps(ra, ensure_ascii=False), encoding="utf-8")
    return ra


def khoa_vung(dong):
    for cot in ("province_name", "province", "province_code", "region"):
        if dong.get(cot):
            return str(dong[cot])
    return "?"


def lay_cau_vimd():
    """Đọc một file ViMD (dùng lại hàm tải của tai_bo_danh_gia). Trả {vùng: {người: [dòng]}}."""
    import tai_bo_danh_gia as tbd
    cau_hinh = dict(tbd.CAC_BO["vimd"], cac_tep=tbd.CAC_BO["vimd"]["cac_tep"][:1])
    cac_dong = tbd.cac_dong_parquet(cau_hinh, THU_MUC_BO / "vimd")
    nhom = defaultdict(lambda: defaultdict(list))
    for _, dong in cac_dong:
        nguoi = dong.get("speakerID")
        if nguoi and len(tbd.lay_van_ban(dong, cau_hinh).split()) >= 3:
            nhom[khoa_vung(dong)][str(nguoi)].append(dong)
    return {vung: {n: ds for n, ds in nguoi.items() if len(ds) >= SO_CAU_TOI_THIEU_MOI_NGUOI}
            for vung, nguoi in nhom.items()}


def song_am_cua_dong(dong):
    import tai_bo_danh_gia as tbd
    from faster_whisper import decode_audio
    du_lieu, _ = tbd.am_thanh_parquet(dong["_tep"], dong["_dong"])
    return decode_audio(io.BytesIO(du_lieu), sampling_rate=SR)


def tao_hoi_thoai(so_hoi_thoai=SO_HOI_THOAI, hat_giong=HAT_GIONG):
    """Tạo (hoặc dùng lại) các hội thoại giả: <id>.wav + <id>.json [{"start","end","nguoi"}]."""
    THU_MUC_HOI_THOAI.mkdir(parents=True, exist_ok=True)
    tep_ds = THU_MUC_HOI_THOAI / "danh_sach.json"
    if tep_ds.exists():
        ds = json.loads(tep_ds.read_text(encoding="utf-8"))
        # Lần tạo trước có thể ra ít hơn số yêu cầu (bỏ cỡ nhóm không đủ người): vẫn dùng lại nếu cùng số yêu cầu
        cung_yeu_cau = ds and ds[0].get("so_yeu_cau", SO_HOI_THOAI) >= so_hoi_thoai
        if (len(ds) >= so_hoi_thoai or cung_yeu_cau) and all((THU_MUC_HOI_THOAI / m["tep"]).exists() for m in ds):
            return ds[:so_hoi_thoai]
    print("Tạo hội thoại giả từ ViMD (chỉ làm lần đầu)...")
    theo_vung = lay_cau_vimd()
    ngau_nhien = random.Random(hat_giong)
    ds = []
    for i in range(so_hoi_thoai):
        k = SO_NGUOI_MOI_HOI_THOAI[i % len(SO_NGUOI_MOI_HOI_THOAI)]
        vung_du = sorted(v for v, nguoi in theo_vung.items() if len(nguoi) >= k)
        if not vung_du:
            print(f"  ⚠ Không vùng nào đủ {k} người có từ {SO_CAU_TOI_THIEU_MOI_NGUOI} câu, bỏ hội thoại {i + 1}")
            continue
        vung = ngau_nhien.choice(vung_du)
        cac_nguoi = ngau_nhien.sample(sorted(theo_vung[vung]), k)
        con_lai = {n: ngau_nhien.sample(theo_vung[vung][n], len(theo_vung[vung][n])) for n in cac_nguoi}
        manh, nhan, t, truoc, so_cau_hong = [], [], 0.0, None, 0
        while t < DO_DAI_HOI_THOAI and so_cau_hong < 50:
            # Đổi người phần lớn thời gian; thỉnh thoảng một người nói hai câu liền
            ung_vien = [n for n in cac_nguoi if n != truoc] if ngau_nhien.random() > 0.2 or truoc is None \
                else [truoc]
            nguoi = ngau_nhien.choice(ung_vien)
            if not con_lai[nguoi]:
                con_lai[nguoi] = ngau_nhien.sample(theo_vung[vung][nguoi], len(theo_vung[vung][nguoi]))
            song = song_am_cua_dong(con_lai[nguoi].pop())
            co_tieng = khoang_co_tieng(song)
            if co_tieng is None:   # câu không có tiếng nói (file gốc hỏng): bỏ qua
                so_cau_hong += 1
                continue
            lang = np.zeros(int(ngau_nhien.uniform(*KHOANG_LANG) * SR), dtype=np.float32)
            manh += [lang, song.astype(np.float32)]
            t += len(lang) / SR
            nhan.append({"start": round(t + co_tieng[0], 3), "end": round(t + co_tieng[1], 3), "nguoi": nguoi})
            t += len(song) / SR
            truoc = nguoi
        if not nhan:
            print(f"  ⚠ Hội thoại {i + 1}: không lấy được câu nào có tiếng nói, bỏ qua")
            continue
        ma = f"hoi_thoai_{i + 1:02d}_{k}nguoi"
        ghi_wav(THU_MUC_HOI_THOAI / f"{ma}.wav", np.concatenate(manh))
        (THU_MUC_HOI_THOAI / f"{ma}.json").write_text(json.dumps(nhan, ensure_ascii=False), encoding="utf-8")
        ds.append({"id": ma, "tep": f"{ma}.wav", "so_nguoi": k, "vung": vung, "do_dai": round(t, 1)})
        print(f"  {ma}: {k} người, vùng {vung}, {t:.0f} giây, {len(nhan)} câu")
    for m in ds:
        m["so_yeu_cau"] = so_hoi_thoai
    tep_ds.write_text(json.dumps(ds, ensure_ascii=False, indent=2), encoding="utf-8")
    return ds


def thanh_annotation(cac_khoang):
    from pyannote.core import Annotation, Segment
    bang = Annotation()
    for i, (b, k, n) in enumerate(cac_khoang):
        bang[Segment(b, k), i] = n
    return bang


def cham_mot_cau_hinh(ds, pipeline, biet_so_nguoi, in_tung_cai=True, tham_so=None):
    """DER của một pipeline trên các hội thoại giả. Trả (DER tổng, {id: DER}, tỉ lệ thời gian / độ dài)."""
    from pyannote.metrics.diarization import DiarizationErrorRate
    do = DiarizationErrorRate(collar=VIEN_DER)
    tung_cai, thoi_gian, do_dai = {}, 0.0, 0.0
    for m in ds:
        song = doc_wav(THU_MUC_HOI_THOAI / m["tep"])
        goc = json.loads((THU_MUC_HOI_THOAI / f"{m['id']}.json").read_text(encoding="utf-8"))
        bd = time.time()
        ra = tnn.tach(song, pipeline, **(tham_so(m) if tham_so else
                                          {"so_nguoi": m["so_nguoi"] if biet_so_nguoi else None}))
        thoi_gian += time.time() - bd
        do_dai += len(song) / SR
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # "uem was approximated": đúng ý, chấm trên toàn đoạn
            tung_cai[m["id"]] = do(thanh_annotation(loi_goc_chi_tiet(m, song, goc)), thanh_annotation(ra))
        if in_tung_cai:
            print(f"  {m['id']:<22} DER {tung_cai[m['id']]:6.1%}")
    return abs(do), tung_cai, thoi_gian / do_dai


BUOC_THU_BIET_SO_NGUOI = 0.2   # đo trên họp thật: biết số người thì 98,7% chữ đúng người (bước 0,1: 98,6%)
NGUONG_DER_TANG = 0.01         # luật chọn (định trước): DER tổng không tăng quá 1 điểm...
NGUONG_DER_TANG_MOT_CAI = 0.05 # ...không hội thoại nào tăng quá 5 điểm...
NGUONG_NHANH_HON = 1.5         # ...và nhanh hơn ít nhất 1,5 lần


def kiem_buoc_biet_so_nguoi(so_hoi_thoai=SO_HOI_THOAI, so_luong=None):
    """Kiểm trên hội thoại giả (bộ KHÁC với họp thật đã dùng để thấy hiện tượng) xem khi biết số người
    có dùng bước trượt lớn hơn được không. Đạt luật thì ghi vào thông số của máy, không đạt thì xóa."""
    ds = tao_hoi_thoai(so_hoi_thoai)
    pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, so_luong)
    pipeline._buoc_biet_so_nguoi = None      # đo tay từng bước, không để tach() tự đổi
    buoc_thuong = pipeline._buoc_thuong
    print(f"\n{len(ds)} hội thoại giả, biết số người. So bước trượt {buoc_thuong} (đang dùng) với "
          f"{BUOC_THU_BIET_SO_NGUOI}. Luật (định trước): DER tổng không tăng quá {NGUONG_DER_TANG * 100:.0f} điểm, "
          f"không hội thoại nào tăng quá {NGUONG_DER_TANG_MOT_CAI * 100:.0f} điểm, nhanh hơn ít nhất "
          f"{NGUONG_NHANH_HON:g} lần.")
    ket_qua = {}
    for buoc in (buoc_thuong, BUOC_THU_BIET_SO_NGUOI):
        tnn.dat_toc_do(pipeline, buoc=buoc)
        print(f"=== bước {buoc} ===")
        ket_qua[buoc] = cham_mot_cau_hinh(ds, pipeline, True)
        print(f"  -> DER {ket_qua[buoc][0]:.1%}, tốc độ {ket_qua[buoc][2]:.2f}x độ dài")
    (der_cu, cu, tg_cu), (der_moi, moi, tg_moi) = ket_qua[buoc_thuong], ket_qua[BUOC_THU_BIET_SO_NGUOI]
    tang_nhieu_nhat = max(moi[k] - cu[k] for k in cu)
    nhanh = tg_cu / tg_moi
    dat = der_moi - der_cu <= NGUONG_DER_TANG and tang_nhieu_nhat <= NGUONG_DER_TANG_MOT_CAI and nhanh >= NGUONG_NHANH_HON
    print(f"\nDER {der_cu:.1%} -> {der_moi:.1%} | hội thoại tăng nhiều nhất {tang_nhieu_nhat * 100:+.1f} điểm | "
          f"nhanh gấp {nhanh:.2f} lần")
    if dat:
        tep = tnn.doi_buoc_biet_so_nguoi(BUOC_THU_BIET_SO_NGUOI,
                                         f"DER {der_cu:.1%} -> {der_moi:.1%}, nhanh {nhanh:.2f}x trên {len(ds)} hội thoại giả")
        print(f"-> ĐẠT: khi nhập số người sẽ dùng bước {BUOC_THU_BIET_SO_NGUOI}. Đã ghi {tep.relative_to(asr.THU_MUC_GOC)}")
    else:
        tnn.doi_buoc_biet_so_nguoi(None, "không đạt luật, giữ bước thường")
        print("-> KHÔNG ĐẠT: giữ bước thường cho mọi trường hợp.")


# Gợi ý số người: người dùng thường biết chắc số người DỰ HỌP, không biết chắc số người NÓI. Đo xem dùng số người
# dự họp làm giới hạn trên có giúp không. "+2" giả lập 2 người dự mà không nói. Luật (định trước): tối đa = thật + 2
# (hoặc một cấu hình "tối đa thật+2" có hạ ngưỡng) phải hơn không nhập >= 5 điểm chữ đúng người trên họp thật, và
# DER hội thoại giả không tệ hơn không nhập quá 1 điểm. Nhiều cấu hình đạt thì chọn cấu hình đúng người cao nhất.
# Lỗi khi không nhập số người (họp thật: 6 người bị gộp còn 4) là ĐẾM THIẾU, mà giới hạn trên không sửa được đếm
# thiếu. Nên đo thêm: hạ ngưỡng gom giọng (tách bạo hơn) KÈM giới hạn trên = số người dự họp để không tách quá tay.
# (tên, tham số tach, độ lệch ngưỡng gom giọng so với mặc định của mô hình)
CAU_HINH_GOI_Y = [
    ("không nhập", lambda k: {}, 0.0),
    ("tối đa = số người thật", lambda k: {"toi_da": k}, 0.0),
    ("tối đa = thật + 2", lambda k: {"toi_da": k + 2}, 0.0),
    ("tối đa thật+2, ngưỡng -0,05", lambda k: {"toi_da": k + 2}, -0.05),
    ("tối đa thật+2, ngưỡng -0,10", lambda k: {"toi_da": k + 2}, -0.10),
    ("nhập đúng số người", lambda k: {"so_nguoi": k}, 0.0),
]
NGUONG_GOI_Y_HOP_THAT = 0.05
NGUONG_GOI_Y_DER = 0.01


def so_goi_y_so_nguoi(ten_bo="hop_that", so_hoi_thoai=SO_HOI_THOAI, so_luong=None):
    pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, so_luong)
    gom = getattr(pipeline, "clustering", None)
    nguong_goc = getattr(gom, "threshold", None)
    print(f"Ngưỡng gom giọng mặc định của mô hình: {nguong_goc}")

    def dat_nguong(lech):
        if nguong_goc is not None:
            gom.threshold = float(nguong_goc) + lech
    ket_qua = {}
    nhan = json.loads((THU_MUC_BO / ten_bo / "nhan.json").read_text(encoding="utf-8"))[0]
    k = len({l["nguoi"] for l in nhan["luot"]})
    cac_tu = tu_asr_hop_that(nhan, ten_bo, so_luong or asr.SO_LUONG_CPU)
    song = asr.doc_am_thanh(THU_MUC_BO / ten_bo / nhan["tep"])
    print(f"\n=== Gợi ý số người: họp thật {ten_bo} ({k} người nói), tỉ lệ chữ gán đúng người ===")
    for ten, ham, lech in CAU_HINH_GOI_Y:
        if lech and nguong_goc is None:
            continue
        dat_nguong(lech)
        bd = time.time()
        luot = tnn.tach(song, pipeline, **ham(k))
        kq = cham_nguoi_theo_chu(nhan["luot"], asr.tach_cau(asr.gan_nguoi_vao_tu(cac_tu, luot)))
        ket_qua.setdefault(ten, {})["hop_that"] = kq["ty_le"]
        print(f"  {ten:<24} {kq['ty_le']:6.1%} đúng người | máy tách {len(kq['may'])} người | "
              f"{time.time() - bd:.0f} giây")
    ds = tao_hoi_thoai(so_hoi_thoai)
    print(f"\n=== Gợi ý số người: {len(ds)} hội thoại giả, DER (càng thấp càng tốt) ===")
    for ten, ham, lech in CAU_HINH_GOI_Y:
        if ten not in ket_qua:
            continue
        dat_nguong(lech)
        der, _, toc_do = cham_mot_cau_hinh(ds, pipeline, False, in_tung_cai=False,
                                           tham_so=lambda m, ham=ham: ham(m["so_nguoi"]))
        ket_qua[ten]["der"] = der
        print(f"  {ten:<24} DER {der:6.1%} | {toc_do:.2f} lần độ dài")
    dat_nguong(0.0)
    moc = ket_qua["không nhập"]
    print("\nSo với không nhập (luật: họp thật >= +5 điểm, DER hội thoại giả không tệ hơn quá 1 điểm):")
    dat = []
    for ten, _, _ in CAU_HINH_GOI_Y:
        if not ten.startswith("tối đa thật+2") and ten != "tối đa = thật + 2" or ten not in ket_qua:
            continue
        thu = ket_qua[ten]
        ok = thu["hop_that"] - moc["hop_that"] >= NGUONG_GOI_Y_HOP_THAT and thu["der"] - moc["der"] <= NGUONG_GOI_Y_DER
        dat += [ten] if ok else []
        print(f"  {ten:<28} họp thật {(thu['hop_that'] - moc['hop_that']) * 100:+.1f} điểm, "
              f"DER {(thu['der'] - moc['der']) * 100:+.1f} điểm -> {'ĐẠT' if ok else 'không đạt'}")
    if dat:
        chon = max(dat, key=lambda t: ket_qua[t]["hop_that"])
        print(f"-> CHỌN: {chon}. Giao diện dùng ô 'Số người dự họp' làm cách nhập chính.")
    else:
        print("-> KHÔNG ĐẠT: số người dự họp không giúp đủ; giao diện nên hỏi số người nói.")


# Đo 28/10 (goi_y_so_nguoi): giới hạn trên và hạ ngưỡng gom KHÔNG đổi kết quả (82,4% / DER 6,4%): ngưỡng chỉ dùng
# cho bước gom khởi đầu, số người cuối cùng do bước VBx quyết định. Tham số chính của VBx là Fb (mức ràng buộc giữa
# các giọng). Đo khi KHÔNG nhập số người, nhân Fb mặc định với các hệ số dưới. Luật (định trước): hơn mặc định
# >= 5 điểm chữ đúng người trên họp thật và DER hội thoại giả không tệ hơn quá 1 điểm; đạt thì CHƯA đổi ngay mà phải
# xác nhận trên họp thật mới (YouTube) không tệ hơn mặc định.
HE_SO_FB = [1.0, 0.25, 0.5, 2.0, 4.0]


def so_tham_so_vbx(ten_bo="hop_that", so_hoi_thoai=SO_HOI_THOAI, so_luong=None):
    pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, so_luong)
    gom = getattr(pipeline, "clustering", None)
    fb_goc = getattr(gom, "Fb", None)
    if fb_goc is None:
        sys.exit("Mô hình không có tham số Fb (không phải VBx): bỏ qua phép đo này.")
    print(f"Fb mặc định của mô hình: {fb_goc}, Fa: {getattr(gom, 'Fa', None)}")
    nhan = json.loads((THU_MUC_BO / ten_bo / "nhan.json").read_text(encoding="utf-8"))[0]
    k = len({l["nguoi"] for l in nhan["luot"]})
    cac_tu = tu_asr_hop_that(nhan, ten_bo, so_luong or asr.SO_LUONG_CPU)
    song = asr.doc_am_thanh(THU_MUC_BO / ten_bo / nhan["tep"])
    ds = tao_hoi_thoai(so_hoi_thoai)
    ket_qua = {}
    print(f"\n=== Fb khi KHÔNG nhập số người: họp thật {ten_bo} ({k} người) và {len(ds)} hội thoại giả ===")
    for he_so in HE_SO_FB:
        luot = tnn.tach(song, pipeline, he_so_fb=he_so)
        kq = cham_nguoi_theo_chu(nhan["luot"], asr.tach_cau(asr.gan_nguoi_vao_tu(cac_tu, luot)))
        der, _, _ = cham_mot_cau_hinh(ds, pipeline, False, in_tung_cai=False,
                                      tham_so=lambda m, h=he_so: {"he_so_fb": h})
        ket_qua[he_so] = (kq["ty_le"], der)
        print(f"  Fb x{he_so:<5g} họp thật {kq['ty_le']:6.1%} đúng người, máy tách {len(kq['may'])} người | "
              f"hội thoại giả DER {der:6.1%}")
    tnn.dat_fb(pipeline, 1.0)
    moc = ket_qua[1.0]
    dat = [h for h in HE_SO_FB if h != 1.0 and ket_qua[h][0] - moc[0] >= NGUONG_GOI_Y_HOP_THAT
           and ket_qua[h][1] - moc[1] <= NGUONG_GOI_Y_DER]
    if dat:
        chon = max(dat, key=lambda h: ket_qua[h][0])
        print(f"-> ỨNG VIÊN: Fb x{chon:g} (họp thật {(ket_qua[chon][0] - moc[0]) * 100:+.1f} điểm, DER "
              f"{(ket_qua[chon][1] - moc[1]) * 100:+.1f} điểm). Chưa đổi: chờ xác nhận trên họp thật mới.")
    else:
        print("-> KHÔNG có hệ số Fb nào đạt luật: giữ mặc định; khi không biết số người thì dùng 'Tách lại người nói'.")


# Xác nhận Fb x0,5 trên họp thật MỚI (chưa dùng để chỉnh). Luật (định trước, 28/10): trên MỖI bộ mới, Fb x0,5 không
# kém Fb gốc quá 1 điểm chữ đúng người, và trung bình các bộ mới không kém Fb gốc. Đạt thì đổi
# tach_nguoi_noi.HE_SO_FB_KHI_TU_DOAN = 0,5.
HE_SO_FB_UNG_VIEN = 0.5
NGUONG_FB_MOI_BO = 0.01


def xac_nhan_fb(cac_bo, so_luong=None):
    pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, so_luong)
    dong = []
    print(f"\n=== Xác nhận Fb x{HE_SO_FB_UNG_VIEN:g} khi không nhập số người, trên họp thật mới ===")
    for ten_bo in cac_bo:
        nhan = json.loads((THU_MUC_BO / ten_bo / "nhan.json").read_text(encoding="utf-8"))[0]
        if not nhan.get("luot"):
            print(f"  {ten_bo}: lời gốc chưa ghi người nói, bỏ qua")
            continue
        k = len({l["nguoi"] for l in nhan["luot"]})
        cac_tu = tu_asr_hop_that(nhan, ten_bo, so_luong or asr.SO_LUONG_CPU)
        song = asr.doc_am_thanh(THU_MUC_BO / ten_bo / nhan["tep"])
        kq = {}
        for ten, tham_so in (("gốc", {"he_so_fb": 1.0}), ("ứng viên", {"he_so_fb": HE_SO_FB_UNG_VIEN}),
                             ("nhập đúng", {"so_nguoi": k})):
            r = cham_nguoi_theo_chu(nhan["luot"], asr.tach_cau(asr.gan_nguoi_vao_tu(cac_tu, tnn.tach(song, pipeline,
                                                                                                    **tham_so))))
            kq[ten] = r
        dong.append((ten_bo, kq))
        print(f"  {ten_bo} ({k} người, {len(song) / asr.TAN_SO_MAU / 60:.1f} phút, lỗi nghe {kq['gốc']['wer']:.1%}): "
              f"Fb gốc {kq['gốc']['ty_le']:.1%} ({len(kq['gốc']['may'])} người) | Fb x{HE_SO_FB_UNG_VIEN:g} "
              f"{kq['ứng viên']['ty_le']:.1%} ({len(kq['ứng viên']['may'])} người) | nhập đúng "
              f"{kq['nhập đúng']['ty_le']:.1%}")
    if not dong:
        sys.exit("Không có bộ nào để xác nhận.")
    moi_bo = all(kq["ứng viên"]["ty_le"] >= kq["gốc"]["ty_le"] - NGUONG_FB_MOI_BO for _, kq in dong)
    tb_goc = sum(kq["gốc"]["ty_le"] for _, kq in dong) / len(dong)
    tb_moi = sum(kq["ứng viên"]["ty_le"] for _, kq in dong) / len(dong)
    print(f"Trung bình: Fb gốc {tb_goc:.1%}, Fb x{HE_SO_FB_UNG_VIEN:g} {tb_moi:.1%}")
    print("-> " + ("ĐẠT: đổi HE_SO_FB_KHI_TU_DOAN = 0,5" if moi_bo and tb_moi >= tb_goc
                   else "KHÔNG ĐẠT: giữ Fb gốc; khi không biết số người dùng 'Tách lại người nói'"))


# Đo 01/11 trên họp thật mới: NHẬP ĐÚNG số người lại kém hơn để máy tự đoán (hop_that_02 61,8%, hop_that_03 81,0%
# so với 96,9% / 96,6%), có thể do ép số người khi có người chỉ nói một hai câu (máy tách đôi người nói nhiều), hoặc
# do bước trượt 0,2 dùng riêng khi nhập số người. Phép đo này tách hai nguyên nhân. Luật (định trước, 01/11):
#   - nhập đúng (bước tốt hơn) không hơn tự đoán >= 1 điểm trung bình -> giao diện khuyên để máy tự đoán (đã làm);
#   - nhập đúng với bước 0,1 hơn bước 0,2 >= 2 điểm trung bình -> bỏ bước riêng 0,2 (xóa khỏi thông số máy).
def so_sanh_nhap_so_nguoi(cac_bo, so_luong=None):
    pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, so_luong)
    buoc_rieng = getattr(pipeline, "_buoc_biet_so_nguoi", None)
    tong = defaultdict(list)
    print(f"\n=== Tự đoán (Fb x{tnn.HE_SO_FB_KHI_TU_DOAN:g}) so với nhập đúng số người (bước {buoc_rieng} / bước thường) ===")
    for ten_bo in cac_bo:
        nhan = json.loads((THU_MUC_BO / ten_bo / "nhan.json").read_text(encoding="utf-8"))[0]
        k = len({l["nguoi"] for l in nhan["luot"]})
        dem = Counter(l["nguoi"] for l in nhan["luot"])
        cac_tu = tu_asr_hop_that(nhan, ten_bo, so_luong or asr.SO_LUONG_CPU)
        song = asr.doc_am_thanh(THU_MUC_BO / ten_bo / nhan["tep"])
        dong = []
        for ten, tham_so, buoc in (("tự đoán", {}, buoc_rieng), ("nhập đúng, bước riêng", {"so_nguoi": k}, buoc_rieng),
                                   ("nhập đúng, bước thường", {"so_nguoi": k}, None)):
            pipeline._buoc_biet_so_nguoi = buoc
            bd = time.time()
            r = cham_nguoi_theo_chu(nhan["luot"], asr.tach_cau(asr.gan_nguoi_vao_tu(cac_tu, tnn.tach(song, pipeline,
                                                                                                    **tham_so))))
            tong[ten].append(r["ty_le"])
            dong.append(f"{ten} {r['ty_le']:.1%} ({len(r['may'])} người, {time.time() - bd:.0f} giây)")
        it_noi = sum(1 for n, so in dem.items() if so <= 1)
        print(f"  {ten_bo} ({k} người, {it_noi} người chỉ nói 1 lượt): " + " | ".join(dong))
    pipeline._buoc_biet_so_nguoi = buoc_rieng
    tb = {ten: sum(v) / len(v) for ten, v in tong.items()}
    print("Trung bình: " + " | ".join(f"{ten} {v:.1%}" for ten, v in tb.items()))
    tot_nhat_nhap = max(tb["nhập đúng, bước riêng"], tb["nhập đúng, bước thường"])
    print("-> " + ("Nhập đúng số người hơn tự đoán rõ: giao diện nên khuyên nhập" if tot_nhat_nhap - tb["tự đoán"] >= 0.01
                   else "Tự đoán không kém nhập đúng: giao diện khuyên để máy tự đoán (giữ như hiện tại)"))
    if tb["nhập đúng, bước thường"] - tb["nhập đúng, bước riêng"] >= 0.02:
        tnn.doi_buoc_biet_so_nguoi(None, "bỏ: nhập đúng số người với bước thường tốt hơn trên họp thật (01/11)")
        print("-> Bước riêng 0,2 làm kém đi khi nhập số người: đã bỏ khỏi thông số máy.")
    else:
        print("-> Giữ bước riêng khi nhập số người.")


def cham_hoi_thoai(so_hoi_thoai=SO_HOI_THOAI, so_luong=None):
    from pyannote.metrics.diarization import DiarizationErrorRate
    ds = tao_hoi_thoai(so_hoi_thoai)
    print(f"\n{len(ds)} hội thoại giả, tổng {sum(m['do_dai'] for m in ds) / 60:.1f} phút, "
          f"số người: {dict(sorted(Counter(m['so_nguoi'] for m in ds).items()))}")
    print("Chỉ số: DER (càng thấp càng tốt) = nhầm người + bỏ sót tiếng nói + báo nhầm tiếng nói, "
          f"bỏ {VIEN_DER / 2:g} giây mỗi bên ranh giới.")
    print("Lời gốc chi tiết: tách mỗi câu theo chỗ ngừng >= "
          f"{NGUNG_TRONG_CAU_MS} ms (bản cũ tính cả chỗ ngừng là đang nói); in kèm DER theo lời gốc cũ để so.")
    print(f"Thông số tốc độ của máy này: {tnn.doc_toc_do_may() or 'mặc định pyannote'}\n")
    tong_ket = []
    for ten, mo_hinh, biet_so_nguoi in CAU_HINH:
        print(f"=== {ten} ({mo_hinh}) ===")
        try:
            pipeline = tnn.nap_mo_hinh(mo_hinh, so_luong)
        except tnn.LoiTachNguoi as loi:
            print(f"  bỏ qua: {loi}\n")
            continue
        do = DiarizationErrorRate(collar=VIEN_DER)
        do_cu = DiarizationErrorRate(collar=VIEN_DER)
        tong = Counter()
        dung_so_nguoi = 0
        thoi_gian = do_dai = 0.0
        for m in ds:
            song = doc_wav(THU_MUC_HOI_THOAI / m["tep"])
            goc = json.loads((THU_MUC_HOI_THOAI / f"{m['id']}.json").read_text(encoding="utf-8"))
            bd = time.time()
            ra = tnn.tach(song, pipeline, so_nguoi=m["so_nguoi"] if biet_so_nguoi else None)
            thoi_gian += time.time() - bd
            do_dai += len(song) / SR
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")   # "uem was approximated": đúng ý, chấm trên toàn đoạn
                chi_tiet = do(thanh_annotation(loi_goc_chi_tiet(m, song, goc)), thanh_annotation(ra), detailed=True)
                do_cu(thanh_annotation([(g["start"], g["end"], g["nguoi"]) for g in goc]), thanh_annotation(ra))
            for khoa in ("confusion", "missed detection", "false alarm", "total"):
                tong[khoa] += chi_tiet[khoa]
            so_doan_ra = len({n for _, _, n in ra})
            dung_so_nguoi += so_doan_ra == m["so_nguoi"]
            print(f"  {m['id']:<22} DER {chi_tiet['diarization error rate']:6.1%} | đoán {so_doan_ra} người "
                  f"(thật {m['so_nguoi']})")
        der = (tong["confusion"] + tong["missed detection"] + tong["false alarm"]) / tong["total"]
        dong = (f"{ten:<34} DER {der:6.1%} | nhầm người {tong['confusion'] / tong['total']:6.1%} | "
                f"bỏ sót {tong['missed detection'] / tong['total']:5.1%} | báo nhầm "
                f"{tong['false alarm'] / tong['total']:5.1%} | đúng số người {dung_so_nguoi}/{len(ds)} | "
                f"tốc độ {thoi_gian / do_dai:.2f}x độ dài | (lời gốc cũ: DER {abs(do_cu):.1%})")
        tong_ket.append(dong)
        print(f"  -> {dong}\n")
    print("=== TỔNG KẾT TÁCH NGƯỜI NÓI (hội thoại giả ViMD) ===")
    for dong in tong_ket:
        print(dong)


# ======================================================================
# 2. HỌP THẬT: TỈ LỆ CHỮ GÁN ĐÚNG NGƯỜI
# ======================================================================
def tu_kem_nguoi(cac_doan, khoa_nguoi, khoa_chu):
    """[(chữ đã chuẩn hóa, người)] cho cả bài, chuẩn hóa giống lúc chấm lỗi nhận dạng."""
    import danh_gia_bo as dg
    ket_qua = []
    for d in cac_doan:
        for chu in dg.chuan_hoa_danh_gia(d[khoa_chu]).split():
            ket_qua.append((chu, d[khoa_nguoi]))
    return ket_qua


def ghep_nhan(cap):
    """Ghép nhãn máy (A, B...) với tên thật sao cho nhiều chữ khớp nhất (thuật toán Hungary)."""
    from scipy.optimize import linear_sum_assignment
    that = sorted({a for a, _ in cap})
    may = sorted({b for _, b in cap})
    dem = Counter(cap)
    bang = np.array([[dem[(a, b)] for b in may] for a in that])
    hang, cot = linear_sum_assignment(-bang)
    return {may[c]: that[h] for h, c in zip(hang, cot)}, bang, that, may


def cham_nguoi_theo_chu(cac_luot_goc, cac_cau_may):
    """So từng chữ (theo cách gióng hàng của WER), trả số liệu tỉ lệ chữ gán đúng người."""
    goc = tu_kem_nguoi(cac_luot_goc, "nguoi", "text")
    may = tu_kem_nguoi(cac_cau_may, "speaker", "text")
    do = jiwer.process_words(" ".join(c for c, _ in goc), " ".join(c for c, _ in may))
    cap = []
    for khuc in do.alignments[0]:
        if khuc.type in ("equal", "substitute"):
            for i, j in zip(range(khuc.ref_start_idx, khuc.ref_end_idx), range(khuc.hyp_start_idx, khuc.hyp_end_idx)):
                cap.append((goc[i][1], may[j][1]))
    if not cap:
        return None
    anh_xa, bang, that, nhan_may = ghep_nhan(cap)
    dung = sum(1 for a, b in cap if anh_xa.get(b) == a)
    return {"so_chu": len(cap), "dung": dung, "ty_le": dung / len(cap), "anh_xa": anh_xa,
            "bang": bang, "that": that, "may": nhan_may, "wer": do.wer}


def cham_hop_that(ten_bo="hop_that", tep_transcript=None):
    nhan = json.loads((THU_MUC_BO / ten_bo / "nhan.json").read_text(encoding="utf-8"))[0]
    if not nhan.get("luot"):
        sys.exit("Lời gốc chưa ghi người nói. Ghi mỗi lượt một dòng dạng 'Tên: lời nói' rồi chạy lại "
                 "tao_bo_hop_that.py (xem hướng dẫn trong file đó).")
    tep = Path(tep_transcript) if tep_transcript else asr.THU_MUC_KET_QUA / (Path(nhan["tep"]).stem + ".json")
    if not tep.exists():
        sys.exit(f"Chưa có bản chép lời của máy: {tep}\nChạy trước:  python src/asr/chuyen_giong_noi.py "
                 f"data/bo_danh_gia/{ten_bo}/{nhan['tep']} --ghi-de  (thêm --so-nguoi N nếu biết số người)")
    cau = json.loads(tep.read_text(encoding="utf-8"))
    kq = cham_nguoi_theo_chu(nhan["luot"], cau)
    if kq is None:
        sys.exit("Không gióng được chữ nào giữa lời gốc và bản máy.")
    print(f"=== Tách người nói trên {ten_bo} ({tep.name}) ===")
    print(f"Người nói thật: {len(kq['that'])} ({', '.join(kq['that'])}); máy tách ra: {len(kq['may'])} "
          f"({', '.join(kq['may'])})")
    print("Máy gán -> người thật: " + ", ".join(f"{b} -> {a}" for b, a in sorted(kq["anh_xa"].items())))
    print(f"Chữ gán đúng người: {kq['dung']}/{kq['so_chu']} = {kq['ty_le']:.1%} "
          f"(chỉ tính chữ gióng được với lời gốc; lỗi nhận dạng WER {kq['wer']:.1%})")
    print("\nBảng chữ (hàng: người thật, cột: nhãn máy):")
    print(" " * 14 + "".join(f"{m:>8}" for m in kq["may"]))
    for ten, hang in zip(kq["that"], kq["bang"]):
        print(f"{ten[:12]:<14}" + "".join(f"{x:>8}" for x in hang))
    so_chong = sum(1 for l in nhan["luot"] if l.get("chong"))
    if so_chong:
        print(f"\nCó {so_chong} lượt đánh dấu nói chồng.")


# ======================================================================
# 3. HỌP THẬT: SO TỐC ĐỘ CÁC CẤU HÌNH TÁCH NGƯỜI NÓI + PHÂN TÍCH LỖI NGHE THEO NGƯỜI
# ======================================================================
# Định sẵn trước khi chạy (không thêm bớt theo kết quả). lo: số mẩu xử lý cùng lúc; buoc: bước trượt
# cửa sổ phân đoạn (tỉ lệ cửa sổ 10 giây); luong: số luồng CPU cho torch (None = số nhân thật)
CAU_HINH_TOC_DO = [
    ("mặc định pyannote", None, None, None),
    ("lô 32", 32, None, None),
    ("lô 32, bước 0,2", 32, 0.2, None),
    ("lô 32, bước 0,3", 32, 0.3, None),
    ("lô 32, 4 luồng", 32, None, 4),
]
NGUONG_DUNG_NGUOI = 0.97   # luật chọn: nhanh nhất mà vẫn >= 97% chữ đúng người khi biết số người...
NGUONG_TUT_KHONG_BIET = 0.03   # ...và khi không biết số người không tụt quá 3 điểm so với mặc định
TU_DEM = {"à", "ừ", "ờ", "ừm", "ờm", "ạ", "a", "ơ", "ư", "hừm", "ồ", "ủa"}


def tu_asr_hop_that(nhan, ten_bo, so_luong):
    """Chép lời khúc họp thật đúng như chuyen_giong_noi (chế độ chính xác) MỘT lần, lưu các chữ kèm mốc
    thời gian để các cấu hình tách người nói dùng chung (khỏi chép lời lại mỗi lần, ~20 phút/lần)."""
    from faster_whisper import WhisperModel
    from faster_whisper.transcribe import Word
    tep_luu = THU_MUC_BO / ten_bo / "tu_asr.json"
    tep_am = THU_MUC_BO / ten_bo / nhan["tep"]
    if tep_luu.exists() and tep_luu.stat().st_mtime > tep_am.stat().st_mtime:
        return [Word(**t) for t in json.loads(tep_luu.read_text(encoding="utf-8"))]
    model_ten, dem_im_lang, goi_y, canh_bao = asr.chon_che_do("chinh_xac")
    if canh_bao:
        print(f"  ⚠ {canh_bao}")
    model = WhisperModel(str(model_ten), device="cpu", compute_type=asr.KIEU_TINH, cpu_threads=so_luong)
    song = asr.doc_am_thanh(tep_am)
    song, _ = asr.tien_xu_ly_am_thanh(song)
    print("Chép lời khúc họp thật (một lần, các cấu hình tách người nói dùng chung)...")
    bd = time.time()
    with open(os.devnull, "w", encoding="utf-8") as bo, contextlib.redirect_stdout(bo):
        cac_tu, _ = asr.nhan_dang(model, song, goi_y=goi_y, tung_luot=asr.TUNG_LUOT_MAC_DINH,
                                  dem_im_lang=dem_im_lang, gop=asr.GOP_LUOT_MAC_DINH if dem_im_lang else 0)
    print(f"  xong sau {time.time() - bd:.0f} giây, {len(cac_tu)} chữ")
    tep_luu.write_text(json.dumps([{"start": t.start, "end": t.end, "word": t.word, "probability": t.probability}
                                   for t in cac_tu], ensure_ascii=False), encoding="utf-8")
    return cac_tu


def wer_theo_nguoi(cac_luot_goc, cac_cau_may):
    """Lỗi nghe tính riêng cho từng người nói thật (thừa chữ tính cho người nói ngay trước chỗ thừa),
    và lỗi nghe khi bỏ từ đệm (à, ừ, ờ, ạ...) ở CẢ HAI bên."""
    goc = tu_kem_nguoi(cac_luot_goc, "nguoi", "text")
    may = tu_kem_nguoi(cac_cau_may, "speaker", "text")
    do = jiwer.process_words(" ".join(c for c, _ in goc), " ".join(c for c, _ in may))
    tong = defaultdict(Counter)
    for c, n in goc:
        tong[n]["chu"] += 1
    for khuc in do.alignments[0]:
        if khuc.type == "substitute":
            for i in range(khuc.ref_start_idx, khuc.ref_end_idx):
                tong[goc[i][1]]["sai"] += 1
        elif khuc.type == "delete":
            for i in range(khuc.ref_start_idx, khuc.ref_end_idx):
                tong[goc[i][1]]["thieu"] += 1
        elif khuc.type == "insert":
            nguoi = goc[max(khuc.ref_start_idx - 1, 0)][1]
            tong[nguoi]["thua"] += khuc.hyp_end_idx - khuc.hyp_start_idx
    bo_dem = jiwer.process_words(" ".join(c for c, _ in goc if c not in TU_DEM),
                                 " ".join(c for c, _ in may if c not in TU_DEM))
    return tong, do.wer, bo_dem.wer


def so_toc_do_hop_that(ten_bo="hop_that", so_luong=None):
    nhan = json.loads((THU_MUC_BO / ten_bo / "nhan.json").read_text(encoding="utf-8"))[0]
    if not nhan.get("luot"):
        sys.exit("Lời gốc chưa ghi người nói (xem tao_bo_hop_that.py).")
    so_nguoi_that = len({l["nguoi"] for l in nhan["luot"]})
    cac_tu = tu_asr_hop_that(nhan, ten_bo, so_luong or asr.SO_LUONG_CPU)
    song = asr.doc_am_thanh(THU_MUC_BO / ten_bo / nhan["tep"])
    do_dai = len(song) / SR

    # Lỗi nghe theo từng người: chỉ phụ thuộc phần chép lời, nên tính một lần
    tong, wer, wer_bo_dem = wer_theo_nguoi(nhan["luot"], asr.tach_cau(cac_tu))
    print(f"\n=== Lỗi nghe trên {ten_bo} ({do_dai / 60:.1f} phút, {so_nguoi_that} người) ===")
    print(f"WER cả bài {wer:.1%}; bỏ từ đệm ({', '.join(sorted(TU_DEM))}) ở cả hai bên: {wer_bo_dem:.1%}")
    for nguoi in sorted(tong):
        t = tong[nguoi]
        loi = t["sai"] + t["thieu"] + t["thua"]
        print(f"  {nguoi[:10]:<10} {t['chu']:>4} chữ | sai {t['sai']:>3} | thiếu {t['thieu']:>3} | thừa {t['thua']:>3} | "
              f"WER {loi / max(t['chu'], 1):6.1%}")

    print(f"\n=== So cấu hình tách người nói trên {ten_bo} (cùng một bản chép lời) ===")
    print(f"Luật chọn (định trước): nhanh nhất mà biết số người vẫn >= {NGUONG_DUNG_NGUOI:.0%} chữ đúng người, "
          f"không biết số người không tụt quá {NGUONG_TUT_KHONG_BIET * 100:.0f} điểm so với mặc định.")
    import torch
    pipeline = tnn.nap_mo_hinh(tnn.MO_HINH_MAC_DINH, so_luong, toc_do_may=False)
    goc_tt = tnn.thong_so_toc_do(pipeline)
    print(f"Thông số gốc của mô hình: {goc_tt}")
    luong_goc = torch.get_num_threads()
    ket_qua = []
    for ten, lo, buoc, luong in CAU_HINH_TOC_DO:
        tnn.dat_toc_do(pipeline, lo or goc_tt.get("embedding_batch_size"), buoc or goc_tt.get("buoc_cua_so"))
        if lo is None and "segmentation_batch_size" in goc_tt:
            pipeline.segmentation_batch_size = goc_tt["segmentation_batch_size"]
        torch.set_num_threads(luong or luong_goc)
        dong = {"ten": ten, "lo": lo, "buoc": buoc, "luong": luong}
        for khoa, k in (("khong_biet", None), ("biet", so_nguoi_that)):
            bd = time.time()
            luot = tnn.tach(song, pipeline, so_nguoi=k)
            giay = time.time() - bd
            cau = asr.tach_cau(asr.gan_nguoi_vao_tu(cac_tu, luot))
            kq = cham_nguoi_theo_chu(nhan["luot"], cau)
            dong[khoa] = {"giay": giay, "ty_le": kq["ty_le"], "so_nguoi": len(kq["may"])}
        ket_qua.append(dong)
        print(f"  {ten:<20} | không biết số người: {dong['khong_biet']['ty_le']:6.1%} đúng, "
              f"{dong['khong_biet']['so_nguoi']} người, {dong['khong_biet']['giay']:5.0f} giây "
              f"({dong['khong_biet']['giay'] / do_dai:.2f}x) | biết số người: {dong['biet']['ty_le']:6.1%} đúng, "
              f"{dong['biet']['giay']:5.0f} giây ({dong['biet']['giay'] / do_dai:.2f}x)")
    moc = ket_qua[0]
    dat = [d for d in ket_qua if d["biet"]["ty_le"] >= NGUONG_DUNG_NGUOI
           and d["khong_biet"]["ty_le"] >= moc["khong_biet"]["ty_le"] - NGUONG_TUT_KHONG_BIET]
    if dat:
        chon = min(dat, key=lambda d: d["biet"]["giay"] + d["khong_biet"]["giay"])
        print(f"\n-> CHỌN: {chon['ten']} (nhanh gấp {(moc['biet']['giay'] + moc['khong_biet']['giay']) / (chon['biet']['giay'] + chon['khong_biet']['giay']):.1f} lần mặc định)")
    else:
        chon = None
        print("\n-> Không cấu hình nào đạt luật chọn, giữ mặc định.")
    if chon is not None and chon is not moc:
        tep = tnn.ghi_toc_do_may(chon["lo"], chon["buoc"], chon["luong"],
                                 f"{chon['ten']}: chọn bởi danh_gia_tach_nguoi.py toc_do trên {ten_bo}")
        print(f"   Đã ghi {tep.relative_to(asr.THU_MUC_GOC)}: từ giờ mọi lần chạy trên máy này dùng thông số này.")
    elif tnn.TEP_TOC_DO_MAY.exists():
        tnn.TEP_TOC_DO_MAY.unlink()
        print("   Đã xóa thông số tốc độ cũ của máy, dùng mặc định pyannote.")


def main():
    parser = argparse.ArgumentParser(description="Chấm phần tách người nói.")
    parser.add_argument("viec", choices=["hoi_thoai_gia", "hop_that", "toc_do", "buoc_biet_so_nguoi", "goi_y_so_nguoi", "tham_so_vbx", "xac_nhan_fb", "so_sanh_nhap_so_nguoi"])
    parser.add_argument("--so-hoi-thoai", type=int, default=SO_HOI_THOAI)
    parser.add_argument("--ten-bo", default="hop_that", help="Tên bộ họp thật (mặc định hop_that)")
    parser.add_argument("--cac-bo", nargs="+", default=None, help="xac_nhan_fb: các bộ họp thật mới")
    parser.add_argument("--transcript", default=None, help="File JSON máy chép (mặc định data/transcripts/<tên>.json)")
    parser.add_argument("--so-luong", type=int, default=asr.SO_LUONG_CPU)
    args = parser.parse_args()
    if args.viec == "hoi_thoai_gia":
        cham_hoi_thoai(args.so_hoi_thoai, args.so_luong)
    elif args.viec == "so_sanh_nhap_so_nguoi":
        so_sanh_nhap_so_nguoi(args.cac_bo or ["hop_that", "hop_that_02", "hop_that_03"], args.so_luong)
    elif args.viec == "xac_nhan_fb":
        xac_nhan_fb(args.cac_bo or ["hop_that_02", "hop_that_03"], args.so_luong)
    elif args.viec == "tham_so_vbx":
        so_tham_so_vbx(args.ten_bo, args.so_hoi_thoai, args.so_luong)
    elif args.viec == "goi_y_so_nguoi":
        so_goi_y_so_nguoi(args.ten_bo, args.so_hoi_thoai, args.so_luong)
    elif args.viec == "buoc_biet_so_nguoi":
        kiem_buoc_biet_so_nguoi(args.so_hoi_thoai, args.so_luong)
    elif args.viec == "toc_do":
        so_toc_do_hop_that(args.ten_bo, args.so_luong)
    else:
        cham_hop_that(args.ten_bo, args.transcript)


if __name__ == "__main__":
    main()
