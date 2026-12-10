"""Pair classifier (frozen with the analysis plan).

Inputs are normalised frames (names already mapped by lmc.names):
  claims: pesticide_key, crop_key, stratum, groups (';'-separated group keys covering the crop), pclass,
          biological (optional; True for biological actives)
  mrls:   pesticide_key, crop_key, stratum, processed_covers ('yes'/'no'/''), mrl_mg_kg
Output: one row per pesticide_key x crop_key, with
  category      registered_with_mrl | registered_no_mrl | mrl_not_registered | '' (not categorised)
  mrl_basis     crop | group | member | group_claim | none | ''
  stratum, pclass (every class that claims the pair, ';'-joined), banned_category (strictest listing),
  registered_pesticide (on the CIB&RC registered list; Q3), mrl_mg_kg.
Rules (spec section 5; analysis plan section 5):
- Claims are aggregated per pair first: stratum field_crop wins over stored_product; groups are pooled.
- Only field_crop and stored_product claims are categorised. A claim is covered by an MRL for the same crop key in a
  field_crop/stored_product stratum, or for the same group key when the claim itself is keyed to a group (basis crop);
  by a processed-food MRL flagged processed_covers=yes (basis crop); in the primary analysis by a broad-group MRL for a
  group listed for the crop (basis group); a claim keyed to a group (e.g. group:citrus) by an MRL on any member crop of
  that group (basis member). Otherwise registered_no_mrl, except biological actives (never registered_no_mrl).
- MRLs without a number ('$': copper, deferred by the regulation to the metal limits) count only with count_nonnumeric.
- mrl_not_registered: a field_crop/stored_product MRL with no claim for that pair; when a group-keyed claim covers the
  crop (member of the group) the pair is registered_with_mrl with basis group_claim. MRL rows in a food stratum take
  precedence over processed/other rows for the same pair; MRLs in other strata stay uncategorised.
"""
from __future__ import annotations

import math

import pandas as pd

FOOD = {"field_crop", "stored_product"}
BIO = {"bio_insecticide", "bio_fungicide"}
BAN_ORDER = ["banned", "banned_formulation", "withdrawn", "refused", "restricted"]
OUT_COLS = ["pesticide_key", "crop_key", "category", "mrl_basis", "stratum", "pclass", "banned_category",
            "registered_pesticide", "mrl_mg_kg"]


def _numeric(v) -> bool:
    try:
        return not math.isnan(float(v))
    except (TypeError, ValueError):
        return False


