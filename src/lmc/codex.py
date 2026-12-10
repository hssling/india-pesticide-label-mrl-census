"""Q4: Codex MRLs (CXLs) for registered pairs without an FSSAI MRL (analysis plan section 6)."""
from __future__ import annotations

import re

import pandas as pd

LEVEL_ORDER = ["commodity", "subgroup", "group"]


def _txt(c: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()


def parse_detail(html: str) -> list[dict]:
    """Rows of a codex.fao.org pesticide-details table: commodity, MRL (mg/kg, number as printed), year, symbols, notes."""
    i = html.find("<tbody")
    seg = html[i:html.find("</tbody>", i)]
    out = []
    for r in re.findall(r"<tr.*?</tr>", seg, re.S):
        cells = [_txt(c) for c in re.findall(r"<td.*?</td>", r, re.S)]
        if len(cells) < 6:
            continue
        out.append({"commodity": cells[1], "mrl": cells[2].replace("mg/Kg", "").replace("mg/kg", "").strip(),
                    "year": cells[3], "symbols": cells[4], "notes": cells[5]})
    return out


def codex_match(gap: pd.DataFrame, cxl: pd.DataFrame, crop_codex: pd.DataFrame, pest_codex: pd.DataFrame
                ) -> pd.DataFrame:
    """For each gap pair: the most specific CXL (commodity > subgroup > group) on a Codex commodity mapped to the crop,
    skipping a CXL whose note excludes the crop ('Except ...' naming the crop's except_word). Pesticides absent from
    the pesticide map are 'not_looked_up'; mapped pesticides without a CXL for the crop are 'none'."""
    pmap = dict(zip(pest_codex["pesticide_key"], pest_codex["codex_name"]))
    out = []
    for p, c in zip(gap["pesticide_key"], gap["crop_key"]):
        name = pmap.get(p)
        level, mrl, comm = ("not_looked_up", "", "") if name is None else ("none", "", "")
        if name:
            rows = cxl[cxl["codex_name"] == name]
            best = None
            for m in crop_codex[crop_codex["crop_key"] == c].to_dict("records"):
                for r in rows[rows["commodity"] == m["codex_commodity"]].to_dict("records"):
                    note = str(r.get("notes", "")).lower()
                    if "except" in note and m["except_word"] and m["except_word"].lower() in note:
                        continue
                    rank = LEVEL_ORDER.index(m["level"])
                    if best is None or rank < best[0]:
                        best = (rank, r["mrl"], r["commodity"])
            if best:
                level, mrl, comm = LEVEL_ORDER[best[0]], best[1], best[2]
        out.append({"pesticide_key": p, "crop_key": c, "codex_name": name or "", "cxl_level": level, "cxl_mrl": mrl,
                    "cxl_commodity": comm})
    return pd.DataFrame(out)
