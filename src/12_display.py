"""Display items (Phase 2 Task 6): Table 1, Figure 1 (registered food uses by crop and MRL status, 20 crops with most
registered uses) and supplementary tables.

Run: python -I src/12_display.py -> outputs/table1.csv, figures/fig1_coverage.png/.svg, outputs/supp_*.csv
Palette (validated with the dataviz validator, light mode): MRL for the crop #257de0, MRL through an FSSAI group
#84b9f3, no MRL #f47230; values are printed on the bars and in Supplementary Table S1 (contrast relief).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from lmc import REPO_ROOT  # noqa: E402
from lmc.analyses import _label, table1  # noqa: E402

O, F = REPO_ROOT / "outputs", REPO_ROOT / "figures"
F.mkdir(exist_ok=True)
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)  # noqa: E731
pairs, s1, q4 = rd(O / "census_pairs.csv"), rd(O / "census_S1_crop_specific.csv"), rd(O / "q4_codex.csv")
t1 = table1(pairs, s1, q4)
t1.to_csv(O / "table1.csv", index=False)
print(t1.to_string(index=False))

# Figure 1
p = pairs.assign(lab=_label(pairs))
p = p[p.lab.isin(["registered_with_mrl", "registered_no_mrl"])]
p["seg"] = p.lab.where(p.lab == "registered_no_mrl", p.mrl_basis.map(lambda b: "group" if b == "group" else "crop"))
c = p.groupby(["crop_key", "seg"]).size().unstack(fill_value=0)
for k in ("crop", "group", "registered_no_mrl"):
    if k not in c:
        c[k] = 0
c["n"] = c.sum(axis=1)
top = c.sort_values("n", ascending=False).head(20).iloc[::-1]
names = {"cottonseed": "Cotton (seed)", "group:citrus": "Citrus (generic)", "group:food grains": "Stored food grains"}
labels = [names.get(k, k[:1].upper() + k[1:]) for k in top.index]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
fig, ax = plt.subplots(figsize=(7.0, 6.2), dpi=300)
left = [0] * len(top)
for col, colour, name in (("crop", "#257de0", "MRL set for the crop"), ("group", "#84b9f3", "MRL through an FSSAI food group"),
                          ("registered_no_mrl", "#f47230", "No MRL")):
    ax.barh(labels, top[col], left=left, color=colour, edgecolor="white", linewidth=1.0, height=0.72, label=name)
    left = [a + b for a, b in zip(left, top[col])]
for i, (n, nm) in enumerate(zip(top["n"], top["registered_no_mrl"])):
    ax.text(n + 1, i, f"{nm}/{n} without MRL ({100 * nm / n:.0f}%)", va="center", fontsize=7.5, color="#191919")
ax.set_xlabel("Registered pesticide uses (pesticide x crop pairs)", color="#191919")
ax.set_xlim(0, top["n"].max() * 1.55)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color("#999999")
ax.spines["bottom"].set_color("#999999")
ax.tick_params(colors="#191919", length=0)
ax.xaxis.grid(True, color="#e6e6e6", linewidth=0.6)
ax.set_axisbelow(True)
ax.legend(loc="lower right", frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(F / "fig1_coverage.png", dpi=300)
fig.savefig(F / "fig1_coverage.svg")
c.sort_values("n", ascending=False).reset_index().to_csv(O / "supp_S1_crops.csv", index=False)

# supplementary tables
pairs.to_csv(O / "supp_S2_pair_matrix.csv", index=False)
q4.to_csv(O / "supp_S4_codex.csv", index=False)
q3 = rd(O / "q3_pesticides.csv")
q3.to_csv(O / "supp_S6_mrl_unregistered_pesticides.csv", index=False)
print("figure and supplementary tables written")
