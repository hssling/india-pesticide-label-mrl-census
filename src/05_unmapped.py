"""Every pesticide and crop/food name in the current extracts, and those the frozen maps do not cover ->
outputs/names_pesticides.csv, outputs/names_crops.csv, outputs/unmapped_names.csv (must be empty before the freeze).
Run: python -I src/05_unmapped.py"""
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.names import crop_row, pesticide_kind  # noqa: E402

D, O = REPO_ROOT / "data", REPO_ROOT / "outputs"
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731
c, m = rd(O / "label_claims_raw.csv"), rd(O / "mrl_as_at_2026-09-30.csv")
r, b = rd(D / "registered_pesticides.csv"), rd(D / "banned_pesticides.csv")
P = collections.defaultdict(lambda: {"sources": set(), "n": 0, "example": ""})
C = collections.defaultdict(lambda: {"sources": set(), "n": 0, "example": ""})
nonfood = lambda s: ":non_food_section" if any(k in s.upper() for k in ("PUBLIC", "HOUSEHOLD")) else ""  # noqa: E731
for x in c.itertuples():
    for a in x.actives.split(" + "):
        d = P[a.strip()]; d["sources"].add(f"label_claim:{x.pclass}{nonfood(x.section)}"); d["n"] += 1
        d["example"] = d["example"] or f"{x.product_raw} | crop {x.crop_raw} | p{x.pdf_page}"
    d = C[x.crop_raw]; d["sources"].add(f"label_claim:{x.pclass}{nonfood(x.section)}"); d["n"] += 1
    d["example"] = d["example"] or f"{x.product_raw} | pest {x.pest_raw[:60]} | p{x.pdf_page}"
for x in m.itertuples():
    d = P[x.pesticide_raw]; d["sources"].add("fssai_mrl"); d["n"] += 1
    d["example"] = d["example"] or f"parent: {x.pesticide_parent_raw} | food {x.food_raw} | p{x.pdf_page}"
    d = C[x.food_raw]; d["sources"].add("fssai_mrl_food"); d["n"] += 1
    d["example"] = d["example"] or f"MRL {x.pesticide_raw[:40]} {x.mrl_raw} (group: {x.food_group_raw})"
    if x.food_group_raw:
        C[x.food_group_raw]["sources"].add("fssai_mrl_group")
for x in r.itertuples():
    P[x.name_raw]["sources"].add("cib_registered")
for x in b.itertuples():
    P[x.name_raw]["sources"].add(f"cib_{x.category}")
for name, store in (("names_pesticides", P), ("names_crops", C)):
    pd.DataFrame([{"name_raw": k, "sources": ";".join(sorted(v["sources"])), "n_rows": v["n"], "example": v["example"]}
                  for k, v in sorted(store.items())]).to_csv(O / f"{name}.csv", index=False)
un = [{"map": "pesticide", "name_raw": k} for k in sorted(P) if pesticide_kind(k) is None] + \
     [{"map": "crop", "name_raw": k} for k in sorted(C) if crop_row(k) is None]
pd.DataFrame(un, columns=["map", "name_raw"]).to_csv(O / "unmapped_names.csv", index=False)
print(f"pesticide names {len(P)}, crop/food names {len(C)}, unmapped {len(un)}")
for u in un:
    print("UNMAPPED:", u)
