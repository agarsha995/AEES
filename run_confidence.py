"""
============================================================
AEES Simulation
File: run_confidence.py

Purpose:
    The extra experiment asked for by Prof. Li, built on the
    result of reservation_analysis.py:

      - 99.5% of the late reservations of AEES come from ONE
        term of the estimate  min(T_hat * f, user limit):
        T_hat * f was too short;
      - the jobs that ran too long had a prediction confidence
        of about 0.01, i.e. AEES already KNEW that these
        predictions were unreliable, but the estimate ignores
        the confidence.

    The fix tested here lets the confidence kappa decide how far
    AEES trusts T_hat * f (policies_sim.py, AEES.current_estimate):

      threshold version  kappa < k_min  ->  estimate = user limit
                         otherwise      ->  estimate = min(T_hat * f, user limit)
      blended version    estimate = limit - kappa * (limit - T_hat * f)
                         (kappa = 1: T_hat * f, kappa = 0: user limit)
      promise-only       the rule above only for promised start times
      reservation-aware  estimate unchanged; jobs with kappa < k_min keep
                         off the node the head job's reservation is on,
                         if another suitable node is free (node choice)

    The six-policy score is not changed; only the runtime
    estimate used for planning. Every variant runs in the six
    cases (3 windows x 70/90% load), with power saving, and is
    compared with EASY and the current AEES (energy-first).

    Needs the runs of run_scaling.py (EASY and AEES of the same
    cluster size). Existing runs are reused.

Results:
    confidence_results.txt   readable tables (upload this)
    confidence.png           line graphs: case on the x axis

Usage (inside the AEES folder):
    nohup python3 run_confidence.py --parallel 3 > run_confidence.log 2>&1 &
    python3 run_confidence.py --nodes 8 16 32 --parallel 3   (also the larger clusters)
============================================================
"""

import argparse                                   # reads the command-line options
import json                                       # reads metrics.json
import subprocess                                 # runs the simulator
import sys                                        # the Python interpreter that runs this file
from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
from pathlib import Path                          # folder and file handling

import pandas as pd                               # reads jobs.csv

from run_scaling import WINDOWS, LOADS, workload_dir, result_dir   # the same cases and folders as the scaling runs
from run_extras import wasted                     # idle capacity while jobs wait

PY = sys.executable                               # the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)

# Variants: short name, extra simulator options, label
VARIANTS = [("conf_t02", ["--conf-threshold", "0.02"], "AEES, limit if conf < 0.02"),
            ("conf_t05", ["--conf-threshold", "0.05"], "AEES, limit if conf < 0.05"),
            ("conf_t10", ["--conf-threshold", "0.10"], "AEES, limit if conf < 0.10"),
            ("conf_blend", ["--conf-blend"], "AEES, confidence-weighted"),
            ("conf_p10", ["--conf-threshold", "0.10", "--conf-promise-only"], "AEES, promises: conf < 0.10"),
            ("conf_pblend", ["--conf-blend", "--conf-promise-only"], "AEES, promises: conf-weighted"),
            ("res_10", ["--res-aware", "0.10"], "AEES, reservation-aware 0.10"),
            ("res_30", ["--res-aware", "0.30"], "AEES, reservation-aware 0.30")]
AEES_OPTS = ["--policy", "aees-typed", "--energy-first"]   # the AEES configuration of the thesis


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
    j = pd.read_csv(p / "jobs.csv")               # one row per job
    idle_gpu = wasted(j)[0]                       # idle GPUs while GPU jobs wait (%)
    return {"wait": m["all"]["wait_mean_s"] / 3600,                       # mean waiting time (h)
            "bsld": m["all"]["bounded_slowdown_mean"],                    # mean bounded slowdown
            "energy": m["energy"]["total_kwh"],                           # total energy (kWh)
            "late": 100 * m["estimates"].get("reserved_started_late_share", 0.0),   # late reservations (%)
            "lateness": m["estimates"].get("reserved_mean_delay_h", 0.0), # mean lateness of late ones (h)
            "short": 100 * float((j["runtime"] > j["planned_estimate"] + 1.0).mean()),   # too-short estimates (%)
            "idle_gpu": idle_gpu,                 # idle GPUs while GPU jobs wait (%)
            "moved": 100 * float(j["avoided_reserved_node"].mean()) if "avoided_reserved_node" in j else 0.0}   # kept off the reserved node (%)


def change(x, b):                                 # change compared with EASY in percent
    return None if x is None or b in (None, 0) else 100 * (x - b) / b


def cell(x, sign=True):                           # one table cell
    if x is None:                                 # missing
        return f"{'-':>9}"
    return f"{x:+8.1f}%" if sign else f"{x:8.1f}%"


