# Analysis plan v1.0: registered but unregulated? A census of India's pesticide label claims against its legal residue limits

Study 24. Single author: Siddalingaiah H S (ORCID 0000-0002-4771-8285). Design approved 10 December 2026
(nexus_studies/docs/superpowers/specs/2026-12-10-pesticide-label-claims-mrl-census-design.md). This plan is frozen and
deposited on Zenodo before any census count other than the pilot crop is computed. Seed 20261210. Every later change
goes to docs/DEVIATIONS.md with its date and whether any result had been seen.

## 1. Questions

- **Q1 Census.** Every pesticide x crop label claim registered by the Central Insecticides Board and Registration
  Committee (CIB&RC) as at 2026-09-30, matched to the maximum residue limits (MRLs) of the Food Safety and Standards
  (Contaminants, Toxins and Residues) Regulations 2011, regulation 2.3.1, as at the same date, classified as
  `registered_with_mrl`, `registered_no_mrl` or `mrl_not_registered`; by pesticide class, crop and crop group.
- **Q2 The stated rule.** The number and share of registered food pairs that are `registered_no_mrl`: a test of the
  statement "in India, a pesticide cannot be registered for use on a crop without first establishing its MRL" (NAAS
  Policy Paper 136, 2025).
- **Q3 Banned and unregistered pesticides with MRLs.** Pairs `mrl_not_registered`; and, per pesticide, MRLs in force
  for pesticides with no registration on any crop, split by the CIB&RC list: banned, banned for use (export only),
  withdrawn, refused, restricted, and never registered.
- **Q4 Codex coverage of the gap.** For each `registered_no_mrl` pair, whether a Codex MRL (CXL) exists for the
  pesticide on the commodity, its subgroup or its group (Codex pesticide residues database, adoptions to CAC48,
  November 2025).
- **Q5 Waiting periods.** For registered food claims, the share whose waiting period is printed as days, as a text
  statement (for example "seed treatment: not required"), or is missing ("-", blank).
- **Q6 Change since 2013.** For the 20 pesticides the Centre for Science and Environment (CSE, January 2013) examined
  crop by crop, the crops registered without an MRL then (as printed in its Table 2 series) and now.
- **Q7 Default limits.** The `registered_no_mrl` pairs that fall under the 0.01 mg/kg default (note to regulation
  2.3.1: "Tolerance limit of 0.01 mg/kg shall apply in cases of pesticides for which MRL have not been fixed"), and
  registered uses on spices and culinary herbs set against the FSSAI order of 8 April 2024, which states that MRLs are
  fixed from field-trial data received through CIB&RC; that a pesticide registered with CIB&RC with MRLs for foods
  other than spices takes the Codex MRL for spices, or 0.1 mg/kg where Codex specifies none; and that a pesticide not
  registered with CIB&RC takes 0.1 mg/kg. For each registered spice pair without an FSSAI MRL, the applicable limit
  under the order (Codex MRL or 0.1 mg/kg) is reported.

## 2. Sources and census date

- Source register: data/source_register.csv (address, access date, SHA-256 of every archived file; 20 documents,
  all 20 archived at 10 Dec 2026).
- Census date **2026-09-30**: the official CIB&RC "Major uses of pesticides" lists on ppqs.gov.in for insecticides,
  fungicides, herbicides, plant growth regulators, bio-insecticides and bio-fungicides are all "UPTO/as on
  30.09.2026". Registered-pesticide list as on 31.03.2026 (371 names; the printed numbering 1-372 skips 277);
  banned, refused and restricted list updated 31.10.2026, used as published.
- MRL table: FSSAI compendium version VI (27.01.2022), whose regulation 2.3.1 table is identical to version V
  (19.08.2020): 1,097 entries for 219 pesticides. No final amendment to regulation 2.3.1 after it: the Gazette copies of
  the First Amendment Regulations 2024 (17.10.2024; in force 1.4.2025) and the Amendment Regulations 2026 (14.05.2026;
  in force 1.12.2026) amend regulations 2.1, 2.2 and 2.3.2 only; the 2020 and 2024 pesticide drafts and the 15.10.2026
  tea draft are drafts and are never applied (data/mrl_amendments.csv). The table is rebuilt as at 2026-09-30 and,
  as sensitivity `S2_freeze_snapshot`, as at the freeze date.
- Context documents: CSE 2013 report and NAAS Policy Paper 136 (archived); FSSAI direction of 27.04.2023 on MRLs of
  pesticides in tea (Section 16(5)) and the 08.04.2024 order on spices and culinary herbs (author copies, both scans).

