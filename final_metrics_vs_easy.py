"""
============================================================
AEES Simulation
File: final_metrics_vs_easy.py

Purpose:
    The final comparison for all metrics: AEES with
    energy-first placement against EASY backfilling, both with
    power saving, in the six cases (3 windows x 2 loads).
    The same runs as story_tables.py final, so all numbers fit
    together.

    For every metric it shows the change compared with EASY:
      waiting time (mean, GPU jobs, 95th percentile),
      bounded slowdown, makespan, throughput,
      GPU and core utilisation, energy, energy-delay product,
      and the median error of the runtime estimates.

    Reads the existing results only; nothing is simulated.

Results:
    final_metrics.txt          readable table (upload this)
    final_metrics_table.tex    LaTeX table for Chapter 4
    final_metrics.png          one small line graph per metric

Usage (inside the AEES folder):
    python3 final_metrics_vs_easy.py
============================================================
"""

import json                                       # reads the metrics.json of every run
from pathlib import Path                          # folder and file handling

import matplotlib                                 # plotting library
matplotlib.use("Agg")                             # draw to a file, no window needed
import matplotlib.pyplot as plt                   # the plotting functions

# The six cases: label, EASY run, AEES energy-first run (both with power saving)
CASES = [("W1, 70%", "results/ps_easy_load70", "results/ps_aees_energy-first_load70"),
         ("W1, 90%", "results/ps_easy_load90", "results/ps_aees_energy-first_load90"),
         ("W2, 70%", "results/w2_ps_easy_load70", "results/w2_ps_aees_first_load70"),
         ("W2, 90%", "results/w2_ps_easy_load90", "results/w2_ps_aees_first_load90"),
         ("W3, 70%", "results/w3_ps_easy_load70", "results/w3_ps_aees_first_load70"),
         ("W3, 90%", "results/w3_ps_easy_load90", "results/w3_ps_aees_first_load90")]

# The metrics: key, name, unit, how to read it from metrics.json, True if a LOWER value is better
METRICS = [
    ("wait", "Mean waiting time", "h", lambda m: m["all"]["wait_mean_s"] / 3600, True),
    ("wait_gpu", "Mean waiting time, GPU jobs", "h", lambda m: m["gpu_jobs"]["wait_mean_s"] / 3600, True),
    ("wait_p95", "95th percentile waiting time", "h", lambda m: m["all"]["wait_p95_s"] / 3600, True),
    ("bsld", "Mean bounded slowdown", "", lambda m: m["all"]["bounded_slowdown_mean"], True),
    ("makespan", "Makespan", "d", lambda m: m["makespan_days"], True),
    ("throughput", "Throughput", "jobs/h", lambda m: m["throughput_jobs_per_h"], False),
    ("util_gpu", "GPU utilisation", "%", lambda m: 100 * m["utilization"]["gpu_all"], False),
    ("util_core", "Core utilisation", "%", lambda m: 100 * m["utilization"]["cores_all"], False),
    ("energy", "Total energy", "kWh", lambda m: m["energy"]["total_kwh"], True),
    ("edp", "Energy-delay product", "kWh x d", lambda m: m["energy"]["total_kwh"] * m["makespan_days"], True),
    ("est_err", "Median error of runtime estimates", "h",
     lambda m: m.get("estimates", {}).get("estimate_median_error_h"), True),
]


def load(run):                                    # the metrics.json of a run (None if missing)
    p = Path(run) / "metrics.json"                # the file
    return json.loads(p.read_text()) if p.exists() else None   # read it, or "missing"


def value(fn, m):                                 # one metric value, or None if it cannot be read
    try:
        return None if m is None else fn(m)       # read it
    except (KeyError, TypeError):                 # older runs may lack a field
        return None


def change(easy, aees):                           # change of AEES compared with EASY, in percent
    if easy is None or aees is None or easy == 0: # missing or not defined
        return None
    return round(100 * (aees - easy) / easy, 2)   # e.g. -4.5 means 4.5% lower than EASY (rounding removes noise)


