"""Q6 input: the CSE (January 2013) Tables 2.3-2.22 'MRL Status of <pesticide>' read from the archived report by
PyMuPDF's table finder (pages 9-13). Each list cell is 'N (crop, crop, ...)' or 'None'.

Run: python -I src/11a_cse2013.py -> data/cse2013.csv (pesticide, column, n_printed, crop_raw, page, quote)
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fitz  # noqa: E402
import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402

JOINED = {"Cabbage Okra": ["Cabbage", "Okra"], "Wheat Sunflower": ["Wheat", "Sunflower"], "Ber Mango": ["Ber", "Mango"]}  # commas missing in print
COLS = ["registered", "mrl_set", "registered_no_mrl", "mrl_not_registered"]
doc = fitz.open(REPO_ROOT / "data_raw" / "sources" / "cse_2013.pdf")
rows, pest = [], None
for pg in range(8, 13):
    for t in doc[pg].find_tables().tables:
        for r in t.extract():
            cells = [re.sub(r"\s+", " ", (c or "")).strip() for c in r]
            m = re.match(r"Table 2\.(\d+)\s*MRL Status of (.+)", cells[0])
            if m:
                pest = (int(m.group(1)), m.group(2).strip())
                continue
            if pest is None or cells[0].startswith("Crops registered"):
                continue
            for col, cell in zip(COLS, cells):
                n = re.match(r"(\d+)\s*\((.*)\)\s*$", cell)
                if not n:
                    rows.append({"table": pest[0], "pesticide": pest[1], "column": col, "n_printed": 0 if cell in ("None", "") else "",
                                 "crop_raw": "", "page": pg + 1, "quote": cell})
                    continue
                crops = [x for c in re.split(r",|\band\b", n.group(2)) if c.strip() for x in JOINED.get(c.strip(), [c.strip()])]
                for c in crops:
                    rows.append({"table": pest[0], "pesticide": pest[1], "column": col, "n_printed": int(n.group(1)),
                                 "crop_raw": c, "page": pg + 1, "quote": cell})
df = pd.DataFrame(rows)
df.to_csv(REPO_ROOT / "data" / "cse2013.csv", index=False)
chk = df[df.crop_raw != ""].groupby(["table", "pesticide", "column"]).agg(n=("n_printed", "first"), listed=("crop_raw", "size"))
print(df.pesticide.nunique(), "pesticides;", "count mismatches:")
print(chk[chk.n != chk.listed].to_string())
