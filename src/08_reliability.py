"""Read 1 vs Read 2 on every page (Phase 2 Task 2): comparison, fixed-rule adjudication, agreement with Wilson CI.
Comparison keys as in the pilot: use rows (page, product heading printed on the page, crop) -> waiting period;
MRL rows (page, pesticide name, food) -> MRL text.

Run: python -I src/08_reliability.py -> outputs/second_read_comparison_full.csv, outputs/reliability_summary.csv,
     outputs/third_read_queue.csv
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.mrl import parse_mrl_table  # noqa: E402
from lmc.mup import _page_rows  # noqa: E402
from lmc.reliability import adjudicate, wilson  # noqa: E402
from lmc.second_read import compare_rows  # noqa: E402

O, SRC = REPO_ROOT / "outputs", REPO_ROOT / "data_raw" / "sources"
OUT = REPO_ROOT / "data_local" / "second_read" / "out"
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731
sq = lambda s: re.sub(r"\s+", "", str(s)).lower()  # noqa: E731
STEM = {"mup_insecticide": "insecticide", "mup_fungicide": "fungicide", "mup_herbicide": "herbicide", "mup_pgr": "pgr",
        "mup_bio_insecticide": "bio_insecticide", "mup_bio_fungicide": "bio_fungicide"}

man = pd.concat([rd(O / "second_read_manifest.csv"), rd(O / "second_read_manifest_full.csv")], ignore_index=True)
claims = rd(O / "label_claims_raw.csv")
mrl_tables = {}
comps = []
for m in man.itertuples():
    img = rd(OUT / f"{m.source_id}_p{m.pdf_page}.csv")
    pg = int(m.pdf_page)
    printed = {sq(c[0]) for row in _page_rows(SRC / f"{m.source_id}.pdf", pg) for c in row if c[0]}
    if m.layout == "uses":
        s = claims[(claims["pclass"] == STEM[m.source_id]) & (claims["pdf_page"] == str(pg))].copy()
        s["product_raw"] = [p if sq(p) in printed else "(continued)" for p in s["product_raw"]]
        key, val = ["pdf_page", "product_raw", "crop_raw"], "waiting_period_raw"
        ids = s.assign(_k=s[key].apply(lambda r: "|".join(sq(x) for x in r), axis=1)).groupby("_k")["row_id"].first()
    else:
        if m.source_id not in mrl_tables:
            mrl_tables[m.source_id] = parse_mrl_table(SRC / f"{m.source_id}.pdf")
        t = mrl_tables[m.source_id]
        t = t[t["pdf_page"] == pg].copy()
        t["food_raw"] = [g or f_ for g, f_ in zip(t["food_group_raw"], t["food_raw"])]
        t = t.drop_duplicates(["pesticide_raw", "food_raw", "mrl_raw"])
        t["pesticide_raw"] = [p if any(sq(p)[:15] in x for x in printed) else "(continued)" for p in t["pesticide_raw"]]
        s = t.assign(pdf_page=str(pg))
        for df in (s, img):
            df["pesticide_raw"] = df["pesticide_raw"].map(lambda p: sq(p)[:15])
        key, val = ["pdf_page", "pesticide_raw", "food_raw"], "mrl_raw"
        ids = None
    img["pdf_page"] = img["pdf_page"].astype(str)
    c = compare_rows(s[key + [val]], img[key + [val]], key, val)
    if ids is not None:
        c["row_id"] = [ids.get("|".join(sq(x) for x in r), "") for r in c[key].itertuples(index=False)]
    comps.append(c.assign(source_id=m.source_id, layout=m.layout))
comp = adjudicate(pd.concat(comps, ignore_index=True))
comp.to_csv(O / "second_read_comparison_full.csv", index=False)
rows = []
for lay, g in comp.groupby("layout"):
    both = g[g["kind"].isin(["match", "value_differs"])]
    k, n = int((both["kind"] == "match").sum()), len(both)
    lo, hi = wilson(k, n)
    rows.append({"layout": lay, "row_keys": len(g), "found_by_both": n, "values_agree": k, "pct_agree": round(100 * k / n, 1),
                 "ci_lo": round(100 * lo, 1), "ci_hi": round(100 * hi, 1),
                 "script_only": int((g.kind == "missing_in_image_read").sum()),
                 "image_only": int((g.kind == "missing_in_script").sum()),
                 "third_read": int((g.ruling == "third_read").sum())})
summ = pd.DataFrame(rows)
summ.to_csv(O / "reliability_summary.csv", index=False)
comp[comp.ruling == "third_read"].to_csv(O / "third_read_queue.csv", index=False)
print(summ.to_string(index=False))
