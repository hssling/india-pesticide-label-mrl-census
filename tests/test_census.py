import pandas as pd

from lmc.census import classify

CL = ["pesticide_key", "crop_key", "stratum", "groups", "pclass"]
ML = ["pesticide_key", "crop_key", "stratum", "processed_covers", "mrl_mg_kg"]


def claims(*rows):
    return pd.DataFrame(rows, columns=CL)


def mrls(*rows):
    return pd.DataFrame(rows, columns=ML)


BANNED = pd.DataFrame([("phorate", "banned")], columns=["pesticide_key", "category"])


def one(out, p, c):
    return out[(out["pesticide_key"] == p) & (out["crop_key"] == c)].iloc[0]


def test_crop_mrl_and_group_mrl_and_no_mrl():
    cl = claims(("x", "brinjal", "field_crop", "group:vegetables", "insecticide"),
                ("y", "mango", "field_crop", "group:fruits", "fungicide"),
                ("z", "okra", "field_crop", "group:vegetables", "insecticide"))
    ml = mrls(("x", "brinjal", "field_crop", "", 0.1), ("y", "group:fruits", "broad_group", "", 2.0))
    out = classify(cl, ml, {"x", "y", "z"}, BANNED)
    assert tuple(one(out, "x", "brinjal")[["category", "mrl_basis"]]) == ("registered_with_mrl", "crop")
    assert tuple(one(out, "y", "mango")[["category", "mrl_basis"]]) == ("registered_with_mrl", "group")
    assert one(out, "z", "okra")["category"] == "registered_no_mrl"
    strict = classify(cl, ml, {"x", "y", "z"}, BANNED, group_counts=False)
    assert one(strict, "y", "mango")["category"] == "registered_no_mrl"


def test_processed_mrl_covers_only_when_flagged():
    cl = claims(("x", "cottonseed", "field_crop", "", "insecticide"), ("x", "chilli", "field_crop", "", "insecticide"))
    ml = mrls(("x", "cottonseed", "processed_food", "yes", 0.1), ("x", "chilli", "processed_food", "no", 2.0))
    out = classify(cl, ml, {"x"}, BANNED)
    assert one(out, "x", "cottonseed")["category"] == "registered_with_mrl"
    assert one(out, "x", "chilli")["category"] == "registered_no_mrl"


def test_biologicals_never_count_as_registered_without_mrl():
    out = classify(claims(("bt", "cabbage", "field_crop", "", "bio_insecticide")), mrls(), {"bt"}, BANNED)
    r = one(out, "bt", "cabbage")
    assert r["category"] == "" and r["stratum"] == "field_crop"


def test_mrl_side_strata_and_banned():
    ml = mrls(("x", "milk", "animal_food", "", 0.05), ("phorate", "maize", "field_crop", "", 0.05),
              ("w", "group:fruits", "broad_group", "", 1.0))
    out = classify(claims(), ml, set(), BANNED)
    assert one(out, "x", "milk")["category"] == "" and one(out, "x", "milk")["stratum"] == "animal_food"
    r = one(out, "phorate", "maize")
    assert (r["category"], r["banned_category"]) == ("mrl_not_registered", "banned")
    assert not bool(r["registered_pesticide"])
    assert one(out, "w", "group:fruits")["category"] == ""


def test_non_food_claims_are_kept_but_not_categorised():
    out = classify(claims(("x", "rubber", "non_food", "", "fungicide")), mrls(), {"x"}, BANNED)
    assert one(out, "x", "rubber")["category"] == ""


def test_one_row_per_pair_even_with_duplicate_claims():
    cl = claims(("x", "rice", "field_crop", "", "insecticide"), ("x", "rice", "field_crop", "", "insecticide"))
    out = classify(cl, mrls(("x", "rice", "field_crop", "", 1.0)), {"x"}, BANNED)
    assert len(out[(out["pesticide_key"] == "x") & (out["crop_key"] == "rice")]) == 1


def test_prepare_claims_explodes_actives_and_crops_with_the_maps():
    from lmc.census import prepare_claims
    raw = pd.DataFrame([{"row_id": "r1", "pclass": "insecticide", "actives": "Acephate + Bifenthrin",
                         "crop_raw": "Bhindi (Okra)", "section": ""},
                        {"row_id": "r2", "pclass": "insecticide", "actives": "German Cockroaches",
                         "crop_raw": "Bhindi (Okra)", "section": ""}])
    out = prepare_claims(raw)
    assert set(out["pesticide_key"]) == {"acephate", "bifenthrin"}
    assert set(out["crop_key"]) == {"okra"} and set(out["stratum"]) == {"field_crop"}
    assert "vegetables" in out.iloc[0]["groups"]


