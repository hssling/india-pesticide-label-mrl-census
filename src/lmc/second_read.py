"""Second read: page images for an independent transcription, and row-level comparison of the two reads."""
from __future__ import annotations

import re
from pathlib import Path

import fitz
import pandas as pd


def render_page(pdf: Path, pdf_page: int, out: Path, dpi: int = 200) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        fitz.open(pdf)[pdf_page - 1].get_pixmap(dpi=dpi).save(out)
    return out


def _sq(x) -> str:
    """Comparison form: case, spacing and spaces around % and brackets ignored."""
    return re.sub(r"\s+", "", str(x)).lower()


def compare_rows(script: pd.DataFrame, image: pd.DataFrame, key: list[str], value: str) -> pd.DataFrame:
    """Join the two reads on the squashed key; kind = match | value_differs | missing_in_image_read |
    missing_in_script. The script's printed forms are kept where both reads have the row."""
    def keyed(df):
        d = df.copy()
        d["_k"] = d[key].astype(str).apply(lambda r: "|".join(_sq(x) for x in r), axis=1)
        return d.drop_duplicates("_k")
    a, b = keyed(script), keyed(image)
    m = a.merge(b[["_k", value] + [c for c in key if c not in a.columns]], on="_k", how="outer",
                suffixes=("_script", "_image"), indicator=True)
    for c in key:
        if c not in m.columns:
            continue
    out = []
    for r in m.to_dict("records"):
        if r["_merge"] == "left_only":
            kind = "missing_in_image_read"
        elif r["_merge"] == "right_only":
            kind = "missing_in_script"
        else:
            kind = "match" if _sq(r[f"{value}_script"]) == _sq(r[f"{value}_image"]) else "value_differs"
        out.append({**{c: r.get(c) for c in key}, "script": r.get(f"{value}_script"), "image_read":
                    r.get(f"{value}_image"), "kind": kind})
    res = pd.DataFrame(out)
    # rows only in the image read carry their key from the image frame
    img = b.set_index("_k")
    for i, r in m.reset_index(drop=True).iterrows():
        if r["_merge"] == "right_only":
            for c in key:
                res.at[i, c] = img.at[r["_k"], c]
    return res
