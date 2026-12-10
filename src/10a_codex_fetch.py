"""Archive the Codex pesticide residues database (codex.fao.org; adoptions to CAC49, July 2026): the pesticide index and
every pesticide-details page, plain HTTP GET, one request per second, no access control bypassed.

Run: python -I src/10a_codex_fetch.py -> data_raw/codex/*.html, data/codex_pages.csv (url, file, sha256, accessed)
"""
import hashlib
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402

BASE = "https://codex.fao.org"
DIR = REPO_ROOT / "data_raw" / "codex"
idx = (DIR / "pesticide_index.html").read_text(encoding="utf-8", errors="ignore")
links = re.findall(r'href="(/codex-texts/[^"]*pesticide-details\?pestId=([0-9a-f-]+))"[^>]*>\s*([^<]+?)\s*<', idx)
rows = [{"url": BASE + "/codex-texts/codex-online-databases/pesticides-residues/pesticide-index", "file": "pesticide_index.html",
         "codex_name": "", "pest_id": ""}]
for path, pid, name in links:
    f = DIR / f"pest_{pid}.html"
    if not f.exists():
        subprocess.run(["curl", "-s", "-L", "--max-time", "90", "-A", "Mozilla/5.0 (research audit)", "-o", str(f), BASE + path],
                       check=True)
        time.sleep(1)
    rows.append({"url": BASE + path, "file": f.name, "codex_name": name.strip(), "pest_id": pid})
df = pd.DataFrame(rows)
df["sha256"] = [hashlib.sha256((DIR / f).read_bytes()).hexdigest() for f in df.file]
df["accessed"] = date.today().isoformat()
df.to_csv(REPO_ROOT / "data" / "codex_pages.csv", index=False)
print(len(df) - 1, "pesticide pages archived")
