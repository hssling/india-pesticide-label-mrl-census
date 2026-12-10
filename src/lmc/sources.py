"""Source register: archive documents, guard against HTML error pages, prove versions by hash."""
from __future__ import annotations

import hashlib
import shutil
import tempfile
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import requests

from lmc import REPO_ROOT

REGISTER_COLUMNS = [
    "source_id", "title", "owner", "side", "jurisdiction", "version_date", "url",
    "access_date", "fetch_method", "local_file", "sha256", "wayback_url", "notes",
]
SIDES = {"cibrc", "fssai", "codex", "context"}
# script: the runner downloads and archives a fixed file; author: the author saves it in a browser; local: a copy
# already held from an earlier scripted download (5 Dec 2026 screen, or study 04), ingested and re-hashed.
FETCH_METHODS = {"script", "author", "local"}
USER_AGENT = "research-archiver/1.0"
TIMEOUT = 60


class SourceError(Exception):
    """A source could not be archived or verified."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sniff_kind(path: Path) -> str:
    with open(path, "rb") as fh:
        head = fh.read(8192)
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] in (b"{", b"["):
        return "json"
    low = head.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    while low.startswith(b"<!--") and b"-->" in low:  # leading comments, e.g. Drupal theme debug (ADD-10)
        low = low.split(b"-->", 1)[1].lstrip(b"\xef\xbb\xbf \t\r\n")
    if low.startswith(b"<!doctype html") or low.startswith(b"<html"):
        return "html"
    return "other"


def _download(url: str) -> bytes:
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.content


def _archive(source_id: str, src: Path, dest_dir: Path, expect: str) -> Path:
    kind = sniff_kind(src)
    if kind != expect:
        raise SourceError(f"{source_id}: expected {expect}, got {kind} (likely an error page)")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{source_id}.{expect}"
    if src.resolve() != dest.resolve():
        shutil.copyfile(src, dest)
    return dest


def fetch(source_id: str, url: str, dest_dir: Path, expect: str = "pdf") -> Path:
    data = _download(url)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "download"
        tmp.write_bytes(data)
        return _archive(source_id, tmp, dest_dir, expect)


def ingest_local(source_id: str, path: Path, dest_dir: Path, expect: str = "pdf") -> Path:
    return _archive(source_id, Path(path), dest_dir, expect)


def wayback_save(url: str) -> str:
    try:
        # The save endpoint answers 302 with the snapshot address in 'Location' (observed
        # 6 Dec 2026); older behaviour used 'Content-Location'. Do not follow the redirect.
        resp = requests.get("https://web.archive.org/save/" + url,
                            headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT,
                            allow_redirects=False)
        h = {k.lower(): v for k, v in resp.headers.items()}
        loc = h.get("content-location") or h.get("location")
        if resp.status_code < 400 and loc and "/web/" in loc:
            return "https://web.archive.org" + loc if loc.startswith("/") else loc
        return f"failed: HTTP {resp.status_code}, no snapshot location"
    except Exception as exc:  # never raises by contract
        return f"failed: {type(exc).__name__}: {exc}"


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def extract_text(source_id: str, path: Path, out_dir: Path) -> int:
    path = Path(path)
    target = Path(out_dir) / source_id
    target.mkdir(parents=True, exist_ok=True)
    if sniff_kind(path) == "html":
        parser = _TextExtractor()
        parser.feed(path.read_bytes().decode("utf-8", errors="replace"))
        (target / "p001.txt").write_text("\n".join(parser.parts), encoding="utf-8")
        return 1
    import fitz  # PyMuPDF
    with fitz.open(path) as doc:
        for i, page in enumerate(doc, start=1):
            (target / f"p{i:03d}.txt").write_text(page.get_text(), encoding="utf-8")
        return doc.page_count


def cutoff_copy_path(local_file: Path) -> Path:
    """`<id>.cutoff.<ext>` beside the archived file (plan Task 6): the archived file itself is never replaced."""
    local_file = Path(local_file)
    return local_file.with_name(f"{local_file.stem}.cutoff{local_file.suffix}")


def recheck_items(items: pd.DataFrame, root: Path, fetcher=None, save: bool = True) -> pd.DataFrame:
    """Re-fetch each item (columns id, url, local_file, sha256; local_file relative to `root` or absolute) and
    compare the sha256 of the bytes with the archived one: `unchanged`, `changed` or `unreachable` (any fetch
    error). For `changed` with `save`, the new bytes go to `cutoff_copy_path(local_file)` (an existing copy is
    kept, never rewritten) and `new_file` names it as `local_file` does; the archived file is never touched.
    `fetcher(url) -> bytes` defaults to `_download`. Returns id, old_sha256, new_sha256, status, new_file."""
    fetch_ = fetcher or _download
    rows = []
    for _, r in items.iterrows():
        old, new, status, new_file = str(r["sha256"]), "", "unreachable", ""
        try:
            data = fetch_(str(r["url"]))
        except Exception:
            data = None
        if data is not None:
            new = hashlib.sha256(data).hexdigest()
            status = "unchanged" if new == old else "changed"
            head = data[:8192].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
            if status == "changed" and (head.startswith(b"<!doctype html") or head.startswith(b"<html")) \
                    and not str(r["local_file"]).lower().endswith((".html", ".htm")):
                status = "error_page"  # an HTML page served in place of the file: never saved as a new version
            if status == "changed" and save and str(r["local_file"]).strip():
                rel = cutoff_copy_path(Path(str(r["local_file"])))
                dest = Path(root) / rel
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
                new_file = rel.as_posix()
        rows.append({"id": r["id"], "old_sha256": old, "new_sha256": new, "status": status, "new_file": new_file})
    return pd.DataFrame(rows, columns=["id", "old_sha256", "new_sha256", "status", "new_file"])


def recheck(register: pd.DataFrame, dest_dir: Path, fetcher=None, save: bool = True) -> pd.DataFrame:
    """Re-check every register row that has a URL (`script` and `local` rows alike; `recheck_items`; a changed file's
    new copy is saved beside the archived one, an HTML error page is reported as `error_page` and not saved).
    `dest_dir` is the root that relative `local_file` paths resolve against."""
    reg = register[(register["url"].astype(str).str.strip() != "") & (register["local_file"].astype(str) != "")]
    items = pd.DataFrame({"id": reg["source_id"], "url": reg["url"], "local_file": reg["local_file"],
                          "sha256": reg["sha256"]})
    out = recheck_items(items, Path(dest_dir), fetcher=fetcher, save=save)
    return out.rename(columns={"id": "source_id"})[["source_id", "old_sha256", "new_sha256", "status"]]


def validate_register(df: pd.DataFrame, root: Path = REPO_ROOT) -> list[str]:
    problems: list[str] = []
    missing = [c for c in REGISTER_COLUMNS if c not in df.columns]
    if missing:
        problems.append(f"missing columns: {missing}")
        return problems
    for sid in df.loc[df["source_id"].duplicated(keep=False), "source_id"].unique():
        problems.append(f"duplicate source_id: {sid}")
    for _, r in df.iterrows():
        sid = r["source_id"]
        if r["side"] not in SIDES:
            problems.append(f"{sid}: bad side {r['side']!r}")
        if r["fetch_method"] not in FETCH_METHODS:
            problems.append(f"{sid}: bad fetch_method {r['fetch_method']!r}")
        lf = r["local_file"]
        if lf and not r["sha256"]:
            problems.append(f"{sid}: local_file {lf} has no sha256 (no version proof)")
        if lf:
            p = Path(lf)
            if not p.is_absolute():
                p = root / p
            if not p.exists():
                problems.append(f"{sid}: local_file missing on disk: {lf}")
            elif r["sha256"] and sha256_file(p) != r["sha256"]:
                problems.append(f"{sid}: sha256 mismatch with {lf}")
    return problems
