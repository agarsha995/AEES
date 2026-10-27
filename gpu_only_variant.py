"""
============================================================
AEES Simulation
File: gpu_only_variant.py

Purpose:
    Tests AEES with all three job types: CPU-only, GPU-only
    and CPU+GPU.

    The real traces contain no GPU-only jobs: every MIT job
    asks for at least one CPU core. In this variant, MIT jobs
    that ask for exactly ONE core are treated as GPU-only
    (cpu = 0, resource_type = "GPU"). That single core only
    starts the program; the work runs on the GPU. All other
    job data (arrival, runtime, GPU count, predictions) stay
    exactly as in the real workload.

    The original workloads and results are not changed: the
    variant is written to new folders.

Results:
    workloads_gpuonly/<window>/   variant workloads
    results/gpuonly_<window>_*    one folder per run
    gpu_only_results.txt          the result table (upload this)
    gpu_only_results.csv          the same numbers

Usage (inside the AEES folder):
    python3 gpu_only_variant.py
    python3 gpu_only_variant.py --parallel 3   (3 runs at a time)
============================================================
"""

import argparse                                   # reads the command-line options
import csv                                        # writes the CSV result file
import json                                       # reads the metrics.json of every run
import subprocess                                 # runs the simulator
import sys                                        # the Python interpreter that runs this file
from concurrent.futures import ThreadPoolExecutor # runs several simulations at the same time
from pathlib import Path                          # folder and file handling

import pandas as pd                               # reads and writes the workload tables

PY = sys.executable                               # use the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)
LOADS = (70, 90)                                  # the two load levels in percent
WINDOWS = [("W1", "workloads"), ("W2", "workloads_w2"), ("W3", "workloads_w3")]   # name, original folder
TYPES = ("CPU", "GPU", "CPU+GPU")                 # the three job types


def job_type(cpu, gpu):                           # the AEES job type from the requested resources
    if gpu > 0 and cpu > 0:                       # cores and GPUs
        return "CPU+GPU"
    if gpu > 0:                                   # only GPUs
        return "GPU"
    return "CPU"                                  # only cores


def make_variant(src_dir, dst_dir, load):         # writes the variant workload of one window and load
    src = Path(src_dir) / f"workload_load{load}.csv"   # the original workload
    dst = Path(dst_dir) / f"workload_load{load}.csv"   # where the variant goes
    if dst.exists():                              # already made earlier
        return pd.read_csv(dst)                   # reuse it
    w = pd.read_csv(src)                          # read the original workload
    one_core = (w["source"] == "MIT") & (w["cpu"] == 1) & (w["gpu"] > 0)   # MIT jobs with exactly one core
    w.loc[one_core, "cpu"] = 0                    # no core reserved: the job only needs GPUs
    w.loc[one_core, "resource_type"] = "GPU"      # AEES now sees a GPU-only job
    dst.parent.mkdir(parents=True, exist_ok=True) # create the folder if needed
    w.to_csv(dst, index=False)                    # save the variant
    return w                                      # return it for the job counts


def runs_of(window, wl_dir, load):                # all runs of one window and load
    wl = f"workloads_gpuonly/{window}/workload_load{load}.csv"   # the variant workload
    pr = f"{wl_dir}/predictions.csv"              # the ORIGINAL predictions (same job ids, same runtimes)
    aees = ["--predictions", pr, "--policy", "aees-typed", *CAP]   # options shared by all AEES runs
    r = f"results/gpuonly_{window}"               # prefix of the result folders
    return {"FCFS": (f"{r}_fcfs_load{load}", ["--workload", wl, "--policy", "fcfs"]),
            "EASY": (f"{r}_easy_load{load}", ["--workload", wl, "--policy", "easy", *CAP]),
            "AEES": (f"{r}_aees_load{load}", ["--workload", wl, *aees]),
            "ps_EASY": (f"{r}_ps_easy_load{load}", ["--workload", wl, "--policy", "easy", *CAP, "--power-save"]),
            "ps_AEES": (f"{r}_ps_aees_load{load}", ["--workload", wl, *aees, "--power-save"]),
            "ps_FIRST": (f"{r}_ps_aees_first_load{load}",
                         ["--workload", wl, *aees, "--power-save", "--energy-first"])}   # key -> (folder, options)


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: shows up at once, also in a log file


def run_sim(job):                                 # one simulation; skipped if it already exists
    out, args = job                               # result folder and simulator options
    if (Path(out) / "metrics.json").exists():     # finished earlier?
        return f"  (exists) {out}"                # then reuse it
    r = subprocess.run([PY, "simulator.py", *args, "--out", out], capture_output=True, text=True)   # run it
    return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


