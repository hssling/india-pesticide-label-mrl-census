# Registered but unregulated? A census of India's pesticide label claims against its legal residue limits

Pre-registration (v0.1.0, analysis plan v1.0 frozen 10 December 2026): https://doi.org/10.5281/zenodo.25036275.
Code, data and results: v1.0.2 https://doi.org/10.5281/zenodo.25091533 (v1.0.1: https://doi.org/10.5281/zenodo.25044776; v1.0.0: https://doi.org/10.5281/zenodo.25042720). All versions (concept DOI): https://doi.org/10.5281/zenodo.25036274.

Code, derived data and outputs for a study by Siddalingaiah H S.

**Status (v1.0.2):** census complete. Every pesticide x crop use registered by India's Central Insecticides Board and
Registration Committee (CIB&RC "Major uses of pesticides", as on 30.09.2026) matched to the maximum residue limits
(MRLs) of FSSAI regulation 2.3.1 in force on the same date: 915 of 1,689 registered food pairs (54.2%) have no MRL for
the crop. Changes after the pre-registration are logged in `docs/DEVIATIONS.md` (DEV-1 to DEV-9).

## Run

    python -I -m pytest -q                       # 105 tests, including: outputs equal a fresh run on current inputs
    python -I src/09_census.py                   # Q1-Q3 census and sensitivity analyses S1-S6
    python -I src/10_codex.py                    # Q4 Codex coverage (from the archived Codex pages in data_raw/codex)
    python -I src/11_q5_q7.py                    # Q5 waiting periods, Q6 CSE 2013, Q7 default limits
    python -I src/12_display.py                  # Table 1, Figure 1, supplementary tables

Source PDFs are not redistributed: `data/source_register.csv` gives the address, access date and SHA-256 of each;
`src/01_register_sources.py` re-fetches and checks them.

## Layout

| Path | Content |
|---|---|
| `docs/ANALYSIS_PLAN.md` | Frozen analysis plan (v1.0) |
| `docs/DEVIATIONS.md` | Every later change, dated, with whether results had been seen |
| `data/` | Source register, name maps, corrections (`corrections.csv`), third-read decisions, Codex extracts, CSE 2013 tables |
| `src/` | Extraction (`lmc/mup.py`, `lmc/mrl.py`), classifier (`lmc/census.py`), analyses (`lmc/analyses.py`, `lmc/codex.py`), runners |
| `outputs/` | Pair-level census, summaries, sensitivity analyses, reliability, Codex matches, supplementary tables |
| `figures/` | Figure 1 (PNG, SVG) |
| `tests/` | Tests pinned to the source pages and to the published outputs |

## Licence

Code: MIT (`LICENSE`). Derived data and outputs: CC BY 4.0 (`LICENSE-DATA`).

## Citation

See `CITATION.cff`.
