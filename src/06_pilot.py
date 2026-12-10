"""Pilot (plan Task 8): independent second read of a seeded sample of brinjal pages, comparison with the script
extraction, and the classifier run on brinjal only.

Run: python -I src/06_pilot.py -> outputs/pilot_second_read_comparison.csv, outputs/pilot_brinjal.csv
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.census import classify, prepare_claims, prepare_mrls  # noqa: E402
from lmc.mrl import parse_mrl_table  # noqa: E402
from lmc.mup import _page_rows  # noqa: E402
from lmc.second_read import compare_rows  # noqa: E402

O, D, SRC = REPO_ROOT / "outputs", REPO_ROOT / "data", REPO_ROOT / "data_raw" / "sources"
OUT = REPO_ROOT / "data_local" / "second_read" / "out"
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731
sq = lambda s: re.sub(r"\s+", "", str(s)).lower()  # noqa: E731
STEM = {"mup_insecticide": "insecticide", "mup_fungicide": "fungicide", "mup_herbicide": "herbicide", "mup_pgr": "pgr",
        "mup_bio_insecticide": "bio_insecticide", "mup_bio_fungicide": "bio_fungicide"}

man = rd(O / "second_read_manifest.csv")
claims = rd(O / "label_claims_raw.csv")
comps = []
for m in man.itertuples():
    f = OUT / f"{m.source_id}_p{m.pdf_page}.csv"
    if not f.exists():
        print("second read missing:", f.name)
        continue
    img = rd(f)
    pg = int(m.pdf_page)
    printed = {sq(c[0]) for row in _page_rows(SRC / f"{m.source_id}.pdf", pg) for c in row if c[0]}
    if m.layout == "uses":
        s = claims[(claims["pclass"] == STEM[m.source_id]) & (claims["pdf_page"] == str(pg))].copy()
        s["product_raw"] = [p if sq(p) in printed else "(continued)" for p in s["product_raw"]]
        key, val = ["pdf_page", "product_raw", "crop_raw"], "waiting_period_raw"
    else:
        t = parse_mrl_table(SRC / f"{m.source_id}.pdf")
        t = t[t["pdf_page"] == pg].copy()
        t["food_raw"] = [g or f_ for g, f_ in zip(t["food_group_raw"], t["food_raw"])]
        t = t.drop_duplicates(["pesticide_raw", "food_raw", "mrl_raw"])
        t["pesticide_raw"] = [p if any(sq(p)[:15] in x for x in printed) else "(continued)" for p in t["pesticide_raw"]]
        s = t.assign(pdf_page=str(pg))
        for df in (s, img):
            df["pesticide_raw"] = df["pesticide_raw"].map(lambda p: sq(p)[:15])
        key, val = ["pdf_page", "pesticide_raw", "food_raw"], "mrl_raw"
    img["pdf_page"] = img["pdf_page"].astype(str)
    c = compare_rows(s[key + [val]], img[key + [val]], key, val)
    comps.append(c.assign(source_id=m.source_id, layout=m.layout))
comp = pd.concat(comps, ignore_index=True)
comp.to_csv(O / "pilot_second_read_comparison.csv", index=False)
k = comp.groupby(["layout", "kind"]).size().unstack(fill_value=0)
print(k.to_string())
both = comp[comp["kind"].isin(["match", "value_differs"])]
print(f"rows read by both: {len(both)}; values agree: {(both['kind'] == 'match').mean():.1%}; "
      f"rows found by both of all rows: {len(both) / len(comp):.1%}")

# classifier on brinjal only (the pilot result disclosed in the plan)
pc = prepare_claims(claims)
pm = prepare_mrls(rd(O / "mrl_as_at_2026-09-30.csv"))
from lmc.names import group_members, mrl_keys  # noqa: E402
reg = {k_ for n in rd(D / "registered_pesticides.csv")["name_raw"] for k_ in mrl_keys(n)}   # CIB&RC registered list
ban = rd(D / "banned_pesticides.csv")
ban = pd.DataFrame([(k_, c_) for n, c_ in zip(ban["name_raw"], ban["category"]) for k_ in mrl_keys(n)],
                   columns=["pesticide_key", "category"])
bc = pc[pc["crop_key"] == "brinjal"]
groups = {g for gs in bc["groups"] for g in gs.split(";") if g}
cls = classify(bc, pm[pm["crop_key"].isin({"brinjal"} | groups)], reg, ban, members=group_members())
cls = cls[cls["crop_key"] == "brinjal"]
cls.to_csv(O / "pilot_brinjal.csv", index=False)
print("brinjal pairs by category:", cls.groupby(["category", "mrl_basis"]).size().to_dict())
