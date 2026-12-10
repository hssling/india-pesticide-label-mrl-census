"""Name maps (frozen data): data/pesticide_synonyms.csv and data/crop_map.csv. Lookups are by the name exactly as
extracted, with a whitespace- and case-insensitive fallback."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from lmc import REPO_ROOT

PEST_KINDS = {"active", "biological", "not_a_pesticide", "garbled"}
STRATA = {"field_crop", "stored_product", "non_food", "animal_food", "processed_food", "broad_group",
          "not_grown_in_india"}


def _k(s: str) -> str:
    return " ".join(str(s).split()).lower()


@lru_cache(maxsize=None)
def _pest() -> dict[str, list[dict]]:
    df = pd.read_csv(REPO_ROOT / "data" / "pesticide_synonyms.csv", dtype=str, keep_default_na=False)
    out: dict[str, list[dict]] = {}
    for r in df.to_dict("records"):
        out.setdefault(r["name_raw"], []).append(r)
        out.setdefault("~" + _k(r["name_raw"]), []).append(r)
    return out


@lru_cache(maxsize=None)
def _crop() -> dict[str, dict]:
    df = pd.read_csv(REPO_ROOT / "data" / "crop_map.csv", dtype=str, keep_default_na=False)
    out = {}
    for r in df.to_dict("records"):
        out[r["name_raw"]] = r
        out.setdefault("~" + _k(r["name_raw"]), r)
    return out


def _pest_rows(name: str) -> list[dict]:
    m = _pest()
    return m.get(name) or m.get("~" + _k(name)) or []


def pesticide_kind(name: str) -> str | None:
    rows = _pest_rows(name)
    return rows[0]["kind"] if rows else None


def mrl_keys(name: str) -> list[str]:
    """Every active an entry covers (an FSSAI residue definition may cover several)."""
    return [r["parent_for_mrl"] for r in _pest_rows(name) if r["parent_for_mrl"]]


def norm_pesticide(name: str) -> str | None:
    keys = mrl_keys(name)
    return keys[0] if keys else None


def crop_row(name: str) -> dict | None:
    m = _crop()
    return m.get(name) or m.get("~" + _k(name))


def crop_keys(name: str) -> list[str]:
    r = crop_row(name)
    return [k.strip() for k in r["crop_key"].split(";") if k.strip()] if r else []


def norm_crop(name: str) -> tuple[str, str] | None:
    r = crop_row(name)
    return (crop_keys(name)[0], r["stratum"]) if r and crop_keys(name) else None


@lru_cache(maxsize=None)
def _key_groups() -> dict[str, tuple[str, ...]]:
    """FSSAI groups of each crop key, taken from the map rows that name that crop alone (a row naming several crops
    carries the union of their groups, which must not pass to each of them)."""
    df = pd.read_csv(REPO_ROOT / "data" / "crop_map.csv", dtype=str, keep_default_na=False)
    out: dict[str, set[str]] = {}
    for r in df.to_dict("records"):
        keys = [k.strip() for k in r["crop_key"].split(";") if k.strip()]
        if len(keys) == 1 and r["stratum"] in ("field_crop", "stored_product"):
            out.setdefault(keys[0], set()).update(g for g in r["groups"].split(";") if g)
    return {k: tuple(sorted(v)) for k, v in out.items()}


def groups_for_key(key: str) -> str:
    return ";".join(_key_groups().get(key, ()))


def group_members() -> dict[str, set[str]]:
    """group key -> crop keys whose single-crop map rows list that group."""
    out: dict[str, set[str]] = {}
    for k, gs in _key_groups().items():
        for g in gs:
            out.setdefault(g, set()).add(k)
    return out
