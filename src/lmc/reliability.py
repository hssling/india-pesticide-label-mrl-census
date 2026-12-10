"""Read 2 manifest, comparison with Read 1, adjudication rules and agreement (plan Phase 2, Tasks 1-2)."""
import pandas as pd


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
