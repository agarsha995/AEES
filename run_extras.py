"""
============================================================
AEES Simulation
File: run_extras.py

Purpose:
    Three further analyses, all for the six cases
    (3 windows x 70% / 90% load, power saving on).

    A  Margin test (ASA adaptive rule): AEES energy-first with
         - factor 1.0  (raw prediction, no margin)
         - factor 1.5  (fixed margin of 50%)
         - adaptive margin (the existing runs)
       12 new simulations; existing ones are reused.

    B  Safety margin over time: the adaptive margin factor
       after every finished job, rebuilt from the existing
       energy-first runs exactly as AEES computes it
       (90% quantile of the last 500 actual/predicted ratios
       per source, from 20 finished jobs on). No new runs.

    C  Wasted capacity while jobs wait, from the jobs.csv of
       every run (no new runs):
         - idle GPUs while at least one GPU job waits (% of 12)
         - idle cores while at least one CPU job waits (% of all)
         - share of the GPU jobs' waiting time during which
           enough GPUs were idle in the cluster as a whole
           (the job waited for another reason: GPUs spread
           over nodes, or held back for a reservation)

Results:
    extras_results.txt     tables of A and C (upload this)
    margin_over_time.png   figure of B (upload this)
    margin_test.png        figure of A (upload this)

Usage (inside the AEES folder):
    python3 run_extras.py --parallel 3
============================================================
"""

import argparse                                   # reads the command-line options
import json                                       # reads the metrics.json of every run
import math                                       # ceil() for the quantile
import subprocess                                 # runs the simulator
import sys                                        # the Python interpreter that runs this file
from collections import deque                     # fixed-length list of recent ratios
from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
from pathlib import Path                          # folder and file handling

import numpy as np                                # fast sums over the time steps
import pandas as pd                               # reads the jobs.csv files

PY = sys.executable                               # the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)
CAP_S = 7 * 86400                                 # the same cap in seconds
TOTAL_GPUS, TOTAL_CORES = 12, 848                 # capacity of the simulated cluster

# The six cases: label, workload folder, prefix of the result folders, load, existing energy-first run
CASES = [("W1, 70%", "workloads", "results/", 70, "results/ps_aees_energy-first_load70"),      # window 1, 70%
         ("W1, 90%", "workloads", "results/", 90, "results/ps_aees_energy-first_load90"),      # window 1, 90%
         ("W2, 70%", "workloads_w2", "results/w2_", 70, "results/w2_ps_aees_first_load70"),    # window 2, 70%
         ("W2, 90%", "workloads_w2", "results/w2_", 90, "results/w2_ps_aees_first_load90"),    # window 2, 90%
         ("W3, 70%", "workloads_w3", "results/w3_", 70, "results/w3_ps_aees_first_load70"),    # window 3, 70%
         ("W3, 90%", "workloads_w3", "results/w3_", 90, "results/w3_ps_aees_first_load90")]    # window 3, 90%

FIXED = [("f10", 1.0, "AEES, raw prediction (x1.0)"),   # short name, factor, label
         ("f15", 1.5, "AEES, fixed margin (x1.5)")]     # (the adaptive run already exists)


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: appears at once, also in a log file


def run_sim(job):                                 # one simulation; skipped if it already exists
    out, args = job                               # result folder and simulator options
    if (Path(out) / "metrics.json").exists():     # finished earlier?
        return f"  (exists) {out}"                # then reuse it
    r = subprocess.run([PY, "simulator.py", *args, "--out", out], capture_output=True, text=True)   # run it
    return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


def load_metrics(run):                            # metrics.json of a run (None if missing)
    p = Path(run) / "metrics.json"                # the file
    return json.loads(p.read_text()) if p.exists() else None   # read it, or "missing"


def load_jobs(run):                               # jobs.csv of a run (None if missing)
    p = Path(run) / "jobs.csv"                    # the file
    return pd.read_csv(p) if p.exists() else None # read it, or "missing"


