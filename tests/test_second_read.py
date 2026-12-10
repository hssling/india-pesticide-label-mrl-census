import pandas as pd

from lmc.second_read import compare_rows


def test_compare_rows_classifies_agreement_and_differences():
    a = pd.DataFrame({"pdf_page": [5, 5, 5], "product_raw": ["Beta-cyfluthrin 02.45 % SC", "X 5 % EC", "Y 1 % SL"],
                      "crop_raw": ["Cotton", "Rice (Paddy)", "Tea"], "waiting_period_raw": ["20", "15", "-"]})
    b = pd.DataFrame({"pdf_page": [5, 5, 5], "product_raw": ["Beta-cyfluthrin 02.45% SC", "X 5 % EC", "Z 2 % WG"],
                      "crop_raw": ["Cotton", "Rice  (Paddy)", "Tea"], "waiting_period_raw": ["20", "21", "7"]})
    out = compare_rows(a, b, ["pdf_page", "product_raw", "crop_raw"], "waiting_period_raw")
    kinds = dict(zip(out["product_raw"], out["kind"]))
    assert kinds["Beta-cyfluthrin 02.45 % SC"] == "match"          # spacing differences do not count
    assert kinds["X 5 % EC"] == "value_differs"
    assert kinds["Y 1 % SL"] == "missing_in_image_read" and kinds["Z 2 % WG"] == "missing_in_script"
