import json

import pandas as pd
import pytest

from lmc.reliability import adjudicate, apply_corrections, wilson


def _comp(kind, script="7", image="7"):
    return pd.DataFrame([{"pdf_page": "3", "script": script, "image_read": image, "kind": kind}])


def test_missing_in_script_goes_to_third_read():
    assert adjudicate(_comp("missing_in_script", None, "7"))["ruling"].iloc[0] == "third_read"
    assert adjudicate(_comp("missing_in_image_read", "7", None))["ruling"].iloc[0] == "third_read"


def test_match_is_agree_and_unreadable_char_keeps_script():
    assert adjudicate(_comp("match", "7 ", "7"))["ruling"].iloc[0] == "agree"
    assert adjudicate(_comp("value_differs", "15", "1?"))["ruling"].iloc[0] == "script_kept"
    assert adjudicate(_comp("value_differs", "15", "16"))["ruling"].iloc[0] == "third_read"


def test_corrections_change_claims():
    claims = pd.DataFrame({"row_id": ["u1", "u2"], "crop_raw": ["Brinjl", "Okra"], "pdf_page": ["3", "3"]})
    mrl = pd.DataFrame({"pdf_page": ["20"], "pesticide_raw": ["X"], "food_raw": ["Rice"], "mrl_raw": ["0.1"]})
    corr = pd.DataFrame([
        {"table": "claims", "action": "set", "row_id": "u1", "field": "crop_raw", "corrected_value": "Brinjal", "basis": "third read"},
        {"table": "claims", "action": "drop", "row_id": "u2", "field": "", "corrected_value": "", "basis": "header"},
        {"table": "claims", "action": "add", "row_id": "u9", "field": "json",
         "corrected_value": json.dumps({"crop_raw": "Okra", "pdf_page": "4"}), "basis": "missed row"},
        {"table": "mrl", "action": "set", "row_id": "20|X|Rice", "field": "mrl_raw", "corrected_value": "0.01", "basis": "x"},
    ])
    c, m = apply_corrections(claims, mrl, corr)
    assert c.set_index("row_id").loc["u1", "crop_raw"] == "Brinjal"
    assert "u2" not in set(c.row_id) and c.set_index("row_id").loc["u9", "pdf_page"] == "4"
    assert m["mrl_raw"].iloc[0] == "0.01"
    with pytest.raises(KeyError):
        apply_corrections(claims, mrl, corr.assign(row_id="nope"))


def test_wilson_ci():
    lo, hi = wilson(313, 313)
    assert round(lo, 3) == 0.988 and hi == 1.0
