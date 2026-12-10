"""Author check workbook (analysis plan section 7): seeded random 10% of extracted rows (seed 20261210), at most 300,
drawn from the corrected use rows and the MRL rows, written to data_local/author/author_check.xlsx (sheet "check",
plus "Instructions"). The author marks MATCH_Y_N against the printed page; the manuscript reads the result.

Run: python -I src/13_author_check.py      (refuses to overwrite a workbook that already holds answers)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.reliability import apply_corrections, author_sample  # noqa: E402

OUT = REPO_ROOT / "data_local" / "author" / "author_check.xlsx"
INSTRUCTIONS = [
    "Author check (analysis plan section 7): a seeded random 10% of extracted rows (seed 20261210), capped at 300.",
    "For each row: open the file named in 'file' (folder data_raw/sources/ or data_raw/author_downloads/) at the PDF page "
    "in 'pdf_page' (the page number shown by the PDF viewer, not the printed page number).",
    "Find the product (or pesticide) in 'item' and the crop (or food) in 'crop_or_food'.",
    "Compare 'value_extracted' with the page: the waiting period for a use row, the MRL in mg/kg for an MRL row.",
    "Type Y in MATCH_Y_N if the row exists on that page with that value; N if not (write what the page says in NOTE).",
    "Ignore differences in spacing, capitals or line wrapping. Save the file and reply 'workbook done'.",
]


def main() -> None:
    if OUT.exists():
        done = pd.read_excel(OUT, sheet_name="check", dtype=str).fillna("")
        if (done["MATCH_Y_N"].str.strip() != "").any():
            raise SystemExit(f"{OUT} already holds answers; not overwritten")
    read = lambda p: pd.read_csv(REPO_ROOT / p, dtype=str, keep_default_na=False)  # noqa: E731
    claims, mrl = apply_corrections(read("outputs/label_claims_raw.csv"), read("outputs/mrl_as_at_2026-09-30.csv"),
                                    read("data/corrections.csv"))
    s = author_sample(claims, mrl, seed=20261210, frac=0.10, cap=300)
    reg = read("data/source_register.csv").set_index("source_id")
    s.insert(2, "file", s["source_id"].map(lambda i: Path(reg.loc[i, "local_file"]).name))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUT) as xw:
        pd.DataFrame({"Instructions": INSTRUCTIONS}).to_excel(xw, sheet_name="Instructions", index=False)
        s.to_excel(xw, sheet_name="check", index=False)
    print(f"{len(s)} rows -> {OUT}; by type {s.row_type.value_counts().to_dict()}; files {s.file.nunique()}")


if __name__ == "__main__":
    main()
