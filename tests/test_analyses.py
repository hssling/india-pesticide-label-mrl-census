import pandas as pd
import pytest

from lmc.analyses import run_census, summarise

COLS = ["pesticide_key", "crop_key", "category", "mrl_basis", "stratum", "pclass", "banned_category",
        "registered_pesticide", "mrl_mg_kg"]


def _pairs(rows):
    return pd.DataFrame([dict(zip(COLS, r)) for r in rows])


def test_nonfood_never_in_denominator():
    p = _pairs([("a", "rice", "registered_no_mrl", "none", "field_crop", "insecticide", "", True, None),
                ("a", "okra", "registered_with_mrl", "crop", "field_crop", "insecticide", "", True, 1),
                ("a", "lawn", "", "", "non_food", "insecticide", "", True, None),
                ("b", "milk", "", "", "animal_food", "", "", False, 0.1)])
    o = summarise(p).query("level == 'overall'").iloc[0]
    assert (o.registered_food, o.no_mrl, o.pct_no_mrl) == (2, 1, 50.0)


def test_biological_counted_apart():
    p = _pairs([("bt", "rice", "", "none", "field_crop", "bio_insecticide", "", True, None),
                ("a", "rice", "registered_no_mrl", "none", "field_crop", "insecticide", "", True, None)])
    o = summarise(p).query("level == 'overall'").iloc[0]
    assert (o.registered_food, o.biological) == (1, 1)


@pytest.fixture(scope="module")
def primary():
    return run_census("primary")


def test_s1_drops_group_basis(primary):
    s1 = run_census("S1_crop_specific").set_index(["pesticide_key", "crop_key"])
    g = primary[primary.mrl_basis == "group"].set_index(["pesticide_key", "crop_key"]).index
    assert len(g) and (s1.loc[g, "category"] == "registered_no_mrl").all()


def test_s5_excludes_stored():
    s5 = run_census("S5_no_stored")
    assert not (s5.stratum == "stored_product").any()


def test_biological_never_no_mrl(primary):
    bio = primary[primary.pclass.str.contains("bio_") & ~primary.pclass.str.contains("insecticide;|fungicide;|herbicide|pgr")]
    assert not (bio.category == "registered_no_mrl").any()


def test_s3_adds_tea_mrls(primary):
    s3 = run_census("S3_directions")
    tea = s3[(s3.crop_key == "tea") & s3.pesticide_key.isin(
        ["emamectin benzoate", "fenpyroximate", "hexaconazole", "propiconazole", "quinalphos"]) & (s3.pclass != "")]
    assert len(tea) and (tea.category == "registered_with_mrl").all()


def test_q5_dash_is_missing_days_and_text():
    from lmc.analyses import wp_form
    assert wp_form("-", "") == "missing" and wp_form("", "") == "missing" and wp_form("- -", "") == "missing"
    assert wp_form("21", "21") == "days" and wp_form("Seed dresser", "") == "text"


def test_q6_unmapped_crop_reported():
    from lmc.analyses import q6_compare
    cse = pd.DataFrame({"table": ["3", "3"], "pesticide": ["Phorate", "Phorate"], "column": ["registered_no_mrl"] * 2,
                        "n_printed": ["2", "2"], "crop_raw": ["Okra", "Zzcrop"], "page": ["9", "9"], "quote": ["", ""]})
    pairs = _pairs([("phorate", "okra", "registered_with_mrl", "crop", "field_crop", "insecticide", "", True, 1)])
    alias = pd.DataFrame({"name_raw": [], "crop_key": []})
    out = q6_compare(cse, pairs, alias).set_index("crop_raw")
    assert out.loc["Okra", "status_now"] == "now_mrl" and out.loc["Zzcrop", "status_now"] == "unmapped"


