"""
============================================================
AEES Simulation
File: run_weights.py

Purpose:
    Sensitivity analysis of the six AEES weights
    (thesis Section 5.5: "each weight is varied on separate data").

    Thesis weights (adaptive_scheduler.py, unchanged):
        ARS 0.25, ALBS 0.18, Util 0.12, RAS 0.18, RPS 0.12, EAS 0.15

    Variants (all rescaled so the six weights add up to 1):
        +0.05 / -0.05   one weight at a time   12 variants
        equal           1/6 each                1 variant
        ARS only        pure best fit           1 variant

    Two AEES set-ups, both with power saving on:
        full    the thesis AEES (Option B + energy-first packing).
                Here packing keeps the fullest node(s) first, and
                the weighted score only decides between nodes that
                are still tied.
        score   AEES Option B WITHOUT energy-first packing.
                Here the weighted score decides every placement,
                so this set-up shows the real effect of the weights.

    Default data: windows 2 and 3 (70% and 90% load). Window 1
    was used during development, so W2 and W3 are "separate
    data". Add --windows W1 W2 W3 for all six cases.

    Reuses the EASY and AEES energy-first runs of run_scaling.py
    (8 nodes). Existing runs are never repeated.

Results:
    weights_results.txt   readable tables (upload this)
    weights.png           waiting time and energy per variant

Usage (inside the AEES folder):
    python3 test_weights.py                                       (first: checks, a few minutes)
    nohup python3 run_weights.py --parallel 3 > run_weights.log 2>&1 &
============================================================
"""

import argparse                                   # reads the command-line options
import json                                       # reads metrics.json
import subprocess                                 # runs the simulator
import sys                                        # the Python interpreter that runs this file
from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
from pathlib import Path                          # folder and file handling

import pandas as pd                               # reads jobs.csv

from run_scaling import WINDOWS, LOADS, workload_dir, result_dir   # the same cases and folders as before
from weights_sim import NAMES, ORIGINAL, shifted, weights_text   # weight helpers (weights_sim.py)

PY = sys.executable                               # the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit: 7 days (as in all runs)
NODES = 8                                         # the thesis cluster

# The two AEES set-ups: short name, simulator options, run of the original weights, label
SETUPS = [("full", ["--policy", "aees-typed", "--energy-first"], "aees_first",
           "Thesis AEES (energy-first packing): the score breaks ties"),
          ("score", ["--policy", "aees-typed"], "w_score_orig",
           "AEES without energy-first packing: the score decides every placement")]


def variants():                                   # every weight variant: short name, weights, label
    out = [("orig", None, "original (thesis)")]   # None = the unchanged scheduler
    for i, name in enumerate(NAMES):              # every policy
        for delta, tag in ((+0.05, "p05"), (-0.05, "m05")):   # one weight up, then down
            out.append((f"{name.lower()}_{tag}", shifted(i, delta), f"{name} {delta:+.2f}"))
    out.append(("equal", (1 / 6,) * 6, "equal (1/6 each)"))   # all policies count the same
    out.append(("arsonly", (1, 0, 0, 0, 0, 0), "ARS only (best fit)"))   # only the fit counts
    return out


def run_name(setup, short):                       # result-folder name of one variant
    return f"w_{setup}_{short}"                   # e.g. w_full_ras_p05


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: appears at once, also in a log file


def run_sim(job):                                 # one simulation; skipped if it already exists
    out, args = job                               # result folder and simulator options
    if (Path(out) / "metrics.json").exists():     # finished earlier?
        return f"  (exists) {out}"                # then reuse it
    r = subprocess.run([PY, "simulator.py", *args, "--out", out], capture_output=True, text=True)   # run it
    return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


def metrics(run):                                 # the numbers of one run (None if missing)
    p = Path(run)                                 # the folder
    if not (p / "metrics.json").exists():         # not finished
        return None                               # missing
    m = json.loads((p / "metrics.json").read_text())   # all metrics
    return {"wait": m["all"]["wait_mean_s"] / 3600,                       # mean waiting time (h)
            "bsld": m["all"]["bounded_slowdown_mean"],                    # mean bounded slowdown
            "energy": m["energy"]["total_kwh"],                           # total energy (kWh)
            "late": 100 * m["estimates"].get("reserved_started_late_share", 0.0)}   # late reservations (%)