def pct(base, x):                                 # change compared with a base value, in percent
    if base is None or x is None or base == 0:    # missing or not defined
        return None                               # no value
    return 100 * (x - base) / base                # e.g. -4.5 = 4.5% lower


# ---------------- C: wasted capacity ----------------

def step_series(times_up, times_down, amounts):   # a quantity that rises at times_up and falls at times_down
    t = np.concatenate([times_up, times_down])    # all change times
    d = np.concatenate([amounts, -amounts])       # +amount at the start, -amount at the end
    order = np.argsort(t, kind="stable")          # in time order
    t, d = t[order], d[order]                     # sorted changes
    return t, np.cumsum(d)                        # value right after each change time


def value_at(t_grid, t_change, v_change):         # value of a step function at the grid times
    idx = np.searchsorted(t_change, t_grid, side="right") - 1   # last change at or before each grid time
    out = np.where(idx >= 0, v_change[np.clip(idx, 0, None)], 0.0)   # before the first change: 0
    return out                                    # value on every grid interval


def wasted(j):                                    # the three wasted-capacity numbers of one run
    gpu = j[j["gpu"] > 0]                         # GPU jobs (they wait for GPUs)
    cpu = j[j["gpu"] == 0]                        # CPU-only jobs (they wait for cores)
    t_all = np.unique(np.concatenate([j["submit_time"], j["start_time"], j["finish_time"]]))   # every event time
    dt = np.diff(t_all)                           # length of every interval between two events
    t0 = t_all[:-1]                               # start of every interval
    bt, bg = step_series(j["start_time"].to_numpy(), j["finish_time"].to_numpy(), j["gpu"].to_numpy(float))
    bt2, bc = step_series(j["start_time"].to_numpy(), j["finish_time"].to_numpy(), j["cpu"].to_numpy(float))
    busy_gpu = value_at(t0, bt, bg)               # busy GPUs in every interval
    busy_cpu = value_at(t0, bt2, bc)              # busy cores in every interval
    wt, wg = step_series(gpu["submit_time"].to_numpy(), gpu["start_time"].to_numpy(), np.ones(len(gpu)))
    wt2, wc = step_series(cpu["submit_time"].to_numpy(), cpu["start_time"].to_numpy(), np.ones(len(cpu)))
    wait_gpu = value_at(t0, wt, wg) > 0.5         # at least one GPU job waiting in the interval?
    wait_cpu = value_at(t0, wt2, wc) > 0.5        # at least one CPU job waiting in the interval?
    idle_gpu = TOTAL_GPUS - busy_gpu              # idle GPUs in every interval
    idle_cpu = TOTAL_CORES - busy_cpu             # idle cores in every interval
    g_share = (idle_gpu * dt)[wait_gpu].sum() / (TOTAL_GPUS * dt[wait_gpu].sum()) if wait_gpu.any() else 0.0
    c_share = (idle_cpu * dt)[wait_cpu].sum() / (TOTAL_CORES * dt[wait_cpu].sum()) if wait_cpu.any() else 0.0
    # share of GPU waiting time with enough idle GPUs in the cluster as a whole
    cum = {}                                      # threshold -> cumulative time with idle >= threshold
    for g in sorted(gpu["gpu"].unique()):         # every GPU count requested (1, 2, 4)
        cum[g] = np.concatenate([[0.0], np.cumsum((idle_gpu >= g) * dt)])   # integral up to each event time
    def integral(g, a, b):                        # time in [a, b] with at least g idle GPUs
        ia, ib = np.searchsorted(t_all, a), np.searchsorted(t_all, b)   # a and b are event times
        return cum[g][ib] - cum[g][ia]            # difference of the cumulative sums
    total_wait = (gpu["start_time"] - gpu["submit_time"]).sum()   # all GPU waiting time
    enough = sum(integral(g, a, b) for g, a, b in zip(gpu["gpu"], gpu["submit_time"], gpu["start_time"]))
    e_share = enough / total_wait if total_wait > 0 else 0.0   # share of waiting with enough idle GPUs
    return 100 * g_share, 100 * c_share, 100 * e_share   # in percent


