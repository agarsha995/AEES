"""
============================================================
AEES Simulation
File: metrics_table.py

Purpose:
    Collects the six evaluation metrics of the thesis
    (makespan, waiting time, throughput, utilisation,
    energy, prediction error) for all three windows and
    both load levels in one table.

    Runs that are missing are simulated first. Runs that
    already exist (results/<name>/metrics.json) are reused,
    so nothing is computed twice. Window 3 is built first
    if its workload folder does not exist yet.

    No existing file is changed.

Results:
    metrics_table.txt   readable table (upload this file)
    metrics_table.csv   the same numbers for further use

Usage (inside the AEES folder, next to scheduler_data.csv
and HPC2N-2002-2.2-cln.swf):
    python3 metrics_table.py
    python3 metrics_table.py --parallel 3   (3 runs at a time)
============================================================
"""

import argparse                                   # reads the command-line options
import csv                                        # writes the CSV result file
import json                                       # reads the metrics.json of every run
import subprocess                                 # runs the other Python scripts
import sys                                        # the Python interpreter that runs this file
from concurrent.futures import ThreadPoolExecutor # runs several simulations at the same time
from pathlib import Path                          # folder and file handling

PY = sys.executable                               # use the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)
LOADS = (70, 90)                                  # the two load levels in percent

# Windows: name, workload folder, prefix of the result folders, (MIT weeks, HPC2N start week)
WINDOWS = [("W1", "workloads",    "results/",    None),          # window 1 (already built)
           ("W2", "workloads_w2", "results/w2_", None),          # window 2 (already built)
           ("W3", "workloads_w3", "results/w3_", (32, 33, 100))] # window 3 (built here if missing)


def runs_of(prefix, wl_dir, load):                # all runs needed for one window and one load
    wl = f"{wl_dir}/workload_load{load}.csv"      # the workload file
    pr = f"{wl_dir}/predictions.csv"              # the predictions of this window
    aees = ["--predictions", pr, "--policy", "aees-typed", *CAP]  # options shared by all AEES runs
    if prefix == "results/":                      # window 1 used other folder names than windows 2 and 3
        names = {"fcfs": f"fcfs_load{load}", "easy": f"easy_7d_load{load}",          # no power saving
                 "aees": f"aees-typed_q0.90_load{load}",
                 "ps_fcfs": f"ps_fcfs_load{load}", "ps_easy": f"ps_easy_load{load}",  # power saving
                 "ps_aees": f"ps_aees_load{load}", "ps_first": f"ps_aees_energy-first_load{load}"}
    else:                                         # windows 2 and 3 share one naming scheme
        names = {"fcfs": f"fcfs_load{load}", "easy": f"easy_load{load}", "aees": f"aees_load{load}",
                 "ps_fcfs": f"ps_fcfs_load{load}", "ps_easy": f"ps_easy_load{load}",
                 "ps_aees": f"ps_aees_load{load}", "ps_first": f"ps_aees_first_load{load}"}
    args = {"fcfs": ["--workload", wl, "--policy", "fcfs"],                       # FCFS, first-fit
            "easy": ["--workload", wl, "--policy", "easy", *CAP],                 # EASY backfilling
            "aees": ["--workload", wl, *aees],                                    # full AEES (Option B)
            "ps_fcfs": ["--workload", wl, "--policy", "fcfs", "--power-save"],    # FCFS with power saving
            "ps_easy": ["--workload", wl, "--policy", "easy", *CAP, "--power-save"],   # EASY with power saving
            "ps_aees": ["--workload", wl, *aees, "--power-save"],                 # AEES with power saving
            "ps_first": ["--workload", wl, *aees, "--power-save", "--energy-first"]}   # AEES energy-first
    return {key: (prefix + names[key], args[key]) for key in names}   # key -> (result folder, options)


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: shows up at once, also in a log file


