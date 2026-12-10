"""Q4 (Phase 2 Task 4): CXLs from the archived Codex pages; match to registered pairs without an FSSAI MRL.

Run: python -I src/10_codex.py -> data/codex_cxl.csv, outputs/q4_codex.csv, outputs/q4_summary.csv
Fails if a Codex commodity named in data/codex_crop_map.csv appears on no archived page (spelling check).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.codex import codex_match, parse_detail  # noqa: E402

O, D = REPO_ROOT / "outputs", REPO_ROOT / "data"
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731
pages = rd(D / "codex_pages.csv")
rows = []
for r in pages[pages.pest_id != ""].to_dict("records"):
    html = (REPO_ROOT / "data_raw" / "codex" / r["file"]).read_text(encoding="utf-8", errors="ignore")
    rows += [{"codex_name": r["codex_name"], **x, "url": r["url"], "accessed": r["accessed"]} for x in parse_detail(html)]
cxl = pd.DataFrame(rows)
cxl.to_csv(D / "codex_cxl.csv", index=False)
cmap = rd(D / "codex_crop_map.csv")
missing = sorted(set(cmap.codex_commodity) - set(cxl.commodity))
if missing:
    raise SystemExit("codex_crop_map names not on any archived page: " + " | ".join(missing))
pairs = rd(O / "census_pairs.csv")
gap = pairs[pairs.category == "registered_no_mrl"][["pesticide_key", "crop_key"]]
q4 = codex_match(gap, cxl, cmap, rd(D / "codex_pesticides.csv"))
q4.to_csv(O / "q4_codex.csv", index=False)
s = q4.groupby("cxl_level").size().rename("pairs").to_frame()
s["pct"] = (100 * s.pairs / len(q4)).round(1)
s.reset_index().to_csv(O / "q4_summary.csv", index=False)
print(len(cxl), "CXLs on", cxl.codex_name.nunique(), "pesticides"); print(s.to_string())