# ---------------- B: margin over time ----------------

def margin_curve(j, source, q=0.90, window=500, min_samples=20):   # the AEES factor after every finished job
    part = j[j["source"] == source].sort_values("finish_time")   # this source's jobs, in finishing order
    ratios = deque(maxlen=window)                 # the last 500 ratios
    times, factors = [], []                       # the curve
    for rt, pr, ft in zip(part["runtime"], part["predicted_runtime"], part["finish_time"]):   # every finished job
        ratios.append(rt / max(pr, 1.0))          # actual / predicted, as AEES stores it
        if len(ratios) >= min_samples:            # enough experience
            s = sorted(ratios)                    # sort the ratios
            k = max(0, math.ceil(q * len(s)) - 1) # the smallest value covering 90% of them
            times.append(ft / 86400)              # time in days
            factors.append(s[k])                  # the factor AEES uses from now on
    return times, factors                         # the curve


def main():                                       # A, B and C
    ap = argparse.ArgumentParser(description="Margin test, margin over time, wasted capacity")   # options
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time (default 1)")
    args = ap.parse_args()                        # read the options

    # ---- A: the margin-test runs ----
    jobs = []                                     # the simulations to run
    for label, wl_dir, prefix, load_, first in CASES:   # every case
        for short, factor, _ in FIXED:            # factor 1.0 and 1.5
            jobs.append((f"{prefix}ps_aees_{short}_load{load_}",       # result folder
                         ["--workload", f"{wl_dir}/workload_load{load_}.csv",
                          "--predictions", f"{wl_dir}/predictions.csv", "--policy", "aees-typed", *CAP,
                          "--power-save", "--energy-first", "--margin-fixed", str(factor)]))   # its options
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")   # progress line
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
        for message in pool.map(run_sim, jobs):   # results come back in order
            say(message)                          # show each one

    labels = [c[0] for c in CASES]                # case names
    runs = {"EASY": [f"{p}ps_easy_load{l}" for _, _, p, l, _ in CASES],   # run folders per scheduler
            "AEES, adaptive margin": [first for *_, first in CASES]}
    for short, _, name in FIXED:                  # the two margin-test variants
        runs[name] = [f"{p}ps_aees_{short}_load{l}" for _, _, p, l, _ in CASES]
    for short, name in (("uarp", "UARP-style"), ("asa", "ASA-style"), ("eco", "EcoSched-style")):
        runs[name] = [f"{p}ps_{short}_load{l}" for _, _, p, l, _ in CASES]   # comparison versions (for C)

    lines = []                                    # the text report

    # ---- A: table ----
    lines += ["=== A  Margin test: AEES energy-first with three margins (change vs EASY, power saving on)", ""]
    a_names = ["AEES, raw prediction (x1.0)", "AEES, fixed margin (x1.5)", "AEES, adaptive margin"]
    a_metrics = [("Mean waiting time", lambda m: m["all"]["wait_mean_s"]),          # name, how to read it
                 ("Mean bounded slowdown", lambda m: m["all"]["bounded_slowdown_mean"]),
                 ("Total energy", lambda m: m["energy"]["total_kwh"])]
    a_changes = {}                                # (metric, name) -> changes per case (for the figure)
    for mname, fn in a_metrics:                   # every metric
        lines.append(f"--- {mname}")              # heading
        base = [load_metrics(r) for r in runs["EASY"]]   # EASY runs
        for name in a_names:                      # every margin variant
            vals = []                             # change per case
            for b, r in zip(base, runs[name]):    # every case
                m = load_metrics(r)               # this run
                vals.append(pct(fn(b), fn(m)) if b and m else None)   # change vs EASY
            a_changes[(mname, name)] = vals       # keep for the figure
            ok = [v for v in vals if v is not None]   # existing values
            tail = f"   mean {sum(ok) / len(ok):+.1f}%" if ok else ""   # mean
            lines.append(f"  {name:30}" + "".join(f"{v:>+8.1f}%" if v is not None else f"{'-':>9}"
                                                   for v in vals) + tail)
        lines.append("")                          # blank line
    lines.append("--- Jobs running longer than planned (%) / median estimate error (h), same jobs for all")
    for name in ["EASY"] + a_names:               # absolute values
        cells = []                                # one cell per case
        for r in runs[name]:                      # every case
            j = load_jobs(r)                      # its jobs
            if j is None:                         # run missing
                cells.append(f"{'-':>14}")
                continue
            planned = j["planned_estimate"].fillna(CAP_S)   # missing estimate = 7-day cap (EASY)
            too_short = 100 * (j["runtime"] > planned).mean()   # share too short
            med = (planned - j["runtime"]).abs().median() / 3600   # median error in hours
            cells.append(f"{too_short:>6.1f}% /{med:>5.2f}h")   # both numbers
        lines.append(f"  {name:30}" + "".join(cells))   # one line per variant
    lines.append("")                              # blank line
    lines.append("--- Reserved jobs started later than promised (%)")
    for name in ["EASY"] + a_names:               # absolute shares
        vals = []                                 # one value per case
        for r in runs[name]:                      # every case
            m = load_metrics(r)                   # its metrics
            vals.append(100 * m["estimates"]["reserved_started_late_share"] if m else None)
        lines.append(f"  {name:30}" + "".join(f"{v:>8.1f}%" if v is not None else f"{'-':>9}" for v in vals))
    lines.append("")                              # blank line

    # ---- C: wasted capacity ----
    lines += ["=== C  Wasted capacity while jobs wait (power saving on)", "",
              "    idle GPUs = share of the 12 GPUs idle while >=1 GPU job waited",
              "    idle cores = share of the 848 cores idle while >=1 CPU job waited",
              "    enough GPUs = share of GPU waiting time with enough idle GPUs in the cluster as a whole", ""]
    c_rows = {}                                   # name -> list of (idle GPUs, idle cores, enough GPUs)
    for name, folders in runs.items():            # every scheduler
        c_rows[name] = [wasted(j) if (j := load_jobs(r)) is not None else None for r in folders]
    for k, title in enumerate(("idle GPUs while GPU jobs wait (%)", "idle cores while CPU jobs wait (%)",
                               "GPU waiting time with enough idle GPUs (%)")):   # the three measures
        lines.append(f"--- {title}")              # heading
        for name, vals in c_rows.items():         # every scheduler
            cells = "".join(f"{v[k]:>8.1f}%" if v is not None else f"{'-':>9}" for v in vals)
            ok = [v[k] for v in vals if v is not None]   # existing values
            tail = f"   mean {sum(ok) / len(ok):5.1f}%" if ok else ""   # mean
            lines.append(f"  {name:30}{cells}{tail}")   # one line per scheduler
        lines.append("")                          # blank line
    lines.append("Cases: " + ", ".join(labels))   # column order
    text = "\n".join(lines) + "\n"                # the complete text
    Path("extras_results.txt").write_text(text)   # save it
    say("\n" + text)                              # and show it

    # ---- figures ----
    import matplotlib                             # plotting library (only needed here)
    matplotlib.use("Agg")                         # draw to a file, no window
    import matplotlib.pyplot as plt               # the plotting functions

    # B: margin over time, one panel per window (90% load), MIT and HPC2N
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)   # three windows side by side
    for ax, (label, wl_dir, _, _, first) in zip(axes, [c for c in CASES if c[3] == 90]):   # the 90% cases
        j = load_jobs(first)                      # the energy-first run of this case
        if j is None:                             # missing
            continue
        pred = pd.read_csv(f"{wl_dir}/predictions.csv")[["job_id", "predicted_runtime"]]   # the predictions
        if "predicted_runtime" not in j.columns:  # older runs: jobs.csv has no prediction column
            j = j.merge(pred, on="job_id", how="left")   # add each job's prediction
        for source, color in (("MIT", "#2a78d6"), ("HPC2N", "#eb6834")):   # GPU and CPU jobs
            t, f = margin_curve(j, source)        # the curve
            ax.plot(t, f, color=color, linewidth=1.6, label=f"{source} ({'GPU' if source == 'MIT' else 'CPU'} jobs)")
        ax.axhline(1.0, color="#6b7280", linewidth=1, linestyle=":")   # factor 1 = raw prediction
        ax.set_title(f"{label} load", fontsize=10, loc="left")   # panel title
        ax.set_xlabel("Simulated time (days)", fontsize=9)       # x axis name
        ax.set_ylabel("Safety margin factor f", fontsize=9)      # y axis name
        ax.set_ylim(bottom=0)                     # start the axis at 0, so the factor 1 line is visible
        ax.grid(color="#e5e7eb", linewidth=0.8)   # light grid
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
    axes[0].legend(fontsize=9, frameon=False)     # legend in the first panel
    fig.suptitle("Adaptive safety margin of AEES over time (90% quantile of the last 500 actual/predicted "
                 "ratios; dotted = factor 1, raw prediction)", fontsize=11, x=0.01, ha="left")   # what it shows
    fig.tight_layout(rect=(0, 0, 1, 0.93))        # spacing
    fig.savefig("margin_over_time.png", dpi=180)  # save

    # A: margin test, change vs EASY
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))   # three metrics
    colors = {"AEES, raw prediction (x1.0)": "#eb6834", "AEES, fixed margin (x1.5)": "#1baf7a",
              "AEES, adaptive margin": "#2a78d6"}  # one colour per variant
    markers = {"AEES, raw prediction (x1.0)": "s", "AEES, fixed margin (x1.5)": "^",
               "AEES, adaptive margin": "o"}      # and one marker
    x = list(range(len(labels)))                  # x positions of the cases
    for ax, (mname, _) in zip(axes, a_metrics):   # one panel per metric
        ax.axhline(0, color="#6b7280", linewidth=1.2)   # EASY
        for xi in (1, 3, 5):                      # shade the 90% cases
            ax.axvspan(xi - 0.4, xi + 0.4, color="#eef2f7", zorder=0)
        for name in a_names:                      # one line per variant
            ys = [v if v is not None else float("nan") for v in a_changes[(mname, name)]]
            ax.plot(x, ys, color=colors[name], marker=markers[name], linewidth=2, markersize=6, label=name)
        ax.set_title(f"{mname} (lower is better)", fontsize=10, loc="left")   # panel title
        ax.set_xticks(x)                          # one tick per case
        ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)   # case names
        ax.set_xlabel("Case (window, load)", fontsize=9)   # x axis name
        ax.set_ylabel("Change vs EASY (%)", fontsize=9)    # y axis name
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)  # light grid
        for side in ("top", "right"):             # no box on two sides
            ax.spines[side].set_visible(False)
    handles, names = axes[0].get_legend_handles_labels()   # shared legend
    fig.legend(handles, names, loc="lower center", ncol=3, frameon=False, fontsize=10)   # below the panels
    fig.suptitle("Margin test: AEES energy-first with raw prediction, fixed and adaptive margin, "
                 "change compared with EASY (power saving on)", fontsize=11, x=0.01, ha="left")   # what vs what
    fig.tight_layout(rect=(0, 0.08, 1, 0.93))     # spacing
    fig.savefig("margin_test.png", dpi=180)       # save
    say("saved extras_results.txt, margin_over_time.png, margin_test.png")   # report
    say("Upload extras_results.txt, margin_over_time.png and margin_test.png")   # what to send back


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it