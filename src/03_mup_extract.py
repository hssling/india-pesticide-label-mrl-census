"""Label claims from the six CIB&RC 'Major uses of pesticides' lists -> outputs/label_claims_raw.csv.
Run: python -I src/03_mup_extract.py   (first run is slow: table finding is cached in data_local/tables/)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fitz  # noqa: E402
import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.mup import parse_mup  # noqa: E402

SRC = REPO_ROOT / "data_raw" / "sources"
CLASSES = {"mup_insecticide": "insecticide", "mup_fungicide": "fungicide", "mup_herbicide": "herbicide",
           "mup_pgr": "pgr", "mup_bio_insecticide": "bio_insecticide", "mup_bio_fungicide": "bio_fungicide"}
frames = []
for stem, pclass in CLASSES.items():
    pdf = SRC / f"{stem}.pdf"
    df = parse_mup(pdf, pclass)
    n = len(fitz.open(pdf))
    empty = sorted(set(range(1, n + 1)) - set(df["pdf_page"]))
    print(f"{stem}: {len(df)} rows, {df['product_raw'].nunique()} products, pages without rows {empty}, "
          f"waiting period parsed {df['waiting_period_days'].notna().mean():.1%}", flush=True)
    frames.append(df)
out = pd.concat(frames, ignore_index=True)
out["actives"] = out["actives"].map(lambda a: " + ".join(a))
out.to_csv(REPO_ROOT / "outputs" / "label_claims_raw.csv", index=False)
print("total rows", len(out))
