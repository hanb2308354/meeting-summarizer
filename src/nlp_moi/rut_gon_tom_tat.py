# -*- coding: utf-8 -*-
"""Chống tóm tắt lặp: bỏ câu gần giống câu đã có (mô hình nhỏ đôi khi sinh đi sinh lại một mẫu câu).

khu_trung_cau(cau) giữ câu xuất hiện đầu tiên, hợp các stt của câu trùng vào câu được giữ (không mất bằng chứng).
Chỉ dùng độ trùng từ (Jaccard), không dùng từ khóa riêng của chủ đề nào.
"""
import re

_TOKEN = re.compile(r"\w+", re.UNICODE)


def _tu(text):
    return set(_TOKEN.findall(text.lower()))


def jaccard(a, b):
    a, b = _tu(a), _tu(b)
    return len(a & b) / len(a | b) if (a or b) else 0.0


def khu_trung_cau(cau, nguong=0.7):
    """cau: [{'text','stt'}]. Trả (danh_sach_moi, so_cau_bi_bo)."""
    giu, bo = [], 0
    for c in cau:
        trung = next((g for g in giu if jaccard(g["text"], c["text"]) >= nguong), None)
        if trung is None:
            giu.append({"text": c["text"], "stt": list(c.get("stt") or [])})
        else:
            trung["stt"] = sorted(set(trung["stt"]) | set(c.get("stt") or []))
            bo += 1
    return giu, bo