def by_type(out):                                 # waiting time and placement per job type for one run
    p = Path(out) / "jobs.csv"                    # the per-job results of the run
    if not p.exists():                            # the run failed
        return None                               # nothing to report
    j = pd.read_csv(p)                            # one line per job
    j["type"] = [job_type(c, g) for c, g in zip(j["cpu"], j["gpu"])]   # the job type of every job
    res = {}                                      # results per job type
    for t in TYPES:                               # CPU, GPU, CPU+GPU
        part = j[j["type"] == t]                  # the jobs of this type
        if part.empty:                            # this type does not occur
            continue
        share = part["node_type"].value_counts(normalize=True)   # share of jobs per node type
        res[t] = {"n": len(part),                 # number of jobs
                  "wait_h": part["wait_time"].mean() / 3600,     # mean waiting time in hours
                  "on_CPU": 100 * share.get("CPU", 0.0),         # % placed on CPU nodes
                  "on_GPU": 100 * share.get("GPU", 0.0),         # % placed on GPU nodes
                  "on_HYBRID": 100 * share.get("HYBRID", 0.0)}   # % placed on hybrid nodes
    return res                                    # the results of this run


def metrics(out):                                 # the metrics.json of a run (None if missing)
    p = Path(out) / "metrics.json"                # the file
    return json.loads(p.read_text()) if p.exists() else None   # read it, or "missing"


def main():                                       # runs when the file is started from the terminal
    ap = argparse.ArgumentParser(description="AEES with CPU, GPU and CPU+GPU jobs")   # options
    ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time (default 1)")
    args = ap.parse_args()                        # read the options

    counts = []                                   # job counts per window and load (for the table)
    usable = []                                   # windows whose original workload exists
    for window, wl_dir in WINDOWS:                # every window
        if not (Path(wl_dir) / "predictions.csv").exists():   # original window missing
            say(f"  {wl_dir} not found, {window} skipped")    # explain and continue
            continue
        usable.append((window, wl_dir))           # remember it
        for load in LOADS:                        # both loads
            w = make_variant(wl_dir, f"workloads_gpuonly/{window}", load)   # build the variant
            types = [job_type(c, g) for c, g in zip(w["cpu"], w["gpu"])]   # job type of every job
            counts.append((window, load, {t: types.count(t) for t in TYPES}))   # count them

    jobs = [run for window, wl_dir in usable for load in LOADS
            for run in runs_of(window, wl_dir, load).values()]   # every run
    say(f"=== {len(jobs)} runs needed (existing ones are reused)")   # progress line
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
        for message in pool.map(run_sim, jobs):   # results come back in order
            say(message)                          # show each one

    lines = ["AEES with three job types (variant: MIT jobs with one core treated as GPU-only)", ""]
    lines.append("Job counts")                    # first table: how many jobs of each type
    for window, load, c in counts:                # every case
        lines.append(f"  {window}, {load}%:  CPU {c['CPU']:,}   GPU {c['GPU']:,}   CPU+GPU {c['CPU+GPU']:,}")

    rows = []                                     # rows of the CSV file
    for window, wl_dir in usable:                 # every window
        for load in LOADS:                        # every load
            runs = runs_of(window, wl_dir, load)  # the run folders of this case
            lines += ["", f"=== {window}, {load}% load", "",
                      f"{'Scheduler':<19}{'Type':<9}{'Jobs':>8}{'Wait (h)':>10}"
                      f"{'on CPU':>8}{'on GPU':>8}{'on HYB':>8}"]   # table head
            for label in ("FCFS", "EASY", "AEES"):   # waiting time and placement, no power saving
                res = by_type(runs[label][0])     # per-type results of this run
                if res is None:                   # failed run
                    lines.append(f"{label:<19}(run missing)")
                    continue
                first = True                      # print the scheduler name only once
                for t in TYPES:                   # every job type that occurs
                    if t not in res:
                        continue
                    x = res[t]                    # results of this type
                    lines.append(f"{label if first else '':<19}{t:<9}{x['n']:>8,}{x['wait_h']:>10.2f}"
                                 f"{x['on_CPU']:>7.1f}%{x['on_GPU']:>7.1f}%{x['on_HYBRID']:>7.1f}%")
                    rows.append({"window": window, "load": load, "scheduler": label, "type": t, **x})
                    first = False
            m = {k: metrics(runs[k][0]) for k in runs}   # metrics of all runs of this case
            lines.append("")                      # blank line before the summary
            for label, key in (("FCFS", "FCFS"), ("EASY", "EASY"), ("AEES", "AEES")):   # all-job summary
                if m[key]:
                    lines.append(f"{label:<19}mean wait {m[key]['all']['wait_mean_s'] / 3600:7.2f} h   "
                                 f"makespan {m[key]['makespan_days']:6.1f} d")
            for label, key in (("EASY", "ps_EASY"), ("AEES", "ps_AEES"),
                               ("AEES energy-first", "ps_FIRST")):   # energy with power saving
                if m[key]:
                    lines.append(f"{label:<19}energy {m[key]['energy']['total_kwh']:>10,.0f} kWh   "
                                 f"mean wait {m[key]['all']['wait_mean_s'] / 3600:6.2f} h (power saving)")

    text = "\n".join(lines) + "\n"                # the complete text
    Path("gpu_only_results.txt").write_text(text) # save the readable table
    with open("gpu_only_results.csv", "w", newline="") as f:   # save the per-type numbers as CSV
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["window"])   # columns
        w.writeheader()                           # column names
        w.writerows(rows)                         # one line per scheduler and job type
    say("\n" + text)                              # show the result
    say("Upload gpu_only_results.txt")            # what to send back


if __name__ == "__main__":                        # only when started directly (not when imported)
    main()                                        # run the program