def run_sim(job):                                 # one simulation; skipped if it already exists
    out, args = job                               # result folder and simulator options
    if (Path(out) / "metrics.json").exists():     # finished earlier?
        return f"  (exists) {out}"                # then reuse it
    cmd = [PY, "simulator.py", *args, "--out", out]   # the simulator command
    r = subprocess.run(cmd, capture_output=True, text=True)   # run it and catch its output
    return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


def build_window(wl_dir, spec):                   # builds a window's workload and predictions if missing
    out = Path(wl_dir)                            # the workload folder
    if (out / "predictions.csv").exists():        # already built
        return True                               # nothing to do
    if spec is None:                              # windows 1 and 2 must exist already
        say(f"  {wl_dir} is missing; build it first as before")   # explain the problem
        return False                              # this window cannot be used
    m0, m1, h = spec                              # MIT weeks and HPC2N start week
    say(f"  building {wl_dir} (MIT weeks {m0}-{m1}, HPC2N from week {h})")   # progress line
    b = subprocess.run([PY, "workload_builder.py", "--mit-csv", "scheduler_data.csv",
                        "--swf", "HPC2N-2002-2.2-cln.swf", "--mit-weeks", str(m0), str(m1),
                        "--hpc2n-start-week", str(h), "--loads", "0.7", "0.9", "--out", str(out)],
                       capture_output=True, text=True)   # build the workload
    if b.returncode != 0:                         # building failed
        say(f"  could not build {wl_dir}: {b.stderr.strip()[-300:]}")   # show why
        return False                              # this window cannot be used
    subprocess.run([PY, "predictors_sim.py", "--workload", str(out / "workload_load70.csv"),
                    "--mit-csv", "scheduler_data.csv", "--hpc2n-pool", str(out / "hpc2n_pool.csv"),
                    "--out", str(out / "predictions.csv")], capture_output=True, text=True)   # predictions
    return (out / "predictions.csv").exists()     # usable only if the predictions were written


def read(out):                                    # metrics of one finished run (None if missing)
    p = Path(out) / "metrics.json"                # the metrics file of the run
    return json.loads(p.read_text()) if p.exists() else None   # read it, or report "missing"


def get(d, *keys, scale=1.0):                     # a nested value, or None if an older run lacks it
    for k in keys:                                # walk down the nested dictionaries
        if not isinstance(d, dict) or k not in d: # the value is missing in this run
            return None                           # report "no value"
        d = d[k]                                  # one level deeper
    return None if d is None else d * scale       # the value, converted if needed


def row(window, load, label, m, e=None):          # one table row from a run (m) and its power-saving run (e)
    return {"window": window, "load": load, "scheduler": label,                    # which case
            "makespan_days": get(m, "makespan_days"),                               # makespan
            "wait_all_h": get(m, "all", "wait_mean_s", scale=1 / 3600),             # mean wait, all jobs
            "wait_gpu_h": get(m, "gpu_jobs", "wait_mean_s", scale=1 / 3600),        # mean wait, GPU jobs
            "throughput_jobs_h": get(m, "throughput_jobs_per_h"),                   # throughput
            "util_gpu_pct": get(m, "utilization", "gpu_all", scale=100),            # GPU utilisation
            "util_cores_pct": get(m, "utilization", "cores_all", scale=100),        # core utilisation
            "energy_kwh": get(e, "energy", "total_kwh"),                            # energy (power saving on)
            "est_too_short_pct": get(m, "estimates", "estimate_too_short_share", scale=100),   # too short
            "est_median_err_h": get(m, "estimates", "estimate_median_error_h")}     # median estimate error


def fmt(v, digits):                               # number as text; "-" when there is no value
    return "-" if v is None else f"{v:,.{digits}f}"   # thousands separator and fixed digits


