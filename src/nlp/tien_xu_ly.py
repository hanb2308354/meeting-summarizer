# Chỗ nối cho các script đánh giá của phần tóm tắt (danh_gia/, tom_tat_truoc.py) vẫn import từ src/nlp.
# Code thật nằm ở src/tien_xu_ly/ (phần làm sạch văn bản dùng chung, một nơi duy nhất); file này chỉ nạp lại,
# để không có hai bản tiền xử lý chạy lệch nhau.
import importlib.util
import sys
from pathlib import Path

_THU_MUC = Path(__file__).resolve().parents[1] / "tien_xu_ly"
if str(_THU_MUC) not in sys.path:
    sys.path.append(str(_THU_MUC))


def _nap(ten_file, ten_module):
    spec = importlib.util.spec_from_file_location(ten_module, _THU_MUC / ten_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_goc = _nap("lam_sach.py", "tien_xu_ly_lam_sach")
tien_xu_ly = _goc.tien_xu_ly
sua_loi_nhan_dang = _goc.sua_loi_nhan_dang
bo_tu_dem = _goc.bo_tu_dem
la_xa_giao = _goc.la_xa_giao
chuan_hoa_khoang_trang = _goc.chuan_hoa_khoang_trang