def test_q7_spice_without_codex_gets_0_1():
    from lmc.analyses import q7_defaults
    pairs = _pairs([("a", "cumin", "registered_no_mrl", "none", "field_crop", "insecticide", "", True, None),
                    ("a", "rice", "registered_with_mrl", "crop", "field_crop", "insecticide", "", True, 1),
                    ("b", "cumin", "registered_no_mrl", "none", "field_crop", "insecticide", "", True, None),
                    ("c", "okra", "registered_no_mrl", "none", "field_crop", "insecticide", "", True, None)])
    q4 = pd.DataFrame({"pesticide_key": ["a"], "crop_key": ["cumin"], "cxl_level": ["none"], "cxl_mrl": [""]})
    out = q7_defaults(pairs, q4).set_index(["pesticide_key", "crop_key"])
    assert out.loc[("a", "cumin"), "applicable_limit"] == "0.1"
    assert out.loc[("b", "cumin"), "rule"] == "spice_order_not_applicable_no_fssai_mrl"
    assert out.loc[("c", "okra"), "applicable_limit"] == "0.01"


def test_table1_totals_match_census(primary):
    from lmc.analyses import summarise, table1
    s1 = run_census("S1_crop_specific")
    q4 = pd.DataFrame({"pesticide_key": [], "crop_key": [], "cxl_level": []})
    t = table1(primary, s1, q4).set_index("row")
    o = summarise(primary).query("level == 'overall'").iloc[0]
    assert t.loc["All registered food uses", "registered"] == o.registered_food
    assert t.loc["All registered food uses", "no_mrl"] == o.no_mrl
    assert t.loc[["Field crops", "Stored products"], "registered"].sum() == o.registered_food


def test_q6_non_food_crop_is_not_reported_as_deregistered():
    from lmc.analyses import q6_compare
    cse = pd.DataFrame([{"pesticide": "Mancozeb", "column": "registered_no_mrl", "crop_raw": "Tobacco"},
                        {"pesticide": "Unknownicide", "column": "registered_no_mrl", "crop_raw": "Rice"}])
    cse = pd.concat([cse, pd.DataFrame([{"pesticide": "Quinalphos", "column": "registered_no_mrl", "crop_raw": "Mustard"}])])
    pairs = pd.DataFrame([{"pesticide_key": "mancozeb", "crop_key": "tobacco", "category": "", "stratum": "non_food"},
                          {"pesticide_key": "quinalphos", "crop_key": "mustard", "category": "registered_no_mrl",
                           "stratum": "field_crop"},
                          {"pesticide_key": "dimethoate", "crop_key": "mustard", "category": "", "stratum": "processed_food"}])
    alias = pd.DataFrame(columns=["name_raw", "crop_key"])
    st = q6_compare(cse, pairs, alias).status_now.tolist()
    assert st == ["non_food", "unmapped", "still_no_mrl"]          # a crop with an oil row is still a food crop


def test_q5_merged_cell_reading_fills_blank_rows_only_from_same_product_crop_page():
    from lmc.analyses import q5_waiting
    base = {"pclass": "insecticide", "pdf_page": "20", "actives": "Chlorpyrifos", "crop_raw": "Maize"}
    claims = pd.DataFrame([{**base, "waiting_period_raw": "21", "waiting_period_days": "21"},
                           {**base, "waiting_period_raw": "", "waiting_period_days": ""},           # merged cell
                           {**base, "crop_raw": "Rice", "waiting_period_raw": "", "waiting_period_days": ""},
                           {**base, "crop_raw": "Wheat", "waiting_period_raw": "-", "waiting_period_days": ""}])
    plain = q5_waiting(claims).set_index("pclass").loc["all"]
    merged = q5_waiting(claims, fill_merged=True).set_index("pclass").loc["all"]
    assert (plain["days"], plain["missing"]) == (1, 3)
    assert (merged["days"], merged["missing"]) == (2, 2)      # only the Maize blank takes the printed 21


def test_shared_residue_definition_is_not_an_own_mrl():
    from lmc.analyses import shared_definition_only
    mrl = pd.DataFrame({"pesticide_raw": ["Sum of benomyl and carbendazim expressed as carbendazim", "Carbaryl",
                                          "Acephate (expressed as mixture of Methamidophos and acephate)."],
                        "mrl_mg_kg": ["0.5", "1", "2"]})
    assert shared_definition_only(mrl, registered={"carbendazim", "acephate"}) == {"benomyl", "methamidophos"}
    own = pd.concat([mrl, pd.DataFrame({"pesticide_raw": ["Benomyl"], "mrl_mg_kg": ["0.01"]})])     # an entry of its own
    assert shared_definition_only(own, registered={"carbendazim", "acephate"}) == {"methamidophos"}