def main():                                       # run, read, report
    ap = argparse.ArgumentParser(description="Confidence-aware runtime estimate for AEES")
    ap.add_argument("--nodes", type=int, nargs="+", default=[8], help="cluster sizes (default 8)")
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time")
    args = ap.parse_args()                        # read the options

    jobs = []                                     # the simulations to run
    for n in args.nodes:                          # every cluster size
        for win in WINDOWS:                       # every window
            wd = workload_dir(n, win)             # its workload folder
            if not Path(wd, "predictions.csv").exists():   # built by run_scaling.py
                say(f"  {wd} missing: run run_scaling.py first")
                continue
            for load_ in LOADS:                   # both loads
                for short, opts, _ in VARIANTS:   # every variant
                    jobs.append((result_dir(n, win, short, load_),
                                 ["--workload", f"{wd}/workload_load{load_}.csv",
                                  "--predictions", f"{wd}/predictions.csv",
                                  *AEES_OPTS, *opts, *CAP, "--power-save", "--nodes", str(n)]))
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
        for message in pool.map(run_sim, jobs):   # results in order
            say(message)

    cases = [(w, l) for w in WINDOWS for l in LOADS]   # the six cases
    labels = [f"{w[0]}, {l}%" for w, l in cases] # their names
    rows = [("easy", "EASY"), ("aees_first", "AEES (current)")] + [(s, lab) for s, _, lab in VARIANTS]
    lines = ["Confidence-aware estimate: AEES variants compared with EASY and the current AEES",
             "(energy-first, power saving on). wait/slowdown/energy: change vs EASY; other rows: values.", ""]
    curves = {}                                   # (nodes, metric, label) -> values per case
    for n in args.nodes:                          # every cluster size
        lines.append(f"================ {n} nodes ================")
        data = {s: [metrics(result_dir(n, w, s, l)) for w, l in cases] for s, _ in rows}   # all runs
        for key, title, rel in (("wait", "Mean waiting time (change vs EASY)", True),
                                ("bsld", "Mean bounded slowdown (change vs EASY)", True),
                                ("energy", "Total energy (change vs EASY)", True),
                                ("late", "Reserved jobs started late (%)", False),
                                ("lateness", "Mean lateness of late reserved jobs (h)", False),
                                ("short", "Estimates too short (%)", False),
                                ("idle_gpu", "Idle GPUs while GPU jobs wait (%)", False),
                                ("moved", "Jobs kept off the reserved node (%)", False)):
            lines += ["", f"--- {title}", f"  {'':30}" + "".join(f"{c:>10}" for c in labels) + "      mean"]
            for s, lab in rows:                   # every scheduler
                if rel and s == "easy":           # EASY is the reference of the changes
                    continue
                vals = []                         # the values of this row
                for i, m in enumerate(data[s]):   # every case
                    x = None if m is None else m[key]   # its value
                    if rel:                       # change compared with EASY
                        b = data["easy"][i]       # EASY in the same case
                        x = change(x, None if b is None else b[key])
                    vals.append(x)
                ok = [v for v in vals if v is not None]   # existing values
                mean = sum(ok) / len(ok) if ok else None  # mean over the cases
                if key == "lateness":             # hours, not percent
                    lines.append(f"  {lab:30}" + "".join(f"{v:10.2f}" if v is not None else f"{'-':>10}" for v in vals)
                                 + (f"{mean:10.2f}" if mean is not None else ""))
                else:
                    lines.append(f"  {lab:30}" + "".join(cell(v, rel) for v in vals) + "  " + cell(mean, rel))
                curves[(n, key, lab)] = vals      # for the figure
        lines.append("")
    text = "\n".join(lines)                       # the report
    Path("confidence_results.txt").write_text(text + "\n")   # save it
    say(text)                                     # show it

    try:                                          # figure (optional)
        import matplotlib                         # plotting library
        matplotlib.use("Agg")                     # draw to a file
        import matplotlib.pyplot as plt           # plotting functions
    except ImportError:                           # no matplotlib
        return
    n = args.nodes[0]                             # the figure shows the first cluster size
    panels = [("late", "Reserved jobs started late (%)"), ("wait", "Waiting time: change vs EASY (%)"),
              ("energy", "Total energy: change vs EASY (%)")]
    colors = {"EASY": "#6b7280", "AEES (current)": "#2a78d6", "AEES, limit if conf < 0.02": "#1baf7a",
              "AEES, limit if conf < 0.05": "#eb6834", "AEES, limit if conf < 0.10": "#9b59b6",
              "AEES, confidence-weighted": "#c0392b", "AEES, promises: conf < 0.10": "#16a085",
              "AEES, promises: conf-weighted": "#2c3e50", "AEES, reservation-aware 0.10": "#d4a017",
              "AEES, reservation-aware 0.30": "#8e44ad"}
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))   # three panels
    x = list(range(len(labels)))                  # x positions
    for ax, (key, title) in zip(axes, panels):    # every panel
        if key != "late":                         # change panels: EASY is the zero line
            ax.axhline(0, color="#9ca3af", linewidth=1)
        for _, lab in rows:                       # every scheduler
            ys = curves.get((n, key, lab))        # its values
            if ys:                                # draw if present
                ax.plot(x, [v if v is not None else float("nan") for v in ys], marker="o", linewidth=2,
                        color=colors.get(lab, "#000000"), label=lab,
                        linestyle="--" if lab in ("EASY", "AEES (current)") else "-")
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xticks(x)
        ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)
        ax.set_xlabel("Case (window, load)", fontsize=9)
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].legend(fontsize=8, frameon=False)     # one legend
    fig.suptitle(f"Confidence-aware estimate for AEES ({n} nodes, power saving on)", fontsize=11, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig("confidence.png", dpi=180)
    say("saved confidence_results.txt and confidence.png (upload them)")


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it