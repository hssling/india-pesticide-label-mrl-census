import pytest

from lmc import REPO_ROOT
from lmc.mup import parse_mup, split_commodities

SRC = REPO_ROOT / "data_raw" / "sources"
need = pytest.mark.skipif(not (SRC / "mup_insecticide.pdf").exists(), reason="archived sources not present")


@need
def test_single_active_row_with_waiting_period():
    r = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[5])
    row = r[r["product_raw"].str.startswith("Beta-cyfluthrin 02.45") & (r["crop_raw"] == "Cotton")].iloc[0]
    assert row["actives"] == ["Beta-cyfluthrin"]
    assert row["waiting_period_days"] == 20 and row["pdf_page"] == 5 and row["pclass"] == "insecticide"


@need
def test_stored_product_row_keeps_commodity_list():
    r = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[5])
    row = r[r["crop_raw"].str.startswith("Millets, pulses")].iloc[0]
    assert row["waiting_period_raw"] == "05" and row["actives"] == ["Aluminum Phosphide"]  # spelt as printed


@need
def test_combination_product_gives_each_active():
    r = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[54])
    rows = r[r["product_raw"].str.startswith("Acephate 50 % + Bifenthrin")]
    assert len(rows) >= 1 and rows.iloc[0]["actives"] == ["Acephate", "Bifenthrin"]


@need
def test_wrapped_crop_is_one_cell():
    r = parse_mup(SRC / "mup_bio_insecticide.pdf", "bio_insecticide", pages=[2])
    assert "Bengal Gram (Gram or Chickpea)" in set(r["crop_raw"])
    row = r[r["crop_raw"] == "Bengal Gram (Gram or Chickpea)"].iloc[0]
    assert row["waiting_period_days"] == 7


@need
def test_dash_waiting_period_is_missing_not_zero():
    r = parse_mup(SRC / "mup_bio_insecticide.pdf", "bio_insecticide", pages=[3])
    g = r[r["product_raw"].str.contains("galleriae")]
    assert len(g) >= 3
    assert g["waiting_period_days"].isna().all() and set(g["waiting_period_raw"]) == {"-"}


def test_split_commodities():
    out = split_commodities("Millets, pulses, dry fruits, nuts, spices & oilseeds (Air tight cover or godowns)")
    assert out == ["Millets", "pulses", "dry fruits", "nuts", "spices", "oilseeds"]
    assert split_commodities("Cotton") == ["Cotton"]


def test_waiting_period_days():
    from lmc.mup import wp_days
    assert [wp_days(x) for x in ["20", "07-14", "0 7", "07 days", "-", "- -", "", "Seed treatment", "NA"]] == \
        [20, 7, 7, 7, None, None, None, None, None]


@need
def test_crop_wrapped_onto_next_page_is_not_a_product():
    r = parse_mup(SRC / "mup_bio_insecticide.pdf", "bio_insecticide", pages=[3, 4])
    assert not r["product_raw"].str.startswith("(").any()
    assert "Bhindi (Okra)" in set(r["crop_raw"])
    assert r[r["pdf_page"] == 4]["product_raw"].str.contains("galleriae").any()


def test_actives_with_concentration_glued_to_the_name():
    from lmc.mup import actives_of
    assert actives_of("Bitertanol25%WP") == ["Bitertanol"]
    assert actives_of("Carboxin37.5% + Thiram37.5% DS") == ["Carboxin", "Thiram"]
    assert actives_of("Ethoxysulfuron l0% WG") == ["Ethoxysulfuron"]


def test_actives_drop_trailing_concentration_numbers():
    from lmc.mup import actives_of
    assert actives_of("Novaluron 11.5 + Indoxacarb 4.5 SC") == ["Novaluron", "Indoxacarb"]
    assert actives_of("Flonicamid -20% WG") == ["Flonicamid"]
