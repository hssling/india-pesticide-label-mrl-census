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
