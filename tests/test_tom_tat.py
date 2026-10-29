# tests/test_tom_tat.py - chạy ở thư mục gốc dự án:  python -m pytest tests -q
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "nlp"))
import tom_tat as t  # noqa: E402


@pytest.mark.parametrize("cau", [
    "Mình có ghi chú lại, mọi người cứ trao đổi tự nhiên rồi mình rà biên bản sau.",
    "Nếu không còn ý kiến khác thì mình ghi nhận điểm này và chuyển tiếp.",
    "Trước khi vào nội dung chính, có ai cần bổ sung gì từ buổi trước không?",
    "Mình bắt đầu, mục tiêu là thống nhất tình hình và ghi rõ những điểm còn mở.",
    "Mọi người vào đủ rồi thì mình bắt đầu.",
])
def test_cau_xa_giao_bi_loai(cau):
    assert t.MAU_XA_GIAO_THEM.search(cau)


@pytest.mark.parametrize("cau", [
    "Hôm nay mình trao đổi về kế hoạch tuyển dụng quý.",
    "Nhóm kỹ thuật cần thêm một backend developer và một QA.",
    "Doanh thu đạt 1 tỷ 200 triệu, tăng 15% so với tháng 8.",
    "Nhóm chưa dùng số hài lòng làm đại diện cho toàn bộ tác động.",
])
def test_cau_noi_dung_khong_bi_coi_la_xa_giao(cau):
    assert not t.MAU_XA_GIAO_THEM.search(cau)


@pytest.mark.parametrize("cau", [
    "Phần này giao cho bạn Vi phụ trách, làm các API thêm sách, sửa sách với xóa sách.",
    "Nên bạn Khoa update lại database.",
    "Còn phần giao diện, bạn Phúc sẽ làm trang tìm kiếm sách.",
    "Hạn chót là ngày 25 tháng 10.",
    "Buổi họp tiếp theo là 9h sáng thứ 2 tuần sau tại phòng họp lớn.",
])
def test_giao_viec_lich_hop_bi_bo(cau):
    assert t.loai_phan_ngoai_le(cau) is None


@pytest.mark.parametrize("cau", [
    "Anh thấy làm đều tay dễ hơn là kiểm thật kỹ một hôm rồi bỏ những hôm sau, nhất là khi khách đông.",
    "Tháng trước bạn dũng đã hoàn thành xong báo cáo chi phí vận hành rồi.",
    "Con số này gồm đơn tạo nhãn nhưng chưa bàn giao cho tài xế.",
])
def test_cau_noi_dung_khong_bi_nham_la_giao_viec(cau):
    assert t.loai_phan_ngoai_le(cau) is not None


def test_cat_phan_lich_hop_giu_quyet_dinh():
    cau = "Quyết định là demo chạy trên máy cục bộ, buổi họp kế tiếp thứ Sáu ngày 9 tháng 10 lúc 15 giờ 30, phòng B.204."
    assert t.loai_phan_ngoai_le(cau) == "Quyết định là demo chạy trên máy cục bộ."


def test_so_kem_don_vi_khong_tinh_gio_va_so_muc():
    assert ("120", "triệu") in t.so_kem_don_vi("Tài trợ 120 triệu.")
    assert not t.so_kem_don_vi("Họp lúc 14h30 tại phòng 402.")
    assert ("15", "%") in t.so_kem_don_vi("Tăng 15% so với tháng 8.")


def test_ket_luan_chua_chot_duoc_cong_diem():
    assert t.MAU_KET_LUAN_CHUA_CHOT.search("Nhóm chưa chốt số cuối cùng, đang đối soát.")
    assert t.MAU_KET_LUAN_CHUA_CHOT.search("Không quy đổi hiện vật thành tiền mặt.")


def test_tom_tat_khong_loi_dau_cham_hoi():
    cau = [{"stt": i, "speaker": "S", "start": i, "end": i + 1, "goc": x, "sach": x, "tach_tu": x, "xa_giao": False}
           for i, x in enumerate(["Hôm nay mình trao đổi về kế hoạch quý.",
                                  "Doanh thu đạt 1 tỷ 200 triệu, tăng 15% so với tháng 8.",
                                  "Nhóm chưa quyết định đổi ca làm việc buổi tối.",
                                  "Ngân sách quảng cáo là 50 triệu cho tháng này."])]
    kq = t.tom_tat(cau)
    assert "?." not in kq and "1 tỷ 200 triệu" in kq and "50 triệu" in kq


def test_tieu_de_muc_va_cau_nua_chung_bi_loai():
    assert t.MAU_TIEU_DE_MUC.match("Mục 3 là lấy mẫu.")
    assert not t.MAU_TIEU_DE_MUC.match("Nhóm họp mục 3 là lấy mẫu.")
    assert t.MAU_XA_GIAO_THEM.search("phần này hiện mới là phương án đề xuất.")


def test_chu_de_tu_cau_khai_mac():
    kq = t.cau_chu_de_mo_dau([{"sach": "Mình bắt đầu buổi họp tổng kết chiến dịch quý 4.", "start": 0}])
    assert kq and kq[0]["sach"] == "Họp tổng kết chiến dịch quý 4."