## 3. Units, universe and strata

- Unit of extraction: one use row of a CIB&RC list (product heading, crop, pest, doses, waiting period); 3,331 rows at
  10 Dec 2026 (insecticides 1,431; fungicides 1,061; herbicides 438; plant growth regulators 116; bio-insecticides
  192; bio-fungicides 93).
- Unit of analysis: pesticide x crop key pair. Each active of a combination product is a separate claim; a crop cell
  naming several commodities gives one claim per commodity.
- Pesticide classes: `insecticide`, `fungicide`, `herbicide`, `pgr`, `bio_insecticide`, `bio_fungicide`.
  Biological actives are exempt from MRLs by design and never enter `registered_no_mrl`; they are counted apart.
- Strata (data/crop_map.csv): `field_crop`, `stored_product` (both categorised), and `non_food`, `animal_food`,
  `processed_food`, `broad_group`, `not_grown_in_india` (reported separately, never pooled into the categories).
  Public-health, household, locust-control and other non-food uses are `non_food`.
- Excluded from the primary census and listed as source inconsistencies: actives whose printed name is garbled
  (kind `garbled` in data/pesticide_synonyms.csv: "PYRACLOSTROBIN AL 80% WP" printed in the fungicide list p13 with
  doses that fit fosetyl-aluminium 80% WP; "Cartap Hydrofipronil ide"; "Benzoate").

## 4. Extraction (frozen code)

- CIB&RC lists: ruled tables read with PyMuPDF's table finder (src/lmc/mup.py); product headings, header rows,
  wrapped lines and bracketed headings handled as pinned by tests/test_mup.py on the real pages.
- Registered and banned lists: src/lmc/lists.py. MRL table: src/lmc/mrl.py (lettered sub-entries kept as separate
  pesticides with their parent; compound cells expanded to one row per food with the printed group kept; "*" = MRL at
  the limit of quantification; "$" = copper, deferred by the regulation to metal limits; pairs printed twice are both
  kept and flagged).
