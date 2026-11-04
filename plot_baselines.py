"""
============================================================
AEES Thesis
File: plot_baselines.py

Purpose:
    Line graphs of the comparison with the UARP-, ASA- and
    EcoSched-style versions (Chapter 4). Values are the exact
    output of run_baselines.py (baselines_results.txt); the
    estimate errors come from estimate_errors_fixed.py, which
    measures every scheduler on the same jobs.

Usage:
    python3 plot_baselines.py   -> figures/results_baselines.png
============================================================
"""

import matplotlib                                 # plotting library
matplotlib.use("Agg")                             # draw to a file, no window needed
import matplotlib.pyplot as plt                   # the plotting functions
from pathlib import Path                          # folder handling

CASES = ["W1\n70%", "W1\n90%", "W2\n70%", "W2\n90%", "W3\n70%", "W3\n90%"]   # x axis: the six cases
NAMES = ["AEES energy-first", "UARP-style", "ASA-style", "EcoSched-style"]   # the compared schedulers
COLORS = {"AEES energy-first": "#2a78d6", "UARP-style": "#eb6834",        # one fixed colour per scheduler
          "ASA-style": "#1baf7a", "EcoSched-style": "#e87ba4", "EASY": "#6b7280"}
MARKERS = {"AEES energy-first": "o", "UARP-style": "s", "ASA-style": "^",  # one marker per scheduler,
           "EcoSched-style": "D", "EASY": "x"}    # so identity never depends on colour alone

# Panels: title, y label, True = change vs EASY (EASY is the 0 line), values per scheduler
PANELS = [
    ("Mean waiting time (lower is better)", "Change vs EASY (%)", True, {
        "AEES energy-first": [-2.3, -4.5, 1.3, -7.9, -0.2, -1.8], "UARP-style": [-1.6, 6.2, 3.1, 1.2, 0.1, 3.8],
        "ASA-style": [-9.1, -4.0, -5.0, -4.4, 9.3, -2.6], "EcoSched-style": [-5.7, -0.2, 0.6, 5.5, 8.3, -1.2]}),
    ("Mean bounded slowdown (lower is better)", "Change vs EASY (%)", True, {
        "AEES energy-first": [-16.4, -3.2, 4.4, -9.9, -5.4, -2.2], "UARP-style": [-8.9, 3.3, 4.1, 8.1, -6.0, 6.3],
        "ASA-style": [-20.8, 1.1, -2.3, 0.3, 8.7, -4.8], "EcoSched-style": [-20.2, -0.6, 2.5, 7.7, 2.5, 3.3]}),
    ("Total energy (lower is better)", "Change vs EASY (%)", True, {
        "AEES energy-first": [3.0, -0.9, 1.6, 1.0, 0.0, -3.4], "UARP-style": [-0.2, 0.4, -0.2, 0.2, 0.1, 0.1],
        "ASA-style": [1.9, 0.2, 0.3, 0.0, 0.0, 0.1], "EcoSched-style": [0.1, -2.2, -0.4, -2.2, -1.6, -1.3]}),
    ("Energy-delay product (lower is better)", "Change vs EASY (%)", True, {
        "AEES energy-first": [2.6, -0.9, 1.6, 1.0, 0.0, -3.4], "UARP-style": [-0.5, -1.6, -0.2, 0.2, 0.1, 0.1],
        "ASA-style": [1.3, 0.1, 0.3, -0.1, 0.0, 0.1], "EcoSched-style": [-0.4, -3.8, -0.4, -2.2, -1.6, -1.3]}),
    ("Median error of runtime estimates (lower is better)", "Change vs EASY (%)", True, {
        "AEES energy-first": [-50.3, -50.0, -59.9, -60.8, -31.6, -35.3], "UARP-style": [0, 0, 0, 0, -0.1, -0.1],
        "ASA-style": [-52.0, -51.7, -66.6, -66.6, -31.2, -31.4], "EcoSched-style": [0, 0, 0, 0, 0, 0]}),
    ("Jobs running longer than planned (lower is better)", "Share of jobs (%)", False, {
        "EASY": [9.4, 9.4, 6.0, 6.0, 5.0, 5.0],
        "AEES energy-first": [16.7, 16.7, 15.3, 15.3, 14.8, 14.9], "UARP-style": [10.4, 10.4, 6.5, 6.5, 5.1, 5.1],
        "ASA-style": [30.8, 30.8, 26.4, 26.4, 30.3, 30.3], "EcoSched-style": [9.4, 9.4, 6.0, 6.0, 5.0, 5.0]}),
    ("Reserved jobs started later than promised (lower is better)", "Share of reserved jobs (%)", False, {
        "EASY": [12.4, 9.7, 43.9, 39.1, 67.8, 67.3],
        "AEES energy-first": [54.9, 59.5, 74.2, 74.2, 97.6, 97.5], "UARP-style": [56.0, 64.5, 65.5, 69.1, 91.1, 89.5],
        "ASA-style": [94.1, 97.3, 97.3, 99.1, 99.8, 99.8], "EcoSched-style": [14.5, 6.7, 42.5, 39.2, 69.1, 70.4]}),
    ("Makespan (lower is better)", "Change vs EASY (%)", True, {
        "AEES energy-first": [-0.3, 0.0, 0.0, 0.0, 0.0, 0.0], "UARP-style": [-0.3, -2.0, -0.1, -0.1, 0.0, 0.0],
        "ASA-style": [-0.6, -0.1, 0.0, -0.1, 0.0, 0.0], "EcoSched-style": [-0.5, -1.6, 0.1, -0.1, 0.0, 0.0]}),
]


