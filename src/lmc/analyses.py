"""Census variants and summaries (Phase 2; analysis plan sections 5-6). Uses the frozen classifier and maps unchanged;
third-read corrections (data/corrections.csv) are applied to the raw inputs first."""
from __future__ import annotations

import re
from functools import lru_cache

import pandas as pd

from lmc import REPO_ROOT
from lmc.census import FOOD, classify, prepare_claims, prepare_mrls
from lmc.reliability import apply_corrections

O, D = REPO_ROOT / "outputs", REPO_ROOT / "data"
VARIANTS = ("primary", "S1_crop_specific", "S2_freeze_snapshot", "S3_directions", "S4_garbled", "S5_no_stored",
            "S6_copper")
_rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731


@lru_cache(maxsize=None)
def _inputs(mrl_file: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    claims, mrl = _rd(O / "label_claims_raw.csv"), _rd(O / mrl_file)
    if (D / "corrections.csv").exists():
        corr = _rd(D / "corrections.csv")
        if len(corr):
            claims, mrl = apply_corrections(claims, mrl, corr)
    return claims, mrl


@lru_cache(maxsize=None)
def _lists() -> tuple[set[str], pd.DataFrame]:
    from lmc.names import mrl_keys
    reg = {k for n in _rd(D / "registered_pesticides.csv")["name_raw"] for k in mrl_keys(n)}
    b = _rd(D / "banned_pesticides.csv")
    ban = pd.DataFrame([(k, c) for n, c in zip(b["name_raw"], b["category"]) for k in mrl_keys(n)],
                       columns=["pesticide_key", "category"])
    return reg, ban


def run_census(variant: str = "primary") -> pd.DataFrame:
    """One classified pair table per variant (plan section 6)."""
    from lmc.names import group_members, pesticide_kind
    if variant not in VARIANTS:
        raise ValueError(variant)
    claims, mrl = _inputs("mrl_as_at_freeze.csv" if variant == "S2_freeze_snapshot" else "mrl_as_at_2026-09-30.csv")
    claims, mrl = claims.copy(), mrl.copy()
    if variant == "S4_garbled":       # garbled names read as the builder's reading (iso_name of the synonym row)
        syn = _rd(D / "pesticide_synonyms.csv")
        read = dict(zip(syn.loc[syn.kind == "garbled", "name_raw"], syn.loc[syn.kind == "garbled", "iso_name"]))
        claims["actives"] = [" + ".join(read.get(a.strip(), a.strip()) for a in s.split(" + ")) for s in claims["actives"]]
    if variant == "S3_directions":
        d = _rd(D / "directions_mrl.csv")
        mrl = pd.concat([mrl, d[["pesticide_raw", "food_raw", "mrl_mg_kg", "mrl_raw"]]], ignore_index=True).fillna("")
    pc, pm = prepare_claims(claims), prepare_mrls(mrl)
    if variant == "S5_no_stored":
        pc, pm = pc[pc.stratum != "stored_product"], pm[pm.stratum != "stored_product"]
    reg, ban = _lists()
    return classify(pc, pm, reg, ban, group_counts=variant != "S1_crop_specific",
                    count_nonnumeric=variant == "S6_copper", members=group_members())


def _label(p: pd.DataFrame) -> pd.Series:
    """category, with biological food pairs (exempt by design) labelled 'biological'."""
    lab = p["category"].copy()
    lab[(p["category"] == "") & (p["mrl_basis"] == "none") & p["stratum"].isin(FOOD)] = "biological"
    return lab


def _row(level: str, key: str, p: pd.DataFrame) -> dict:
    lab = _label(p)
    w, n = int((lab == "registered_with_mrl").sum()), int((lab == "registered_no_mrl").sum())
    reg_food = w + n
    return {"level": level, "key": key, "registered_food": reg_food, "with_mrl": w, "no_mrl": n,
            "pct_no_mrl": round(100 * n / reg_food, 1) if reg_food else None,
            "with_mrl_group_basis": int(((lab == "registered_with_mrl") & (p["mrl_basis"] == "group")).sum()),
            "biological": int((lab == "biological").sum()),
            "mrl_not_registered": int((lab == "mrl_not_registered").sum())}


def summarise(pairs: pd.DataFrame, top_crops: int | None = None) -> pd.DataFrame:
    """Counts by category: overall, by stratum, by pesticide class (a pair claimed by several classes counts in each),
    by crop and by FSSAI group. Only categorised registered food pairs enter the denominators."""
    rows = [_row("overall", "all", pairs)]
    for s, g in pairs[pairs.stratum.isin(FOOD)].groupby("stratum"):
        rows.append(_row("stratum", s, g))
    ex = pairs.assign(pc=pairs["pclass"].str.split(";")).explode("pc")
    for c, g in ex[ex.pc.astype(bool)].groupby("pc"):
        rows.append(_row("pclass", c, g))
    food = pairs[pairs.stratum.isin(FOOD)]
    crops = food.groupby("crop_key").size().sort_values(ascending=False)
    for c in (crops.index[:top_crops] if top_crops else crops.index):
        rows.append(_row("crop", c, food[food.crop_key == c]))
    from lmc.names import groups_for_key
    gx = food.assign(g=food["crop_key"].map(lambda k: [x for x in groups_for_key(k).split(";") if x])).explode("g")
    for c, g in gx[gx.g.notna()].groupby("g"):
        rows.append(_row("fssai_group", c, g))
    return pd.DataFrame(rows)


def q3_pesticides(pairs: pd.DataFrame) -> pd.DataFrame:
    """Pesticides with at least one numeric MRL and no label claim on any crop, by CIB&RC list status."""
    claimed = set(pairs.loc[pairs.pclass != "", "pesticide_key"])
    num = pd.to_numeric(pairs["mrl_mg_kg"], errors="coerce").notna()
    m = pairs[num & (pairs.pclass == "")]
    out = []
    for p, g in m.groupby("pesticide_key"):
        if p in claimed:
            continue
        b = g["banned_category"].iloc[0]
        status = b or ("registered_no_claim" if bool(g["registered_pesticide"].iloc[0]) else "never_registered")
        out.append({"pesticide_key": p, "status": status, "n_mrls": len(g),
                    "n_food_mrls": int(g.stratum.isin(FOOD).sum())})
    return pd.DataFrame(out, columns=["pesticide_key", "status", "n_mrls", "n_food_mrls"])


# ---- Q5 waiting periods -------------------------------------------------------------------------------------------
def wp_form(raw: str, days: str) -> str:
    """days (a number of days was parsed) | missing (blank or dashes only) | text (any other printed statement)."""
    if str(days).strip():
        return "days"
    if re.fullmatch(r"[\s\-–—]*", str(raw)):
        return "missing"
    return "text"


def q5_waiting(claims: pd.DataFrame, fill_merged: bool = False) -> pd.DataFrame:
    """Waiting-period form of each use row of the four chemical classes on a field-crop or stored-product food.
    fill_merged (post hoc sensitivity, DEV-7): a row whose waiting-period cell is empty (not a printed dash) takes the
    form printed for another row of the same class, page, active ingredients and crop, reading the column as a merged
    cell spanning several pest rows."""
    from lmc.names import crop_row
    c = claims[~claims["pclass"].str.startswith("bio_")].copy()
    c["stratum"] = [(crop_row(x) or {}).get("stratum", "") for x in c["crop_raw"]]
    c = c[c["stratum"].isin(FOOD)]
    c["form"] = [wp_form(r, d) for r, d in zip(c["waiting_period_raw"], c["waiting_period_days"])]
    if fill_merged:
        key = c["pclass"] + "|" + c["pdf_page"].astype(str) + "|" + c["actives"] + "|" + c["crop_raw"]
        printed = c[c["form"] != "missing"].assign(k=key).groupby("k")["form"].first()
        empty = c["waiting_period_raw"].astype(str).str.strip() == ""
        c.loc[empty, "form"] = key[empty].map(printed).fillna("missing")
    t = c.groupby(["pclass", "form"]).size().unstack(fill_value=0)
    t.loc["all"] = t.sum()
    t["rows"] = t.sum(axis=1)
    for f in ("days", "text", "missing"):
        if f not in t:
            t[f] = 0
        t[f"pct_{f}"] = (100 * t[f] / t["rows"]).round(1)
    return t.reset_index()


# ---- Q6 CSE 2013 ------------------------------------------------------------------------------------------------
def q6_compare(cse: pd.DataFrame, pairs: pd.DataFrame, alias: pd.DataFrame) -> pd.DataFrame:
    """Each crop CSE (2013) printed as registered without an MRL, with its status now: still_no_mrl | now_mrl |
    not_registered_now | non_food (crop outside the food strata) | unmapped (pesticide or crop name not mapped)."""
    from lmc.names import crop_keys, mrl_keys
    al = dict(zip(alias["name_raw"], alias["crop_key"]))
    pal = {"2,4 \u2013 D": "2,4-d", "2,4 - D": "2,4-d"}
    cat = {(p, c): k for p, c, k in zip(pairs["pesticide_key"], pairs["crop_key"], pairs["category"])}
    food_crops = set(pairs.loc[pairs["stratum"].isin(["field_crop", "stored_product"]), "crop_key"])
    known = set(pairs["crop_key"])
    out = []
    for r in cse[(cse["column"] == "registered_no_mrl") & (cse["crop_raw"] != "")].to_dict("records"):
        pk = (mrl_keys(r["pesticide"]) or [pal.get(r["pesticide"].replace("\ufffd", "\u2013"), "")])[0]
        cks = [al[r["crop_raw"]]] if r["crop_raw"] in al else crop_keys(r["crop_raw"])
        if not cks or not pk:
            status = "unmapped"
        elif all(ck in known and ck not in food_crops for ck in cks):
            status = "non_food"                           # outside the food census: not compared
        else:
            ks = [cat.get((pk, ck), "") for ck in cks]
            status = ("still_no_mrl" if "registered_no_mrl" in ks else "now_mrl" if "registered_with_mrl" in ks
                      else "not_registered_now")
        out.append({"pesticide": r["pesticide"], "pesticide_key": pk, "crop_raw": r["crop_raw"],
                    "crop_key": ";".join(cks), "status_now": status})
    return pd.DataFrame(out, columns=["pesticide", "pesticide_key", "crop_raw", "crop_key", "status_now"])


# ---- Q7 default limits ------------------------------------------------------------------------------------------
SPICES = {"black pepper", "cardamom", "cumin", "ginger", "turmeric", "coriander", "mint", "group:spices"}


def q7_defaults(pairs: pd.DataFrame, q4: pd.DataFrame) -> pd.DataFrame:
    """For each registered_no_mrl pair, the limit that applies by default: on spices and culinary herbs the FSSAI order
    of 8 April 2024 (registered pesticide with FSSAI MRLs for other foods: the Codex MRL for the spice, else 0.1 mg/kg);
    elsewhere, and for a spice pesticide with no FSSAI MRL for any food, the 0.01 mg/kg default of regulation 2.3.1."""
    num = pd.to_numeric(pairs["mrl_mg_kg"], errors="coerce").notna()
    has_mrl = set(pairs.loc[num, "pesticide_key"])          # any numeric FSSAI MRL, any food
    cx = {(p, c): (lv, m) for p, c, lv, m in zip(q4["pesticide_key"], q4["crop_key"], q4["cxl_level"], q4["cxl_mrl"])}
    out = []
    for r in pairs[pairs["category"] == "registered_no_mrl"].to_dict("records"):
        k = (r["pesticide_key"], r["crop_key"])
        if r["crop_key"] in SPICES and r["pesticide_key"] in has_mrl:
            lv, m = cx.get(k, ("not_looked_up", ""))
            rule, lim = ("spice_order_codex", m) if lv in ("commodity", "subgroup", "group") else ("spice_order_0.1", "0.1")
        elif r["crop_key"] in SPICES:
            rule, lim = "spice_order_not_applicable_no_fssai_mrl", "0.01"
        else:
            rule, lim = "default_0.01", "0.01"
        out.append({"pesticide_key": k[0], "crop_key": k[1], "spice": r["crop_key"] in SPICES, "rule": rule,
                    "applicable_limit": lim})
    return pd.DataFrame(out, columns=["pesticide_key", "crop_key", "spice", "rule", "applicable_limit"])


# ---- display items ------------------------------------------------------------------------------------------------
def table1(pairs: pd.DataFrame, s1: pd.DataFrame, q4: pd.DataFrame) -> pd.DataFrame:
    """Table 1: registered food pairs with and without an MRL, overall, by stratum and by pesticide class; S1 (group
    MRLs not counted) and Codex coverage of the pairs without an MRL."""
    s1k = s1.set_index(["pesticide_key", "crop_key"])["category"]
    cx = {(p, c) for p, c, lv in zip(q4["pesticide_key"], q4["crop_key"], q4["cxl_level"])
          if lv in ("commodity", "subgroup", "group")}

    def row(name, p):
        lab = _label(p)
        reg = p[lab.isin(["registered_with_mrl", "registered_no_mrl"])]
        w, n = int((_label(reg) == "registered_with_mrl").sum()), int((_label(reg) == "registered_no_mrl").sum())
        keys = list(zip(reg["pesticide_key"], reg["crop_key"]))
        n_s1 = sum(1 for k in keys if s1k.get(k, "") == "registered_no_mrl")
        gap = [k for k, lb in zip(keys, _label(reg)) if lb == "registered_no_mrl"]
        return {"row": name, "registered": w + n, "with_mrl": w, "via_group": int((reg["mrl_basis"] == "group").sum()),
                "no_mrl": n, "pct_no_mrl": round(100 * n / (w + n), 1) if w + n else None, "no_mrl_s1": n_s1,
                "pct_no_mrl_s1": round(100 * n_s1 / (w + n), 1) if w + n else None,
                "no_mrl_with_cxl": sum(1 for k in gap if k in cx), "biological": int((lab == "biological").sum())}
    rows = [row("All registered food uses", pairs),
            row("Field crops", pairs[pairs.stratum == "field_crop"]),
            row("Stored products", pairs[pairs.stratum == "stored_product"])]
    for c, lab in (("insecticide", "Insecticides"), ("fungicide", "Fungicides"), ("herbicide", "Herbicides"),
                   ("pgr", "Plant growth regulators")):
        rows.append(row(lab, pairs[pairs["pclass"].str.split(";").map(lambda x: c in x)]))
    return pd.DataFrame(rows)


# ---- residue definitions shared with another active (post hoc, DEV-8) ---------------------------------------------
def shared_definition_only(mrl: pd.DataFrame, registered: set) -> set:
    """Pesticides whose every numeric MRL entry is a residue definition shared with a registered active (e.g. 'Sum of
    benomyl and carbendazim expressed as carbendazim'; the dithiocarbamates expressed as CS2): such an entry is the
    registered active's limit, not a limit kept for the other pesticide."""
    from lmc.names import mrl_keys
    own, shared = set(), set()
    for name, v in zip(mrl["pesticide_raw"], mrl["mrl_mg_kg"]):
        if pd.isna(pd.to_numeric(v, errors="coerce")):
            continue
        keys = mrl_keys(name)
        for k in keys:
            if len(keys) == 1:
                own.add(k)
            elif any(o in registered for o in keys if o != k):
                shared.add(k)
    return shared - own