def classify(claims: pd.DataFrame, mrls: pd.DataFrame, registered: set[str], banned: pd.DataFrame,
             group_counts: bool = True, count_nonnumeric: bool = False,
             members: dict[str, set[str]] | None = None) -> pd.DataFrame:
    members = members or {}
    ban: dict[str, str] = {}
    for k, c in zip(banned.get("pesticide_key", []), banned.get("category", [])):
        if k not in ban or BAN_ORDER.index(c) < BAN_ORDER.index(ban[k]):
            ban[k] = c
    direct, group = {}, {}
    for r in mrls.to_dict("records"):
        if not count_nonnumeric and not _numeric(r["mrl_mg_kg"]):
            continue
        k = (r["pesticide_key"], r["crop_key"])
        if r["stratum"] in FOOD or (r["stratum"] == "processed_food" and r["processed_covers"] == "yes"):
            direct.setdefault(k, r["mrl_mg_kg"])
        elif r["stratum"] == "broad_group":
            group.setdefault(k, r["mrl_mg_kg"])
    # aggregate claims per pair
    agg: dict[tuple[str, str], dict] = {}
    for r in claims.to_dict("records"):
        k = (r["pesticide_key"], r["crop_key"])
        a = agg.setdefault(k, {"strata": set(), "groups": set(), "pclass": set(), "bio": False})
        a["strata"].add(r["stratum"])
        a["groups"].update(g.strip() for g in str(r.get("groups") or "").split(";") if g.strip())
        a["pclass"].add(r["pclass"])
        a["bio"] = a["bio"] or bool(r.get("biological", False)) or r["pclass"] in BIO
    group_claims: dict[str, set[str]] = {}               # pesticide -> group keys it is registered on
    for (p, c), a in agg.items():
        if c.startswith("group:") and a["strata"] & FOOD:
            group_claims.setdefault(p, set()).add(c)
    rows, seen = [], set()
    for (p, c), a in agg.items():
        stratum = next((s for s in ("field_crop", "stored_product") if s in a["strata"]), sorted(a["strata"])[0])
        cat, basis, val = "", "", None
        if stratum in FOOD:
            g_hit = next(((p, g) for g in sorted(a["groups"]) if (p, g) in group), None)
            mem = [m for m in sorted(members.get(c, ())) if (p, m) in direct]
            if (p, c) in direct:
                cat, basis, val = "registered_with_mrl", "crop", direct[(p, c)]
            elif c.startswith("group:") and (p, c) in group:
                cat, basis, val = "registered_with_mrl", "crop", group[(p, c)]
            elif g_hit and group_counts:
                cat, basis, val = "registered_with_mrl", "group", group[g_hit]
            elif mem:
                cat, basis, val = "registered_with_mrl", "member", direct[(p, mem[0])]
            elif a["bio"]:
                cat, basis = "", "none"
            else:
                cat, basis = "registered_no_mrl", "none"
        seen.add((p, c))
        rows.append({"pesticide_key": p, "crop_key": c, "category": cat, "mrl_basis": basis, "stratum": stratum,
                     "pclass": ";".join(sorted(a["pclass"])), "banned_category": ban.get(p, ""),
                     "registered_pesticide": p in registered, "mrl_mg_kg": val})
    m_rows = sorted(mrls.to_dict("records"), key=lambda r: r["stratum"] not in FOOD)   # food strata first
    for r in m_rows:
        k = (r["pesticide_key"], r["crop_key"])
        if k in seen:
            continue
        seen.add(k)
        cat, basis = "", ""
        if r["stratum"] in FOOD:
            via = [g for g in group_claims.get(k[0], ()) if k[1] in members.get(g, ())]
            cat, basis = ("registered_with_mrl", "group_claim") if via else ("mrl_not_registered", "")
        rows.append({"pesticide_key": k[0], "crop_key": k[1], "category": cat, "mrl_basis": basis,
                     "stratum": r["stratum"], "pclass": "", "banned_category": ban.get(k[0], ""),
                     "registered_pesticide": k[0] in registered, "mrl_mg_kg": r["mrl_mg_kg"]})
    return pd.DataFrame(rows, columns=OUT_COLS)


def prepare_claims(raw: pd.DataFrame) -> pd.DataFrame:
    """Label-claim rows (outputs/label_claims_raw.csv) -> one row per active x crop key, via the frozen maps.
    Groups are taken per crop key (lmc.names.groups_for_key); actives of kind not_a_pesticide or garbled are left out
    (garbled ones are reported as source inconsistencies); biological actives are flagged."""
    from lmc.names import crop_keys, crop_row, groups_for_key, mrl_keys, pesticide_kind
    out = []
    for r in raw.to_dict("records"):
        cr = crop_row(r["crop_raw"])
        if cr is None:
            continue
        for name in [a.strip() for a in str(r["actives"]).split(" + ") if a.strip()]:
            kind = pesticide_kind(name)
            if kind not in ("active", "biological"):
                continue
            for pk in mrl_keys(name):
                for ck in crop_keys(r["crop_raw"]):
                    out.append({"row_id": r["row_id"], "pesticide_key": pk, "crop_key": ck, "stratum": cr["stratum"],
                                "groups": groups_for_key(ck) or cr["groups"], "pclass": r["pclass"],
                                "biological": kind == "biological"})
    return pd.DataFrame(out, columns=["row_id", "pesticide_key", "crop_key", "stratum", "groups", "pclass", "biological"])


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
