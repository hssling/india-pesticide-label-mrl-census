import pandas as pd

from lmc.codex import codex_match, parse_detail

GAP = pd.DataFrame({"pesticide_key": ["a", "a", "b", "c"], "crop_key": ["cucumber", "brinjal", "okra", "okra"]})
CXL = pd.DataFrame({"codex_name": ["A", "A", "A", "C"],
                    "commodity": ["Fruiting vegetables, cucurbits (group)", "Eggplants", "Fruiting vegetables, other than cucurbits (group)", "Rice"],
                    "mrl": ["0.2", "0.5", "0.3", "1"], "notes": ["Except cucumber.", "", "", ""]})
PMAP = pd.DataFrame({"pesticide_key": ["a", "c"], "codex_name": ["A", "C"]})
CMAP = pd.DataFrame({"crop_key": ["cucumber", "brinjal", "brinjal", "okra"],
                     "codex_commodity": ["Fruiting vegetables, cucurbits (group)", "Eggplants",
                                         "Fruiting vegetables, other than cucurbits (group)",
                                         "Fruiting vegetables, other than cucurbits (group)"],
                     "level": ["group", "commodity", "group", "group"], "except_word": ["cucumber", "eggplant", "eggplant", "okra"]})


def _m():
    return codex_match(GAP, CXL, CMAP, PMAP).set_index(["pesticide_key", "crop_key"])


def test_unmapped_pesticide_is_not_looked_up():
    assert _m().loc[("b", "okra"), "cxl_level"] == "not_looked_up"


def test_commodity_beats_group():
    r = _m().loc[("a", "brinjal")]
    assert (r.cxl_level, r.cxl_mrl) == ("commodity", "0.5")


def test_except_note_excludes_member():
    assert _m().loc[("a", "cucumber"), "cxl_level"] == "none"


def test_pesticide_in_codex_without_cxl_for_crop_is_none():
    assert _m().loc[("c", "okra"), "cxl_level"] == "none"


def test_parse_detail_reads_rows():
    html = ('<tbody><tr><td><a></a></td><td data-label="Commodities"> Eggplants </td><td>0.5 mg/Kg</td><td>2016</td>'
            '<td>(*)</td><td>Po</td></tr></tbody>')
    assert parse_detail(html) == [{"commodity": "Eggplants", "mrl": "0.5", "year": "2016", "symbols": "(*)", "notes": "Po"}]


def _except_case(note, crop, word, commodity="Dry beans (subgroup)"):
    gap = pd.DataFrame({"pesticide_key": ["fluopyram"], "crop_key": [crop]})
    cxl = pd.DataFrame({"codex_name": ["Fluopyram (243)"], "commodity": [commodity], "mrl": ["0.15"], "year": ["2016"],
                        "symbols": [""], "notes": [note]})
    cmap = pd.DataFrame({"crop_key": [crop], "codex_commodity": [commodity], "level": ["subgroup"], "except_word": [word],
                         "note": [""]})
    pmap = pd.DataFrame({"pesticide_key": ["fluopyram"], "codex_name": ["Fluopyram (243)"]})
    return codex_match(gap, cxl, cmap, pmap).iloc[0]["cxl_level"]


def test_except_soya_bean_does_not_exclude_kidney_bean():
    assert _except_case("Except soya bean (dry).", "kidney bean", "bean") == "subgroup"


def test_except_list_excludes_a_named_crop():
    assert _except_case("Except chili pepper, fungi, and sweet corn.", "chilli", "chili") == "none"
    assert _except_case("Except maize and rice.", "rice", "rice") == "none"
    assert _except_case("Except pistachio nut.", "group:nuts", "nut", "Tree nuts (group)") == "subgroup"


def test_crop_without_codex_mapping_is_not_looked_up():
    assert _except_case("", "betel leaf", "betel", "Unmapped commodity") in ("subgroup",)   # mapped: found
    gap = pd.DataFrame({"pesticide_key": ["fluopyram"], "crop_key": ["betel leaf"]})
    cxl = pd.DataFrame({"codex_name": ["Fluopyram (243)"], "commodity": ["Dry beans (subgroup)"], "mrl": ["0.15"],
                        "year": [""], "symbols": [""], "notes": [""]})
    cmap = pd.DataFrame({"crop_key": ["rice"], "codex_commodity": ["Rice"], "level": ["commodity"], "except_word": ["rice"],
                         "note": [""]})
    pmap = pd.DataFrame({"pesticide_key": ["fluopyram"], "codex_name": ["Fluopyram (243)"]})
    assert codex_match(gap, cxl, cmap, pmap).iloc[0]["cxl_level"] == "not_looked_up"


def test_chilli_is_not_matched_to_a_dried_chilli_limit():
    """The registered use is on the chilli crop; a dried-pepper limit is set for a processed food and is far higher."""
    from lmc import REPO_ROOT
    q4 = pd.read_csv(REPO_ROOT / "outputs" / "q4_codex.csv", dtype=str, keep_default_na=False)
    chilli = q4[q4["crop_key"] == "chilli"]
    assert len(chilli) and not chilli["cxl_commodity"].str.contains("dried", case=False).any()
    cmap = pd.read_csv(REPO_ROOT / "data" / "codex_crop_map.csv", dtype=str, keep_default_na=False)
    assert not cmap[cmap["crop_key"] == "chilli"]["codex_commodity"].str.contains("dried", case=False).any()
