"""
============================================================
AEES Simulation
File: metrics.py

Purpose:
    Performance metrics for one simulation run, reported
    overall and separately for GPU jobs (MIT) and CPU jobs
    (HPC2N), because CPU jobs dominate the workload by count.

Metrics
-------
    makespan            time from t = 0 to the last completion
    throughput          completed jobs per hour of makespan
    waiting time        start - submit (mean, median, p95, max)
    turnaround time     finish - submit (mean)
    bounded slowdown    max(1, turnaround / max(runtime, TAU)),
                        TAU = 10 s, so very short jobs do not
                        dominate the average
    utilization         busy GPU-seconds and busy core-seconds
                        divided by capacity x makespan,
                        for all nodes and per node type
    placement           where each job class ran, including CPU
                        jobs placed on GPU or hybrid nodes
============================================================
"""

import numpy as np                                # fast maths on whole columns (mean, median, ...)

TAU = 10.0      # bounded-slowdown threshold (s)

CLASSES = {                                       # the three groups every metric is reported for:
    "all": None,                                  # all jobs
    "gpu_jobs": "MIT",                            # GPU jobs come from MIT
    "cpu_jobs": "HPC2N",                          # CPU jobs come from HPC2N
}                                                 # end of the group list


def job_stats(df):                                # waiting-time statistics for one group of jobs
    if df.empty:                                  # no jobs in this group?
        return {"n": 0}                           # report only "0 jobs"
    wait = df["wait_time"].to_numpy()             # waiting time of every job (s)
    turn = (df["finish_time"] - df["submit_time"]).to_numpy()   # turnaround = finish - arrival (s)
    bsld = np.maximum(1.0, turn / np.maximum(df["runtime"].to_numpy(), TAU))   # bounded slowdown per job
    return {                                      # the statistics:
        "n": int(len(df)),                        # number of jobs
        "wait_mean_s": float(wait.mean()),        # average waiting time
        "wait_median_s": float(np.median(wait)),  # middle waiting time (half wait less, half more)
        "wait_p95_s": float(np.percentile(wait, 95)),   # 95% of jobs waited less than this
        "wait_max_s": float(wait.max()),          # longest waiting time
        "turnaround_mean_s": float(turn.mean()),  # average turnaround time
        "bounded_slowdown_mean": float(bsld.mean()),      # average slowdown
        "bounded_slowdown_median": float(np.median(bsld)),   # middle slowdown
        "started_immediately_share": float((wait <= 1e-9).mean()),   # share of jobs that did not wait
        "backfilled_share": float(df["backfilled"].mean()) if "backfilled" in df else 0.0,   # share backfilled
    }                                             # end of the statistics


def compute_metrics(res):                         # all metrics of one simulation run
    jobs, nodes, makespan = res["jobs"], res["nodes"], res["makespan"]   # unpack the simulator results
    m = {"policy": res["policy"], "makespan_s": makespan,                # policy name, makespan (s)
         "makespan_days": makespan / 86400,                               # makespan in days
         "completed_jobs": int(len(jobs)), "rejected_jobs": len(res["rejected"]),   # job counts
         "throughput_jobs_per_h": len(jobs) / (makespan / 3600) if makespan > 0 else 0.0}   # jobs per hour

    for name, source in CLASSES.items():          # for "all", "gpu_jobs" and "cpu_jobs":
        part = jobs if source is None else jobs[jobs["source"] == source]   # select that group's jobs
        m[name] = job_stats(part)                 # and compute its waiting-time statistics

    util = {}                                     # utilization results
    total_gpu = nodes["total_gpu"].sum()          # number of GPUs in the cluster
    util["gpu_all"] = float(nodes["busy_gpu_s"].sum() / (total_gpu * makespan)) if total_gpu else 0.0   # GPU use
    util["cores_all"] = float(nodes["busy_core_s"].sum() / (nodes["total_cpu"].sum() * makespan))      # core use
    for ntype, g in nodes.groupby("node_type"):   # the same, per node type (CPU, GPU, HYBRID):
        util[f"cores_{ntype}"] = float(g["busy_core_s"].sum() / (g["total_cpu"].sum() * makespan))   # cores
        if g["total_gpu"].sum() > 0:              # only node types that have GPUs:
            util[f"gpu_{ntype}"] = float(g["busy_gpu_s"].sum() / (g["total_gpu"].sum() * makespan))  # GPUs
    m["utilization"] = util                       # store the utilization results

    place = {}                                    # placement results
    for name, source in (("gpu_jobs", "MIT"), ("cpu_jobs", "HPC2N")):   # for each job class:
        part = jobs[jobs["source"] == source]     # its jobs
        place[name] = {k: int(v) for k, v in part["node_type"].value_counts().items()}   # jobs per node type
    cpu = jobs[jobs["source"] == "HPC2N"]         # the CPU jobs
    place["cpu_jobs_on_gpu_capable_nodes_share"] = (                     # share of CPU jobs that ran
        float((cpu["node_type"] != "CPU").mean()) if len(cpu) else 0.0)  # on GPU or hybrid nodes
    m["placement"] = place                        # store the placement results

    est = {}                                      # results about runtime estimates and reservations
    promised = res.get("reservations", {})        # job id -> first start time promised by a reservation
    if promised:                                  # only backfilling policies make promises:
        starts = jobs.set_index("job_id")["start_time"]          # actual start times
        delay = np.array([starts[j] - t for j, t in promised.items() if j in starts.index])   # start - promise
        late = delay > 1e-6                       # started later than promised
        est["reserved_jobs"] = int(len(delay))    # how many jobs got a reservation
        est["reserved_started_late_share"] = float(late.mean()) if len(delay) else 0.0   # share started late
        est["reserved_mean_delay_h"] = float(delay[late].mean() / 3600) if late.any() else 0.0   # avg lateness
    if "planned_estimate" in jobs:                # the estimate each job was planned with:
        pe = jobs.dropna(subset=["planned_estimate"])            # jobs that had one
        too_short = pe["runtime"] > pe["planned_estimate"]       # ran longer than planned
        est["estimate_too_short_share"] = float(too_short.mean()) if len(pe) else 0.0   # share too short
        est["estimate_median_error_h"] = float((pe["planned_estimate"] - pe["runtime"]).abs().median() / 3600) \
            if len(pe) else 0.0                   # typical size of the estimate error
        bf = pe[pe["backfilled"]] if "backfilled" in pe else pe.iloc[0:0]   # backfilled jobs only
        est["backfilled_overran_share"] = float((bf["runtime"] > bf["planned_estimate"]).mean()) \
            if len(bf) else 0.0                   # share of backfilled jobs that ran past their estimate
    m["estimates"] = est                          # store them
    return m                                      # all metrics


