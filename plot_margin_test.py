"""
============================================================
AEES Thesis
File: plot_margin_test.py

Purpose:
    Line graphs of the margin test (Chapter 4, Figure
    "AEES with energy-first placement and three margins").
    AEES with energy-first placement is run with the raw
    prediction (factor 1.0), a fixed margin (factor 1.5) and
    the adaptive margin. Every value is the change compared
    with EASY (both with power saving) in the six cases.
    All values are the exact output of run_extras.py
    (extras_results.txt); the means match Table tab:res-margin.

Usage:
    python3 plot_margin_test.py   -> figures/results_margin_test.png
============================================================
"""

import matplotlib                                 # plotting library
matplotlib.use("Agg")                             # draw to a file, no window needed
import matplotlib.pyplot as plt                   # the plotting functions
from pathlib import Path                          # folder handling

CASES = ["W1\n70%", "W1\n90%", "W2\n70%", "W2\n90%", "W3\n70%", "W3\n90%"]   # x axis: the six cases
NAMES = ["Raw prediction (x1.0)", "Fixed margin (x1.5)", "Adaptive margin (AEES)"]   # the three variants
COLORS = {NAMES[0]: "#eb6834", NAMES[1]: "#1baf7a", NAMES[2]: "#2a78d6"}   # one colour per variant
MARKERS = {NAMES[0]: "s", NAMES[1]: "^", NAMES[2]: "o"}   # one marker per variant, so colour is not needed
STYLES = {NAMES[0]: "--", NAMES[1]: "--", NAMES[2]: "-"}  # AEES solid, the two test variants dashed

# Panel title, change vs EASY in % per case for each variant, mean per variant (Table tab:res-margin)
PANELS = [
    ("Mean waiting time", {
        NAMES[0]: [-0.3, -7.1, 6.3, -7.0, 3.1, 3.5],
        NAMES[1]: [-3.7, -4.7, 12.6, -4.0, 1.2, 1.3],
        NAMES[2]: [-2.3, -4.5, 1.3, -7.9, -0.2, -1.8]},
     {NAMES[0]: -0.3, NAMES[1]: 0.4, NAMES[2]: -2.6}),
    ("Mean bounded slowdown", {
        NAMES[0]: [1.0, -4.3, 11.0, 9.9, -11.9, 2.3],
        NAMES[1]: [-5.1, -4.3, 13.7, 1.2, -5.9, 3.6],
        NAMES[2]: [-16.4, -3.2, 4.4, -9.9, -5.4, -2.2]},
     {NAMES[0]: 1.3, NAMES[1]: 0.5, NAMES[2]: -5.4}),
    ("Total energy", {
        NAMES[0]: [1.6, 1.0, 1.5, 0.6, -0.4, 0.3],
        NAMES[1]: [3.0, -0.3, 1.3, 0.7, -3.2, -2.4],
        NAMES[2]: [3.0, -0.9, 1.6, 1.0, 0.0, -3.4]},
     {NAMES[0]: 0.8, NAMES[1]: -0.2, NAMES[2]: 0.2}),
]


def main():                                       # builds and saves the figure
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.4))   # one panel per metric
    x = list(range(len(CASES)))                   # x positions of the cases
    for ax, (title, data, means) in zip(axes, PANELS):   # one panel per metric
        ax.axhline(0, color="#6b7280", linewidth=1.3, label="EASY (0 = no change)")   # the EASY line
        for xi in (1, 3, 5):                      # shade the 90% cases
            ax.axvspan(xi - 0.4, xi + 0.4, color="#eef2f7", zorder=0)
        for name in NAMES:                        # one line per variant
            ax.plot(x, data[name], color=COLORS[name], marker=MARKERS[name], linestyle=STYLES[name],
                    linewidth=2.6 if name == NAMES[2] else 1.8, markersize=7,
                    label=name, zorder=3 if name == NAMES[2] else 2)   # AEES drawn on top
        mean_text = "   ".join(f"{n.split(' (')[0].split(' margin')[0]}: {means[n]:+.1f}%"
                               for n in NAMES)    # e.g. "Raw prediction: -0.3%   Fixed: +0.4% ..."
        ax.set_title(f"{title} (lower is better)", fontsize=11, loc="left", color="#2b2f36")   # panel title
        ax.text(0.0, -0.36, f"Mean change vs EASY:  {mean_text}", transform=ax.transAxes,
                fontsize=8.5, color="#2b2f36")    # the means of Table tab:res-margin under the panel
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels(CASES, fontsize=9)     # case names
        ax.set_xlabel("Case (window, load)", fontsize=9.5)   # x axis name
        ax.set_ylabel("Change vs EASY (%)", fontsize=9.5)    # y axis name
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)    # light grid
        ax.set_axisbelow(True)                    # grid behind the lines
        ax.margins(y=0.12)                        # room around the lines
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=9, colors="#4b5563")   # readable ticks
    handles, names = axes[0].get_legend_handles_labels()   # shared legend
    fig.legend(handles, names, loc="lower center", ncol=4, frameon=False, fontsize=11)   # below the panels
    fig.suptitle("Margin test: AEES (energy-first) with three safety margins, change compared with EASY "
                 "(both with power saving; shaded = 90% load)", fontsize=12.5, x=0.01, ha="left")   # what vs what
    fig.tight_layout(rect=(0, 0.08, 1, 0.95))     # spacing
    out = Path("figures") / "results_margin_test.png"   # output file
    out.parent.mkdir(exist_ok=True)               # create figures/ if needed
    fig.savefig(out, dpi=200)                     # save in print quality
    print(f"saved {out}")                         # report


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it