def main():                                       # builds and saves the figure
    fig, axes = plt.subplots(2, 4, figsize=(17, 9.4))   # 8 panels, 2 rows of 4
    x = list(range(len(CASES)))                   # x positions of the cases
    for ax, (title, ylabel, relative, data) in zip(axes.flat, PANELS):   # one panel per metric
        if relative:                              # change vs EASY: EASY is the zero line
            ax.axhline(0, color=COLORS["EASY"], linewidth=1.2)
        for xi in (1, 3, 5):                      # shade the 90% cases
            ax.axvspan(xi - 0.4, xi + 0.4, color="#eef2f7", zorder=0)
        for name in (["EASY"] if "EASY" in data else []) + NAMES:   # EASY first where it is a line
            style = ":" if name == "EASY" else ("-" if name == "AEES energy-first" else "--")   # AEES solid
            width = 2.6 if name == "AEES energy-first" else 1.8   # AEES drawn a little stronger
            ax.plot(x, data[name], color=COLORS[name], marker=MARKERS[name], linestyle=style,
                    linewidth=width, markersize=6, label=name)   # the line
        ax.set_title(title, fontsize=9.5, loc="left", color="#2b2f36")   # panel title
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels(CASES, fontsize=8)     # case names
        ax.set_xlabel("Case (window, load)", fontsize=8.5)   # x axis name
        ax.set_ylabel(ylabel, fontsize=8.5)       # y axis name
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)    # light grid
        ax.set_axisbelow(True)                    # grid behind the lines
        ax.margins(y=0.12)                        # room around the lines
        if relative:                              # change panels: at least -1 % to +1 %
            lo, hi = ax.get_ylim()
            ax.set_ylim(min(lo, -1.0), max(hi, 1.0))
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=8, colors="#6b7280")   # quiet ticks
    handles, names = axes.flat[5].get_legend_handles_labels()   # legend from a panel that includes EASY
    fig.legend(handles, names, loc="lower center", ncol=len(names), frameon=False, fontsize=10)   # shared legend
    fig.suptitle("AEES (energy-first) compared with UARP-, ASA- and EcoSched-style versions and EASY "
                 "(all with power saving; shaded = 90% load)", fontsize=12, x=0.01, ha="left")   # what vs what
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))     # spacing
    out = Path("figures") / "results_baselines.png"   # output file
    out.parent.mkdir(exist_ok=True)               # create figures/ if needed
    fig.savefig(out, dpi=200)                     # save in print quality
    print(f"saved {out}")                         # report


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it