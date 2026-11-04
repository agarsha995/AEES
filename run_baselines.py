"""
============================================================
AEES Simulation
File: run_baselines.py

Purpose:
    The comparison Prof. Li asked for: AEES (energy-first)
    against simplified UARP-, ASA- and EcoSched-style versions
    (baselines_sim.py) and EASY, in the same six cases
    (3 windows x 70% / 90% load), all with power saving.

    1. Runs the 18 new simulations (existing ones are reused).
    2. Reads them together with the existing EASY and AEES
       energy-first runs.
    3. Writes the comparison table, a LaTeX table and line
       graphs (x axis: case, y axis: change compared with EASY).

Results:
    baselines_results.txt     readable table (upload this)
    baselines_table.tex       LaTeX table for Chapter 4
    baselines_compare.png     line graphs (upload this)

Usage (inside the AEES folder):
    python3 run_baselines.py --parallel 3
    (about as long as the earlier window runs; existing
     results are reused, so it can be restarted at any time)
============================================================
"""

import argparse                                   # reads the command-line options
import json                                       # reads the metrics.json of every run
import subprocess                                 # runs the simulator
import sys                                        # the Python interpreter that runs this file
from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
from pathlib import Path                          # folder and file handling

PY = sys.executable                               # the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)

# The six cases: label, workload folder, prefix of the result folders, load, existing energy-first run
CASES = [("W1, 70%", "workloads", "results/", 70, "results/ps_aees_energy-first_load70"),      # window 1, 70%
         ("W1, 90%", "workloads", "results/", 90, "results/ps_aees_energy-first_load90"),      # window 1, 90%
         ("W2, 70%", "workloads_w2", "results/w2_", 70, "results/w2_ps_aees_first_load70"),    # window 2, 70%
         ("W2, 90%", "workloads_w2", "results/w2_", 90, "results/w2_ps_aees_first_load90"),    # window 2, 90%
         ("W3, 70%", "workloads_w3", "results/w3_", 70, "results/w3_ps_aees_first_load70"),    # window 3, 70%
         ("W3, 90%", "workloads_w3", "results/w3_", 90, "results/w3_ps_aees_first_load90")]    # window 3, 90%

BASELINES = [("uarp", "uarp-style", "UARP-style", []),       # short name, --policy value, label, extra options
             ("asa", "asa-style", "ASA-style", []),          # ASA's adaptive rule for the margin
             ("eco", "ecosched-style", "EcoSched-style", []),   # energy-aware packing
             ("aees_eco", "aees-typed", "AEES eco-packing", ["--energy-eco"])]   # AEES + EcoSched-style packing

# Metrics: name, how to read it from metrics.json, True if a lower value is better
METRICS = [                                       # the metrics compared
    ("Mean waiting time", lambda m: m["all"]["wait_mean_s"] / 3600, True),                  # hours
    ("Mean waiting time, GPU jobs", lambda m: m["gpu_jobs"]["wait_mean_s"] / 3600, True),   # hours
    ("Mean bounded slowdown", lambda m: m["all"]["bounded_slowdown_mean"], True),           # no unit
    ("Total energy", lambda m: m["energy"]["total_kwh"], True),                             # kWh
    ("Energy-delay product", lambda m: m["energy"]["total_kwh"] * m["makespan_days"], True),   # kWh x days
    ("Median error of runtime estimates", lambda m: m["estimates"]["estimate_median_error_h"], True),   # hours
    ("Makespan", lambda m: m["makespan_days"], True),                                      # days
    ("Throughput", lambda m: m["throughput_jobs_per_h"], False),                            # jobs per hour
]                                                 # end of the metric list

COLORS = {"AEES energy-first": "#2a78d6", "UARP-style": "#eb6834",       # one fixed colour per scheduler
          "ASA-style": "#1baf7a", "EcoSched-style": "#e87ba4",           # (never changes between figures)
          "AEES eco-packing": "#184f95"}          # dark blue: the AEES family
MARKERS = {"AEES energy-first": "o", "UARP-style": "s", "ASA-style": "^", "EcoSched-style": "D",
           "AEES eco-packing": "v"}               # one marker per scheduler (identity not by colour alone)
STYLES = {"AEES eco-packing": "--"}               # dashed line for the AEES variant


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: appears at once, also in a log file


