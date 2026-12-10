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


def test_author_sample_is_seeded_capped_and_page_referenced():
    from lmc.reliability import author_sample
    claims = pd.DataFrame({"row_id": [f"c{i}" for i in range(4000)], "pclass": "insecticide", "product_raw": "P",
                           "crop_raw": "Rice", "waiting_period_raw": "7", "pdf_page": 5})
    mrl = pd.DataFrame({"pesticide_raw": [f"x{i}" for i in range(600)], "food_raw": "Rice", "mrl_raw": "0.1", "pdf_page": 16})
    a = author_sample(claims, mrl, seed=20261210, frac=0.10, cap=300)
    b = author_sample(claims, mrl, seed=20261210, frac=0.10, cap=300)
    assert len(a) == 300 and a.equals(b)                       # 10% of 4,600 = 460 -> capped at 300; deterministic
    assert {"source_id", "pdf_page", "MATCH_Y_N"} <= set(a.columns) and (a.MATCH_Y_N == "").all()
    small = author_sample(claims.head(900), mrl.head(100), seed=1, frac=0.10, cap=300)
    assert len(small) == 100                                   # 10% of 1,000


def test_misspelt_correction_field_raises():
    claims = pd.DataFrame([{"row_id": "r1", "waiting_period_days": "7"}])
    mrl = pd.DataFrame(columns=["pdf_page", "pesticide_raw", "food_raw"])
    corr = pd.DataFrame([{"table": "claims", "row_id": "r1", "action": "set", "field": "waiting_period_day",
                          "corrected_value": "5"}])
    with pytest.raises(KeyError, match="field"):
        apply_corrections(claims, mrl, corr)
