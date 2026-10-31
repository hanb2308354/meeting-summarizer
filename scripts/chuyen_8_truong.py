import json
import sys
from pathlib import Path

GOC_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC_REPO / "src" / "nlp"))

from doc_transcript import doc_transcript
from tien_xu_ly import tien_xu_ly

THU_MUC_NGUON = GOC_REPO / "baseline" / "transcripts_4truong"
THU_MUC_DICH = GOC_REPO / "data" / "transcripts_8"


def main():
    if not THU_MUC_NGUON.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục nguồn: {THU_MUC_NGUON}")

    THU_MUC_DICH.mkdir(parents=True, exist_ok=True)
    files = sorted(THU_MUC_NGUON.glob("*.json"))
    for tep_nguon in files:
        cac_cau = tien_xu_ly(doc_transcript(tep_nguon))
        tep_dich = THU_MUC_DICH / tep_nguon.name
        with open(tep_dich, "w", encoding="utf-8", newline="\n") as f:
            json.dump(cac_cau, f, ensure_ascii=False, indent=2)
            f.write("\n")

    print(f"Đã chuyển {len(files)} transcript sang {THU_MUC_DICH}")


if __name__ == "__main__":
    main()
