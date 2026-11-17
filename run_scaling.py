"""
============================================================
AEES Simulation
File: run_scaling.py

Purpose:
    Scaling experiment asked for by Prof. Li (meeting on
    11 November 2026): the same comparison on larger clusters
    of 16 and 32 nodes (2 and 4 copies of the 8-node cluster,
    see cluster_scaled.py), in all three windows at 70% and
    90% load, with power saving.

    For every cluster size:
      1. builds the workloads (same jobs as the 8-node windows,
         arrivals rescaled so that the larger cluster runs at
         the same 70% / 90% load)
      2. reuses the 8-node predictions (they depend only on the
         jobs and their history, not on the cluster size), or
         makes new ones if a job is missing
      3. runs EASY and AEES (energy-first), and optionally the
         UARP-, ASA- and EcoSched-style versions
      4. writes the change compared with EASY for every case

    The 8-node cluster is run again as well, so that all sizes
    are measured with the same simulator version. The new runs
    also save reservations.csv (promised start and reserved node
    of every reserved job) for reservation_analysis.py.

    Existing runs are reused, so the script can be restarted.
    No existing file or result folder is changed.

Results:
    scaling_results.txt   readable tables (upload this)
    scaling_results.csv   the same numbers, one row per run
    scaling.png           line graphs: case on the x axis,
                          change compared with EASY on the y axis

Usage (inside the AEES folder, next to scheduler_data.csv and
HPC2N-2002-2.2-cln.swf):
    python3 run_scaling.py --parallel 3
    python3 run_scaling.py --parallel 3 --with-baselines   (also UARP-, ASA-, EcoSched-style)
    python3 run_scaling.py --nodes 16                      (only one size)
============================================================
"""

import argparse                                   # reads the command-line options
import csv                                        # writes the CSV result file
import json                                       # reads metrics.json
import shutil                                     # copies the prediction files
import subprocess                                 # runs the other scripts
import sys                                        # the Python interpreter that runs this file
from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
from pathlib import Path                          # folder and file handling

import pandas as pd                               # reads the workloads and predictions

PY = sys.executable                               # the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)

# The three windows: name, MIT weeks, HPC2N start week, 8-node workload folder
WINDOWS = [("W1", (24, 25), 26, "workloads"),     # window 1 (development)
           ("W2", (28, 29), 60, "workloads_w2"),  # window 2 (independent check)
           ("W3", (32, 33), 100, "workloads_w3")] # window 3 (independent check)
LOADS = [70, 90]                                  # the two load levels in percent

# Schedulers: short name, simulator options, label
SCHEDULERS = [("easy", ["--policy", "easy"], "EASY"),
              ("aees_first", ["--policy", "aees-typed", "--energy-first"], "AEES energy-first")]
BASELINES = [("uarp", ["--policy", "uarp-style"], "UARP-style"),
             ("asa", ["--policy", "asa-style"], "ASA-style"),
             ("eco", ["--policy", "ecosched-style"], "EcoSched-style")]

# Metrics: name, how to read it from metrics.json, True = compared with EASY in %, False = absolute value
METRICS = [
    ("Mean waiting time", lambda m: m["all"]["wait_mean_s"] / 3600, True),          # hours
    ("Mean bounded slowdown", lambda m: m["all"]["bounded_slowdown_mean"], True),   # no unit
    ("Total energy", lambda m: m["energy"]["total_kwh"], True),                     # kWh
    ("Makespan", lambda m: m["makespan_days"], True),                               # days
    ("GPU utilisation", lambda m: 100 * m["utilization"]["gpu_all"], True),         # percent
    ("Late reservations (%)", lambda m: 100 * m["estimates"]["reserved_started_late_share"], False),   # share
]


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: appears at once, also in a log file


def workload_dir(nodes, win):                     # folder of the workload for one size and window
    return win[3] if nodes == 8 else f"workloads_n{nodes}_{win[0].lower()}"   # 8 nodes: the existing folders


