"""The committed outputs must equal a fresh run on the current inputs (data/corrections.csv and the frozen rules), so
an edited correction that was never re-run cannot reach the manuscript."""
import io

import pandas as pd

from lmc import REPO_ROOT
from lmc.analyses import _inputs, q5_waiting, run_census

O = REPO_ROOT / "outputs"


def _same(df: pd.DataFrame, path) -> bool:
    fresh = pd.read_csv(io.StringIO(df.to_csv(index=False)), dtype=str, keep_default_na=False)
    saved = pd.read_csv(path, dtype=str, keep_default_na=False)
    return fresh.equals(saved)


def test_census_output_is_current():
    assert _same(run_census("primary"), O / "census_pairs.csv"), "rerun src/09_census.py"


def test_waiting_period_output_is_current():
    claims, _ = _inputs("mrl_as_at_2026-09-30.csv")
    assert _same(q5_waiting(claims), O / "q5_waiting.csv"), "rerun src/11_q5_q7.py"
