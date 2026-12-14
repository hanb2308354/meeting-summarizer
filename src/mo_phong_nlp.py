# -*- coding: utf-8 -*-
"""Mô hình MÔ PHỎNG cho NLP mới: dùng để thử đường ống (đọc -> NLP -> giao diện) khi không có GPU / Kaggle.

KHÔNG phải mô hình Qwen3 thật và KHÔNG phản ánh chất lượng thật: chỉ trả về JSON đúng định dạng bằng vài luật rất đơn giản
(chủ đề = đoạn đầu, thẻ số liệu = dòng có số, thẻ quyết định = dòng có "quyết định/thống nhất/chốt", việc = "X phụ trách ...").
Kết quả của chế độ này được đánh dấu che_do = "mo_phong" để không bị nhầm với kết quả thật.
"""
import json
import re
import sys
from pathlib import Path

_THU_MUC_NLP_MOI = str(Path(__file__).resolve().parent / "nlp_moi")
if _THU_MUC_NLP_MOI not in sys.path:
    sys.path.append(_THU_MUC_NLP_MOI)
from so_doc_chu import tim_so  # noqa: E402

_DOAN = re.compile(r"\[(\d+)\]\s*([^\[]+)")
_VIEC = re.compile(r"\b([\wÀ-ỹ]+)\s+(?:phụ trách|chịu trách nhiệm)\s+([^.\[]{3,80})", re.IGNORECASE)
_QUYET = ("quyết định", "thống nhất", "chốt", "kết luận")


def _doan(noi_dung):
    return [(int(s), t.strip()) for s, t in _DOAN.findall(noi_dung)]


class MoHinhMoPhong:
    """Gọi như hàm sinh của mô hình thật: sinh(messages, max_new_tokens) -> chuỗi JSON."""

    def __init__(self):
        self.so_lan_goi = 0

    def __call__(self, messages, max_new_tokens=0):
        self.so_lan_goi += 1
        nd = messages[1]["content"]
        if "NHIỆM VỤ: TRÍCH THẺ" in nd:
            return self._the(nd)
        if "NHIỆM VỤ: TRÍCH VIỆC" in nd:
            return self._viec(nd)
        if "NHIỆM VỤ: VIẾT TÓM TẮT" in nd:
            return self._viet(nd)
        if "NHIỆM VỤ: XÁC MINH VIỆC" in nd:
            return json.dumps({"giu": list(range(1, 60))})
        if "NHIỆM VỤ: SỬA CÂU" in nd:
            return json.dumps({"summary": {"cau": []}})
        if "NHIỆM VỤ: BỔ SUNG THẺ" in nd:
            return json.dumps({"the": []})
        return "{}"          # prompt baseline toàn văn không được mô phỏng

    def _the(self, nd):
        the, doan = [], _doan(nd)
        if "đoạn 1 trên" in nd and doan:
            s, t = doan[0]
            the.append({"loai": "chu_de", "noi_dung": "Cuộc họp bắt đầu với nội dung: " + " ".join(t.split()[:14]), "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [s]})
        for s, t in doan:
            if tim_so(t):
                the.append({"loai": "so_lieu", "noi_dung": " ".join(t.split()[:30]), "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [s]})
            elif any(k in t.lower() for k in _QUYET):
                the.append({"loai": "quyet_dinh", "noi_dung": " ".join(t.split()[:30]), "trang_thai": "da_thong_nhat", "nguoi_noi": "", "stt": [s]})
        return json.dumps({"the": the[:12]}, ensure_ascii=False)

    def _viec(self, nd):
        viec = []
        for s, t in _doan(nd):
            m = _VIEC.search(t)
            if m:
                viec.append({"nguoi_thuc_hien": [m.group(1).capitalize()], "nguoi_giao": "", "noi_dung": m.group(2).strip(),
                             "deadline_goc": "", "trang_thai_giao_viec": "da_giao", "stt": [s]})
        return json.dumps({"tasks": viec[:6]}, ensure_ascii=False)

    def _viet(self, nd):
        cau = []
        for dong in nd.split("CÁC THẺ:")[-1].splitlines():
            m = re.match(r"-\s*\(([^)]*)\)\s*(.+?)\s*\[stt:\s*([\d,\s]+)\]\s*$", dong.strip())
            if m and "so_lieu" not in m.group(1):
                cau.append({"text": m.group(2).rstrip(".") + ".", "stt": [int(x) for x in re.findall(r"\d+", m.group(3))]})
        return json.dumps({"summary": {"cau": cau}}, ensure_ascii=False)
