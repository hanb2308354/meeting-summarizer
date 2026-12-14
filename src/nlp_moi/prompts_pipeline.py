# -*- coding: utf-8 -*-
"""Prompt cho pipeline v1 (the thong tin co bang chung -> tom tat -> kiem chung). Moi prompt co dong NHIEM VU de de test."""
import prompts

LOAI = ["chu_de", "y_chinh", "quyet_dinh", "ket_luan", "de_xuat", "y_kien", "van_de_mo", "so_lieu", "lich_su_kien"]
TRANG_THAI = ["da_thong_nhat", "de_xuat", "bi_bac", "chua_ket_luan"]

QUY_TAC_THE = (
    "Trích các THẺ THÔNG TIN từ đoạn bản ghi. Mỗi thẻ gồm: loai (một trong: " + ", ".join(LOAI) + "), "
    "noi_dung (một câu ngắn tiếng Việt, giữ nguyên số liệu, tên riêng và điều kiện 'nếu...'), "
    "trang_thai (một trong: " + ", ".join(TRANG_THAI) + "), nguoi_noi (nhãn người nói như A, B hoặc rỗng), "
    "stt (các số dòng làm bằng chứng). Quy tắc: "
    "ý kiến của một người mà chưa ai đồng ý thì loai là y_kien, trang_thai là de_xuat và ghi nguoi_noi; "
    "chỉ dùng quyet_dinh và da_thong_nhat khi có người chốt hoặc cả nhóm đồng ý; đề xuất khác quyết định; "
    "QUYẾT ĐỊNH NGẦM cũng là quyết định: người chủ trì hoặc một thành viên nêu phương án, phân công, chỉ tiêu, lịch họp "
    "rồi người khác đáp đồng ý ngắn (\"được rồi\", \"ờ đúng rồi\", \"vâng\", \"ừ\", \"ok\", \"thế nhé\", \"vào nhận việc thôi\") "
    "hoặc không ai phản đối mà cuộc họp chuyển sang ý khác; khi đó loai là quyet_dinh, trang_thai là da_thong_nhat, "
    "stt gồm cả dòng nêu và dòng đồng ý; trưởng nhóm tuyên bố chỉ tiêu, mục tiêu, lịch cho cả nhóm cũng là quyet_dinh; "
    "phân công đã được nhận thì tạo MỘT thẻ quyet_dinh tóm cả bảng phân công (vd. \"Phân công: Thảo lập trình sản phẩm, Vân phân tích hệ thống\"); "
    "với quyết định ngầm, noi_dung bắt đầu bằng \"Thống nhất\" hoặc \"Phân công\" và nêu rõ nội dung đã chốt; "
    "nếu chỉ một người đồng ý mà người nêu vẫn còn lưỡng lự thì để chua_ket_luan; "
    "điều kiện 'nếu...' và lý do phải giữ trong noi_dung; cấu trúc \"việc X của Y\" nghĩa là Y phụ trách việc X (tên người đứng SAU chữ 'của'), đừng gán tên đứng trước 'của' cho việc đứng sau nó; không gộp hai ý khác nhau vào một thẻ; "
    "mỗi con số quan trọng (chỉ tiêu, giá trị, đơn vị, kỳ) là một thẻ loai so_lieu; "
    "không tạo thẻ cho câu xã giao hoặc câu đệm lặp; không bỏ sót quyết định, số liệu, lịch hẹn."
)


def lenh_the(van_ban, i, tong):
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: TRÍCH THẺ\nĐây là đoạn %d trên %d của một cuộc họp (có thể bắt đầu hoặc kết thúc giữa chừng); "
                                    "mỗi lượt có dạng 'người nói: [stt] nội dung [stt] nội dung'.\n" % (i, tong) + QUY_TAC_THE +
                                    "\nChỉ trả về JSON: {\"the\": [{\"loai\": \"quyet_dinh\", \"noi_dung\": \"...\", \"trang_thai\": \"da_thong_nhat\", "
                                    "\"nguoi_noi\": \"A\", \"stt\": [12, 13]}]}\n\nĐOẠN BẢN GHI:\n" + van_ban},
    ]


def lenh_viec(van_ban, i, tong):
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: TRÍCH VIỆC\nĐây là đoạn %d trên %d của một cuộc họp; mỗi lượt có dạng 'người nói: [stt] nội dung [stt] nội dung'.\n" % (i, tong)
                                    + prompts.QUY_TAC_CONG_VIEC_CHAT + " Tối đa 6 việc mỗi đoạn. Việc được nhắc lại thì chỉ ghi một lần. nguoi_giao là nhãn người nói câu giao việc."
                                    "\nChỉ trả về JSON: {\"tasks\": [{\"nguoi_thuc_hien\": [\"tên\"], \"nguoi_giao\": \"A\", \"noi_dung\": \"...\", "
                                    "\"deadline_goc\": \"\", \"trang_thai_giao_viec\": \"da_giao\", \"stt\": [58]}]}\n\nĐOẠN BẢN GHI:\n" + van_ban},
    ]


