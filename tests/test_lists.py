import pytest

from lmc import REPO_ROOT
from lmc.lists import parse_banned, parse_registered

SRC = REPO_ROOT / "data_raw" / "sources"
need = pytest.mark.skipif(not (SRC / "cib_registered_list.pdf").exists(), reason="archived sources not present")


@need
def test_registered_list_has_371_names_as_numbered():
    # the list is numbered 1-372 but skips 277 (checked 10 Dec 2026): 371 pesticides
    r = parse_registered(SRC / "cib_registered_list.pdf")
    assert len(r) == 371
    assert list(r["sl_no"]) == [n for n in range(1, 373) if n != 277]
    assert r.loc[r["sl_no"] == 8, "name_raw"].item() == "Acephate"
    assert r.loc[r["sl_no"] == 372, "name_raw"].item() == "Zoxamide"
    assert r["pdf_page"].min() == 1 and r["pdf_page"].max() == 10


@need
def test_banned_list_categories_and_order_references():
    b = parse_banned(SRC / "cib_banned_list.pdf")
    row = b[(b["name_raw"] == "Alachlor")].iloc[0]
    assert (row["category"], row["order_ref"]) == ("banned", "S.O. 3951 (E), dated 08.08.2018")
    pq = b[b["name_raw"] == "Paraquat Dichloride"].iloc[0]
    assert pq["category"] == "banned" and "22.09.2026" in pq["order_ref"]
    assert set(b[b["name_raw"] == "Phorate"]["category"]) == {"banned", "banned_formulation"}
    assert "Warfarin" in set(b[b["category"] == "withdrawn"]["name_raw"])
    assert "Lead Arsenate" in set(b[b["category"] == "refused"]["name_raw"])
    assert "Aluminium Phosphide" in set(b[b["category"] == "restricted"]["name_raw"])
    assert (b.groupby("category").size()[["banned", "banned_formulation", "withdrawn", "refused"]].tolist()
            == [50, 5, 8, 18])