def main():                                       # runs when the file is started from the terminal
    ap = argparse.ArgumentParser(description="Six metrics for all windows and loads")   # options
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time (default 1)")
    args = ap.parse_args()                        # read the options

    usable = []                                   # windows that have workload and predictions
    for window, wl_dir, prefix, spec in WINDOWS:  # every window
        if build_window(wl_dir, spec):            # build it if needed
            usable.append((window, wl_dir, prefix))   # remember it

    jobs = [run for _, wl_dir, prefix in usable for load in LOADS
            for run in runs_of(prefix, wl_dir, load).values()]   # every run of every usable window
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")   # progress line
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # run them, several at a time
        for message in pool.map(run_sim, jobs):   # results come back in order
            say(message)                          # show each one

    rows = []                                     # all table rows
    for window, wl_dir, prefix in usable:         # every usable window
        for load in LOADS:                        # every load level
            r = {k: read(out) for k, (out, _) in runs_of(prefix, wl_dir, load).items()}   # all its runs
            pairs = [("FCFS", "fcfs", "ps_fcfs"), ("EASY", "easy", "ps_easy"),        # label, run, energy run
                     ("AEES", "aees", "ps_aees"), ("AEES energy-first", "aees", "ps_first")]
            for label, key, ekey in pairs:        # one row per scheduler
                if label == "AEES energy-first":  # energy-first exists only with power saving:
                    m = r[ekey]                   # so all its metrics come from that run
                else:
                    m = r[key]                    # the run without power saving
                if m is not None:                 # skip runs that failed
                    rows.append(row(window, load, label, m, r[ekey]))   # add the row

    head = (f"{'Case':<10}{'Scheduler':<19}{'Makesp.':>8}{'Wait':>8}{'GPU wait':>9}{'Thrpt':>7}"
            f"{'GPU util':>9}{'Core util':>10}{'Energy':>9}{'Too short':>10}{'Med.err':>8}")   # header
    units = (f"{'':<10}{'':<19}{'(d)':>8}{'(h)':>8}{'(h)':>9}{'(j/h)':>7}"
             f"{'(%)':>9}{'(%)':>10}{'(kWh)':>9}{'(%)':>10}{'(h)':>8}")   # units line
    lines = ["Six metrics per window and load", "Makespan, waiting, throughput, utilisation and "
             "estimate errors: runs without power saving (energy-first: with power saving).",
             "Energy: runs with power saving.", "", head, units, "-" * len(head)]   # table top
    last = None                                   # the previous case (for blank lines between cases)
    for x in rows:                                # every row
        case = f"{x['window']}, {x['load']}%"     # e.g. "W1, 70%"
        if last is not None and case != last:     # a new case begins
            lines.append("")                      # leave one blank line
        lines.append(f"{case if case != last else '':<10}{x['scheduler']:<19}"
                     f"{fmt(x['makespan_days'], 1):>8}{fmt(x['wait_all_h'], 2):>8}{fmt(x['wait_gpu_h'], 2):>9}"
                     f"{fmt(x['throughput_jobs_h'], 2):>7}{fmt(x['util_gpu_pct'], 1):>9}"
                     f"{fmt(x['util_cores_pct'], 1):>10}{fmt(x['energy_kwh'], 0):>9}"
                     f"{fmt(x['est_too_short_pct'], 1):>10}{fmt(x['est_median_err_h'], 2):>8}")   # the row
        last = case                               # remember the case

    for window, wl_dir, _ in usable:              # raw prediction accuracy of every window
        p = Path(wl_dir) / "predictions_summary.txt"   # written by predictors_sim.py
        lines += ["", f"=== Raw prediction accuracy, {window} ({p})",
                  p.read_text().strip() if p.exists() else "(file not found)"]   # copy it in

    text = "\n".join(lines) + "\n"                # the complete text
    Path("metrics_table.txt").write_text(text)    # save the readable table
    with open("metrics_table.csv", "w", newline="") as f:   # save the numbers as CSV
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["window"])   # columns
        w.writeheader()                           # first line: column names
        w.writerows(rows)                         # one line per row
    say("\n" + text)                              # show the table
    say("Upload metrics_table.txt")               # what to send back


if __name__ == "__main__":                        # only when started directly (not when imported)
    main()                                        # run the program