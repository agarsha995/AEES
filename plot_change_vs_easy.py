"""
============================================================
AEES Thesis
File: plot_change_vs_easy.py

Purpose:
    Line graph of the final comparison (story_tables.py final):
    AEES with energy-first placement against EASY backfilling,
    both with power saving, in the six cases (3 windows x 2 loads).
    One line for the mean waiting time, one for the total energy.
    0% is EASY. Below 0 means AEES is better than EASY.

    The values are the exact output of story_tables.py final
    (Table 4.x in Chapter 4).

Usage:
    python3 plot_change_vs_easy.py   -> figures/results_change_vs_easy.png
============================================================
"""

import matplotlib                            # plotting library
matplotlib.use("Agg")                             # draw to a file, no window needed
import matplotlib.pyplot as plt                   # the plotting functions
from pathlib import Path                          # folder handling

CASES = ["W1, 70%", "W1, 90%", "W2, 70%", "W2, 90%", "W3, 70%", "W3, 90%"]   # x axis: the six cases
WAIT = [-2.3, -4.5, +1.3, -7.9, -0.2, -1.8]      # change in mean waiting time vs EASY (%)
ENERGY = [+3.0, -0.9, +1.6, +1.0, 0.0, -3.4]    # change in total energy vs EASY (%)
MEAN_WAIT, MEAN_ENERGY = -2.6, +0.2              # means over the six cases (%)

BLUE, ORANGE = "#2a78d6", "#eb6834"              # the two series colours (validated pair)
INK, MUTED = "#2b2f36", "#6b7280"                # text colour, axis colour


def fmt(v):                                       # value as text, without a "-0.0%"
    return "0.0%" if abs(v) < 0.05 else f"{v:+.1f}%"


def label_points(ax, x, values, others):          # writes the value next to every point
    for xi, v, o in zip(x, values, others):       # every point, with the other line's value there
        dy = 10 if v >= o else -16                # the higher point gets its label above, the lower below
        ax.annotate(fmt(v), (xi, v), textcoords="offset points", xytext=(0, dy),
                    ha="center", fontsize=8.5, color=INK)   # the value as text


def main():                                       # builds and saves the figure
    x = list(range(len(CASES)))                   # x positions of the six cases
    fig, ax = plt.subplots(figsize=(9, 4.6))      # one panel
    ax.axhline(0, color=MUTED, linewidth=1.2)     # the EASY reference line
    ax.text(len(CASES) - 0.55, 0.3, "EASY", color=MUTED, fontsize=9, ha="right")   # name the line
    for xi in (1, 3, 5):                          # shade the 90% cases (heavy load)
        ax.axvspan(xi - 0.4, xi + 0.4, color="#eef2f7", zorder=0)
    ax.plot(x, WAIT, color=BLUE, marker="o", linestyle="-", linewidth=2, markersize=7,
            label=f"Mean waiting time (mean {MEAN_WAIT:+.1f}%)")      # waiting line
    ax.plot(x, ENERGY, color=ORANGE, marker="s", linestyle="--", linewidth=2, markersize=7,
            label=f"Total energy (mean {MEAN_ENERGY:+.1f}%)")         # energy line
    label_points(ax, x, WAIT, ENERGY)             # values of the waiting line
    label_points(ax, x, ENERGY, WAIT)             # values of the energy line
    ax.set_xticks(x)                              # one tick per case
    ax.set_xticklabels(CASES, fontsize=9.5, color=INK)   # case names
    ax.set_ylabel("Change compared with EASY (%)", fontsize=10, color=INK)   # y axis title
    ax.set_title("AEES with energy-first placement compared with EASY (power saving on)",
                 fontsize=11, color=INK, loc="left")     # figure title
    ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)    # light horizontal grid
    ax.set_axisbelow(True)                        # grid behind the lines
    ax.margins(y=0.2)                             # room for the value labels
    for side in ("top", "right"):                 # no box on two sides
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):               # quiet axis lines
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED)                  # quiet tick marks
    ax.legend(fontsize=9, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)   # legend below
    fig.text(0.99, 0.01, "Shaded: 90% load.  Below 0 = better than EASY.", ha="right",
             fontsize=8.5, color=MUTED)           # reading hint
    fig.tight_layout(rect=(0, 0.03, 1, 1))        # spacing
    out = Path("figures") / "results_change_vs_easy.png"   # output file
    out.parent.mkdir(exist_ok=True)               # create figures/ if needed
    fig.savefig(out, dpi=200)                     # save in print quality
    print(f"saved {out}")                         # report


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it