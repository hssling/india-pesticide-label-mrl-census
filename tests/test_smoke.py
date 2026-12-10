from lmc import CENSUS_DATE, SEED


def test_constants():
    assert SEED == 20261210
    assert CENSUS_DATE == "2026-09-30"


def test_freeze_date_is_fixed():
    from lmc import FREEZE_DATE
    assert FREEZE_DATE == "2026-12-10"
