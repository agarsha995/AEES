"""
============================================================
AEES Simulation
File: workload_builder.py

Purpose:
    Build the mixed evaluation workload used by every
    scheduler in the AEES simulation (FCFS, EASY, AEES).

    GPU jobs  : MIT Supercloud (scheduler_data.csv)
    CPU jobs  : HPC2N (HPC2N-2002-2.2-cln.swf)

    The original datasets are NOT modified. This module only
    selects, rescales and writes jobs to new CSV files.

Inclusion rules
---------------
MIT (GPU jobs):
    - runtime = time_end - time_start > 0
    - GPU request > 0 (parsed from gres_req)
    - nodes_alloc == 1         (single-node jobs only)
    - cpus_req <= MAX_NODE_CPU
    - gpu      <= MAX_NODE_GPU
    MIT CPU-only records are excluded: they carry no node
    information and implausible runtimes (see thesis).

HPC2N (CPU jobs):
    - runtime > 0
    - cpu = requested processors (allocated if missing)
    - cpu <= MAX_NODE_CPU

Jobs that ran past their own time limit are KEPT in both
sources: they are the test case for runtime underprediction.

Arrival scaling
---------------
The traces come from much larger systems than the simulated
cluster. Inter-arrival times of each stream are scaled so the
cluster runs at a chosen offered load L:

    GPU stream : load relative to all GPUs of the cluster
    CPU stream : load relative to the cores of the CPU nodes

    T (simulated span) = GPU demand / (L * total GPUs)
    MIT window  [0, W_mit]  is mapped to [0, T]
    HPC2N jobs are taken from START_WEEK onward until their
    core demand reaches L * CPU-node cores * T; that slice is
    also mapped to [0, T].

Original submit and end times are kept, so runtime predictors
can use the original trace history (no information leakage).

Outputs (in --out):
    mit_pool.csv          all MIT jobs passing the filter (predictor history)
    hpc2n_pool.csv        all HPC2N jobs passing the filter (predictor history)
    workload_load70.csv   simulation workload at 70% load (one per load level)
    workload_summary.txt  counts, exclusions and achieved loads

Usage:
    python3 workload_builder.py \
        --mit-csv scheduler_data.csv \
        --swf HPC2N-2002-2.2-cln.swf \
        --mit-weeks 24 25 --hpc2n-start-week 26 \
        --loads 0.7 0.9 --out workloads
============================================================
"""

import argparse                                   # reads the command-line options
from pathlib import Path                          # convenient handling of folders and file paths

import numpy as np                                # fast maths on whole columns
import pandas as pd                               # reads, filters and writes tables (CSV)

WEEK_S = 7 * 86400                                # one week in seconds
UNLIMITED_TIMELIMIT = 4294967294          # MIT values >= this mean "no limit"

SWF_COLUMNS = [                                   # the 18 standard columns of an SWF trace file:
    "id", "submit", "wait", "runtime", "alloc_cpu", "avg_cpu", "mem",    # columns 1-7
    "req_cpu", "req_time", "req_mem", "status", "user", "group",         # columns 8-13
    "exe", "queue", "partition", "prev", "think",                        # columns 14-18
]                                                 # end of the column names

OUTPUT_COLUMNS = [                                # the columns of the workload CSV that is written:
    "job_id", "source", "orig_id",                # job identity and origin
    "submit_time", "orig_submit_time", "orig_end_time",   # simulated arrival + original times
    "runtime", "cpu", "gpu", "resource_type", "partition",   # what the job needs and how long it runs
    "user_estimate", "state",                     # user's runtime estimate, final job state
]                                                 # end of the output columns


# ============================================================
# Cluster capacity
# ============================================================

