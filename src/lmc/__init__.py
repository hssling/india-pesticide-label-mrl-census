"""Study 24: India's pesticide label claims (CIB&RC) against its legal residue limits (FSSAI)."""
from pathlib import Path

SEED = 20261210
CENSUS_DATE = "2026-09-30"   # official CIB&RC "Major uses" editions: UPTO 30.09.2026
REPO_ROOT = Path(__file__).resolve().parents[2]
FREEZE_DATE = "2026-12-10"   # analysis plan frozen; the S2_freeze_snapshot MRL table is taken as at this date
