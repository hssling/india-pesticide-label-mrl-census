# Second read (one page per call; model claude-opus-5-5)

Repository root: `D:/AI Book and Content Writer/One_Health_Nutrition_AMR_Manuscript/nexus_studies/code/india-pesticide-label-mrl-census`
Phase 2 (full read): use `outputs/second_read_manifest_full.csv` in step 1 instead of the pilot manifest; you may be
given several row numbers: read them one at a time, one page image per Read call, writing each page's CSV before
opening the next image.

1. Open `outputs/second_read_manifest.csv` and take ONLY the row number you were given (row 1 = first data row after
   the header). It names `source_id`, `pdf_page`, `layout` (`uses` or `mrl`) and `image`.
2. View the image with the Read tool. Do not open the PDF, any text extract, any other CSV, or any other file.
3. Write `data_local/second_read/out/<source_id>_p<pdf_page>.csv` (quote every field; single spaces; exactly as
   printed; no inference, no correction; "?" for an unreadable character):
   - layout `uses` (CIB&RC major uses of pesticides): columns `source_id,pdf_page,product_raw,crop_raw,pest_raw,waiting_period_raw`.
     One row per use row in the table (a crop with its pest, doses and waiting period). `product_raw` = the product
     heading printed above the row on THIS page (active ingredient(s), concentration and formulation, as printed); if
     the row comes before any heading on this page, write `(continued)`. `crop_raw` = the crop cell (join a name
     broken over lines; when a crop cell spans several pest rows, repeat it on each row). `pest_raw` = the pest cell.
     `waiting_period_raw` = the waiting-period cell exactly as printed (`-`, a number, text), empty if blank. Skip
     header rows, section titles and rows that only continue a dose or note cell.
   - layout `mrl` (FSSAI table of maximum residue limits): columns `source_id,pdf_page,pesticide_raw,food_raw,mrl_raw`.
     One row per food line. `pesticide_raw` = the insecticide name cell for that food (a lettered sub-entry such as
     `(a) Alpha Cypermethrin` gives its own name without the letter); if the food line comes before any name on this
     page, write `(continued)`. `food_raw` = the food cell. `mrl_raw` = the MRL cell exactly as printed (keep `*`,
     brackets, compound texts such as `Maize-0.05, Wheat-2 and ...`).
4. Reply with one line: rows written.