def cluster_capacity(n_nodes=8):                  # how big the simulated cluster is
    """
    Read capacity from cluster_config.py so the workload always
    matches the simulated cluster. Falls back to the values of
    the current configuration if the module is not importable.
    """
    if n_nodes != 8:                              # scaling experiment: 16 or 32 nodes
        from cluster_scaled import capacity       # copies of the 8-node cluster
        return capacity(n_nodes)                  # their capacity figures
    try:                                          # try to read the user's cluster_config.py
        from cluster_config import cluster        # the 8-node cluster
        nodes = cluster.nodes                     # its list of nodes
        return {                                  # the capacity figures:
            "total_gpu": sum(n.total_gpu for n in nodes),   # all GPUs (12)
            "cpu_node_cores": sum(n.total_cpu for n in nodes if n.node_type == "CPU"),   # CPU-node cores (320)
            "max_node_cpu": max(n.total_cpu for n in nodes),   # largest node, cores (240)
            "max_node_gpu": max(n.total_gpu for n in nodes),   # largest node, GPUs (4)
            "source": "cluster_config.py",        # where the figures came from
        }                                         # end of the capacity figures
    except Exception:                             # if cluster_config.py cannot be imported:
        return {                                  # use the same figures, written in by hand
            "total_gpu": 12,
            "cpu_node_cores": 320,
            "max_node_cpu": 240,
            "max_node_gpu": 4,
            "source": "built-in defaults (cluster_config.py not importable)",
        }                                         # end of the fallback figures


# ============================================================
# Unique job ids
# ============================================================

def unique_ids(pool, log):                        # makes every job_id unique (repeated ids get #2, #3, ...)
    dup = pool["job_id"].duplicated(keep="first") # rows whose id already appeared earlier
    n = int(dup.sum())                            # how many repeated ids
    if n:                                         # only if there are repeats:
        k = pool.groupby("job_id").cumcount() + 1 # 1st, 2nd, 3rd occurrence of each id (in time order)
        pool.loc[dup, "job_id"] = pool.loc[dup, "job_id"] + "#" + k[dup].astype(str)   # e.g. MIT-123#2
    log.append(f"  repeated job ids renamed      : {n:,}")   # note it in the summary
    return pool                                   # the table with unique ids


# ============================================================
# MIT Supercloud (GPU jobs)
# ============================================================

def parse_gpu(gres):                              # number of GPUs from the gres_req text, e.g. "gpu:volta:2" -> 2
    """Same rule as MITSupercloudReader.detect_gpu."""
    if pd.isna(gres):                             # empty field?
        return 0                                  # no GPUs
    value = str(gres).lower().strip()             # clean up the text
    if "gpu" not in value:                        # no GPU mentioned?
        return 0                                  # no GPUs
    try:                                          # the number is after the last ":"
        return int(value.split(":")[-1])          # e.g. "gpu:volta:2" -> 2
    except ValueError:                            # not a number?
        return 0                                  # treat as no GPUs