def other_node(run, ref):                         # % of jobs placed on another node than in the reference run
    a, b = Path(run) / "jobs.csv", Path(ref) / "jobs.csv"   # the two job tables
    if not a.exists() or not b.exists():          # one of them missing
        return None
    x = pd.read_csv(a, usecols=["job_id", "node_id"]).set_index("job_id")["node_id"]   # node per job
    y = pd.read_csv(b, usecols=["job_id", "node_id"]).set_index("job_id")["node_id"]   # node per job (reference)
    common = x.index.intersection(y.index)        # the same jobs in both runs
    return 100 * float((x[common] != y[common]).mean()) if len(common) else None


def change(x, b):                                 # change compared with a reference in percent
    return None if x is None or b in (None, 0) else 100 * (x - b) / b


def mean(vals):                                   # mean of the existing values (None if none)
    ok = [v for v in vals if v is not None]
    return sum(ok) / len(ok) if ok else None


def cell(x, sign=True, unit="%"):                 # one table cell
    if x is None:                                 # missing
        return f"{'-':>10}"
    return f"{x:+9.1f}{unit}" if sign else f"{x:9.1f}{unit}"


def main():                                       # run, read, report
    ap = argparse.ArgumentParser(description="Sensitivity analysis of the AEES weights")
    ap.add_argument("--windows", nargs="+", default=["W2", "W3"], help="windows to use (default W2 W3)")
    ap.add_argument("--setups", nargs="+", default=["full", "score"], help="AEES set-ups (default: both)")
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time")
    args = ap.parse_args()                        # read the options

    wins = [w for w in WINDOWS if w[0] in args.windows]   # the chosen windows
    setups = [s for s in SETUPS if s[0] in args.setups]   # the chosen set-ups
    cases = [(w, l) for w in wins for l in LOADS]          # window x load
    vlist = variants()                            # all weight variants

    jobs = []                                     # the simulations to run
    for win, load_ in cases:                      # every case
        wd = workload_dir(NODES, win)             # its workload folder
        if not Path(wd, "predictions.csv").exists():   # built earlier
            say(f"  {wd}/predictions.csv missing: run run_scaling.py first")
            continue
        base = ["--workload", f"{wd}/workload_load{load_}.csv", "--predictions", f"{wd}/predictions.csv",
                *CAP, "--power-save", "--nodes", str(NODES)]   # options every run shares
        for setup, opts, orig_run, _ in setups:   # every set-up
            for short, w, _ in vlist:             # every weight variant
                name = orig_run if short == "orig" else run_name(setup, short)   # original: reuse if it exists
                extra = [] if w is None else ["--weights", weights_text(w)]   # original: no --weights at all
                jobs.append((result_dir(NODES, win, name, load_), [*base, *opts, *extra]))
        if not Path(result_dir(NODES, win, "easy", load_), "metrics.json").exists():   # EASY reference
            jobs.append((result_dir(NODES, win, "easy", load_), [*base, "--policy", "easy"]))
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
        for message in pool.map(run_sim, jobs):   # results in order
            say(message)

    labels = [f"{w[0]}, {l}%" for w, l in cases]  # case names
    lines = ["Sensitivity analysis of the AEES weights (8 nodes, power saving on)",
             f"Cases: {', '.join(labels)}. Each variant changes ONE weight by 0.05, then all six are",
             "rescaled to add up to 1. 'vs EASY' = change compared with EASY in the same case (mean over cases).",
             "'other node' = share of jobs placed on a different node than with the original weights.",
             "Original weights (ARS, ALBS, Util, RAS, RPS, EAS): " + weights_text(ORIGINAL), ""]
    summary = {}                                  # (setup, short) -> means, for the figure
    for setup, _, orig_run, title in setups:      # every set-up
        lines += [f"================ {title} ================",
                  f"  {'Weights':24}{'wait':>10}{'slowdown':>10}{'energy':>10}{'late res.':>10}{'other node':>11}",
                  f"  {'':24}{'vs EASY':>10}{'vs EASY':>10}{'vs EASY':>10}{'(%)':>10}{'(% jobs)':>11}"]
        per_case = {}                             # short -> waiting-time change per case
        for short, _, lab in vlist:               # every variant
            name = orig_run if short == "orig" else run_name(setup, short)
            vals = {"wait": [], "bsld": [], "energy": [], "late": [], "node": []}
            for win, load_ in cases:              # every case
                m = metrics(result_dir(NODES, win, name, load_))        # this variant
                e = metrics(result_dir(NODES, win, "easy", load_))      # EASY in the same case
                for k in ("wait", "bsld", "energy"):                    # changes vs EASY
                    vals[k].append(None if m is None or e is None else change(m[k], e[k]))
                vals["late"].append(None if m is None else m["late"])   # absolute share
                vals["node"].append(0.0 if short == "orig" else
                                    other_node(result_dir(NODES, win, name, load_),
                                               result_dir(NODES, win, orig_run, load_)))
            means = {k: mean(v) for k, v in vals.items()}               # mean over the cases
            summary[(setup, short)] = means
            per_case[lab] = vals["wait"]
            lines.append(f"  {lab:24}" + cell(means["wait"]) + cell(means["bsld"]) + cell(means["energy"])
                         + cell(means["late"], False) + " " + cell(means["node"], False))
        waits = [summary[(setup, s)]["wait"] for s, _, _ in vlist if summary[(setup, s)]["wait"] is not None]
        if waits:                                 # how far the variants spread
            o = summary[(setup, "orig")]["wait"]
            lines += ["", f"  Waiting time vs EASY over all {len(waits)} weight settings: "
                          f"from {min(waits):+.1f}% to {max(waits):+.1f}% (original weights: "
                          + (f"{o:+.1f}%)" if o is not None else "-)"),
                      f"  Better than EASY in {sum(1 for x in waits if x < 0)} of {len(waits)} settings."]
        lines += ["", "  Waiting time vs EASY per case:",
                  f"  {'':24}" + "".join(f"{c:>10}" for c in labels)]
        for lab, v in per_case.items():           # one row per variant
            lines.append(f"  {lab:24}" + "".join(cell(x) for x in v))
        lines.append("")
    text = "\n".join(lines)                       # the report
    Path("weights_results.txt").write_text(text + "\n")   # save it
    say(text)                                     # show it

    try:                                          # figure (optional)
        import matplotlib                         # plotting library
        matplotlib.use("Agg")                     # draw to a file
        import matplotlib.pyplot as plt           # plotting functions
    except ImportError:                           # no matplotlib
        return
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2))   # waiting time | energy
    y = list(range(len(vlist)))                   # one row per variant
    for ax, key, title in ((axes[0], "wait", "Waiting time: change vs EASY (%)"),
                           (axes[1], "energy", "Total energy: change vs EASY (%)")):
        ax.axvline(0, color="#9ca3af", linewidth=1)   # EASY = zero line
        for k, (setup, _, _, _) in enumerate(setups):   # every set-up
            xs = [summary[(setup, s)][key] for s, _, _ in vlist]   # one value per variant
            ax.scatter([x if x is not None else float("nan") for x in xs], [v + 0.18 * k for v in y],
                       color=("#2a78d6", "#eb6834")[k], s=30, label=setup, zorder=3)
        ax.set_yticks(y)
        ax.set_yticklabels([lab for _, _, lab in vlist], fontsize=8)
        ax.invert_yaxis()                         # original weights on top
        ax.set_title(title, fontsize=10, loc="left")
        ax.grid(axis="x", color="#e5e7eb", linewidth=0.8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].legend(fontsize=8, frameon=False)     # one legend
    fig.suptitle("Sensitivity of AEES to its weights (8 nodes, " + ", ".join(labels) + ")",
                 fontsize=11, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig("weights.png", dpi=180)
    say("saved weights_results.txt and weights.png (upload them)")


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it