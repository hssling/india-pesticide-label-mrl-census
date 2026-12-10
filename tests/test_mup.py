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


@need
def test_heading_in_second_cell_starts_a_new_product():
    r = parse_mup(SRC / "mup_fungicide.pdf", "fungicide", pages=[83])
    assert not r["pest_raw"].str.contains("Metiram").any()
    tom = r[r["crop_raw"] == "Tomato"].iloc[0]
    assert tom["product_raw"].startswith("Pyraclostrobin 10% + Metiram")


@need
def test_use_rows_mentioning_waiting_period_or_dosage_are_not_headers():
    r = parse_mup(SRC / "mup_fungicide.pdf", "fungicide", pages=[83])
    sed = r[r["product_raw"].str.startswith("Sedaxane")]
    assert set(sed["crop_raw"]) == {"Rice", "Direct seeded rice"}
    c = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[19])
    cy = c[c["product_raw"].str.startswith("CYANTRANILIPROLE")]
    assert "Chilli" in set(cy["crop_raw"]) and (cy["crop_raw"] != "").all()


@need
def test_sub_header_rows_and_wrapped_value_lines_are_not_claims():
    r = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[48])
    s = r[r["product_raw"].str.startswith("Sulfoxaflor")]
    assert (s["crop_raw"] != "").all() and s[s["crop_raw"] == "Rice"].iloc[0]["waiting_period_days"] == 14
    f = parse_mup(SRC / "mup_fungicide.pdf", "fungicide", pages=[83])
    assert (f["crop_raw"] != "").all()


@need
def test_heading_with_a_note_cell_is_still_a_heading():
    r = parse_mup(SRC / "mup_pgr.pdf", "pgr", pages=[4])
    assert not r["crop_raw"].str.contains("%").any()
    assert "Mango" in set(r[r["product_raw"].str.startswith("Ethephon 39")]["crop_raw"])


@need
def test_pest_is_read_from_the_pest_column():
    r = parse_mup(SRC / "mup_fungicide.pdf", "fungicide", pages=[83])
    assert r[r["crop_raw"] == "Rice"].iloc[0]["pest_raw"] != ""


@need
def test_crop_text_with_percent_is_not_a_product_heading():
    for f, cls, pg, bad in [("mup_herbicide", "herbicide", 33, "Potato (Post-emergence"), ("mup_pgr", "pgr", 4, "15% berries"),
                            ("mup_bio_insecticide", "bio_insecticide", 11, "WP @"),
                            ("mup_bio_fungicide", "bio_fungicide", 2, "1. Major uses")]:
        r = parse_mup(SRC / f"{f}.pdf", cls, pages=[pg])
        assert not r["product_raw"].str.startswith(bad).any(), (f, pg)


@need
def test_other_column_header_rows_are_not_claims():
    r = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[4, 90, 91])
    assert not r["crop_raw"].str.match(r"(?i)^(name of|common name|location|place of application|purpose)").any()


@need
def test_bracketed_product_heading_is_not_a_wrapped_crop():
    r = parse_mup(SRC / "mup_fungicide.pdf", "fungicide", pages=[27])
    assert "Chilli" in set(r[r["product_raw"].str.startswith("Pyriofenone")]["crop_raw"])
    apple = r[r["crop_raw"] == "Apple"].iloc[0]
    assert "Streptomycin" in apple["product_raw"] and "streptomycin" in " ".join(apple["actives"]).lower()


@need
def test_no_claim_without_a_crop():
    r = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=[23, 97, 98, 101])
    assert (r["crop_raw"] != "").all()


@need
def test_waiting_period_column_is_found_on_each_page():
    # parse a run of pages, as the full extraction does: a header seen on an earlier page must not fix the column
    run = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=list(range(2, 25)))
    r = run[run["pdf_page"] == 11]
    cs = r[r["product_raw"].str.startswith("Carbosulfan 25% EC")].drop_duplicates("crop_raw").set_index("crop_raw")["waiting_period_raw"]
    assert (cs["Chilli"], cs["Cotton"], cs["Cumin"]) == ("08", "70", "17")
    r = run[run["pdf_page"] == 24]
    dm = r[r["product_raw"].str.startswith("Dimethoate 30 % EC")].drop_duplicates("crop_raw").set_index("crop_raw")["waiting_period_raw"]
    assert dm["Cotton"] == "24" and dm["Brinjal"] == "-"


@need
def test_waiting_period_header_comes_only_from_header_rows():
    run = parse_mup(SRC / "mup_insecticide.pdf", "insecticide", pages=list(range(36, 41)))
    r = run[run["pdf_page"] == 40]
    mal = r[r["product_raw"].str.startswith("Malathion 50")].drop_duplicates("crop_raw").set_index("crop_raw")
    assert not mal["waiting_period_raw"].str.contains("500").any()
    mf = r[r["product_raw"].str.startswith("Metaflumizone")].drop_duplicates("crop_raw").set_index("crop_raw")
    assert mf.loc["Cabbage", "waiting_period_raw"] == "03"


@need
def test_notes_column_is_not_taken_as_waiting_period():
    r = parse_mup(SRC / "mup_pgr.pdf", "pgr", pages=[4])
    assert not r["waiting_period_raw"].str.contains("lit|water|ml", case=False).any()
    assert not (r["crop_raw"] == "").any()


def test_waiting_period_joins_only_a_split_leading_digit():
    from lmc.mup import wp_days
    assert [wp_days(x) for x in ["0 7", "77 77", "10 9", "78 78"]] == [7, 77, 10, 78]