def build(nodes, win):                            # builds workload + predictions if missing
    out = Path(workload_dir(nodes, win))          # the workload folder
    if (out / "predictions.csv").exists():        # already complete
        return True                               # nothing to do
    if nodes == 8:                                # the 8-node windows must exist from the earlier work
        say(f"  {out} is missing; build the 8-node window first as before")   # explain
        return False                              # cannot continue with this window
    (m0, m1), h = win[1], win[2]                  # MIT weeks and HPC2N start week
    say(f"  building {out} ({nodes} nodes, MIT weeks {m0}-{m1}, HPC2N from week {h})")   # progress line
    b = subprocess.run([PY, "workload_builder.py", "--mit-csv", "scheduler_data.csv",
                        "--swf", "HPC2N-2002-2.2-cln.swf", "--mit-weeks", str(m0), str(m1),
                        "--hpc2n-start-week", str(h), "--loads", "0.7", "0.9",
                        "--nodes", str(nodes), "--out", str(out)],
                       capture_output=True, text=True)   # build the workload for this cluster size
    if b.returncode != 0:                         # building failed
        say(f"  could not build {out}: {b.stderr.strip()[-400:]}")   # show why
        return False                              # this window cannot be used
    src = Path(win[3]) / "predictions.csv"        # the predictions of the 8-node window
    jobs = pd.read_csv(out / "workload_load70.csv")["job_id"]   # the jobs of the new workload
    if src.exists() and jobs.isin(pd.read_csv(src)["job_id"]).all():   # same jobs: reuse the predictions
        shutil.copy(src, out / "predictions.csv") # copy them (predictions do not depend on the cluster size)
        say(f"  predictions copied from {src}")   # progress line
    else:                                         # some job is new: predict again
        say(f"  making new predictions for {out}")   # progress line
        subprocess.run([PY, "predictors_sim.py", "--workload", str(out / "workload_load70.csv"),
                        "--mit-csv", "scheduler_data.csv", "--hpc2n-pool", str(out / "hpc2n_pool.csv"),
                        "--out", str(out / "predictions.csv")], capture_output=True, text=True)   # predictions
    return (out / "predictions.csv").exists()     # usable only if the predictions exist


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
    try:                                          # a field may be missing
        return None if m is None else fn(m)       # read the value
    except (KeyError, TypeError):                 # the field is missing
        return None                               # no value


def result_dir(nodes, win, short, load_):         # result folder of one run
    return f"results/scale_n{nodes}_{win[0].lower()}_{short}_load{load_}"   # e.g. results/scale_n16_w1_easy_load90


def fmt(x, pct=True):                             # one table cell
    if x is None:                                 # missing value
        return f"{'-':>9}"                        # dash
    return f"{x:+8.1f}%" if pct else f"{x:8.1f}%" # change with sign, or plain share


