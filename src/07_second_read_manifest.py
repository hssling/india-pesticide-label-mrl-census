"""Read 2 on every page (Phase 2 Task 1): manifest of every page holding a use row or an MRL row, minus pilot pages,
and 200-dpi page images.

Run: python -I src/07_second_read_manifest.py -> outputs/second_read_manifest_full.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.reliability import build_manifest  # noqa: E402
from lmc.second_read import render_page  # noqa: E402

O, SRC = REPO_ROOT / "outputs", REPO_ROOT / "data_raw" / "sources"
STEM = {"insecticide": "mup_insecticide", "fungicide": "mup_fungicide", "herbicide": "mup_herbicide", "pgr": "mup_pgr",
        "bio_insecticide": "mup_bio_insecticide", "bio_fungicide": "mup_bio_fungicide"}
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731

am = rd(REPO_ROOT / "data" / "mrl_amendments.csv")
mrl_source = am.loc[am["status"] == "base", "source_id"].iloc[0]
man = build_manifest(rd(O / "label_claims_raw.csv"), rd(O / "mrl_as_at_2026-09-30.csv"), mrl_source,
                     rd(O / "second_read_manifest.csv"), STEM)
for m in man.itertuples():
    render_page(SRC / f"{m.source_id}.pdf", int(m.pdf_page), REPO_ROOT / m.image)
man.to_csv(O / "second_read_manifest_full.csv", index=False)
print(len(man), "pages;", man.groupby("source_id").size().to_dict())