def _h(seconds):                                  # formats seconds as hours
    return f"{seconds / 3600:10.2f} h"            # e.g. "     30.83 h"


def format_metrics(m):                            # turns the metrics into a readable text table
    lines = [                                     # the header lines:
        f"Policy: {m['policy']}",                 # policy name
        "=" * 60,                                 # separator line
        f"Makespan            : {m['makespan_days']:.2f} days",   # makespan
        f"Completed / rejected: {m['completed_jobs']:,} / {m['rejected_jobs']:,}",   # job counts
        f"Throughput          : {m['throughput_jobs_per_h']:.2f} jobs/h",          # throughput
        "",                                       # empty line
        f"{'':26}{'all':>14}{'GPU jobs':>14}{'CPU jobs':>14}",   # column titles
    ]                                             # end of the header lines
    rows = [                                      # the table rows: (label, metric key, number format)
        ("Jobs", "n", lambda v: f"{v:,}"),
        ("Mean wait", "wait_mean_s", _h),
        ("Median wait", "wait_median_s", _h),
        ("95th pct wait", "wait_p95_s", _h),
        ("Max wait", "wait_max_s", _h),
        ("Mean turnaround", "turnaround_mean_s", _h),
        ("Mean bounded slowdown", "bounded_slowdown_mean", lambda v: f"{v:12.2f}"),
        ("Median bounded slowdown", "bounded_slowdown_median", lambda v: f"{v:12.2f}"),
        ("Started immediately", "started_immediately_share", lambda v: f"{v:12.1%}"),
        ("Backfilled", "backfilled_share", lambda v: f"{v:12.1%}"),
    ]                                             # end of the rows
    for label, key, fmt in rows:                  # for every row:
        cells = []                                # its three cells (all, GPU jobs, CPU jobs)
        for cls in ("all", "gpu_jobs", "cpu_jobs"):   # for each column:
            v = m[cls].get(key)                   # the value (or None if missing)
            cells.append(f"{fmt(v):>14}" if v is not None else f"{'n/a':>14}")   # formatted cell
        lines.append(f"{label:26}" + "".join(cells))   # label + cells = one line

    lines += ["", "Utilization"]                  # utilization section title
    for k, v in m["utilization"].items():         # one line per utilization value
        lines.append(f"  {k:24}{v:8.1%}")         # e.g. "  gpu_all   58.0%"
    lines += ["", "Placement (node type: jobs)"]  # placement section title
    for cls in ("gpu_jobs", "cpu_jobs"):          # one line per job class
        lines.append(f"  {cls:24}{m['placement'][cls]}")   # jobs per node type
    lines.append(f"  CPU jobs on GPU/hybrid nodes: "        # share of CPU jobs on
                 f"{m['placement']['cpu_jobs_on_gpu_capable_nodes_share']:.1%}")   # GPU/hybrid nodes
    e = m.get("estimates", {})                    # estimate and reservation results
    if e:                                         # only if there are any:
        lines += ["", "Runtime estimates and reservations"]   # section title
        if "estimate_too_short_share" in e:
            lines.append(f"  {'estimate too short':30}{e['estimate_too_short_share']:8.1%}")
            lines.append(f"  {'estimate median error':30}{e['estimate_median_error_h']:8.2f} h")
            lines.append(f"  {'backfilled jobs that overran':30}{e['backfilled_overran_share']:8.1%}")
        if "reserved_jobs" in e:
            lines.append(f"  {'jobs given a reservation':30}{e['reserved_jobs']:8,}")
            lines.append(f"  {'started later than promised':30}{e['reserved_started_late_share']:8.1%}")
            lines.append(f"  {'average lateness (late ones)':30}{e['reserved_mean_delay_h']:8.2f} h")
    return "\n".join(lines)                       # all lines joined into one text