- Name maps: src/lmc/names.py with data/pesticide_synonyms.csv (ISO common names; FSSAI residue definitions mapped to
  every active they name: e.g. the dithiocarbamate entry expressed as CS2 to all nine dithiocarbamates, "Sum of
  benomyl and carbendazim" to both) and data/crop_map.csv (crop keys, strata, FSSAI group membership `groups`, and
  `processed_covers` for processed foods that are a crop's principal food form, e.g. cottonseed oil).

## 5. Category rules (src/lmc/census.py)

- A field-crop or stored-product claim is `registered_with_mrl` when an MRL exists for the same pesticide key and crop
  key in a field-crop or stored-product stratum, or on a processed food flagged `processed_covers` = yes (basis
  `crop`), or, in the primary analysis, on an FSSAI group listed for the crop (basis `group`); otherwise
  `registered_no_mrl` (basis `none`), except biologicals.
- `mrl_not_registered`: a field-crop or stored-product MRL with no claim for that pair. `registered_pesticide` reports
  whether the pesticide is on the CIB&RC registered list (Q3).
- Pairs printed twice in the MRL table: both values reported; the lower value is used where a value is compared.
- Defaults (0.01 mg/kg; 0.1 mg/kg for spices under the 2024 order) are never counted as MRLs for Q1-Q2.

## 6. Analyses and sensitivity

- Q1-Q3: counts and percentages of pairs by category, overall, by pesticide class, by crop (all crops; the 20 crops
  with most claims shown) and by FSSAI group. It is a census of published documents: no sampling, no inferential
  statistics.
- Q4: Codex database pages read per pesticide by script or web tool without bypassing any access control. If automated
  reading is refused, Q4 covers a subset declared here: the pesticides with the most `registered_no_mrl` pairs,
  together covering at least 80% of those pairs, looked up from pages saved by the author; the share covered is
  reported.
- Q5: shares of waiting-period forms (days, text, missing) among registered field-crop and stored-product claims.
- Q6: the CSE 2013 counts are taken from its tables as printed (crops registered, crops with MRLs, crops registered
  without MRLs, per pesticide) and set beside the same counts today.
- Q7: counts of `registered_no_mrl` pairs on spices and culinary herbs and elsewhere, with the order quoted verbatim.
- Sensitivity analyses: `S1_crop_specific` (group MRLs do not count as coverage); `S2_freeze_snapshot` (MRL table as at
  the freeze date); `S3_directions` (the five tea MRLs operationalised by the direction of 27 April 2023 under Section 16(5),
  data/directions_mrl.csv, count as MRLs); `S4_garbled` (garbled names mapped to the builder's reading); `S5_no_stored` (stored-product claims
  excluded).
- Optional add-on (MPRNL): included only if national pesticide-residue monitoring results by pesticide and commodity
  for at least one recent year are publicly available by 17 December 2026; otherwise the paper says it was not
  available.

## 7. Reliability

- Read 1: the scripts above. Read 2: independent transcription of every page holding a claim or an MRL from a 200-dpi
  image by a large language model (Claude Opus, `claude-opus-5-5`), one page per call, blind to Read 1
  (docs/SECOND_READ_BATCH.md); rows compared by src/lmc/second_read.py; disagreements resolved by fixed rules and a
  third read of every value taken from the image. Author check: seeded random 10% of extracted rows (seed 20261210),
  capped at 300, against the page; agreement with a Wilson 95% confidence interval.

## 8. What was seen before the freeze

- At design (10 Dec 2026): the CSE 2013 report, NAAS Policy Paper 136, the first pages of the 2026 CIB&RC lists and
  page 9 of the FSSAI compendium version II; the counts of rows, products and names reported in this plan; the list of
  pages and rows that motivated parser fixes (tests/test_mup.py).
- Pilot (Task 8): second read of a seeded sample of brinjal pages (8 of 68 use-list pages, 4 of 14 MRL pages) and the
  classifier run on brinjal only. Pilot result (10 Dec 2026): the two reads agreed on every row both found (313 of 313: 190 MRL rows and 123 use rows);
  3 rows were found by one read only (a stray header line and two public-health rows outside the census). The pilot
  found one parser defect, fixed before the freeze with a test pinned to the pages: when no waiting-period header was
  printed on a page the parser had used a column position carried from an earlier page and read the dilution column
  (for example '500 - 1000') as the waiting period (insecticide pp 11, 12, 24, 31); the column is now located on each
  page. Brinjal (classifier on brinjal only): 58 registered food pairs; 27 with an MRL (21 for brinjal, 6 through an
  FSSAI group); 31 registered without an MRL; 8 biological pairs counted apart.

## 9. Display items and reporting

- Table 1: the census (categories by pesticide class and stratum, with S1). Figure 1: coverage by crop and pesticide
  class. Table 2: actions linked to findings and the body that can act (CIB&RC; FSSAI Scientific Panel on Pesticide
  Residues). Supplement: the full pair-level matrix, both name maps, Codex matches, waiting periods, the CSE 2013
  comparison, MRLs of banned pesticides, source inconsistencies, deviations and reliability.
- Source re-check (re-fetch and re-hash every archived source) the day before submission.

## 10. Frozen files (SHA-256 of the file with LF line endings)

| File | Role | SHA-256 |
|---|---|---|
| src/lmc/census.py | category rules | 9fd10c64177b1f3570825f398ee4da00464dfd3a1d363323f2334a88b58b7a3f |
| src/lmc/mup.py | CIB&RC major-uses parser | 378f0e9247282ca21c49509020e600bb71f50fbbc1266647d53b3cb2c90252b2 |
| src/lmc/mrl.py | FSSAI MRL table and as-at rule | 4d922510887ee59dbf25816d630d8ef9f617ce3aa66df4aa5d3b1d55e071850b |
| src/lmc/lists.py | registered and banned lists | 08f728e3e399fb87a223a8d5fd4a4c8757d8f9c4f3bb30932fbe551db340961a |
| src/lmc/names.py | map lookups | f6b03770eae12c9130c741a5dccac7aaceb7b734fe83011b6946afdd6777056d |
| data/pesticide_synonyms.csv | pesticide name map | 230f3e035c793df2bb9ba17a36df1c215c3e17e2465112e189775d245e3081a1 |
| data/crop_map.csv | crop and food map | fef7ff9d988c0461305688393d3f3f503df448bf5b4ed5ebdd7fcafea13cc152 |
| data/mrl_amendments.csv | amendment register | a0a0ec0362860b4dcfbae91413da7a796a526b3fe112fa4ceadde3157019e36c |

## 11. Deviations

Any change to a frozen file, a rule or a question after the freeze is logged in docs/DEVIATIONS.md (id, date, change,
whether results had been seen, reason) and reported in the paper.
