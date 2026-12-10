"""CIB&RC lists: pesticides registered under section 9(3) of the Insecticides Act 1968, and pesticides banned,
withdrawn, refused registration or restricted in use. Parsed from the text layer of the archived PDFs."""
from __future__ import annotations

import re
from pathlib import Path

import fitz
import pandas as pd

NUM = re.compile(r"^(\d+)\.?$")


def _lines(pdf: Path) -> list[tuple[int, str]]:
    """Non-empty text lines with their 1-based page; the printed page number heading each page is dropped."""
    out = []
    for i, page in enumerate(fitz.open(pdf)):
        lines = [" ".join(ln.split()) for ln in page.get_text().splitlines()]
        lines = [ln for ln in lines if ln]
        if lines and lines[0] == str(i + 1):
            lines = lines[1:]
        out += [(i + 1, ln) for ln in lines]
    return out


def parse_registered(pdf: Path) -> pd.DataFrame:
    """One row per registered pesticide: a serial-number line followed by the name line."""
    rows, lines = [], _lines(pdf)
    for k, (pg, ln) in enumerate(lines[:-1]):
        m = NUM.match(ln)
        if m and k + 1 < len(lines):
            nxt = lines[k + 1][1]
            if not NUM.match(nxt):                    # serial numbers kept as printed (the list skips 277)
                rows.append({"sl_no": int(m.group(1)), "name_raw": nxt, "pdf_page": pg})
    return pd.DataFrame(rows)


SECTION = [  # (pattern on a heading line, category)
    (re.compile(r"^Pesticides Banned for manufacture, import and use", re.I), "banned"),
    (re.compile(r"^Pesticide / Pesticide formulations banned for use but continued", re.I), "banned_formulation"),
    (re.compile(r"^Pesticides Withdrawn", re.I), "withdrawn"),
    (re.compile(r"^II\. PESTICIDES REFUSED REGISTRATION", re.I), "refused"),
    (re.compile(r"^III\. PESTICIDES RESTRICTED FOR USE", re.I), "restricted"),
]
REF = re.compile(r"\(\s*(.*?)\s*\)\s*\*?$")


def _split_name(text: str) -> tuple[str, str]:
    """'Alachlor ( S.O. 3951 (E), dated 08.08.2018)' -> ('Alachlor', 'S.O. 3951 (E), dated 08.08.2018')."""
    i = text.find("(")
    if i < 0:
        return text.strip(), ""
    name, rest = text[:i].strip(), text[i:].strip()
    # a bracket that is part of the name (e.g. 'Lindane (Gamma-HCH)') has no order reference in it
    if not re.search(r"S\.\s?O\.|G\.S\.R|order|dated|Court", rest, re.I):
        return text.strip(), ""
    m = REF.match(rest)
    ref = m.group(1) if m else rest.strip("() ")
    return name, " ".join(ref.split())


def parse_banned(pdf: Path) -> pd.DataFrame:
    """One row per listed pesticide, with its section category and the order reference printed with it.
    Restricted entries keep only the pesticide name (the restriction text is not parsed)."""
    rows, cat, cur = [], None, None
    lines = _lines(pdf)

    def close():
        if cur and cat:
            if cat == "restricted":
                name, ref = " ".join(cur["parts"]), ""
            else:
                name, ref = _split_name(" ".join(cur["parts"]))
            rows.append({"category": cat, "name_raw": name, "order_ref": ref, "pdf_page": cur["page"]})

    for pg, ln in lines:
        hit = next((c for p, c in SECTION if p.match(ln)), None)
        if hit:
            close()
            cat, cur = hit, None
            continue
        if cat is None:
            continue
        m = NUM.match(ln)
        if m:
            close()
            cur = {"page": pg, "parts": []}
            continue
        if cur is None or ln.startswith("*") or ln in ("S. No.", "S.", "No.", "Name of Pesticides",
                                                        "Details of Restrictions"):
            continue
        if cat == "restricted":
            if len(ln.split()) <= 3 and not cur.get("detail"):   # short name lines before the restriction text
                cur["parts"].append(ln)
            else:
                cur["detail"] = True
        elif cat == "withdrawn" and re.match(r"^(data as per|Government and|Jun,?\d{4})", ln):
            continue
        else:
            cur["parts"].append(ln)
    close()
    df = pd.DataFrame(rows)
    df["name_raw"] = df["name_raw"].str.replace(r"\s+", " ", regex=True).str.strip()
    return df
