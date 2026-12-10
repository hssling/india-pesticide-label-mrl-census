"""Census variants and summaries (Phase 2; analysis plan sections 5-6). Uses the frozen classifier and maps unchanged;
third-read corrections (data/corrections.csv) are applied to the raw inputs first."""
from __future__ import annotations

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
