"""Pre-submission source re-check (analysis plan section 9): re-fetch every registered source that has an address and
compare its SHA-256 with the register. Read-only for the archive: downloads go to a temporary folder and are deleted.

Run: python -I src/14_source_recheck.py      writes outputs/source_recheck.csv (same | changed | not fetched)
"""
import datetime
import hashlib
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (research source re-check)"}


def fetch(url: str, dest: Path) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r, open(dest, "wb") as f:
        f.write(r.read())
    return hashlib.sha256(dest.read_bytes()).hexdigest()


def main() -> None:
    reg = pd.read_csv(REPO_ROOT / "data" / "source_register.csv", dtype=str, keep_default_na=False)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for r in reg.to_dict("records"):
            status, new = "no address (author copy)", ""
            if r["url"]:
                try:
                    new = fetch(r["url"], Path(tmp) / "f")
                    html = (Path(tmp) / "f").read_bytes()[:512].lstrip().startswith(b"<")
                    status = ("same" if new == r["sha256"] else
                              "not fetched (web page returned instead of the file; archived copy used)" if html else "changed")
                except Exception as e:                      # refused, moved or offline: reported, never retried
                    status = f"not fetched ({type(e).__name__})"
            rows.append({"source_id": r["source_id"], "status": status, "sha256_register": r["sha256"],
                         "sha256_now": new, "checked": datetime.date.today().isoformat()})
    out = pd.DataFrame(rows)
    out.to_csv(REPO_ROOT / "outputs" / "source_recheck.csv", index=False)
    print(out.status.value_counts().to_string())


if __name__ == "__main__":
    main()
