"""Q5 (waiting periods), Q6 (CSE 2013 comparison), Q7 (default limits; needs outputs/q4_codex.csv).

Run: python -I src/11_q5_q7.py -> outputs/q5_waiting.csv, outputs/q6_cse.csv, outputs/q6_cse_summary.csv,
     outputs/q7_defaults.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.analyses import _inputs, q5_waiting, q6_compare, q7_defaults  # noqa: E402

O, D = REPO_ROOT / "outputs", REPO_ROOT / "data"
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731
pairs = rd(O / "census_pairs.csv")
claims, _ = _inputs("mrl_as_at_2026-09-30.csv")
q5 = q5_waiting(claims)
q5.to_csv(O / "q5_waiting.csv", index=False)
q5_waiting(claims, fill_merged=True).to_csv(O / "q5_waiting_merged.csv", index=False)   # DEV-7 sensitivity
print(q5.to_string(index=False))
q6 = q6_compare(rd(D / "cse2013.csv"), pairs, rd(D / "cse_crop_alias.csv"))
q6.to_csv(O / "q6_cse.csv", index=False)
s6 = q6.groupby(["pesticide", "status_now"]).size().unstack(fill_value=0)
s6.loc["all"] = s6.sum()
s6.reset_index().to_csv(O / "q6_cse_summary.csv", index=False)
print(s6.to_string())
if (O / "q4_codex.csv").exists():
    q7 = q7_defaults(pairs, rd(O / "q4_codex.csv"))
    q7.to_csv(O / "q7_defaults.csv", index=False)
    print(q7.groupby(["spice", "rule"]).size().to_string())
