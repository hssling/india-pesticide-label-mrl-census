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
