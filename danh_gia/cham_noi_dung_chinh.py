# danh_gia/cham_noi_dung_chinh.py
# Chấm bản tóm tắt theo danh sách nội dung chính (đồng thời sinh noi_dung_chinh.csv).
# Cách dùng (chạy ở thư mục gốc dự án):
#   python danh_gia/cham_noi_dung_chinh.py tom_tat          # bản hiện tại
#   python danh_gia/cham_noi_dung_chinh.py tom_tat_moi      # bản thử nghiệm
import csv
import importlib
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC / "src" / "nlp"))

# Mỗi file: mục đích buổi họp, số chính (nhãn, regex), kết luận chính (nhãn, regex).
# Số phụ (giờ họp, mã phòng, số thứ tự mục, hạn giao việc) cố ý KHÔNG nằm trong danh sách.
DANH_SACH = {
    "hop_06": {
        "duong_dan": "data/hop_06.json",
        "muc_dich": r"phản hồi khách hàng về giao hàng",
        "chu_de": "giao hàng chậm ở ngoại thành; không phải mọi đơn trễ do cùng một đối tác",
        "so": [("312 ticket (bảng đầu ca)", r"312\s*ticket"),
               ("24 ticket gửi lặp", r"24\s*ticket"),
               ("288 vụ việc duy nhất", r"288")],
        "ket_luan": [("báo cáo tuần dùng số vụ việc duy nhất kèm ticket gốc", r"vụ việc duy nhất,? kèm"),
                     ("đề xuất chưa xác nhận để ở mục chờ phản hồi", r"chờ phản hồi")],
    },
    "hop_28": {
        "duong_dan": "data/hop_28.json",
        "muc_dich": r"doanh số và tồn hàng",
        "chu_de": "doanh số ngày (86 trước điều chỉnh, 79,5 ròng) so với chỉ tiêu 90; tồn kho",
        "so": [("86 triệu (trước điều chỉnh)", r"86\s*triệu"),
               ("79,5 triệu (ròng)", r"79,5\s*triệu"),
               ("90 triệu (chỉ tiêu)", r"90\s*triệu"),
               ("140 sản phẩm (hệ thống)", r"140\s*sản phẩm"),
               ("132 (kiểm đếm tại quầy)", r"(?<![\d.,])132(?!\d)"),
               ("8 sản phẩm ở khu khác", r"(?<![\d.,])8\s*sản phẩm"),
               ("15 phần trăm (giảm giá)", r"15\s*phần trăm"),
               ("14 lượt trả hàng", r"14\s*lượt")],
        "ket_luan": [("nhóm chốt số sau khi đối soát", r"chốt số sau khi đối soát"),
                     ("chưa quyết định đổi ca", r"chưa quyết định đổi ca")],
    },
    "ton_kho": {
        "duong_dan": "data/ton_kho.json",
        "muc_dich": r"đối soát tồn kho",
        "chu_de": "đối soát tồn đầu, nhập, xuất, tồn khả dụng và kiểm đếm thực tế",
        "so": [("1.250 đơn vị (tồn đầu ngày)", r"1\.250\s*đơn vị"),
               ("35 đơn vị chờ kiểm tra", r"35\s*đơn vị"),
               ("180 (nhập)", r"(?<![\d.,])180(?!\d)"),
               ("240 đơn vị (phiếu xuất ghi)", r"240\s*đơn vị"),
               ("8 phiếu hủy", r"(?<![\d.,])8\s*phiếu"),
               ("232 đơn vị (xuất thực tế)", r"(?<![\d.,])232(?!\d)"),
               ("1.190 (phép tính chưa xử lý QC/hủy)", r"1\.190"),
               ("1.183 đơn vị (kiểm đếm tại kệ)", r"1\.183\s*đơn vị")],
        "ket_luan": [("1.183 chưa phải tồn kế toán chính thức", r"chưa phải tồn kế toán chính thức"),
                     ("chưa chốt số cuối cùng, đang đối soát", r"chưa chốt số cuối cùng")],
    },
    "cong_dong": {
        "duong_dan": "data/cong_dong.json",
        "muc_dich": r"chương trình hỗ trợ cộng đồng",
        "chu_de": "số người tham gia, nguồn hỗ trợ tiền mặt/hiện vật, chi phí, phân phối, đánh giá tác động",
        "so": [("350 người đăng ký", r"350\s*người"),
               ("287 check-in", r"(?<![\d.,])287(?!\d)"),
               ("18 người không đăng ký", r"18\s*người"),
               ("120 triệu (tài trợ)", r"120\s*triệu"),
               ("35 triệu (cá nhân)", r"35\s*triệu"),
               ("20 triệu (hiện vật, không phải tiền mặt)", r"20\s*triệu"),
               ("95 triệu (chi phí)", r"95\s*triệu"),
               ("175 triệu (tổng, gồm hiện vật)", r"175\s*triệu"),
               ("155 triệu (tiền mặt)", r"155\s*triệu"),
               ("80 hộ nhận hỗ trợ", r"80\s*hộ"),
               ("45 hộ tư vấn riêng", r"45\s*hộ"),
               ("20 hộ nằm trong cả hai nhóm", r"20\s*hộ"),
               ("125 hộ (không cộng)", r"125\s*hộ"),
               ("62 người phản hồi (mẫu)", r"62\s*người")],
        "ket_luan": [("không quy đổi hiện vật thành tiền mặt", r"không quy đổi hiện vật"),
                     ("chưa dùng số hài lòng làm đại diện tác động", r"chưa dùng số hài lòng"),
                     ("báo cáo tách đăng ký/tham dự/hộ duy nhất/tiền mặt/hiện vật", r"báo cáo tách")],
    },
    "giao_ban": {
        "duong_dan": "data/giao_ban.json",
        "muc_dich": r"doanh số",
        "chu_de": "doanh thu tháng 9 chưa đạt target; marketing; khách Minh Phát; giá bán; KPI",
        "so": [("1 tỷ 200 triệu (doanh thu)", r"1\s*tỷ\s*200\s*triệu"),
               ("15% (tăng so với tháng 8)", r"15%"),
               ("target 1 tỷ rưỡi", r"1\s*tỷ\s*rưỡi"),
               ("50 triệu (budget)", r"50\s*triệu"),
               ("2000 sản phẩm (Minh Phát)", r"2000"),
               ("20% (dự định giảm)", r"20%"),
               ("10% (chốt giảm)", r"10%"),
               ("30 đơn hàng/tháng (KPI)", r"30\s*đơn")],
        "ket_luan": [("ban giám đốc chốt giảm 10% kèm miễn phí vận chuyển", r"chốt là chỉ giảm 10%"),
                     ("KPI tối thiểu 30 đơn mỗi tháng", r"30 đơn hàng mỗi tháng")],
    },
}

