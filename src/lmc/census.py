"""Pair classifier (frozen with the analysis plan).

Inputs are normalised frames (names already mapped by lmc.names):
  claims: pesticide_key, crop_key, stratum, groups (';'-separated group keys covering the crop), pclass
  mrls:   pesticide_key, crop_key, stratum, processed_covers ('yes'/'no'/''), mrl_mg_kg
Output: one row per pesticide_key x crop_key, with
  category      registered_with_mrl | registered_no_mrl | mrl_not_registered | '' (not categorised)
  mrl_basis     crop | group | none | ''
  stratum, pclass, banned_category, registered_pesticide (on the CIB&RC registered list; Q3).
Rules (spec section 5): only field_crop and stored_product claims are categorised; a claim is covered by an MRL for
the same crop key in a field_crop/stored_product stratum, by a processed-food MRL flagged processed_covers=yes, or
(primary analysis) by a broad-group MRL for a group listed for the crop. Biological classes are never
registered_no_mrl. mrl_not_registered is only for field_crop/stored_product MRLs with no claim for that pair; MRLs in
other strata keep their stratum and stay uncategorised.
"""
from __future__ import annotations

import pandas as pd

FOOD = {"field_crop", "stored_product"}
BIO = {"bio_insecticide", "bio_fungicide"}
OUT_COLS = ["pesticide_key", "crop_key", "category", "mrl_basis", "stratum", "pclass", "banned_category",
            "registered_pesticide", "mrl_mg_kg"]


def classify(claims: pd.DataFrame, mrls: pd.DataFrame, registered: set[str], banned: pd.DataFrame,
             group_counts: bool = True) -> pd.DataFrame:
    ban = dict(zip(banned["pesticide_key"], banned["category"])) if len(banned) else {}
    direct, group = {}, {}
    for r in mrls.to_dict("records"):
        k = (r["pesticide_key"], r["crop_key"])
        if r["stratum"] in FOOD or (r["stratum"] == "processed_food" and r["processed_covers"] == "yes"):
            direct.setdefault(k, r["mrl_mg_kg"])
        elif r["stratum"] == "broad_group":
            group.setdefault(k, r["mrl_mg_kg"])
    rows, seen = [], set()
    for r in claims.to_dict("records"):
        k = (r["pesticide_key"], r["crop_key"])
        if k in seen:
            continue
        seen.add(k)
        cat, basis, val = "", "", None
        if r["stratum"] in FOOD:
            groups = [g.strip() for g in str(r["groups"] or "").split(";") if g.strip()]
            g_hit = next(((r["pesticide_key"], g) for g in groups if (r["pesticide_key"], g) in group), None)
            if k in direct:
                cat, basis, val = "registered_with_mrl", "crop", direct[k]
            elif g_hit and group_counts:
                cat, basis, val = "registered_with_mrl", "group", group[g_hit]
            elif r["pclass"] in BIO:
                cat, basis = "", "none"
            else:
                cat, basis = "registered_no_mrl", "none"
        rows.append({"pesticide_key": k[0], "crop_key": k[1], "category": cat, "mrl_basis": basis,
                     "stratum": r["stratum"], "pclass": r["pclass"], "banned_category": ban.get(k[0], ""),
                     "registered_pesticide": k[0] in registered, "mrl_mg_kg": val})
    for r in mrls.to_dict("records"):
        k = (r["pesticide_key"], r["crop_key"])
        if k in seen:
            continue
        seen.add(k)
        cat = "mrl_not_registered" if r["stratum"] in FOOD else ""
        rows.append({"pesticide_key": k[0], "crop_key": k[1], "category": cat, "mrl_basis": "",
                     "stratum": r["stratum"], "pclass": "", "banned_category": ban.get(k[0], ""),
                     "registered_pesticide": k[0] in registered, "mrl_mg_kg": r["mrl_mg_kg"]})
    return pd.DataFrame(rows, columns=OUT_COLS)


def prepare_claims(raw: pd.DataFrame) -> pd.DataFrame:
    """Label-claim rows (outputs/label_claims_raw.csv) -> one row per active x crop key, via the frozen maps.
    Actives of kind not_a_pesticide or garbled are left out (garbled ones are reported as source inconsistencies)."""
    from lmc.names import crop_keys, crop_row, mrl_keys, pesticide_kind
    out = []
    for r in raw.to_dict("records"):
        cr = crop_row(r["crop_raw"])
        if cr is None:
            continue
        for name in [a.strip() for a in str(r["actives"]).split(" + ") if a.strip()]:
            if pesticide_kind(name) not in ("active", "biological"):
                continue
            for pk in mrl_keys(name):
                for ck in crop_keys(r["crop_raw"]):
                    out.append({"row_id": r["row_id"], "pesticide_key": pk, "crop_key": ck, "stratum": cr["stratum"],
                                "groups": cr["groups"], "pclass": r["pclass"]})
    return pd.DataFrame(out, columns=["row_id", "pesticide_key", "crop_key", "stratum", "groups", "pclass"])


def prepare_mrls(raw: pd.DataFrame) -> pd.DataFrame:
    """MRL table rows -> one row per covered active x crop key, via the frozen maps."""
    from lmc.names import crop_keys, crop_row, mrl_keys
    out = []
    for r in raw.to_dict("records"):
        cr = crop_row(r["food_raw"])
        if cr is None:
            continue
        for pk in mrl_keys(r["pesticide_raw"]):
            for ck in crop_keys(r["food_raw"]):
                out.append({"pesticide_key": pk, "crop_key": ck, "stratum": cr["stratum"],
                            "processed_covers": cr["processed_covers"], "mrl_mg_kg": r["mrl_mg_kg"]})
    return pd.DataFrame(out, columns=["pesticide_key", "crop_key", "stratum", "processed_covers", "mrl_mg_kg"])