def load_mit_pool(path, cap, log):                # reads MIT and keeps only usable GPU jobs
    d = pd.read_csv(path)                         # load scheduler_data.csv
    log.append(f"MIT records read              : {len(d):,}")   # note how many rows were read

    d["runtime"] = d["time_end"] - d["time_start"]   # actual runtime = end - start (s)
    d["gpu"] = d["gres_req"].apply(parse_gpu)     # GPUs requested by each job

    steps = [                                     # the filter steps, in order:
        ("runtime > 0", d["runtime"] > 0),        # 1. a real, positive runtime
        ("GPU request > 0", d["gpu"] > 0),        # 2. a GPU job (CPU-only MIT records are unusable)
        ("nodes_alloc == 1", d["nodes_alloc"] == 1),   # 3. ran on exactly one node
        (f"cpus_req <= {cap['max_node_cpu']}", d["cpus_req"] <= cap["max_node_cpu"]),   # 4. fits a node (cores)
        (f"gpu <= {cap['max_node_gpu']}", d["gpu"] <= cap["max_node_gpu"]),             # 5. fits a node (GPUs)
    ]                                             # end of the filter steps
    mask = pd.Series(True, index=d.index)         # start with "keep every job"
    for label, cond in steps:                     # apply the steps one after another:
        mask &= cond                              # keep only jobs that also pass this step
        log.append(f"  after {label:<24}: {int(mask.sum()):,}")   # note how many remain
    d = d[mask].copy()                            # the jobs that passed every step

    limit = d["timelimit"].where(d["timelimit"] < UNLIMITED_TIMELIMIT)   # unlimited -> empty (NaN)
    pool = pd.DataFrame({                         # build the MIT job table in the common format:
        "job_id": "MIT-" + d["id_job"].astype("int64").astype(str),   # unique id, e.g. "MIT-123"
        "source": "MIT",                          # where the job comes from
        "orig_id": d["id_job"].astype("int64"),   # original MIT job id
        "orig_submit_time": d["time_submit"].astype(float),   # original arrival time
        "orig_end_time": d["time_end"].astype(float),         # original end time
        "runtime": d["runtime"].astype(float),    # actual runtime (s)
        "cpu": d["cpus_req"].astype(int),         # cores requested
        "gpu": d["gpu"].astype(int),              # GPUs requested
        "resource_type": "CPU+GPU",            # every kept MIT job has cpu > 0 and gpu > 0
        "partition": d["partition"].astype(str), # MIT partition name
        "user_estimate": limit * 60.0,         # MIT timelimit is in minutes; NaN = unlimited
        "state": d["state"],                      # final job state
    })                                            # end of the MIT table
    past = (pool["runtime"] > pool["user_estimate"]).sum()   # jobs that ran longer than their limit
    log.append(f"  unlimited timelimit           : {int(pool['user_estimate'].isna().sum()):,}")   # note
    log.append(f"  ran past finite timelimit     : {int(past):,} (kept)")                          # note
    return unique_ids(pool.sort_values("orig_submit_time").reset_index(drop=True), log)   # sorted, unique ids


# ============================================================
# HPC2N (CPU jobs)
# ============================================================

def load_hpc2n_pool(path, cap, log):              # reads HPC2N and keeps usable CPU jobs
    h = pd.read_csv(path, comment=";", sep=r"\s+", header=None, names=SWF_COLUMNS)   # read the SWF file
    log.append(f"HPC2N records read            : {len(h):,}")   # note how many rows were read

    h["cpu"] = h["req_cpu"].where(h["req_cpu"] > 0, h["alloc_cpu"])   # requested cores (allocated if missing)
    steps = [                                     # the filter steps, in order:
        ("runtime > 0", h["runtime"] > 0),        # 1. a real, positive runtime
        ("cpu > 0", h["cpu"] > 0),                # 2. a known core count
        (f"cpu <= {cap['max_node_cpu']}", h["cpu"] <= cap["max_node_cpu"]),   # 3. fits a node
    ]                                             # end of the filter steps
    mask = pd.Series(True, index=h.index)         # start with "keep every job"
    for label, cond in steps:                     # apply the steps one after another:
        mask &= cond                              # keep only jobs that also pass this step
        log.append(f"  after {label:<24}: {int(mask.sum()):,}")   # note how many remain
    h = h[mask].copy()                            # the jobs that passed every step

    req = h["req_time"].where(h["req_time"] > 0)  # requested time; missing (-1) -> empty
    pool = pd.DataFrame({                         # build the HPC2N job table in the common format:
        "job_id": "HPC2N-" + h["id"].astype(str), # unique id, e.g. "HPC2N-123"
        "source": "HPC2N",                        # where the job comes from
        "orig_id": h["id"].astype("int64"),       # original HPC2N job id
        "orig_submit_time": h["submit"].astype(float),   # original arrival time
        "orig_end_time": (h["submit"] + h["wait"].clip(lower=0) + h["runtime"]).astype(float),   # arrival+wait+run
        "runtime": h["runtime"].astype(float),    # actual runtime (s)
        "cpu": h["cpu"].astype(int),              # cores
        "gpu": 0,                                 # CPU jobs need no GPU
        "resource_type": "CPU",                   # CPU-only job
        "partition": "hpc2n-q" + h["queue"].astype(str),   # HPC2N queue used as "partition"
        "user_estimate": req.astype(float),     # SWF requested time, already in seconds
        "state": h["status"],                     # SWF status
    })                                            # end of the HPC2N table
    past = (pool["runtime"] > pool["user_estimate"]).sum()   # jobs that ran longer than requested
    log.append(f"  missing requested time        : {int(pool['user_estimate'].isna().sum()):,}")   # note
    log.append(f"  ran past requested time       : {int(past):,} (kept)")                          # note
    return unique_ids(pool.sort_values("orig_submit_time").reset_index(drop=True), log)   # sorted, unique ids


