"""
============================================================
AEES Thesis
File: plot_all_metrics.py

Purpose:
    Figure of all metrics: change of AEES with energy-first
    placement compared with EASY (both with power saving) in
    the six cases. Values are the exact output of
    final_metrics_vs_easy.py (final_metrics.txt).

Usage:
    python3 plot_all_metrics.py   -> figures/results_all_metrics.png
============================================================
"""

import matplotlib                                 # plotting library
matplotlib.use("Agg")                             # draw to a file, no window needed
import matplotlib.pyplot as plt                   # the plotting functions
from pathlib import Path                          # folder handling

CASES = ["W1\n70%", "W1\n90%", "W2\n70%", "W2\n90%", "W3\n70%", "W3\n90%"]   # x axis: the six cases

# name, True if lower is better, change vs EASY in % per case (from final_metrics.txt)
ROWS = [
    ("Mean waiting time", True, [-2.3, -4.5, +1.3, -7.9, -0.2, -1.8]),
    ("Mean waiting time, GPU jobs", True, [-2.3, -4.6, +1.3, -8.0, -0.3, -1.7]),
    ("95th percentile waiting time", True, [+0.1, +0.6, -21.4, +5.5, +0.1, +6.2]),
    ("Mean bounded slowdown", True, [-16.4, -3.2, +4.4, -9.9, -5.4, -2.2]),
    ("Median error of runtime estimates", True, [-50.0, -49.7, -57.5, -58.3, -10.4, -15.3]),
    ("Makespan", True, [-0.3, 0.0, 0.0, 0.0, 0.0, 0.0]),
    ("Throughput", False, [+0.3, 0.0, 0.0, 0.0, 0.0, 0.0]),
    ("GPU utilisation", False, [+0.3, 0.0, 0.0, 0.0, 0.0, 0.0]),
    ("Core utilisation", False, [+0.3, 0.0, 0.0, 0.0, 0.0, 0.0]),
    ("Total energy", True, [+3.0, -0.9, +1.6, +1.0, 0.0, -3.4]),
    ("Energy-delay product", True, [+2.6, -0.9, +1.6, +1.0, 0.0, -3.4]),
]

MEANS = {"Mean waiting time": -2.6, "Mean waiting time, GPU jobs": -2.6,
         "95th percentile waiting time": -1.5, "Mean bounded slowdown": -5.4,
         "Median error of runtime estimates": -40.2, "Makespan": -0.1, "Throughput": +0.1,
         "GPU utilisation": +0.1, "Core utilisation": +0.1, "Total energy": +0.2,
         "Energy-delay product": +0.2}            # means computed from unrounded values (final_metrics.txt)

BLUE, GREEN, MUTED, INK = "#2a78d6", "#008300", "#6b7280", "#2b2f36"   # line, "better" ring, axes, text


def main():                                       # builds and saves the figure
    cols, rws = 4, 3                              # 11 panels in a 4 x 3 grid
    fig, axes = plt.subplots(rws, cols, figsize=(15, 11.5))   # the grid
    x = list(range(len(CASES)))                   # x positions of the cases
    for ax, (name, lower_better, ch) in zip(axes.flat, ROWS):   # one panel per metric
        mean = MEANS[name]                        # mean change, exact from final_metrics.txt
        ax.axhline(0, color=MUTED, linewidth=1)   # the EASY line
        for xi in (1, 3, 5):                      # shade the 90% cases
            ax.axvspan(xi - 0.4, xi + 0.4, color="#eef2f7", zorder=0)
        ax.plot(x, ch, color=BLUE, marker="o", linewidth=2, markersize=5.5)   # the change line
        for xi, c in zip(x, ch):                  # ring the cases where AEES is clearly better
            if (c < -0.05) if lower_better else (c > 0.05):
                ax.plot(xi, c, marker="o", markersize=9, markerfacecolor="none",
                        markeredgecolor=GREEN, markeredgewidth=1.6)
        sub = "lower is better" if lower_better else "higher is better"   # how to read the panel
        ax.set_title(f"{name}\n({sub}; mean {mean:+.1f}%)", fontsize=9, loc="left", color=INK)
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)   # light grid
        ax.set_axisbelow(True)                    # grid behind the line
        ax.margins(y=0.25)                        # room around the line
        lo, hi = ax.get_ylim()                    # current y range
        ax.set_ylim(min(lo, -1.0), max(hi, 1.0))  # at least -1% to +1%: a flat line reads as 'no change'
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=8, colors=MUTED) # quiet ticks
        ax.set_xlabel("Case (window, load)", fontsize=8.5, color="#2b2f36")   # x axis name
        ax.set_ylabel("Change vs EASY (%)", fontsize=8.5, color="#2b2f36")     # y axis name
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels(CASES, fontsize=8)     # case names
    for ax in list(axes.flat)[len(ROWS):]:        # hide the unused panel
        ax.set_visible(False)
    fig.suptitle("AEES with energy-first placement vs EASY backfilling (both with power saving): "
                 "change compared with EASY in the six cases", fontsize=12, x=0.01, ha="left",
                 color="#2b2f36")             # which scheduler is compared with which
    fig.text(0.99, 0.005, "Green ring = better than EASY in that case.  Shaded = 90% load.",
             ha="right", fontsize=8.5, color=MUTED)   # reading hint
    fig.tight_layout(rect=(0.01, 0.02, 1, 0.97))     # spacing
    out = Path("figures") / "results_all_metrics.png"   # output file
    out.parent.mkdir(exist_ok=True)               # create figures/ if needed
    fig.savefig(out, dpi=200)                     # save in print quality
    print(f"saved {out}")                         # report


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it