def run_sim(job):                                 # one simulation; skipped if it already exists
    out, args = job                               # result folder and simulator options
    if (Path(out) / "metrics.json").exists():     # finished earlier?
        return f"  (exists) {out}"                # then reuse it
    r = subprocess.run([PY, "simulator.py", *args, "--out", out], capture_output=True, text=True)   # run it
    return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


def load(run):                                    # metrics.json of a run (None if missing)
    p = Path(run) / "metrics.json"                # the file
    return json.loads(p.read_text()) if p.exists() else None   # read it, or "missing"


def value(fn, m):                                 # one metric value, or None
    try:                                          # older runs may lack a field
        return None if m is None else fn(m)       # read the value
    except (KeyError, TypeError):                 # the field is missing
        return None                               # no value


def change(base, x):                              # change compared with EASY, in percent
    if base is None or x is None or base == 0:    # missing or not defined
        return None                               # no value
    return round(100 * (x - base) / base, 2)      # e.g. -4.5 = 4.5% lower than EASY


def late_share(m):                                # share of reserved jobs that started later than promised
    try:                                          # older runs may lack the field
        return 100 * m["estimates"]["reserved_started_late_share"]   # in percent
    except (KeyError, TypeError):                 # missing
        return None                               # no value


def main():                                       # run, read, report
    ap = argparse.ArgumentParser(description="AEES vs UARP-, ASA- and EcoSched-style")   # options
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time (default 1)")   # how many at once
    args = ap.parse_args()                        # read the options

    jobs = []                                     # the simulations to run
    for label, wl_dir, prefix, load_, first in CASES:   # every case
        wl = f"{wl_dir}/workload_load{load_}.csv" # its workload
        pr = f"{wl_dir}/predictions.csv"          # its predictions
        for short, policy, _, extra in BASELINES: # every comparison policy
            jobs.append((f"{prefix}ps_{short}_load{load_}",       # result folder
                         ["--workload", wl, "--predictions", pr, "--policy", policy, *CAP, "--power-save",
                          *extra]))               # extra options (eco packing for AEES)   # its options, power saving on
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")   # progress line
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
        for message in pool.map(run_sim, jobs):   # results come back in order
            say(message)                          # show each one

    # ---- read everything ----
    labels = [c[0] for c in CASES]                # case names
    runs = {}                                     # scheduler -> metrics per case
    runs["EASY"] = [load(f"{prefix}ps_easy_load{l}") for _, _, prefix, l, _ in CASES]   # existing EASY runs
    runs["AEES energy-first"] = [load(first) for *_, first in CASES]   # existing AEES energy-first runs
    for short, _, name, _ in BASELINES:           # the new comparison runs
        runs[name] = [load(f"{prefix}ps_{short}_load{l}") for _, _, prefix, l, _ in CASES]   # one list per baseline
    schedulers = [s for s in runs if s != "EASY"] # everything that is compared with EASY

    # ---- text table ----
    lines = ["Comparison with EASY (power saving on for all). Change in % compared with EASY;",   # header
             "negative = lower than EASY. 'mean' = mean over the six cases.", ""]   # second header line
    changes = {}                                  # (metric, scheduler) -> list of changes
    for name, fn, lower_better in METRICS:        # every metric
        lines.append(f"--- {name}" + ("" if lower_better else " (higher is better)"))   # metric heading
        base = [value(fn, m) for m in runs["EASY"]]   # EASY values
        for s in schedulers:                      # every scheduler
            ch = [change(b, value(fn, m)) for b, m in zip(base, runs[s])]   # change per case
            changes[(name, s)] = ch               # keep it for the table and the graph
            valid = [c for c in ch if c is not None]   # the changes that exist
            mean = sum(valid) / len(valid) if valid else None   # mean over the cases
            cells = "".join(f"{c:>+9.1f}%" if c is not None else f"{'-':>10}" for c in ch)   # the six values
            tail = f"   mean {mean:+.1f}%" if mean is not None else ""   # the mean
            lines.append(f"  {s:20}{cells}{tail}")   # one line per scheduler
        lines.append("")                          # blank line between metrics
    lines.append("--- Reserved jobs that started later than promised (%, absolute)")   # reliability
    for s in ["EASY"] + schedulers:               # absolute shares, EASY included
        vals = [late_share(m) for m in runs[s]]   # share per case
        lines.append(f"  {s:20}" + "".join(f"{v:>9.1f}%" if v is not None else f"{'-':>10}" for v in vals))   # one line per scheduler
    lines += ["", "Cases: " + ", ".join(labels)]  # the order of the columns
    missing = [f"{s} {l}" for s in runs for l, m in zip(labels, runs[s]) if m is None]   # runs not found
    if missing:                                   # report them
        lines += ["", "Missing runs: " + ", ".join(missing)]   # list them
    text = "\n".join(lines) + "\n"                # the complete text
    Path("baselines_results.txt").write_text(text)   # save it
    say("\n" + text)                              # and show it

    # ---- LaTeX table: mean change compared with EASY ----
    tex = [r"\begin{tabular}{l" + "r" * len(schedulers) + "}", r"    \toprule",       # table head
           "    \\textbf{Metric (mean change vs EASY)} & " + " & ".join(f"\\textbf{{{s}}}" for s in schedulers)   # column names
           + r" \\", r"    \midrule"]             # column names
    for name, fn, lower_better in METRICS:        # one row per metric
        cells = []                                # the cells of this row
        for s in schedulers:                      # one cell per scheduler
            ch = [c for c in changes[(name, s)] if c is not None]   # its changes
            cells.append(f"${sum(ch) / len(ch):+.1f}\\%$" if ch else "--")   # the mean, or a dash
        star = "$^\\ast$" if not lower_better else ""   # mark metrics where higher is better
        tex.append(f"    {name}{star} & " + " & ".join(cells) + r" \\")   # the row
    tex += [r"    \bottomrule", r"\end{tabular}"] # table end
    Path("baselines_table.tex").write_text("\n".join(tex) + "\n")   # save it

    # ---- line graphs ----
    import matplotlib                             # plotting library (only needed here)
    matplotlib.use("Agg")                         # draw to a file, no window
    import matplotlib.pyplot as plt               # the plotting functions
    fig, axes = plt.subplots(2, 4, figsize=(17, 9))   # 8 metrics, 2 rows of 4
    x = list(range(len(labels)))                  # x positions of the cases
    for ax, (name, fn, lower_better) in zip(axes.flat, METRICS):   # one panel per metric
        ax.axhline(0, color="#6b7280", linewidth=1.2)   # EASY
        for xi in (1, 3, 5):                      # shade the 90% cases
            ax.axvspan(xi - 0.4, xi + 0.4, color="#eef2f7", zorder=0)   # light band behind the 90% cases
        for s in schedulers:                      # one line per scheduler
            ys = [c if c is not None else float("nan") for c in changes[(name, s)]]   # gaps for missing values
            ax.plot(x, ys, color=COLORS[s], marker=MARKERS[s], linestyle=STYLES.get(s, "-"),
                    linewidth=2, markersize=6, label=s)   # the line
        sub = "lower is better" if lower_better else "higher is better"   # how to read the panel
        ax.set_title(f"{name}\n({sub})", fontsize=9.5, loc="left", color="#2b2f36")   # panel title
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)   # case names
        ax.set_xlabel("Case (window, load)", fontsize=8.5)   # x axis name
        ax.set_ylabel("Change vs EASY (%)", fontsize=8.5)    # y axis name
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)    # light grid
        ax.set_axisbelow(True)                    # grid behind the lines
        ax.margins(y=0.15)                        # room around the lines
        lo, hi = ax.get_ylim()                    # current y range
        ax.set_ylim(min(lo, -1.0), max(hi, 1.0))  # a flat line reads as 'no change'
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)    # hide it
        ax.tick_params(labelsize=8, colors="#6b7280")   # quiet ticks
    handles, names = axes.flat[0].get_legend_handles_labels()   # one shared legend
    fig.legend(handles, names, loc="lower center", ncol=len(schedulers), frameon=False, fontsize=10)   # below the panels
    fig.suptitle("AEES vs UARP-, ASA- and EcoSched-style: change compared with EASY "   # figure title
                 "(all with power saving; 0% = EASY; shaded = 90% load)", fontsize=12, x=0.01, ha="left")   # title
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))     # spacing
    fig.savefig("baselines_compare.png", dpi=180) # save
    say("saved baselines_results.txt, baselines_table.tex, baselines_compare.png")   # report
    say("Upload baselines_results.txt and baselines_compare.png")   # what to send back


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it