"""FSSAI pesticide MRL table as at the census date and as at the freeze date -> outputs/mrl_as_at_2026-09-30.csv,
outputs/mrl_as_at_freeze.csv. Base: the newest official compendium; amendments: final pesticide amendments listed in
data/mrl_amendments.csv (none after the base as of 10 Dec 2026). Run: python -I src/04_mrl_table.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import CENSUS_DATE, FREEZE_DATE, REPO_ROOT  # noqa: E402
from lmc.mrl import parse_mrl_table, table_as_at  # noqa: E402

am = pd.read_csv(REPO_ROOT / "data" / "mrl_amendments.csv", dtype=str, keep_default_na=False)
base = am.loc[am["status"] == "base"].iloc[0]
base_id, base_date = base["source_id"], base["gazette_date"]
table = parse_mrl_table(REPO_ROOT / "data_raw" / "sources" / f"{base_id}.pdf")
finals = am[(am["status"] == "final") & (am["scope_pesticide"] == "true") & (am["gazette_date"] > base_date)]
amendments = []                      # parse_amendment() is needed only when a final pesticide amendment is listed
assert finals.empty, f"final pesticide amendments to apply: {list(finals['source_id'])}"
for name, date in (("2026-09-30", CENSUS_DATE), ("freeze", FREEZE_DATE)):
    t = table_as_at(table, amendments, date)
    t.to_csv(REPO_ROOT / "outputs" / f"mrl_as_at_{name}.csv", index=False)
    print(f"as at {date}: {len(t)} entries, {t['pesticide_raw'].nunique()} pesticides, "
          f"{t['food_raw'].nunique()} foods, {int(t['mrl_mg_kg'].isna().sum())} without a number ('$' copper)")
