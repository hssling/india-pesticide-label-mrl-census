"""CIB&RC 'Major uses of pesticides' (registered label claims) from the ruled tables of the archived PDFs.

Each table row is one of: a column header (records the x-position of the waiting-period column), a section label
('Agricultural Use', 'Public Health Use', ...), a product heading (only the first cell filled: active ingredient(s),
concentration and formulation), or a use row (crop, pest, doses, waiting period). A use row with an empty crop cell
continues the crop above it within the same product. Tables are read with PyMuPDF's table finder; page results are
cached as JSON under data_local/tables/ because table finding takes seconds per page.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import fitz
import pandas as pd

from lmc import REPO_ROOT

CACHE = REPO_ROOT / "data_local" / "tables"
SECTION = re.compile(r"\b(use|uses|combinations?|locust|household|public health)\b", re.I)
HEADER_PHRASES = ("waiting period", "common name", "dosage", "dilution in", "a.i (gm)", "a.i. (g)", "name of crop")
CROP_HEADERS = {"crop", "crops", "crop(s)", "name of crop", "name of the crop", "sr. no.", "s. no.", "s.no."}
SUBHEADER = re.compile(r"^(a\.?\s?i\.?|formulation|water|dilution|dose|dosage|waiting|qty|quantity|\()", re.I)
FORMULATION = re.compile(r"\b(?:EC|SC|SL|WP|WG|WDG|GR|DP|FS|ZC|CS|EW|OD|SE|ME|DS|WS|SP|SG|DF|WSP|GB|RB|AS|CG|"
                         r"Tablet|Paste|Granules?)\b|\+")
HEADER_FIRST = re.compile(r"(?i)^((?:crops?|crop\(s\))$|name of|common name|location|place of application|usage|use|"
                          r"regime of application|purpose|target|insects?|sr\.?\s?no\.?|s\.?\s?no\.?)\b")


def product_like(text: str) -> bool:
    """A product heading: starts with a letter, prints a concentration ('N %' or 'N g/l') and a formulation code or a
    '+' between actives; a note ('... @ 50 gm/sq.m') or a crop-stage text ('at 5-10 % emergence') is not."""
    text = text.lstrip("( ")                                    # '(Streptomycin Sulphate 90% + ...) SP'
    return (bool(re.match(r"[A-Za-z]", text)) and "@" not in text
            and bool(re.search(r"\d\s*%|\d\s*(?:g|gm)\s*/\s*l\b", text)) and bool(FORMULATION.search(text)))
WP = re.compile(r"(\d+)(?:\s*[-–]\s*\d+)?(?:\s*days?)?", re.I)
ACTIVE_END = re.compile(
    r"(?<=[A-Za-z])\d[\d.]*\s*%|\s+[l\d][\d. ]*\s*%|\s+\d[\d.]*\s*(?:PPM|ppm)\b|\s+\d[\d.]*\s*(?:WP|EC|SC|GR|SL|WG|WDG|DP|CS|EW|OD|ME|FS|SG|ZC|SE|DF|G|P|"
    r"Tablet)\b|,\s*(?:serotype|strain|potency)|\s+\(|\s+w/w|\s+Min\.", re.I)


def _norm(s) -> str:
    return " ".join(str(s or "").split())


def _page_rows(pdf: Path, page: int) -> list[list[tuple[str, float, float]]]:
    """Rows of all tables on a 1-based page, each cell as (text, x0, x1); cached."""
    f = CACHE / f"{pdf.stem}_p{page:03d}.json"
    if f.exists():
        return [[tuple(c) for c in r] for r in json.loads(f.read_text(encoding="utf-8"))]
    p = fitz.open(pdf)[page - 1]
    rows = []
    for t in p.find_tables().tables:
        for r, texts in zip(t.rows, t.extract()):
            rows.append([(_norm(x), c[0], c[2]) if c else ("", -1.0, -1.0) for x, c in zip(texts, r.cells)])
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def _is_header(cells: list[tuple[str, float, float]]) -> bool:
    """A column header: its first cell names the crop (or serial) column, or it is a sub-header row (first cell
    empty) whose cells are all column labels. A use row whose text mentions 'waiting period' is not a header."""
    first = cells[0][0].lower()
    if first in CROP_HEADERS or HEADER_FIRST.match(first):
        return True
    filled = [c[0].lower() for c in cells if c[0]]
    return not first and bool(filled) and all(SUBHEADER.match(t) or any(h in t for h in HEADER_PHRASES)
                                               for t in filled)


def _wp_centre(pdf: Path, pages: list[int]) -> float | None:
    for pg in pages:
        for cells in _page_rows(pdf, pg):
            for text, x0, x1 in cells:
                if "waiting" in text.lower() and x0 >= 0:
                    return (x0 + x1) / 2
    return None


def wp_days(raw: str) -> int | None:
    """Waiting period in days when printed as days ('20', '07-14', '07 days', '0 7'); None otherwise ('-', text)."""
    raw = re.sub(r"^(\d)\s+(?=\d\b)", r"\1", raw.strip())    # '0 7' -> '07' (one split leading digit only)
    m = WP.fullmatch(raw) or re.fullmatch(r"(\d+)\s+\d+", raw)   # '77 77' -> 77 (first number)
    return int(m.group(1)) if m else None


def actives_of(product: str) -> list[str]:
    """'Acephate 50 % + Bifenthrin 10 % WDG' -> ['Acephate', 'Bifenthrin']."""
    out = []
    for part in re.split(r"\s\+\s|\+", product):
        name = ACTIVE_END.split(" " + part.strip().lstrip("( "), maxsplit=1)[0].strip(" ,")
        name = re.sub(r"\s+[-–]?\s*[\d.]+\s*%?\s*(?:[A-Z]{1,3})?$", "", name).strip(" ,-")   # 'Novaluron 11.5'
        name = re.sub(r"\s+[-–]$", "", name)
        if name:
            out.append(name)
    return out


def split_commodities(crop_raw: str) -> list[str]:
    """'Millets, pulses, dry fruits, nuts, spices & oilseeds (Air tight cover or godowns)' -> 6 commodities."""
    s = re.sub(r"\([^)]*\)", "", crop_raw).strip()
    parts = [x.strip(" .") for x in re.split(r",|&|\band\b", s)]
    return [x for x in parts if x] if len(parts) > 1 else [s]


def parse_mup(pdf: Path, pclass: str, pages: list[int] | None = None) -> pd.DataFrame:
    n = len(fitz.open(pdf))
    pages = pages or list(range(1, n + 1))
    out, product, section, crop, blocked = [], "", "", "", []
    # a product heading may sit on an earlier page than its first use rows: prime the state from up to 3 pages back
    primer = list(range(max(1, pages[0] - 3), pages[0]))
    for pg in primer + pages:
        emit = pg not in primer
        page = _page_rows(pdf, pg)
        # waiting-period column: the header on this page if printed, else the page's right-most populated column
        # the column header on this page (header rows only); else the right-most column holding waiting-period-like
        # values ('-', days, 'NA'), never a notes column; else none (recorded as missing)
        hdr = [(x0 + x1) / 2 for row in page if _is_header(row) for t, x0, x1 in row
               if "waiting" in t.lower() and x0 >= 0]
        wpish = [x0 for row in page if not _is_header(row) for t, x0, x1 in row[1:]
                 if x0 >= 0 and re.fullmatch(r"-+|\d{1,3}(?:\s*[-–]\s*\d{1,3})?(?:\s*days?)?|N\.?\s?A\.?|Nil", t.strip(), re.I)]
        wp_x = hdr[0] if hdr else (max(wpish) + 5 if wpish else None)
        for cells in page:
            filled = [i for i, c in enumerate(cells) if c[0]]
            if not filled:
                continue
            if _is_header(cells):
                hit = [(x0 + x1) / 2 for t, x0, x1 in cells if "waiting" in t.lower()]
                wp_x = hit[0] if hit else wp_x
                continue
            first = cells[0][0]
            if len(filled) == 1 and filled[0] > 0:
                only = cells[filled[0]][0]
                if product_like(only):                          # heading set in the second column
                    product, crop, blocked = only, "", []
                continue                                        # otherwise a wrapped line of another cell
            if first and product_like(first) and filled != [0]:
                product, crop = first, ""                       # heading with a note cell beside it
                # the note cell labels a column of this table (e.g. 'Method of preparation'): not a waiting period
                blocked = [(c[1], c[2]) for c in cells[1:] if c[0] and c[1] >= 0]
                continue
            if filled == [0] and not re.search(r"[A-Za-z]", first):
                continue                                        # stray punctuation cell
            if filled == [0] and first.startswith("(") and crop and not product_like(first):
                crop = f"{crop} {first}"                          # crop name wrapped onto the next row or page
                if out and out[-1]["product_raw"] == product:
                    for row in reversed(out):
                        if row["product_raw"] != product or not row["crop_raw"].startswith(crop[: -len(first) - 1]):
                            break
                        if row["crop_raw"] == crop[: -len(first) - 1]:
                            row["crop_raw"] = crop
                continue
            if filled == [0]:
                if re.match(r"^\d+\.\s", first) or (SECTION.search(first) and len(first.split()) <= 6
                                                       and not re.search(r"\d", first)):
                    section = first
                else:
                    product, crop, blocked = first, "", []
                continue
            if not product:
                continue
            wp_cell = next((c for c in cells if wp_x is not None and c[1] <= wp_x <= c[2]), ("", -1.0, -1.0))
            if any(a <= (wp_cell[1] + wp_cell[2]) / 2 <= b for a, b in blocked):
                wp_cell = ("", -1.0, -1.0)
            raw = wp_cell[0]
            pest = next((c[0] for c in cells[1:3] if c[0]), "")
            if not first and not pest and not raw:
                continue                                        # a wrapped line of dose cells, not a new claim
            crop = first or crop
            if not crop:
                continue                                        # sub-header lines before the first crop row
            if emit:
                out.append({"pclass": pclass, "section": section, "product_raw": product, "actives": actives_of(product),
                            "crop_raw": crop, "pest_raw": pest,
                            "waiting_period_raw": raw, "waiting_period_days": wp_days(raw),
                            "pdf_page": pg})
    df = pd.DataFrame(out)
    if len(df):
        df["waiting_period_days"] = df["waiting_period_days"].astype("Int64")
        df.insert(0, "row_id", [f"{pdf.stem}-{i:05d}" for i in range(len(df))])
    return df
