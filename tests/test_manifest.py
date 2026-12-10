import pandas as pd

from lmc.reliability import build_manifest

STEM = {"insecticide": "mup_insecticide", "fungicide": "mup_fungicide"}


def test_manifest_covers_every_page_once():
    claims = pd.DataFrame({"pclass": ["insecticide", "insecticide", "fungicide"], "pdf_page": ["11", "12", "3"]})
    mrl = pd.DataFrame({"pdf_page": [19, 20, 20]})
    pilot = pd.DataFrame({"source_id": ["mup_insecticide"], "pdf_page": ["11"], "layout": ["uses"]})
    man = build_manifest(claims, mrl, "fssai_x", pilot, STEM)
    got = set(zip(man.source_id, man.pdf_page.astype(int)))
    assert got == {("mup_insecticide", 12), ("mup_fungicide", 3), ("fssai_x", 19), ("fssai_x", 20)}
    assert not man.duplicated(["source_id", "pdf_page"]).any()
    assert list(man.columns) == ["row", "source_id", "pdf_page", "layout", "image"]
    assert man.loc[man.source_id == "fssai_x", "layout"].eq("mrl").all()
    assert man.image.iloc[0].startswith("data_local/second_read/pages/")