def main():                                       # build, run, read, report
    ap = argparse.ArgumentParser(description="AEES scaling experiment (8, 16, 32 nodes)")   # options
    ap.add_argument("--nodes", type=int, nargs="+", default=[8, 16, 32], help="cluster sizes (default 8 16 32)")
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time (default 1)")
    ap.add_argument("--with-baselines", action="store_true", help="also run UARP-, ASA- and EcoSched-style")
    args = ap.parse_args()                        # read the options
    scheds = SCHEDULERS + (BASELINES if args.with_baselines else [])   # which schedulers to run

    # ---- 1. workloads and predictions ----
    say("=== workloads")                          # progress line
    ok = {}                                       # (nodes, window) -> usable?
    for n in args.nodes:                          # every cluster size
        for win in WINDOWS:                       # every window
            ok[(n, win[0])] = build(n, win)       # build it if missing

    # ---- 2. simulations ----
    jobs = []                                     # the simulations to run
    for n in args.nodes:                          # every cluster size
        for win in WINDOWS:                       # every window
            if not ok[(n, win[0])]:               # workload missing
                continue                          # skip this window
            wd = workload_dir(n, win)             # its workload folder
            for load_ in LOADS:                   # both loads
                wl = f"{wd}/workload_load{load_}.csv"   # the workload file
                for short, opts, _ in scheds:     # every scheduler
                    jobs.append((result_dir(n, win, short, load_),
                                 ["--workload", wl, "--predictions", f"{wd}/predictions.csv",
                                  *opts, *CAP, "--power-save", "--nodes", str(n)]))   # options of the run
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")   # progress line
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
        for message in pool.map(run_sim, jobs):   # results come back in order
            say(message)                          # show each one

    # ---- 3. tables ----
    cases = [(w, l) for w in WINDOWS for l in LOADS]   # the six cases
    labels = [f"{w[0]}, {l}%" for w, l in cases] # case names
    lines = ["Scaling experiment: AEES energy-first and the other schedulers compared with EASY,",
             "on clusters of 8, 16 and 32 nodes (copies of the 8-node cluster), power saving on.",
             "Change in % compared with EASY (negative = lower than EASY); late reservations as share in %.", ""]
    rows = []                                     # rows of the CSV file
    curves = {}                                   # (metric, nodes, scheduler) -> list of values (for the figure)
    for n in args.nodes:                          # every cluster size
        lines += [f"================ {n} nodes ================"]   # section header
        for name, fn, rel in METRICS:             # every metric
            lines += ["", f"--- {name}", f"  {'':22}" + "".join(f"{c:>10}" for c in labels) + "      mean"]
            for short, _, label in scheds:        # every scheduler
                if short == "easy" and rel:       # EASY is the reference of the changes
                    continue                      # no row of zeros
                vals = []                         # values of this row
                for w, l in cases:                # every case
                    m = load(result_dir(n, w, short, l))   # this run
                    x = value(fn, m)              # its value
                    if rel:                       # change compared with EASY
                        b = value(fn, load(result_dir(n, w, "easy", l)))   # EASY's value
                        x = None if x is None or b in (None, 0) else 100 * (x - b) / b
                    vals.append(x)                # keep it
                    rows.append({"nodes": n, "case": f"{w[0]} {l}%", "scheduler": label, "metric": name,
                                 "value": None if x is None else round(x, 3),
                                 "kind": "change vs EASY (%)" if rel else "share (%)"})   # CSV row
                ok_vals = [v for v in vals if v is not None]   # the values that exist
                mean = sum(ok_vals) / len(ok_vals) if ok_vals else None   # mean over the cases
                lines.append(f"  {label:22}" + "".join(fmt(v, rel) for v in vals) + "  " + fmt(mean, rel))
                curves[(name, n, label)] = vals   # for the figure
        lines.append("")                          # empty line between sizes
    text = "\n".join(lines)                       # the whole report
    Path("scaling_results.txt").write_text(text + "\n")   # save it
    with open("scaling_results.csv", "w", newline="") as f:   # save the numbers
        w = csv.DictWriter(f, fieldnames=["nodes", "case", "scheduler", "metric", "value", "kind"])
        w.writeheader()                           # column names
        w.writerows(rows)                         # one row per run and metric
    say(text)                                     # show the report

    # ---- 4. figure ----
    try:                                          # the figure is optional (matplotlib may be missing)
        import matplotlib                         # plotting library
        matplotlib.use("Agg")                     # draw to a file, no window needed
        import matplotlib.pyplot as plt           # the plotting functions
    except ImportError:                           # no matplotlib
        say("matplotlib not installed: no figure")   # explain
        return                                    # tables are written already
    panels = [("Mean waiting time", "Waiting time: change vs EASY (%)"),
              ("Total energy", "Total energy: change vs EASY (%)"),
              ("Late reservations (%)", "Reserved jobs started late (%)")]   # three panels
    colors = {8: "#6b7280", 16: "#2a78d6", 32: "#1baf7a"}   # one colour per cluster size
    markers = {8: "o", 16: "s", 32: "^"}          # one marker per cluster size
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))   # three panels
    x = list(range(len(labels)))                  # x positions of the cases
    for ax, (metric, title) in zip(axes, panels): # every panel
        rel = metric != "Late reservations (%)"   # change panels have an EASY zero line
        if rel:                                   # change compared with EASY
            ax.axhline(0, color="#9ca3af", linewidth=1)   # EASY
        for n in args.nodes:                      # every cluster size
            ys = curves.get((metric, n, "AEES energy-first"))   # AEES values
            if ys:                                # draw AEES
                ax.plot(x, [v if v is not None else float("nan") for v in ys], color=colors.get(n, "#000000"),
                        marker=markers.get(n, "o"), linewidth=2, label=f"AEES, {n} nodes")
            if not rel:                           # late reservations: also EASY, dashed
                ys = curves.get((metric, n, "EASY"))
                if ys:
                    ax.plot(x, [v if v is not None else float("nan") for v in ys], color=colors.get(n, "#000000"),
                            marker=markers.get(n, "o"), linewidth=1.2, linestyle="--", label=f"EASY, {n} nodes")
        ax.set_title(title, fontsize=10, loc="left")   # panel title
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)   # case names
        ax.set_xlabel("Case (window, load)", fontsize=9)   # x axis name
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)  # light grid
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
        ax.legend(fontsize=8, frameon=False)      # legend in each panel
    fig.suptitle("Scaling experiment: AEES (energy-first) vs EASY on 8, 16 and 32 nodes (power saving on)",
                 fontsize=11, x=0.01, ha="left")  # what is compared
    fig.tight_layout(rect=(0, 0, 1, 0.93))        # spacing
    fig.savefig("scaling.png", dpi=180)           # save
    say("saved scaling_results.txt, scaling_results.csv, scaling.png (upload them)")   # what to send back


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it