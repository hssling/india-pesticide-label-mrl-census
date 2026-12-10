"""Registered and banned/refused/restricted pesticide lists (CIB&RC) -> data/registered_pesticides.csv and
data/banned_pesticides.csv. Run: python -I src/02_lists.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lmc import REPO_ROOT  # noqa: E402
from lmc.lists import parse_banned, parse_registered  # noqa: E402

SRC = REPO_ROOT / "data_raw" / "sources"
r = parse_registered(SRC / "cib_registered_list.pdf")
b = parse_banned(SRC / "cib_banned_list.pdf")
r.to_csv(REPO_ROOT / "data" / "registered_pesticides.csv", index=False)
b.to_csv(REPO_ROOT / "data" / "banned_pesticides.csv", index=False)
gaps = sorted(set(range(1, int(r["sl_no"].max()) + 1)) - set(r["sl_no"]))
print(f"registered: {len(r)} names (serial numbers 1-{r['sl_no'].max()}, not printed: {gaps})")
print("banned list:", b.groupby("category").size().to_dict())
