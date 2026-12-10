"""FSSAI pesticide maximum residue limits: the regulation 2.3.1 table of the Contaminants, Toxins and Residues
Regulations 2011 (base compendium), later gazette amendments, and the table as at a date.

The base table runs from the header row 'Name of the Insecticide' to regulation 2.3.2 (antibiotics). Rows: a serial
number opens a pesticide; a row with only the name cell filled continues the name; a food cell without an MRL
continues the food; an MRL cell without a food continues the previous MRL cell (compound cells split over rows).
Compound cells ('Maize-0.05, Wheat-2 and Rice-0.1and other food grains- 0.01') become one row per food, keeping the
printed group ('Food grains') in food_group_raw and the cell verbatim in mrl_raw.
"""
from __future__ import annotations

import re
from pathlib import Path

import fitz
import pandas as pd

from lmc.mup import _page_rows

SERIAL = re.compile(r"^(\d+)\.?\s*(.*)$")
SUB = re.compile(r"^\(([a-z])\)\s*(.+)$")
PAIR = re.compile(r"([A-Za-z][A-Za-z ,()&]*?)\s*-?\s*(\d+(?:\.\d+)?)")  # hyphen optional: "other food grains 1.5"
NUMBER = re.compile(r"\s*(\d+(?:\.\d+)?)")


def expand_compound(food: str, raw: str) -> list[tuple[str, float | None]]:
    """One (food, mg/kg) per food named in an MRL cell; a plain cell gives [(food, value)]."""
    raw = re.sub(r"(\d)\s*\.\s*(\d)", r"\1.\2", raw)          # '0. 4' is 0.4
    text = re.sub(r"(\d)\s*and\b", r"\1 and", raw)
    pairs = PAIR.findall(text)
    if pairs:
        out = []
        for names, val in pairs:
            names = re.sub(r"^(?:and|,)\s+", "", names.strip(" ,")).strip()
            for name in names.split("&"):                       # 'other fruits & other vegetables 15'
                out.append((name.strip(" ,"), float(val)))
        return out
    m = NUMBER.match(raw)
    return [(food, float(m.group(1)) if m else None)]


def _table_pages(pdf: Path) -> tuple[int, int]:
    doc = fitz.open(pdf)
    start = next(i + 1 for i, p in enumerate(doc) if "Name of the Insecticide" in p.get_text())
    end = next(i + 1 for i, p in enumerate(doc) if i + 1 >= start and "2.3.2" in p.get_text())
    return start, end


def parse_mrl_table(pdf: Path) -> pd.DataFrame:
    start, end = _table_pages(pdf)
    raw_rows, name, parent, food_pending, started = [], "", "", "", False
    for pg in range(start, end + 1):
        for cells in _page_rows(pdf, pg):
            if len(cells) != 4:
                continue
            c = [x[0] for x in cells]
            if "Name of the Insecticide" in c[1]:
                started = True
                continue
            if not started or c[0] == "(1)":
                continue
            m = SERIAL.match(c[0])
            sub = SUB.match(c[1]) if not c[0] else None
            if m and c[0]:
                name, food_pending = (c[1] or m.group(2)).strip(), ""
                parent = name
            elif sub:                                       # '(a) Alpha Cypermethrin': a sub-entry of the serial entry
                name, food_pending = sub.group(2).strip(), ""
            elif c[1] and not c[0]:
                if name == parent:
                    parent = f"{parent} {c[1]}".strip()
                name = f"{name} {c[1]}".strip()
            if not name:
                continue
            if c[2] and not c[3]:
                food_pending = f"{food_pending} {c[2]}".strip()
            elif c[3] and not c[2] and raw_rows and raw_rows[-1]["pesticide_raw"] == name:
                raw_rows[-1]["mrl_raw"] = f"{raw_rows[-1]['mrl_raw']} {c[3]}".strip()
            elif c[3]:
                raw_rows.append({"pesticide_raw": name, "pesticide_parent_raw": parent, "food": f"{food_pending} {c[2]}".strip(), "mrl_raw": c[3],
                                 "pdf_page": pg})
                food_pending = ""
    # a name that wraps onto the next row or page is first seen in part: give each row the fullest form of its name
    # (a shorter name of the same parent that is a prefix of a longer one is the same entry)
    by_parent: dict[str, list[str]] = {}
    for r in raw_rows:
        by_parent.setdefault(r["pesticide_parent_raw"], [])
        if r["pesticide_raw"] not in by_parent[r["pesticide_parent_raw"]]:
            by_parent[r["pesticide_parent_raw"]].append(r["pesticide_raw"])
    for r in raw_rows:
        longer = [n for n in by_parent[r["pesticide_parent_raw"]] if n != r["pesticide_raw"] and
                  n.startswith(r["pesticide_raw"])]
        if longer:
            r["pesticide_raw"] = max(longer, key=len)
    out = []
    for r in raw_rows:
        items = expand_compound(r["food"], r["mrl_raw"])
        group = r["food"] if len(items) > 1 or items[0][0] != r["food"] else ""
        for food, val in items:
            out.append({"pesticide_raw": r["pesticide_raw"].rstrip("”\" "), "pesticide_parent_raw":
                        r["pesticide_parent_raw"].rstrip("”\" "), "food_raw": food, "food_group_raw": group,
                        "mrl_mg_kg": val, "mrl_raw": r["mrl_raw"], "loq": "*" in r["mrl_raw"], "pdf_page": r["pdf_page"]})
    df = pd.DataFrame(out)
    df["dup_in_source"] = df.duplicated(["pesticide_raw", "food_raw"], keep=False)   # the table lists the pair twice
    return df


def table_as_at(base: pd.DataFrame, amendments: list[tuple[str, pd.DataFrame]], as_at: str) -> pd.DataFrame:
    """Apply amendments (gazette date, rows with action insert/substitute/omit) dated on or before as_at, oldest
    first, keyed on (pesticide_raw, food_raw)."""
    t = [dict(r) for r in base.to_dict("records")]          # a list, so pairs printed twice are both kept
    for date, rows in sorted(amendments, key=lambda a: a[0]):
        if date > as_at:
            continue
        for r in rows.to_dict("records"):
            k = (r["pesticide_raw"], r["food_raw"])
            hit = [x for x in t if (x["pesticide_raw"], x["food_raw"]) == k]
            if r["action"] == "omit":
                t = [x for x in t if (x["pesticide_raw"], x["food_raw"]) != k]
                continue
            new = {c: v for c, v in r.items() if c != "action"} | {"amended": date}
            if hit:
                for x in hit:
                    x.update(new)
            else:
                t.append(new)
    return pd.DataFrame(t).reset_index(drop=True)
