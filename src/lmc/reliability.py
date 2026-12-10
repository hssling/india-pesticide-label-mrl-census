"""Read 2 manifest, comparison with Read 1, adjudication rules and agreement (plan Phase 2, Tasks 1-2)."""
import pandas as pd
import json
import math
import re



def build_manifest(claims: pd.DataFrame, mrl: pd.DataFrame, mrl_source: str, pilot: pd.DataFrame,
                   stem: dict[str, str]) -> pd.DataFrame:
    """Every page holding a use row or an MRL row, minus pages already read in the pilot; one row per page."""
    pages = {(stem[c], int(p), "uses") for c, p in zip(claims["pclass"], claims["pdf_page"])}
    pages |= {(mrl_source, int(p), "mrl") for p in mrl["pdf_page"]}
    done = {(s, int(p)) for s, p in zip(pilot["source_id"], pilot["pdf_page"])}
    rows = sorted(x for x in pages if x[:2] not in done)
    man = pd.DataFrame(rows, columns=["source_id", "pdf_page", "layout"])
    man["image"] = [f"data_local/second_read/pages/{s}_p{p:03d}.png" for s, p in zip(man.source_id, man.pdf_page)]
    man.insert(0, "row", range(1, len(man) + 1))
    return man


def _sq(x) -> str:
    return re.sub(r"\s+", "", str(x)).lower()


def adjudicate(comp: pd.DataFrame) -> pd.DataFrame:
    """Fixed rules: match -> agree; a differing value the image read marked '?' that fits the script value -> script_kept;
    everything else (other differences, rows found by one read only) -> third_read."""
    def rule(r):
        if r["kind"] == "match":
            return "agree"
        if r["kind"] == "value_differs":
            img = _sq(r["image_read"])
            if "?" in img and re.fullmatch(re.escape(img).replace(r"\?", "."), _sq(r["script"])):
                return "script_kept"
        return "third_read"
    out = comp.copy()
    out["ruling"] = [rule(r) for r in out.to_dict("records")] if len(out) else []
    return out


def _mrl_key(df: pd.DataFrame) -> pd.Series:
    return df["pdf_page"].astype(str) + "|" + df["pesticide_raw"] + "|" + df["food_raw"]


def apply_corrections(claims: pd.DataFrame, mrl: pd.DataFrame, corr: pd.DataFrame
                      ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply third-read corrections (actions set | drop | add) to the raw claim and MRL tables. A target row that does
    not exist raises KeyError, so no correction is silently lost."""
    c, m = claims.copy(), mrl.copy()
    for r in corr.to_dict("records"):
        df = c if r["table"] == "claims" else m
        ids = df["row_id"] if r["table"] == "claims" else _mrl_key(df)
        if r["action"] == "add":
            row = {**json.loads(r["corrected_value"])}
            if r["table"] == "claims":
                row["row_id"] = r["row_id"]
            df = pd.concat([df, pd.DataFrame([row])], ignore_index=True).fillna("")
        else:
            hit = ids == r["row_id"]
            if not hit.any():
                raise KeyError(f"correction target not found: {r['table']} {r['row_id']}")
            if r["action"] == "drop":
                df = df[~hit].reset_index(drop=True)
            else:
                if r["field"] not in df.columns:
                    raise KeyError(f"correction field not in the {r['table']} table: {r['field']}")
                df.loc[hit, r["field"]] = r["corrected_value"]
        if r["table"] == "claims":
            c = df
        else:
            m = df
    return c, m


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score 95% interval for k agreements out of n."""
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def author_sample(claims: pd.DataFrame, mrl: pd.DataFrame, seed: int, frac: float, cap: int,
                  mrl_source: str = "fssai_ctr_compendium_2022") -> pd.DataFrame:
    """Seeded simple random sample of extracted rows (use rows and MRL rows pooled) for the author's check against the
    printed page: round(frac x rows), at most cap. One row per sampled record with its source file and PDF page."""
    c = pd.DataFrame({"record": claims["row_id"].astype(str), "source_id": "mup_" + claims["pclass"].astype(str),
                      "pdf_page": claims["pdf_page"].astype(int), "row_type": "use row",
                      "item": claims["product_raw"], "crop_or_food": claims["crop_raw"],
                      "value_extracted": "waiting period: " + claims["waiting_period_raw"].astype(str).replace("", "(blank)")})
    m = pd.DataFrame({"record": "mrl-" + mrl.index.astype(str), "source_id": mrl_source,
                      "pdf_page": mrl["pdf_page"].astype(int), "row_type": "MRL row", "item": mrl["pesticide_raw"],
                      "crop_or_food": mrl["food_raw"],
                      "value_extracted": "MRL (mg/kg): " + (mrl["mrl_mg_kg"].astype(str).mask(mrl["mrl_mg_kg"].astype(str) == "", mrl["mrl_raw"].astype(str))
                                                  if "mrl_mg_kg" in mrl else mrl["mrl_raw"].astype(str))})
    pool = pd.concat([c, m], ignore_index=True)
    n = min(cap, int(round(frac * len(pool))))
    s = pool.sample(n=n, random_state=seed).sort_values(["source_id", "pdf_page", "record"]).reset_index(drop=True)
    s.insert(0, "check_id", [f"A{i + 1:03d}" for i in range(len(s))])
    s["MATCH_Y_N"], s["NOTE"] = "", ""
    return s
