"""
============================================================
AEES Simulation
File: plot_margin_over_time.py

Purpose:
    Thesis figure of the adaptive safety margin over time, for
    all six cases. The margin factor after every finished job is
    rebuilt from the existing AEES energy-first runs exactly as
    AEES computes it (run_extras.margin_curve). A logarithmic y
    axis shows small and very large factors in one picture.
    Nothing is simulated.

Result:
    margin_over_time.png   (upload this)

Usage (inside the AEES folder):
    python3 plot_margin_over_time.py
============================================================
"""

import matplotlib                                 # plotting library
matplotlib.use("Agg")                             # draw to a file, no window needed
import matplotlib.pyplot as plt                   # the plotting functions
from matplotlib.ticker import FuncFormatter       # plain numbers on the log axis
import pandas as pd                               # reads the files

from run_extras import CASES, load_jobs, margin_curve   # the six cases and the margin rebuild

COLORS = {"MIT": "#2a78d6", "HPC2N": "#eb6834"}   # GPU jobs blue, CPU jobs orange


def main():                                       # builds and saves the figure
    fig, axes = plt.subplots(2, 3, figsize=(16, 8.4))   # 2 loads x 3 windows
    order = [c for c in CASES if c[3] == 70] + [c for c in CASES if c[3] == 90]   # 70% row, then 90% row
    for ax, (label, wl_dir, _, _, first) in zip(axes.flat, order):   # one panel per case
        j = load_jobs(first)                      # the energy-first run of this case
        if j is None:                             # missing
            ax.set_title(f"{label}: run not found", fontsize=10, loc="left")
            continue
        pred = pd.read_csv(f"{wl_dir}/predictions.csv")[["job_id", "predicted_runtime"]]   # predictions
        if "predicted_runtime" not in j.columns:  # older runs: jobs.csv has no prediction column
            j = j.merge(pred, on="job_id", how="left")   # add each job's prediction
        for source in ("MIT", "HPC2N"):           # GPU and CPU jobs
            t, f = margin_curve(j, source)        # the curve
            if f:                                 # only if the margin was ever active
                ax.plot(t, f, color=COLORS[source], linewidth=1.3,
                        label=f"{source} ({'GPU' if source == 'MIT' else 'CPU'} jobs)")   # the line
        ax.axhline(1.0, color="#6b7280", linewidth=1, linestyle=":")   # factor 1 = raw prediction
        ax.set_yscale("log")                      # factors range from about 1 to several hundred
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))   # 1, 10, 100 instead of 10^0 ...
        ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))   # no labels on the minor ticks
        ax.set_title(f"{label} load", fontsize=10, loc="left")   # panel title
        ax.set_xlabel("Simulated time (days)", fontsize=9)       # x axis name
        ax.set_ylabel("Safety margin factor f (log scale)", fontsize=9)   # y axis name
        ax.grid(color="#e5e7eb", linewidth=0.8, which="major")   # light grid
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=8, colors="#6b7280")   # quiet ticks
    handles, names = axes.flat[0].get_legend_handles_labels()   # shared legend
    fig.legend(handles, names, loc="lower center", ncol=2, frameon=False, fontsize=10)   # below the panels
    fig.suptitle("Adaptive safety margin of AEES (energy-first) over time: 90% quantile of the last 500 "
                 "actual/predicted runtime ratios per job source (dotted: factor 1 = raw prediction)",
                 fontsize=11, x=0.01, ha="left")  # what the figure shows
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))     # spacing
    fig.savefig("margin_over_time.png", dpi=180)  # save
    print("saved margin_over_time.png  (upload it)")   # report


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it