DINH_CHU = ["ghinhận", "nênphân", "diễnthêm", "khôngsuy", "đãtrao"]


def khop(mau, text):
    """Regex khớp có ranh giới số bên trái: '20 triệu' không được khớp trong '120 triệu'."""
    if mau[:1].isdigit():
        mau = r"(?<![\d.,])" + mau
    return re.search(mau, text, re.I)


def tong_tu_goc(duong_dan):
    with open(GOC / duong_dan, encoding="utf-8") as f:
        return sum(len(d["text"].split()) for d in json.load(f))


def ghi_csv():
    duong_ra = GOC / "danh_gia" / "noi_dung_chinh.csv"
    with open(duong_ra, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "chu_de_chinh", "so_chinh"])
        for ten, d in DANH_SACH.items():
            w.writerow([ten, d["chu_de"], "; ".join(n for n, _ in d["so"])])
    return duong_ra


def main():
    ten_module = sys.argv[1] if len(sys.argv) > 1 else "tom_tat"
    mod = importlib.import_module(ten_module)
    from doc_transcript import doc_transcript
    from tien_xu_ly import tien_xu_ly

    print(f"CSV: {ghi_csv()}")
    print(f"Module chấm: {ten_module}\n")
    tong_so = tong_so_giu = tong_kl = tong_kl_giu = tong_md = 0
    for ten, d in DANH_SACH.items():
        kq = mod.tom_tat(tien_xu_ly(doc_transcript(GOC / d["duong_dan"])))
        mat_so = [n for n, p in d["so"] if not khop(p, kq)]
        mat_kl = [n for n, p in d["ket_luan"] if not khop(p, kq)]
        co_md = bool(khop(d["muc_dich"], kq))
        ti_le = len(kq.split()) / tong_tu_goc(d["duong_dan"])
        dinh = [s for s in DINH_CHU if s in kq.lower()]
        print(f"[{ten}] số chính {len(d['so']) - len(mat_so)}/{len(d['so'])} | "
              f"kết luận {len(d['ket_luan']) - len(mat_kl)}/{len(d['ket_luan'])} | "
              f"mục đích {'CÓ' if co_md else 'MẤT'} | dài {len(kq.split())} từ = {ti_le:.1%} | dính chữ: {dinh or 'không'}")
        for n in mat_so:
            print(f"    MẤT số: {n}")
        for n in mat_kl:
            print(f"    MẤT kết luận: {n}")
        tong_so += len(d["so"]); tong_so_giu += len(d["so"]) - len(mat_so)
        tong_kl += len(d["ket_luan"]); tong_kl_giu += len(d["ket_luan"]) - len(mat_kl)
        tong_md += co_md
    n_file = len(DANH_SACH)
    print(f"\nTỔNG: số chính {tong_so_giu}/{tong_so} | kết luận {tong_kl_giu}/{tong_kl} | mục đích {tong_md}/{n_file}")


if __name__ == "__main__":
    main()