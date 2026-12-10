import pandas as pd
import pytest

from lmc import REPO_ROOT
from lmc.mrl import expand_compound, parse_mrl_table, table_as_at

SRC = REPO_ROOT / "data_raw" / "sources"
need = pytest.mark.skipif(not (SRC / "fssai_ctr_compendium_2020.pdf").exists(), reason="archived sources not present")


def _t(rows):
    return pd.DataFrame(rows, columns=["pesticide_raw", "food_raw", "mrl_mg_kg", "mrl_raw"])


def _a(rows):
    return pd.DataFrame(rows, columns=["action", "pesticide_raw", "food_raw", "mrl_mg_kg", "mrl_raw"])


BASE = _t([("Atrazine", "Maize", 0.01, "0.01"), ("Atrazine", "Sugarcane", 0.25, "0.25"), ("Alachlor", "Maize", 0.1, "0.1")])


def test_substitution_replaces_the_earlier_limit():
    out = table_as_at(BASE, [("2021-05-01", _a([("substitute", "Atrazine", "Maize", 0.05, "0.05")]))], "2026-09-30")
    assert out.set_index(["pesticide_raw", "food_raw"]).loc[("Atrazine", "Maize"), "mrl_mg_kg"] == 0.05
    assert len(out) == 3


def test_omission_removes_the_entry():
    out = table_as_at(BASE, [("2021-05-01", _a([("omit", "Alachlor", "Maize", None, "")]))], "2026-09-30")
    assert ("Alachlor", "Maize") not in set(zip(out["pesticide_raw"], out["food_raw"]))


def test_amendment_after_the_as_at_date_is_not_applied():
    out = table_as_at(BASE, [("2026-10-16", _a([("insert", "Acetamiprid", "Tea", 20.0, "20")]))], "2026-09-30")
    assert "Acetamiprid" not in set(out["pesticide_raw"])


def test_two_amendments_to_one_entry_apply_in_date_order():
    am = [("2023-01-01", _a([("substitute", "Atrazine", "Maize", 0.2, "0.2")])),
          ("2022-01-01", _a([("substitute", "Atrazine", "Maize", 0.1, "0.1")]))]
    out = table_as_at(BASE, am, "2026-09-30")
    assert out.set_index(["pesticide_raw", "food_raw"]).loc[("Atrazine", "Maize"), "mrl_mg_kg"] == 0.2


def test_expand_compound_cell():
    got = expand_compound("Food grains", "Maize-0.05, Wheat-2 and Rice-0.1and other food grains- 0.01")
    assert got == [("Maize", 0.05), ("Wheat", 2.0), ("Rice", 0.1), ("other food grains", 0.01)]
    assert expand_compound("Eggs", "0.05 (shell free basis)") == [("Eggs", 0.05)]
    assert expand_compound("Rice", "0.02*") == [("Rice", 0.02)]
    assert expand_compound("Food grains", "Wheat-2.0 and Maize- 0.02, other food grains 1.5") == \
        [("Wheat", 2.0), ("Maize", 0.02), ("other food grains", 1.5)]


@need
def test_base_table_reads_known_entries_verbatim():
    t = parse_mrl_table(SRC / "fssai_ctr_compendium_2020.pdf")
    k = t.drop_duplicates(["pesticide_raw", "food_raw"]).set_index(["pesticide_raw", "food_raw"])
    assert t[t["pesticide_raw"] == "Carbaryl"].query("food_raw == 'Maize'")["dup_in_source"].all()
    assert k.loc[("2,4-Dichlorophenoxy Acetic Acid", "Sugarcane"), "mrl_mg_kg"] == 0.05
    assert k.loc[("2,4-Dichlorophenoxy Acetic Acid", "Wheat"), "mrl_mg_kg"] == 2.0
    assert k.loc[("2,4-Dichlorophenoxy Acetic Acid", "Wheat"), "food_group_raw"] == "Food grains"
    assert k.loc[("Azimsulfuron", "Rice"), "mrl_raw"] == "0.02*" and bool(k.loc[("Azimsulfuron", "Rice"), "loq"])
    assert k.loc[("Alachlor", "Groundnut"), "mrl_mg_kg"] == 0.05
    assert t["mrl_mg_kg"].notna().mean() > 0.97


def test_pairs_printed_twice_survive_and_are_both_amended():
    base = _t([("Carbaryl", "Maize", 0.02, "Maize- 0.02"), ("Carbaryl", "Maize", 0.5, "0.5"), ("Atrazine", "Maize", 0.01, "0.01")])
    assert len(table_as_at(base, [], "2026-09-30")) == 3
    out = table_as_at(base, [("2021-01-01", _a([("substitute", "Carbaryl", "Maize", 1.0, "1")]))], "2026-09-30")
    assert sorted(out[out["pesticide_raw"] == "Carbaryl"]["mrl_mg_kg"]) == [1.0, 1.0]
    out = table_as_at(base, [("2021-01-01", _a([("omit", "Carbaryl", "Maize", None, "")]))], "2026-09-30")
    assert "Carbaryl" not in set(out["pesticide_raw"])


@need
def test_lettered_sub_entries_are_separate_pesticides_with_parent():
    t = parse_mrl_table(SRC / "fssai_ctr_compendium_2022.pdf")
    a = t[(t["pesticide_raw"] == "Alpha Cypermethrin") & (t["food_raw"] == "Cotton seed Oil")].iloc[0]
    assert a["mrl_mg_kg"] == 0.05 and a["pesticide_parent_raw"].startswith("Cypermethrin (sum of isomers)")
    assert (t[t["pesticide_raw"].str.startswith("Cypermethrin (sum of isomers)")]["food_raw"] == "Rice").any()
    eb = t[t["pesticide_raw"].str.startswith("Ethylene bis- dithiocarbamates")]
    assert "Cherries" in set(eb["food_raw"]) and eb["pesticide_parent_raw"].str.startswith("Dithiocarbamates").all()
    assert not t["pesticide_raw"].str.contains(r"\(b\)|\(c\)").any()


def test_ampersand_names_share_the_trailing_value():
    got = expand_compound("Fruits", "Cherries-25, Grapes-25 and Melons-10, other fruits & other vegetables 15")
    assert got == [("Cherries", 25.0), ("Grapes", 25.0), ("Melons", 10.0), ("other fruits", 15.0),
                   ("other vegetables", 15.0)]


def test_spaced_decimal_point_is_read():
    assert expand_compound("Chilly", "0. 4") == [("Chilly", 0.4)]


@need
def test_sub_entry_name_wrapped_across_pages_takes_its_full_form():
    t = parse_mrl_table(SRC / "fssai_ctr_compendium_2022.pdf")
    eb = t[t["pesticide_raw"].str.startswith("Ethylene bis- dithiocarbamates")]
    assert eb["pesticide_raw"].nunique() == 1
    assert "mancozeb, maneb or zineb" in eb["pesticide_raw"].iloc[0]
    assert "Cherries" in set(eb["food_raw"])
    v = t[(t["pesticide_raw"].str.startswith("Trifloxystrobin")) & (t["mrl_raw"] == "0. 4")]
    assert (v["mrl_mg_kg"] == 0.4).all() and len(v) >= 1
