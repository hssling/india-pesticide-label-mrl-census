"""Register, archive and text-extract the study's sources.

Reads data/source_seed.csv and writes data/source_register.csv. Files are archived as data_raw/sources/<id>.<ext>;
PDF text goes to data_local/text/<id>/pNNN.txt. A register row whose archived file still matches its sha256 is kept
as it is (provenance is never rewritten on a re-run). `local` rows are ingested from a copy already held
(none in study 24) and, where a URL is known, compared
with a fresh download: the result goes in `notes`. `author` rows are taken from data_raw/author_downloads/<id>.*;
those still missing are listed in docs/AUTHOR_DOWNLOADS.md.

Run: python -I src/01_register_sources.py [--wayback]
"""
import argparse
import datetime
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc import sources as S  # noqa: E402

PREFIX: dict = {}  # no local copies: every source is fetched from its address or saved by the author
DEST = REPO_ROOT / "data_raw" / "sources"
TEXT = REPO_ROOT / "data_local" / "text"
AUTHOR = REPO_ROOT / "data_raw" / "author_downloads"


def local_path(spec: str) -> Path:
    for pre, root in PREFIX.items():
        if spec.startswith(pre):
            return root / spec[len(pre):]
    raise ValueError(f"unknown local_path prefix: {spec}")


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wayback", action="store_true", help="request an Internet Archive snapshot of each URL")
    args = ap.parse_args(argv)
    seed = read_csv(REPO_ROOT / "data" / "source_seed.csv")
    reg_path = REPO_ROOT / "data" / "source_register.csv"
    old = read_csv(reg_path).set_index("source_id") if reg_path.exists() and reg_path.stat().st_size else None
    today = datetime.date.today().isoformat()
    rows, missing = [], []
    for _, s in seed.iterrows():
        sid, expect = s["source_id"], s["expect"]
        if old is not None and sid in old.index and old.loc[sid, "local_file"]:
            prev = old.loc[sid].to_dict()
            f = REPO_ROOT / prev["local_file"]
            if f.exists() and S.sha256_file(f) == prev["sha256"]:
                prev.update(source_id=sid, title=s["title"], url=s["url"], fetch_method=s["fetch_method"])
                rows.append(prev)
                continue
        note = s["notes"]
        dest = None
        try:
            if s["fetch_method"] == "script":
                dest = S.fetch(sid, s["url"], DEST, expect)
            elif s["fetch_method"] == "local":
                dest = S.ingest_local(sid, local_path(s["local_path"]), DEST, expect)
                if s["url"]:
                    try:
                        live = hashlib.sha256(S._download(s["url"])).hexdigest()
                        same = live == S.sha256_file(dest)
                        note = (note + "; " if note else "") + (
                            f"matches live copy at {today}" if same else f"live copy differs at {today} (sha256 {live})")
                    except Exception as exc:
                        note = (note + "; " if note else "") + f"live copy unreachable at {today} ({type(exc).__name__})"
            else:
                hits = sorted(AUTHOR.glob(f"{sid}.*")) if AUTHOR.exists() else []
                if hits:
                    dest = S.ingest_local(sid, hits[0], DEST, expect)
                else:
                    missing.append(s)
        except S.SourceError as exc:
            note = (note + "; " if note else "") + f"NOT ARCHIVED: {exc}"
        except Exception as exc:
            note = (note + "; " if note else "") + f"NOT ARCHIVED: {type(exc).__name__}: {exc}"
        r = {c: "" for c in S.REGISTER_COLUMNS}
        r.update({c: s[c] for c in ["source_id", "title", "owner", "side", "jurisdiction", "version_date", "url",
                                     "fetch_method"]})
        r["notes"] = note
        if dest is not None:
            r["local_file"] = dest.relative_to(REPO_ROOT).as_posix()
            r["sha256"] = S.sha256_file(dest)
            r["access_date"] = today
            if expect == "pdf":
                S.extract_text(sid, dest, TEXT)
            if args.wayback and s["url"]:
                r["wayback_url"] = S.wayback_save(s["url"])
        rows.append(r)
    reg = pd.DataFrame(rows)[S.REGISTER_COLUMNS]
    reg.to_csv(reg_path, index=False)
    lines = ["# Author downloads", "",
             "Save each file in a browser as data_raw/author_downloads/<source_id>.pdf, then re-run "
             "`python -I src/01_register_sources.py`.", ""]
    lines += [f"- `{m['source_id']}`: {m['title']}. {m['notes']}" for m in missing] or ["- none"]
    (REPO_ROOT / "docs" / "AUTHOR_DOWNLOADS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    problems = S.validate_register(reg)
    print(f"{len(reg)} sources, {int((reg['local_file'] != '').sum())} archived, {len(missing)} author downloads missing")
    for p in problems:
        print("PROBLEM:", p)
    for _, r in reg[reg["notes"].str.contains("NOT ARCHIVED|differs|unreachable")].iterrows():
        print("NOTE:", r["source_id"], "-", r["notes"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
