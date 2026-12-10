import hashlib

from lmc import REPO_ROOT

PLAN = REPO_ROOT / "docs" / "ANALYSIS_PLAN.md"
FROZEN = ["src/lmc/census.py", "src/lmc/mup.py", "src/lmc/mrl.py", "src/lmc/lists.py", "src/lmc/names.py",
          "data/pesticide_synonyms.csv", "data/crop_map.csv", "data/mrl_amendments.csv", "data/directions_mrl.csv"]


def sha_lf(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_plan_names_every_question():
    text = PLAN.read_text(encoding="utf-8")
    for token in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "2026-09-30", "20261210", "claude-opus-5-5",
                  "registered_no_mrl", "S1_crop_specific"]:
        assert token in text, token
    assert "PENDING" not in text


def test_plan_hashes_every_frozen_file():
    text = PLAN.read_text(encoding="utf-8")
    for rel in FROZEN:
        assert sha_lf(REPO_ROOT / rel) in text, rel
