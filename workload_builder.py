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

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

WEEK_S = 7 * 86400
UNLIMITED_TIMELIMIT = 4294967294          # MIT values >= this mean "no limit"

SWF_COLUMNS = [
    "id", "submit", "wait", "runtime", "alloc_cpu", "avg_cpu", "mem",
    "req_cpu", "req_time", "req_mem", "status", "user", "group",
    "exe", "queue", "partition", "prev", "think",
]

OUTPUT_COLUMNS = [
    "job_id", "source", "orig_id",
    "submit_time", "orig_submit_time", "orig_end_time",
    "runtime", "cpu", "gpu", "resource_type", "partition",
    "user_estimate", "state",
]


# ============================================================
# Cluster capacity
# ============================================================

def cluster_capacity():
    """
    Read capacity from cluster_config.py so the workload always
    matches the simulated cluster. Falls back to the values of
    the current configuration if the module is not importable.
    """
    try:
        from cluster_config import cluster
        nodes = cluster.nodes
        return {
            "total_gpu": sum(n.total_gpu for n in nodes),
            "cpu_node_cores": sum(n.total_cpu for n in nodes if n.node_type == "CPU"),
            "max_node_cpu": max(n.total_cpu for n in nodes),
            "max_node_gpu": max(n.total_gpu for n in nodes),
            "source": "cluster_config.py",
        }
    except Exception:
        return {
            "total_gpu": 12,
            "cpu_node_cores": 320,
            "max_node_cpu": 240,
            "max_node_gpu": 4,
            "source": "built-in defaults (cluster_config.py not importable)",
        }


# ============================================================
# MIT Supercloud (GPU jobs)
# ============================================================

def parse_gpu(gres):
    """Same rule as MITSupercloudReader.detect_gpu."""
    if pd.isna(gres):
        return 0
    value = str(gres).lower().strip()
    if "gpu" not in value:
        return 0
    try:
        return int(value.split(":")[-1])
    except ValueError:
        return 0


def load_mit_pool(path, cap, log):
    d = pd.read_csv(path)
    log.append(f"MIT records read              : {len(d):,}")

    d["runtime"] = d["time_end"] - d["time_start"]
    d["gpu"] = d["gres_req"].apply(parse_gpu)

    steps = [
        ("runtime > 0", d["runtime"] > 0),
        ("GPU request > 0", d["gpu"] > 0),
        ("nodes_alloc == 1", d["nodes_alloc"] == 1),
        (f"cpus_req <= {cap['max_node_cpu']}", d["cpus_req"] <= cap["max_node_cpu"]),
        (f"gpu <= {cap['max_node_gpu']}", d["gpu"] <= cap["max_node_gpu"]),
    ]
    mask = pd.Series(True, index=d.index)
    for label, cond in steps:
        mask &= cond
        log.append(f"  after {label:<24}: {int(mask.sum()):,}")
    d = d[mask].copy()

    limit = d["timelimit"].where(d["timelimit"] < UNLIMITED_TIMELIMIT)
    pool = pd.DataFrame({
        "job_id": "MIT-" + d["id_job"].astype("int64").astype(str),
        "source": "MIT",
        "orig_id": d["id_job"].astype("int64"),
        "orig_submit_time": d["time_submit"].astype(float),
        "orig_end_time": d["time_end"].astype(float),
        "runtime": d["runtime"].astype(float),
        "cpu": d["cpus_req"].astype(int),
        "gpu": d["gpu"].astype(int),
        "resource_type": "CPU+GPU",            # every kept MIT job has cpu > 0 and gpu > 0
        "partition": d["partition"].astype(str),
        "user_estimate": limit * 60.0,         # MIT timelimit is in minutes; NaN = unlimited
        "state": d["state"],
    })
    past = (pool["runtime"] > pool["user_estimate"]).sum()
    log.append(f"  unlimited timelimit           : {int(pool['user_estimate'].isna().sum()):,}")
    log.append(f"  ran past finite timelimit     : {int(past):,} (kept)")
    return pool.sort_values("orig_submit_time").reset_index(drop=True)


# ============================================================
# HPC2N (CPU jobs)
# ============================================================

def load_hpc2n_pool(path, cap, log):
    h = pd.read_csv(path, comment=";", sep=r"\s+", header=None, names=SWF_COLUMNS)
    log.append(f"HPC2N records read            : {len(h):,}")

    h["cpu"] = h["req_cpu"].where(h["req_cpu"] > 0, h["alloc_cpu"])
    steps = [
        ("runtime > 0", h["runtime"] > 0),
        ("cpu > 0", h["cpu"] > 0),
        (f"cpu <= {cap['max_node_cpu']}", h["cpu"] <= cap["max_node_cpu"]),
    ]
    mask = pd.Series(True, index=h.index)
    for label, cond in steps:
        mask &= cond
        log.append(f"  after {label:<24}: {int(mask.sum()):,}")
    h = h[mask].copy()

    req = h["req_time"].where(h["req_time"] > 0)
    pool = pd.DataFrame({
        "job_id": "HPC2N-" + h["id"].astype(str),
        "source": "HPC2N",
        "orig_id": h["id"].astype("int64"),
        "orig_submit_time": h["submit"].astype(float),
        "orig_end_time": (h["submit"] + h["wait"].clip(lower=0) + h["runtime"]).astype(float),
        "runtime": h["runtime"].astype(float),
        "cpu": h["cpu"].astype(int),
        "gpu": 0,
        "resource_type": "CPU",
        "partition": "hpc2n-q" + h["queue"].astype(str),
        "user_estimate": req.astype(float),     # SWF requested time, already in seconds
        "state": h["status"],
    })
    past = (pool["runtime"] > pool["user_estimate"]).sum()
    log.append(f"  missing requested time        : {int(pool['user_estimate'].isna().sum()):,}")
    log.append(f"  ran past requested time       : {int(past):,} (kept)")
    return pool.sort_values("orig_submit_time").reset_index(drop=True)


