"""Census (Phase 2 Task 3): primary and sensitivity variants, summaries, Q3 per-pesticide view.

Run: python -I src/09_census.py -> outputs/census_pairs.csv, outputs/census_<variant>.csv, outputs/q1_q3_summary.csv,
     outputs/q1_q3_sensitivity.csv, outputs/q3_pesticides.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.analyses import VARIANTS, q3_pesticides, run_census, summarise  # noqa: E402

O = REPO_ROOT / "outputs"
sens = []
for v in VARIANTS:
    p = run_census(v)
    if v == "primary":
        p.to_csv(O / "census_pairs.csv", index=False)
        summarise(p).to_csv(O / "q1_q3_summary.csv", index=False)
        q3_pesticides(p).to_csv(O / "q3_pesticides.csv", index=False)
    else:
        p.to_csv(O / f"census_{v}.csv", index=False)
    s = summarise(p).query("level in ['overall', 'stratum']").assign(variant=v)
    sens.append(s)
sens = pd.concat(sens, ignore_index=True)
sens.to_csv(O / "q1_q3_sensitivity.csv", index=False)
print(sens.query("level == 'overall'")[["variant", "registered_food", "with_mrl", "no_mrl", "pct_no_mrl", "biological",
                                       "mrl_not_registered"]].to_string(index=False))