# ============================================================
# Window selection and arrival scaling
# ============================================================

def build_workload(mit_pool, hpc2n_pool, mit_weeks, hpc2n_start_week, load, cap, log):   # one load level
    # ---- GPU stream: MIT window ----
    w0, w1 = min(mit_weeks), max(mit_weeks)       # first and last week of the MIT window (24, 25)
    mit_start = w0 * WEEK_S                       # window start in seconds
    mit_span = (w1 - w0 + 1) * WEEK_S             # window length in seconds (2 weeks)
    in_win = (mit_pool["orig_submit_time"] >= mit_start) & \
             (mit_pool["orig_submit_time"] < mit_start + mit_span)   # jobs submitted inside the window
    mit = mit_pool[in_win].copy()                 # the MIT jobs of the window
    if mit.empty:                                 # nothing in the window?
        raise SystemExit(f"No MIT jobs in weeks {w0}-{w1}")   # stop with a message

    gpu_demand = float((mit["gpu"] * mit["runtime"]).sum())   # total GPU-seconds the window needs
    sim_span = gpu_demand / (load * cap["total_gpu"])         # simulated time so 12 GPUs are busy load% of it
    s_gpu = sim_span / mit_span                   # stretch factor for MIT arrival times
    mit["submit_time"] = (mit["orig_submit_time"] - mit_start) * s_gpu   # new arrival times, starting at 0

    # ---- CPU stream: HPC2N slice filling the same simulated span ----
    h_start = hpc2n_start_week * WEEK_S           # where the HPC2N slice starts (week 26)
    h = hpc2n_pool[hpc2n_pool["orig_submit_time"] >= h_start].copy()   # HPC2N jobs from that week on
    required = load * cap["cpu_node_cores"] * sim_span        # core-seconds needed for load% on CPU nodes
    cum = (h["cpu"] * h["runtime"]).cumsum()      # running total of core-seconds, job by job
    reached = np.nonzero(cum.to_numpy() >= required)[0]       # positions where the total is reached
    if len(reached) == 0:                         # never reached?
        raise SystemExit("HPC2N trace too short for the requested load; lower the load "   # stop with
                         "or choose an earlier --hpc2n-start-week")                        # a message
    cut = reached[0]                                  # first job reaching the demand
    cutoff_time = float(h["orig_submit_time"].iloc[cut])      # its original arrival time
    h = h[h["orig_submit_time"] < cutoff_time].copy()         # keep the jobs before that time
    h_span = cutoff_time - h_start                # length of the HPC2N slice in seconds
    s_cpu = sim_span / h_span                     # stretch (or compress) factor for HPC2N arrivals
    h["submit_time"] = (h["orig_submit_time"] - h_start) * s_cpu   # new arrival times, starting at 0

    jobs = pd.concat([mit, h], ignore_index=True) # put both streams into one table
    jobs = jobs.sort_values(["submit_time", "job_id"]).reset_index(drop=True)   # order by arrival

    # ---- Achieved offered loads ----
    gpu_load = gpu_demand / (cap["total_gpu"] * sim_span)     # check: GPU load actually reached
    cpu_load = float((h["cpu"] * h["runtime"]).sum()) / (cap["cpu_node_cores"] * sim_span)   # check: CPU load
    gpu_job_cores = float((mit["cpu"] * mit["runtime"]).sum()) / sim_span   # cores GPU jobs use on average

    pct = int(round(load * 100))                  # e.g. 0.7 -> 70
    log += [                                      # summary lines for this load level:
        "",
        f"--- Workload at {pct}% target load ---",
        f"{'MIT weeks ' + str(w0) + '-' + str(w1):<23}: {len(mit):,} GPU jobs, "
        f"{gpu_demand / 3600:,.0f} GPU-h",
        f"{'HPC2N from week ' + str(hpc2n_start_week):<23}: {len(h):,} CPU jobs, "
        f"{h_span / WEEK_S:.1f} original weeks",
        f"Simulated span         : {sim_span / 86400:,.1f} days ({sim_span / WEEK_S:.1f} weeks)",
        f"Arrival scale MIT      : x{s_gpu:.2f} (stretched)" if s_gpu >= 1 else
        f"Arrival scale MIT      : x{s_gpu:.2f} (compressed)",
        f"Arrival scale HPC2N    : x{s_cpu:.2f} " + ("(stretched)" if s_cpu >= 1 else "(compressed)"),
        f"Offered GPU load       : {gpu_load:.1%} of {cap['total_gpu']} GPUs",
        f"Offered CPU load       : {cpu_load:.1%} of {cap['cpu_node_cores']} CPU-node cores",
        f"Cores used by GPU jobs : {gpu_job_cores:.1f} on average",
        f"Total jobs             : {len(jobs):,}",
    ]                                             # end of the summary lines
    return jobs[OUTPUT_COLUMNS]                   # the finished workload (only the output columns)