def test_prepare_mrls_expands_residue_definitions():
    from lmc.census import prepare_mrls
    raw = pd.DataFrame([{"pesticide_raw": "Sum of benomyl and carbendazim expressed as carbendazim",
                         "food_raw": "Brinjal", "mrl_mg_kg": 0.5}])
    out = prepare_mrls(raw)
    assert set(out["pesticide_key"]) == {"carbendazim", "benomyl"} and set(out["crop_key"]) == {"brinjal"}


def test_pair_class_lists_every_class_and_field_crop_wins():
    cl = claims(("x", "rice", "stored_product", "", "insecticide"), ("x", "rice", "field_crop", "", "fungicide"))
    r = one(classify(cl, mrls(), {"x"}, BANNED), "x", "rice")
    assert r["pclass"] == "fungicide;insecticide" and r["stratum"] == "field_crop"


def test_biological_active_in_a_chemical_list_is_never_registered_no_mrl():
    cl = claims(("gossyplure", "cottonseed", "field_crop", "", "insecticide")).assign(biological=True)
    assert one(classify(cl, mrls(), {"gossyplure"}, BANNED), "gossyplure", "cottonseed")["category"] == ""


def test_mrl_only_pair_takes_its_food_stratum_whatever_the_row_order():
    ml = mrls(("d", "wheat", "processed_food", "no", 0.5), ("d", "wheat", "field_crop", "", 1.0))
    assert one(classify(claims(), ml, set(), BANNED), "d", "wheat")["category"] == "mrl_not_registered"


def test_non_numeric_mrl_does_not_count_unless_asked():
    cl = claims(("cu", "grape", "field_crop", "", "fungicide"))
    ml = mrls(("cu", "grape", "field_crop", "", float("nan")))
    assert one(classify(cl, ml, {"cu"}, BANNED), "cu", "grape")["category"] == "registered_no_mrl"
    assert one(classify(cl, ml, {"cu"}, BANNED, count_nonnumeric=True), "cu", "grape")["category"] == "registered_with_mrl"


def test_group_keyed_claims_and_members():
    members = {"group:citrus": {"acid lime", "mandarin"}}
    cl = claims(("m", "group:citrus", "field_crop", "", "fungicide"), ("i", "group:citrus", "field_crop", "", "insecticide"),
                ("g", "group:food grains", "stored_product", "", "insecticide"))
    ml = mrls(("m", "acid lime", "field_crop", "", 1.0), ("g", "group:food grains", "broad_group", "", 0.5))
    out = classify(cl, ml, {"m", "i", "g"}, BANNED, members=members)
    assert tuple(one(out, "m", "group:citrus")[["category", "mrl_basis"]]) == ("registered_with_mrl", "member")
    assert tuple(one(out, "m", "acid lime")[["category", "mrl_basis"]]) == ("registered_with_mrl", "group_claim")
    assert one(out, "i", "group:citrus")["category"] == "registered_no_mrl"
    strict = classify(cl, ml, {"m", "i", "g"}, BANNED, group_counts=False, members=members)
    assert tuple(one(strict, "g", "group:food grains")[["category", "mrl_basis"]]) == ("registered_with_mrl", "crop")


def test_banned_category_takes_the_strictest_listing():
    ban = pd.DataFrame([("phorate", "banned"), ("phorate", "banned_formulation"), ("captafol", "restricted"),
                        ("captafol", "banned_formulation")], columns=["pesticide_key", "category"])
    out = classify(claims(), mrls(("phorate", "maize", "field_crop", "", 0.05), ("captafol", "maize", "field_crop", "", 0.1)),
                   set(), ban)
    assert one(out, "phorate", "maize")["banned_category"] == "banned"
    assert one(out, "captafol", "maize")["banned_category"] == "banned_formulation"


def test_prepare_claims_takes_groups_per_crop_and_flags_biologicals():
    from lmc.census import prepare_claims
    raw = pd.DataFrame([{"row_id": "r1", "pclass": "fungicide", "actives": "Thiram", "crop_raw": "Rice (Paddy) &cotton", "section": ""},
                        {"row_id": "r2", "pclass": "insecticide", "actives": "Gossyplure", "crop_raw": "Cotton", "section": ""}])
    out = prepare_claims(raw)
    cot = out[(out["pesticide_key"] == "thiram") & (out["crop_key"] == "cottonseed")].iloc[0]
    assert "food grains" not in cot["groups"]
    assert bool(out[out["pesticide_key"] == "gossyplure"].iloc[0]["biological"])