def main():                                       # builds the table, the LaTeX table and the figure
    runs = [(label, load(e), load(a)) for label, e, a in CASES]   # read all runs
    found = [(label, e, a) for label, e, a in runs if e and a]    # cases where both runs exist
    missing = [label for label, e, a in runs if not (e and a)]    # cases that could not be read
    labels = [label for label, _, _ in found]     # case names, in order

    rows = []                                     # one row per metric
    for key, name, unit, fn, lower_better in METRICS:   # every metric
        easy = [value(fn, e) for _, e, _ in found]      # EASY value in each case
        aees = [value(fn, a) for _, _, a in found]      # AEES value in each case
        ch = [change(x, y) for x, y in zip(easy, aees)]  # change in each case
        valid = [c for c in ch if c is not None]        # the changes that exist
        mean = sum(valid) / len(valid) if valid else None   # mean change over the cases
        better = sum(1 for c in valid if (c < -0.05 if lower_better else c > 0.05))   # cases where AEES is better
        worse = sum(1 for c in valid if (c > 0.05 if lower_better else c < -0.05))    # cases where AEES is worse
        rows.append((key, name, unit, lower_better, easy, aees, ch, mean, better, worse))

    # ---- readable text table ----
    lines = ["AEES energy-first vs EASY, both with power saving (change in %, negative = lower than EASY)", ""]
    if missing:                                   # report cases that were skipped
        lines.append("Missing runs, skipped: " + ", ".join(missing))
        lines.append("")
    head = f"{'Metric':36}" + "".join(f"{l:>10}" for l in labels) + f"{'mean':>9}{'better':>8}{'worse':>7}"
    lines += [head, "-" * len(head)]              # table head
    for key, name, unit, lb, easy, aees, ch, mean, better, worse in rows:   # one line per metric
        cells = "".join(f"{c:>+9.1f}%" if c is not None else f"{'-':>10}" for c in ch)
        m = f"{mean:>+8.1f}%" if mean is not None else f"{'-':>9}"
        lines.append(f"{name + (' (higher is better)' if not lb else ''):36}{cells}{m}{better:>8}{worse:>7}")
    lines += ["", "Values (EASY / AEES energy-first)", ""]
    for key, name, unit, lb, easy, aees, ch, mean, better, worse in rows:   # the raw values too
        pairs = "  ".join(f"{l}: {x:.2f}/{y:.2f}" if x is not None and y is not None else f"{l}: -"
                          for l, x, y in zip(labels, easy, aees))
        lines.append(f"{name} [{unit}]  {pairs}")
    text = "\n".join(lines) + "\n"                # the complete text
    Path("final_metrics.txt").write_text(text)    # save it
    print(text)                                   # and show it

    # ---- LaTeX table ----
    tex = [r"\begin{tabular}{l" + "r" * len(labels) + "r}", r"    \toprule",
           "    \\textbf{Metric} & " + " & ".join(f"\\textbf{{{l.replace('%', chr(92) + '%')}}}" for l in labels)
           + r" & \textbf{Mean} \\", r"    \midrule"]  # head of the table
    for key, name, unit, lb, easy, aees, ch, mean, better, worse in rows:   # one row per metric
        cells = " & ".join(f"${c:+.1f}\\%$" if c is not None else "--" for c in ch)
        m = f"${mean:+.1f}\\%$" if mean is not None else "--"
        star = "$^\\ast$" if not lb else ""          # mark metrics where higher is better
        tex.append(f"    {name}{star} & {cells} & {m} \\\\")
    tex += [r"    \bottomrule", r"\end{tabular}"]
    Path("final_metrics_table.tex").write_text("\n".join(tex) + "\n")   # save it

    # ---- figure: one small line graph per metric ----
    n = len(rows)                                 # number of panels
    cols = 4                                      # panels per row
    rws = (n + cols - 1) // cols                  # rows of panels
    fig, axes = plt.subplots(rws, cols, figsize=(15, 3.8 * rws))   # the grid
    x = list(range(len(labels)))                  # x positions of the cases
    for ax, (key, name, unit, lb, easy, aees, ch, mean, better, worse) in zip(axes.flat, rows):
        ys = [c if c is not None else float("nan") for c in ch]   # missing values leave a gap
        good = [(c is not None) and ((c < -0.05) if lb else (c > 0.05)) for c in ch]   # clearly better than EASY?
        ax.axhline(0, color="#6b7280", linewidth=1)   # the EASY line
        ax.plot(x, ys, color="#2a78d6", marker="o", linewidth=2, markersize=6)   # the change line
        for xi, y, g in zip(x, ys, good):         # colour the better points
            if y == y and g:                      # (y == y is False for a gap)
                ax.plot(xi, y, marker="o", markersize=9, markerfacecolor="none",
                        markeredgecolor="#008300", markeredgewidth=1.6)   # ring = better than EASY
        sub = "lower is better" if lb else "higher is better"   # how to read this panel
        mtxt = f"mean {mean:+.1f}%" if mean is not None else "mean -"   # mean change
        ax.set_title(f"{name}\n({sub}; {mtxt})", fontsize=9, loc="left", color="#2b2f36")
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)   # light grid
        ax.set_axisbelow(True)                    # grid behind the line
        ax.margins(y=0.25)                        # room around the line
        lo, hi = ax.get_ylim()                    # current range of the y axis
        ax.set_ylim(min(lo, -1.0), max(hi, 1.0))  # at least -1% to +1%, so a flat line reads as 'no change'
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=8, colors="#6b7280")   # quiet ticks
        ax.set_xlabel("Case (window, load)", fontsize=8.5, color="#2b2f36")   # x axis name
        ax.set_ylabel("Change vs EASY (%)", fontsize=8.5, color="#2b2f36")     # y axis name
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)   # case names
    for ax in list(axes.flat)[n:]:                # hide unused panels
        ax.set_visible(False)
    fig.suptitle("AEES with energy-first placement vs EASY backfilling (both with power saving): "
                 "change compared with EASY in the six cases", fontsize=12, x=0.01, ha="left",
                 color="#2b2f36")             # which scheduler is compared with which
    fig.text(0.99, 0.005, "Ring = better than EASY in that case", ha="right", fontsize=8.5, color="#6b7280")
    fig.tight_layout(rect=(0.01, 0.02, 1, 0.97))     # spacing
    fig.savefig("final_metrics.png", dpi=180)     # save
    print("saved final_metrics.txt, final_metrics_table.tex, final_metrics.png")   # report
    print("Upload final_metrics.txt and final_metrics.png")   # what to send back


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it