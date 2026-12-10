"""Publish one decision per third-read row (DEV-2 scope: the 76 disagreeing use-row keys on food crops of the chemical
classes, or unmapped) as data/third_read_decisions.csv.

Inputs: data_local/third_read_food.csv (the 76 keys, from src/08_reliability.py; local because it is derived from the
image transcriptions), data/corrections.csv, data/third_read_verdicts.csv (page-image verdicts for continuation rows).
Rules, in order: continuation rows judged on the page image are 'script_confirmed' or 'wrapped_fragment_dropped';
a key whose script row is corrected, or whose image row is the corrected or added row (re-credited
heading, dropped heading row, added Ethephon row), is 'corrected'; a value difference where both reads show no waiting
period, or the same value printed twice, is 'agree_both_missing' / 'agree_value'; two text statements of the same
waiting-period form are 'agree_text_form'; a crop cell naming a public-health or household site is 'non_food_site'; the same use read
under a different crop-cell key (pest names in the crop column; 'Ground nut' vs 'Ground nut (Seed Treatment)') is
'same_use_other_key'.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402

rd = lambda p: pd.read_csv(REPO_ROOT / p, dtype=str, keep_default_na=False)  # noqa: E731
t = rd("data_local/third_read_food.csv")
corr = rd("data/corrections.csv")
ver = rd("data/third_read_verdicts.csv").set_index("row_id")
corrected = set(corr.row_id)
SITES = re.compile(r"water|pond|drain|cesspit|polyester|wall|cooler|manure|sewage|park|garden|hospital|house|"
                   r"porous|surface", re.I)
MISSING = {"", "-", "- -", "NA"}


def decide(r):
    rid, k, s, i = r["row_id"], r["kind"], r["script"].strip(), r["image_read"].strip()
    if rid in ver.index:
        v = ver.loc[rid]
        if v.verdict == "real_row":
            return "script_confirmed", "page image: separate use row; " + v.note
        return "wrapped_fragment_dropped", "page image: " + v.note + "; dropped in data/corrections.csv"
    if rid and rid in corrected:
        return "corrected", "data/corrections.csv row(s) for " + rid
    if k == "missing_in_script" and (r["source_id"], r["pdf_page"]) in {("mup_fungicide", "91"), ("mup_insecticide", "58"),
                                                                       ("mup_pgr", "4")}:
        return "corrected", "image row matches a corrected or added row on this page (data/corrections.csv)"
    if k == "value_differs" and s in MISSING and i in MISSING:
        return "agree_both_missing", "both reads show no waiting period"
    if k == "value_differs" and re.fullmatch(r"(\S+) \1", s) and i == s.split()[0]:
        return "agree_value", "same value; the script read it printed twice"
    if k == "value_differs" and not re.search(r"\d", s + i):
        return "agree_text_form", "both reads give a text statement (the image read is longer)"
    if SITES.search(r["crop_raw"]):
        return "non_food_site", "crop cell names a public-health or household site, not a food crop"
    if r["pdf_page"] in ("83", "97") and r["source_id"] == "mup_insecticide":
        return "same_use_other_key", "same use; the reads keyed the crop cell differently (pest names or a bracketed note)"
    raise SystemExit(f"no rule decides {r['source_id']} p{r['pdf_page']} {r['crop_raw']} {k}")


out = t.copy()
out[["decision", "basis"]] = out.apply(lambda r: pd.Series(decide(r)), axis=1)
cols = ["source_id", "pdf_page", "product_raw", "crop_raw", "kind", "row_id", "script", "image_read", "decision", "basis"]
out[cols].to_csv(REPO_ROOT / "data" / "third_read_decisions.csv", index=False)
print(out.decision.value_counts().to_string())
