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
        from lmc.analyses import shared_definition_only            # post hoc, DEV-8
        from lmc.names import mrl_keys
        _r = lambda f: pd.read_csv(f, dtype=str, keep_default_na=False)  # noqa: E731
        reg = {k for n in _r(REPO_ROOT / "data" / "registered_pesticides.csv")["name_raw"] for k in mrl_keys(n)}
        sh = sorted(shared_definition_only(_r(O / "mrl_as_at_2026-09-30.csv"), reg))
        pd.DataFrame({"pesticide_key": sh}).to_csv(O / "q3_shared_definitions.csv", index=False)
    else:
        p.to_csv(O / f"census_{v}.csv", index=False)
    s = summarise(p).query("level in ['overall', 'stratum']").assign(variant=v)
    sens.append(s)
sens = pd.concat(sens, ignore_index=True)
sens.to_csv(O / "q1_q3_sensitivity.csv", index=False)
print(sens.query("level == 'overall'")[["variant", "registered_food", "with_mrl", "no_mrl", "pct_no_mrl", "biological",
                                       "mrl_not_registered"]].to_string(index=False))
