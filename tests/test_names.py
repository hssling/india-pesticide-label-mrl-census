import pandas as pd

from lmc import REPO_ROOT
from lmc.names import PEST_KINDS, STRATA, crop_keys, mrl_keys, norm_crop, norm_pesticide, pesticide_kind


def test_pesticide_lookups():
    assert norm_pesticide("Paraquat Dichloride") == "paraquat"
    assert norm_pesticide("Beta-cyfluthrin") == "beta-cyfluthrin"
    assert norm_pesticide("Aluminum Phosphide") == norm_pesticide("Aluminium Phosphide")
    assert norm_pesticide("Thaimethoxam") == norm_pesticide("THIAMETHOXAM") == "thiamethoxam"
    assert set(mrl_keys("Sum of benomyl and carbendazim expressed as carbendazim")) >= {"carbendazim", "benomyl"}
    assert pesticide_kind("2. PUBLIC HEALTH USE") == "not_a_pesticide" and norm_pesticide("2. PUBLIC HEALTH USE") is None
    assert norm_pesticide("no such pesticide") is None


def test_crop_lookups():
    assert norm_crop("Bhindi (Okra)") == ("okra", "field_crop")
    assert norm_crop("Rubber") == ("rubber", "non_food")
    assert norm_crop("Stored whole cereals and seed grains.")[1] == "stored_product"
    assert norm_crop("Rice (Paddy)") == norm_crop("Rice") == ("rice", "field_crop")
    assert len(crop_keys("Millets, pulses, dry fruits, nuts, spices & oilseeds (Air tight cover or godowns)")) >= 5
    assert norm_crop("no such crop") is None


def test_maps_use_the_frozen_vocabularies_and_cover_every_extracted_name():
    p = pd.read_csv(REPO_ROOT / "data" / "pesticide_synonyms.csv", dtype=str, keep_default_na=False)
    c = pd.read_csv(REPO_ROOT / "data" / "crop_map.csv", dtype=str, keep_default_na=False)
    assert set(p["kind"]) <= PEST_KINDS and set(c["stratum"]) <= STRATA
    assert not c["name_raw"].duplicated().any()
    want_p = set(pd.read_csv(REPO_ROOT / "outputs" / "names_pesticides.csv", dtype=str, keep_default_na=False)["name_raw"])
    want_c = set(pd.read_csv(REPO_ROOT / "outputs" / "names_crops.csv", dtype=str, keep_default_na=False)["name_raw"])
    assert want_p <= set(p["name_raw"]) and want_c <= set(c["name_raw"])
    assert (p.loc[p["kind"] == "garbled", "source"].str.contains("page")).all()
