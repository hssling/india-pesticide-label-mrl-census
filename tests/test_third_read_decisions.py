"""Every third-read row (food rows of the chemical classes and unmapped rows that disagreed between the reads; DEV-2)
has a published decision, and every decision that changes the inputs is backed by a correction."""
import pandas as pd

from lmc import REPO_ROOT

DECISIONS = {"corrected", "agree_both_missing", "agree_value", "agree_text_form", "script_confirmed",
             "wrapped_fragment_dropped", "same_use_other_key", "non_food_site"}


def _read(p):
    return pd.read_csv(REPO_ROOT / p, dtype=str, keep_default_na=False)


def test_every_third_read_row_has_a_decision():
    d = _read("data/third_read_decisions.csv")
    assert len(d) == 76
    assert set(d.decision) <= DECISIONS and (d.basis != "").all()


def test_dropped_fragments_are_corrections():
    d = _read("data/third_read_decisions.csv")
    corr = _read("data/corrections.csv")
    dropped = set(corr.loc[corr.action == "drop", "row_id"])
    assert set(d.loc[d.decision == "wrapped_fragment_dropped", "row_id"]) <= dropped
    assert set(d.loc[d.decision == "corrected", "row_id"]) - {""} <= set(corr.row_id)