# ============================================================
# Main
# ============================================================

def main():                                       # runs when the file is started from the terminal
    ap = argparse.ArgumentParser(description="Build the mixed AEES evaluation workload.")   # option parser
    ap.add_argument("--mit-csv", default="scheduler_data.csv")           # MIT data file
    ap.add_argument("--swf", default="HPC2N-2002-2.2-cln.swf")           # HPC2N data file
    ap.add_argument("--mit-weeks", type=int, nargs="+", default=[24, 25])   # MIT window weeks
    ap.add_argument("--hpc2n-start-week", type=int, default=26)          # HPC2N start week
    ap.add_argument("--loads", type=float, nargs="+", default=[0.7, 0.9])   # load levels to build
    ap.add_argument("--out", default="workloads")                        # output folder
    ap.add_argument("--nodes", type=int, default=8)                      # cluster size: 8, 16 or 32
    args = ap.parse_args()                        # read the options

    out = Path(args.out)                          # the output folder
    out.mkdir(parents=True, exist_ok=True)        # create it if needed
    cap = cluster_capacity(args.nodes)            # read the cluster size (8, 16 or 32 nodes)

    log = [                                       # first lines of the summary:
        "AEES evaluation workload",
        "=" * 60,
        f"Cluster capacity from {cap['source']}:",
        f"  GPUs {cap['total_gpu']}, CPU-node cores {cap['cpu_node_cores']}, "
        f"largest node {cap['max_node_cpu']} cores / {cap['max_node_gpu']} GPUs",
        "",
    ]                                             # end of the first lines
    mit_pool = load_mit_pool(args.mit_csv, cap, log)   # read + filter MIT
    log.append("")                                # empty line in the summary
    hpc2n_pool = load_hpc2n_pool(args.swf, cap, log)   # read + filter HPC2N

    mit_pool.to_csv(out / "mit_pool.csv", index=False)       # save all usable MIT jobs
    hpc2n_pool.to_csv(out / "hpc2n_pool.csv", index=False)   # save all usable HPC2N jobs (predictor history)

    for load in args.loads:                       # for every load level (0.7, 0.9):
        jobs = build_workload(mit_pool, hpc2n_pool, args.mit_weeks,   # build the workload
                              args.hpc2n_start_week, load, cap, log)
        jobs.to_csv(out / f"workload_load{int(round(load * 100))}.csv", index=False)   # and save it

    text = "\n".join(log)                         # the whole summary as one text
    (out / "workload_summary.txt").write_text(text + "\n")   # save the summary
    print(text)                                   # show it on screen
    print(f"\nFiles written to {out.resolve()}")  # where the files went


if __name__ == "__main__":                        # only when started directly (not when imported):
    main()                                        # run main()