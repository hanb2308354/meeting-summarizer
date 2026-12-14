# -*- coding: utf-8 -*-
"""Prompt cho baseline (P1.5, P1.6). Tieng Viet; yeu cau dau ra JSON co dan nguon stt."""

HE_THONG = (
    "Bạn là trợ lý tóm tắt cuộc họp tiếng Việt, làm việc trên bản ghi tự động (ASR) có thể chứa lỗi nghe nhầm. "
    "Quy tắc bắt buộc: chỉ dùng thông tin có trong bản ghi; không suy diễn, không bịa; "
    "giữ nguyên số liệu, tên riêng và mức độ chắc chắn (đề xuất khác quyết định; ý kiến cá nhân khác kết luận chung); "
    "nếu nghi ngờ một từ bị nghe nhầm thì trích nguyên văn hoặc bỏ qua, không tự sửa; "
    "mỗi câu tóm tắt phải kèm số thứ tự dòng [stt] làm bằng chứng. "
    "Chỉ trả về một đối tượng JSON hợp lệ, không giải thích, không dùng markdown."
)

LUOC_DO = """\
Định dạng JSON cần trả về:
{
 "summary": {"cau": [{"text": "một câu tóm tắt, nêu rõ ý hoặc quyết định hoặc số liệu", "stt": [12, 13]}]},
 "tasks": [{"nguoi_thuc_hien": ["tên người"], "nguoi_giao": "tên hoặc rỗng", "noi_dung": "việc cần làm",
            "deadline_goc": "cụm thời gian nguyên văn hoặc rỗng", "trang_thai_giao_viec": "da_giao", "stt": [58]}]
}"""

QUY_TAC_TOM_TAT = (
    "Yêu cầu tóm tắt: nêu chủ đề; các ý chính đã thảo luận; từng quyết định và kết luận (ghi rõ đã thống nhất hay mới là đề xuất); "
    "số liệu quan trọng (giữ nguyên con số); vấn đề còn bỏ ngỏ. Không chép lại cả cuộc họp, không bỏ sót quyết định hoặc số liệu quan trọng."
)

QUY_TAC_CONG_VIEC = (
    "Yêu cầu công việc: chỉ tính khi có người được giao hoặc tự nhận một hành động cụ thể. "
    "KHÔNG tính: việc đã xong, ý tưởng, mong muốn, quy tắc hoặc chính sách, cam kết chung chung không nói rõ việc gì. "
    "Không tự suy ra hạn: ghi nguyên cụm thời gian trong deadline_goc hoặc để rỗng. "
    "Nếu chưa rõ người thực hiện thì nguoi_thuc_hien để [] và trang_thai_giao_viec là chua_phan_cong. "
    "Giá trị trang_thai_giao_viec: da_giao, tu_nhan, de_xuat, chua_phan_cong. "
    "Nếu không có công việc nào, trả \"tasks\": []."
)


def lenh_toan_van(van_ban):
    return [
        {"role": "system", "content": HE_THONG},
        {"role": "user", "content": "Dưới đây là bản ghi cuộc họp, mỗi dòng có dạng [stt] người nói: nội dung.\n"
                                    + QUY_TAC_TOM_TAT + "\n" + QUY_TAC_CONG_VIEC + "\n" + LUOC_DO + "\n\nBẢN GHI:\n" + van_ban},
    ]


def lenh_cua_so(van_ban, so_thu_tu, tong):
    return [
        {"role": "system", "content": HE_THONG},
        {"role": "user", "content": "Dưới đây là đoạn %d trên %d của một cuộc họp (đoạn có thể bắt đầu hoặc kết thúc giữa chừng), "
                                    "mỗi dòng có dạng [stt] người nói: nội dung.\n" % (so_thu_tu, tong)
                                    + QUY_TAC_TOM_TAT + "\n" + QUY_TAC_CONG_VIEC + "\n" + LUOC_DO + "\n\nĐOẠN BẢN GHI:\n" + van_ban},
    ]