def lenh_xac_minh(cac_viec, van_ban):
    dong = []
    for i, v in enumerate(cac_viec, 1):
        bc = " / ".join("[%d] %s" % (s, van_ban[s]) for s in v["stt"] if s in van_ban)
        dong.append("%d. người thực hiện: %s | việc: %s | bằng chứng: %s" % (i, ", ".join(v["nguoi_thuc_hien"]) or "chưa rõ", v["noi_dung"], bc))
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: XÁC MINH VIỆC\nVới mỗi mục dưới đây, quyết định đó có phải là một CÔNG VIỆC THẬT không: "
                                    "có người được giao hoặc tự cam kết làm một hành động cụ thể trong tương lai. "
                                    "LOẠI các mục chỉ là câu dẫn buổi họp, ghi nhận, đồng ý, hỏi lại, chuyển mục, mô tả tình hình, nhận xét không có hành động, việc đã xong hoặc quy tắc chung. "
                                    "GIỮ các hành động được đề xuất hoặc thống nhất là cần làm, kể cả khi chưa có người nhận. "
                                    "Chỉ trả về JSON: {\"giu\": [các số thứ tự cần giữ]}\n\n" + "\n".join(dong)},
    ]


def lenh_bo_sung(van_ban):
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: BỔ SUNG THẺ\nCác lượt sau của cuộc họp chưa được ghi nhận vào thẻ nào. Chỉ trích thêm thẻ nếu lượt có quyết định, số liệu, "
                                    "lịch hẹn hoặc nội dung quan trọng; nếu không có thì trả {\"the\": []}.\n" + QUY_TAC_THE +
                                    "\nChỉ trả về JSON: {\"the\": [...]}\n\nCÁC LƯỢT:\n" + van_ban},
    ]


def lenh_viet(cac_the):
    dong = "\n".join("- (%s, %s%s) %s [stt: %s]" % (t["loai"], t["trang_thai"], (", người nói " + t["nguoi_noi"]) if t.get("nguoi_noi") else "",
                                                     t["noi_dung"], ", ".join(str(s) for s in t["stt"])) for t in cac_the)
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: VIẾT TÓM TẮT\nTừ các thẻ thông tin sau, viết bản tóm tắt cuộc họp thành các câu. Quy tắc: câu đầu nêu chủ đề; "
                                    "mỗi quyết định hoặc kết luận quan trọng một câu; số liệu quan trọng giữ nguyên con số; "
                                    "ý kiến và đề xuất chưa chốt phải nêu rõ ai đề xuất và rằng chưa được chấp nhận; giữ nguyên điều kiện 'nếu...'; "
                                    "không thêm thông tin ngoài thẻ; mỗi câu kèm stt là hợp các stt của các thẻ dùng."
                                    "\nChỉ trả về JSON: {\"summary\": {\"cau\": [{\"text\": \"...\", \"stt\": [1, 2]}]}}\n\nCÁC THẺ:\n" + dong},
    ]


def lenh_sua(cau_loi, van_ban_bang_chung):
    dong = "\n".join("%d. %s [stt: %s] -> vấn đề: %s" % (i + 1, c["text"], ", ".join(str(s) for s in c["stt"]), c["van_de"]) for i, c in enumerate(cau_loi))
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: SỬA CÂU\nCác câu tóm tắt sau có số, tên hoặc cụm thời gian không có trong bằng chứng. Hãy sửa cho đúng bằng chứng "
                                    "hoặc bỏ câu đó.\n" + dong + "\n\nBẰNG CHỨNG:\n" + van_ban_bang_chung +
                                    "\nChỉ trả về JSON: {\"summary\": {\"cau\": [{\"text\": \"...\", \"stt\": [1, 2]}]}} (các câu đã sửa; câu bỏ thì không ghi)"},
    ]


def lenh_chu_de(cau):
    dong = "\n".join("- " + c["text"] for c in cau)
    return [
        {"role": "system", "content": prompts.HE_THONG},
        {"role": "user", "content": "NHIỆM VỤ: CHỦ ĐỀ\nDựa vào các câu tóm tắt sau, nêu chủ đề của cuộc họp trong MỘT cụm từ hoặc một câu ngắn (tối đa 20 từ), "
                                    "không thêm thông tin ngoài các câu này.\nChỉ trả về JSON: {\"chu_de\": \"...\"}\n\n" + dong},
    ]