# ============================================================
# Window selection and arrival scaling
# ============================================================

def build_workload(mit_pool, hpc2n_pool, mit_weeks, hpc2n_start_week, load, cap, log):
    # ---- GPU stream: MIT window ----
    w0, w1 = min(mit_weeks), max(mit_weeks)
    mit_start = w0 * WEEK_S
    mit_span = (w1 - w0 + 1) * WEEK_S
    in_win = (mit_pool["orig_submit_time"] >= mit_start) & \
             (mit_pool["orig_submit_time"] < mit_start + mit_span)
    mit = mit_pool[in_win].copy()
    if mit.empty:
        raise SystemExit(f"No MIT jobs in weeks {w0}-{w1}")

    gpu_demand = float((mit["gpu"] * mit["runtime"]).sum())
    sim_span = gpu_demand / (load * cap["total_gpu"])
    s_gpu = sim_span / mit_span
    mit["submit_time"] = (mit["orig_submit_time"] - mit_start) * s_gpu

    # ---- CPU stream: HPC2N slice filling the same simulated span ----
    h_start = hpc2n_start_week * WEEK_S
    h = hpc2n_pool[hpc2n_pool["orig_submit_time"] >= h_start].copy()
    required = load * cap["cpu_node_cores"] * sim_span
    cum = (h["cpu"] * h["runtime"]).cumsum()
    reached = np.nonzero(cum.to_numpy() >= required)[0]
    if len(reached) == 0:
        raise SystemExit("HPC2N trace too short for the requested load; lower the load "
                         "or choose an earlier --hpc2n-start-week")
    cut = reached[0]                                  # first job reaching the demand
    cutoff_time = float(h["orig_submit_time"].iloc[cut])
    h = h[h["orig_submit_time"] < cutoff_time].copy()
    h_span = cutoff_time - h_start
    s_cpu = sim_span / h_span
    h["submit_time"] = (h["orig_submit_time"] - h_start) * s_cpu

    jobs = pd.concat([mit, h], ignore_index=True)
    jobs = jobs.sort_values(["submit_time", "job_id"]).reset_index(drop=True)

    # ---- Achieved offered loads ----
    gpu_load = gpu_demand / (cap["total_gpu"] * sim_span)
    cpu_load = float((h["cpu"] * h["runtime"]).sum()) / (cap["cpu_node_cores"] * sim_span)
    gpu_job_cores = float((mit["cpu"] * mit["runtime"]).sum()) / sim_span

    pct = int(round(load * 100))
    log += [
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
    ]
    return jobs[OUTPUT_COLUMNS]


# ============================================================
# Main
# ============================================================

def main():
    ap = argparse.ArgumentParser(description="Build the mixed AEES evaluation workload.")
    ap.add_argument("--mit-csv", default="scheduler_data.csv")
    ap.add_argument("--swf", default="HPC2N-2002-2.2-cln.swf")
    ap.add_argument("--mit-weeks", type=int, nargs="+", default=[24, 25])
    ap.add_argument("--hpc2n-start-week", type=int, default=26)
    ap.add_argument("--loads", type=float, nargs="+", default=[0.7, 0.9])
    ap.add_argument("--out", default="workloads")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cap = cluster_capacity()

    log = [
        "AEES evaluation workload",
        "=" * 60,
        f"Cluster capacity from {cap['source']}:",
        f"  GPUs {cap['total_gpu']}, CPU-node cores {cap['cpu_node_cores']}, "
        f"largest node {cap['max_node_cpu']} cores / {cap['max_node_gpu']} GPUs",
        "",
    ]
    mit_pool = load_mit_pool(args.mit_csv, cap, log)
    log.append("")
    hpc2n_pool = load_hpc2n_pool(args.swf, cap, log)

    mit_pool.to_csv(out / "mit_pool.csv", index=False)
    hpc2n_pool.to_csv(out / "hpc2n_pool.csv", index=False)

    for load in args.loads:
        jobs = build_workload(mit_pool, hpc2n_pool, args.mit_weeks,
                              args.hpc2n_start_week, load, cap, log)
        jobs.to_csv(out / f"workload_load{int(round(load * 100))}.csv", index=False)

    text = "\n".join(log)
    (out / "workload_summary.txt").write_text(text + "\n")
    print(text)
    print(f"\nFiles written to {out.resolve()}")


if __name__ == "__main__":
    main()