def lenh_gop_tom_tat(cau, toi_da):
    dong = "\n".join("- %s [stt: %s]" % (c["text"], ", ".join(str(s) for s in c["stt"])) for c in cau)
    return [
        {"role": "system", "content": HE_THONG},
        {"role": "user", "content": "Dưới đây là các câu tóm tắt từng đoạn của một cuộc họp. Hãy gộp các câu trùng ý và rút gọn còn tối đa %d câu, "
                                    "giữ nguyên số liệu, quyết định, mức độ chắc chắn, và giữ đủ các stt bằng chứng. "
                                    "Chỉ trả về JSON: {\"summary\": {\"cau\": [{\"text\": \"...\", \"stt\": [1, 2]}]}}\n\n" % toi_da + dong},
    ]


QUY_TAC_CONG_VIEC_CHAT = (
    "Yêu cầu công việc: ghi MỌI hành động cụ thể cần làm trong tương lai mà cuộc họp nêu ra, gồm: "
    "(a) việc được giao hoặc tự nhận (\"Tuấn phụ trách API\", \"mình sẽ gửi báo cáo\", \"để mình...\"); "
    "(b) việc được ĐỀ XUẤT hoặc THỐNG NHẤT là cần làm, kể cả khi chưa nêu tên người "
    "(\"đề xuất phối hợp với bộ phận nhân sự để kêu gọi tham gia\", \"cần bổ sung phân tích theo phòng ban\", \"nên thiết lập giám sát nội bộ\", "
    "\"cần điều chỉnh dự toán\"). "
    "KHÔNG ghi: câu dẫn buổi họp, ghi nhận, đồng ý, hỏi lại, chuyển mục, cảm ơn; mô tả tình hình hoặc kết quả đã có (vd. \"khảo sát đạt 82%\"); "
    "việc đã xong; quy tắc chung không có hành động cụ thể. "
    "Ví dụ ĐÚNG: \"Anh giao phần API cho Tuấn\" → người thực hiện [Tuấn], da_giao; \"Tuấn xem lại phần API trước thứ Sáu\" → [Tuấn], deadline_goc \"trước thứ Sáu\"; "
    "\"Đề xuất rà soát lại hình thức truyền thông\" → người thực hiện [], trang_thai_giao_viec de_xuat. "
    "Ví dụ SAI (không ghi): \"Mình ghi nhận nội dung đã trao đổi\", \"Mình chuyển sang mục tiếp theo\", \"Cho mình hỏi lại một chút\", \"Nhóm đang gặp khó khăn về tiến độ\". "
    "Viết noi_dung thành MỘT việc ngắn bắt đầu bằng động từ (không chép nguyên câu nói). "
    "nguoi_thuc_hien là NGƯỜI SẼ LÀM VIỆC (tên được nhắc trong lời nói, hoặc nhãn người nói nếu chính người đó tự cam kết), KHÔNG phải người đang nói lời giao việc; "
    "không nêu được người thì để []. Trong tiếng Việt, \"việc X của Y\" nghĩa là Y phụ trách việc X (tên người đứng SAU chữ \"của\"); bản ghi ASR hay liệt kê liền nhau, nên đừng gán tên đứng trước \"của\" cho việc đứng sau nó. Mỗi người một việc ghi riêng. Không tự suy ra hạn: ghi nguyên cụm thời gian trong deadline_goc hoặc để rỗng. "
    "Giá trị trang_thai_giao_viec: da_giao, tu_nhan, de_xuat (cần làm/đề xuất nhưng chưa ai nhận), chua_phan_cong (đã thống nhất cần làm nhưng chưa có người). "
    "Chỉ trả \"tasks\": [] khi cuộc họp thật sự không nêu hành động nào cần làm."
)


def lenh_toan_van_chat(van_ban):
    """Baseline A+: cung cau truc voi lenh_toan_van nhung quy tac cong viec chat hon."""
    return [
        {"role": "system", "content": HE_THONG},
        {"role": "user", "content": "Dưới đây là bản ghi cuộc họp, mỗi dòng có dạng [stt] người nói: nội dung.\n"
                                    + QUY_TAC_TOM_TAT + "\n" + QUY_TAC_CONG_VIEC_CHAT + "\n" + LUOC_DO + "\n\nBẢN GHI:\n" + van_ban},
    ]
