"""
============================================================
AEES Simulation
File: simulator.py

Purpose:
    Event-driven batch scheduling simulator for the AEES
    evaluation. It replays a workload (from workload_builder.py)
    on the heterogeneous cluster in cluster_config.py using a
    scheduling policy (from policies_sim.py).

Simulation rules
----------------
- Jobs arrive at their (rescaled) submit_time and wait in a
  queue in arrival order.
- At every event (arrival or completion) the policy decides
  which waiting jobs start and on which node.
- A started job occupies its CPU cores and GPUs on ONE node
  for its ACTUAL runtime. Predicted runtimes may drive policy
  decisions, but never the actual finish time.
- At equal times, completions are processed before arrivals,
  and both before the scheduling decision.
- Every run uses a fresh deep copy of the cluster, so runs of
  different policies never share state.
- Jobs that cannot fit any node even when it is empty are
  rejected on arrival and reported.

Recorded for later analysis (including energy accounting):
- per job : submit, start, finish, node, wait
- per node: busy core-seconds and busy GPU-seconds over
            [0, makespan]

Usage:
    python3 simulator.py --workload workloads/workload_load70.csv \
                         --policy fcfs --out results/fcfs_load70
============================================================
"""

import argparse                      # reads the command-line options (--workload, --policy, ...)
import copy                          # makes an independent copy of the cluster for every run
import heapq                         # priority queue: always gives the job that finishes next
import json                          # saves the metrics in a machine-readable file
import math                          # provides math.inf ("infinitely far in the future")
import time                          # measures how long the simulation took (wall clock)
from collections import OrderedDict  # dictionary that remembers insertion order (= arrival order)
from pathlib import Path             # convenient handling of folders and file paths

import pandas as pd                  # reads and writes CSV tables

from cluster_config import cluster as base_cluster          # the user's 8-node cluster (never modified)
from metrics import compute_metrics, format_metrics          # computes and prints the results
from policies_sim import POLICIES, gpu_ok, unlimited_cap     # scheduling policies and helpers


# ============================================================
# Workload loading
# ============================================================

def load_workload(path):                          # reads a workload CSV and returns a list of job dictionaries
    df = pd.read_csv(path)                        # load the whole CSV file as a table
    jobs = []                                     # the jobs will be collected here
    for r in df.itertuples(index=False):          # go through the table row by row (one row = one job)
        est = r.user_estimate                     # user's own runtime estimate (may be empty)
        jobs.append({                             # build one job dictionary
            "id": r.job_id,                     # Node.allocate/release use job["id"]
            "source": r.source,                   # "MIT" (GPU job) or "HPC2N" (CPU job)
            "submit_time": float(r.submit_time),  # arrival time in the simulation (rescaled), seconds
            "orig_submit_time": float(r.orig_submit_time),  # arrival time in the original trace
            "orig_end_time": float(r.orig_end_time),        # end time in the original trace
            "runtime": float(r.runtime),          # ACTUAL runtime in seconds (decides when the job ends)
            "cpu": int(r.cpu),                    # number of CPU cores the job needs
            "gpu": int(r.gpu),                    # number of GPUs the job needs (0 for CPU jobs)
            "resource_type": r.resource_type,     # "CPU" or "CPU+GPU"
            "partition": r.partition,             # partition/queue name from the original trace
            "user_estimate": None if pd.isna(est) else float(est),  # empty value -> None (no estimate)
        })                                        # end of the job dictionary
    jobs.sort(key=lambda j: (j["submit_time"], j["id"]))  # order by arrival time (ties: by job id)
    if df["job_id"].duplicated().any():           # every job id must be unique
        raise SystemExit(f"{int(df['job_id'].duplicated().sum())} repeated job ids in {path}; "   # stop with
                         "rebuild the workload with the current workload_builder.py")             # a hint
    return jobs                                   # give the job list back to the caller


PREDICTION_FIELDS = ("predicted_runtime", "uncertainty", "relative_uncertainty",   # names of the
                     "confidence", "similar_jobs", "prediction_level")             # prediction columns


def attach_predictions(jobs, path):               # adds the precomputed predictions to every job
    """
    Attach precomputed runtime predictions (predictors_sim.py) to the jobs,
    using the field names AdaptiveScheduler.apply_runtime_prediction sets.
    """
    p = pd.read_csv(path)                         # load the predictions
    if p["job_id"].duplicated().any():            # one prediction per job, never two
        raise SystemExit(f"{int(p['job_id'].duplicated().sum())} repeated job ids in {path}; "   # stop with
                         "rebuild the workload and the predictions")                             # a hint
    p = p.set_index("job_id")                     # look rows up by job id
    missing = [j["id"] for j in jobs if j["id"] not in p.index]   # jobs that have no prediction
    if missing:                                   # if any job is missing a prediction ...
        raise SystemExit(f"{len(missing)} jobs have no prediction (e.g. {missing[0]}); "   # ... stop
                         "were the predictions made for this workload?")              # with a hint
    for j in jobs:                                # for every job in the workload
        r = p.loc[j["id"]]                        # find its prediction row
        j["predicted_runtime"] = float(r["predicted_runtime"])        # predicted runtime (s)
        j["prediction_confidence"] = float(r["confidence"])           # how much to trust it (0..1)
        j["prediction_uncertainty"] = float(r["uncertainty"])         # spread of similar jobs (s)
        j["prediction_relative_uncertainty"] = float(r["relative_uncertainty"])  # spread / prediction
        j["similar_jobs"] = int(r["similar_jobs"])                    # how many past jobs were used
        j["prediction_level"] = int(r["prediction_level"])            # which matching level was used
    return jobs                                   # same list, now with predictions attached


# ============================================================
# Simulator
# ============================================================

class Simulator:                                  # replays one workload with one policy

    def __init__(self, jobs, policy, cluster=None):   # set up a new, empty simulation
        self.jobs = jobs                          # the jobs to replay (sorted by arrival)
        for j in self.jobs:                       # for every job ...
            j.pop("backfilled", None)          # flags from an earlier run must not leak
            j.pop("aees_estimate", None)          # AEES estimates from an earlier run must not leak
        self.policy = policy                      # the scheduling policy (FCFS, EASY, AEES, ...)
        self.cluster = copy.deepcopy(cluster if cluster is not None else base_cluster)  # private copy
        self._reset_nodes()                       # make sure every node starts completely free

        self.queue = OrderedDict()        # job_id -> job, arrival order
        self.running = {}                 # job_id -> {"job", "node", "start"}
        self.completions = []             # heap of (finish_time, seq, job_id)
        self.records = []                         # one result row per finished job
        self.rejected = []                        # ids of jobs too big for every node
        self.now = 0.0                            # the simulation clock, in seconds
        self._seq = 0                             # counter that keeps the heap order stable
        self.busy_core_s = {n.node_id: 0.0 for n in self.cluster.nodes}   # busy core-seconds per node
        self.busy_gpu_s = {n.node_id: 0.0 for n in self.cluster.nodes}    # busy GPU-seconds per node

    def _reset_nodes(self):                       # empties every node of the private cluster copy
        for n in self.cluster.nodes:              # for every node ...
            n.available_cpu = n.total_cpu         # all cores free
            n.available_gpu = n.total_gpu         # all GPUs free
            n.available_memory = n.total_memory   # all memory free
            n.running_jobs = []                   # no jobs running
            n.status = "IDLE"                     # node is idle

    # ---------------- accounting ----------------

    def _advance(self, t):                        # moves the clock forward to time t
        dt = t - self.now                         # how much time passes
        if dt > 0:                                # only if time actually moves forward
            for n in self.cluster.nodes:          # for every node, add the busy time of this interval:
                self.busy_core_s[n.node_id] += (n.total_cpu - n.available_cpu) * dt   # used cores x time
                self.busy_gpu_s[n.node_id] += (n.total_gpu - n.available_gpu) * dt    # used GPUs x time
        self.now = t                              # the clock is now at t

    def _fits_empty_node(self, job):              # could this job EVER run on some node?
        return any(gpu_ok(job, n) and job["cpu"] <= n.total_cpu and job["gpu"] <= n.total_gpu  # fits
                   for n in self.cluster.nodes)   # ... on at least one node when that node is empty

    # ---------------- events ----------------

    def _complete(self, job_id):                  # a running job has finished
        entry = self.running.pop(job_id)          # remove it from the running jobs
        entry["node"].release(entry["job"])       # free its cores and GPUs (Node.release from resource_model)
        if hasattr(self.policy, "on_complete"):   # policies that learn from finished jobs (AEES) ...
            self.policy.on_complete(entry["job"], self.now)   # ... are told about it now
        self.records.append({                     # store one result row for this job
            "job_id": job_id,                     # which job
            "source": entry["job"]["source"],     # MIT (GPU) or HPC2N (CPU)
            "cpu": entry["job"]["cpu"],           # cores it used
            "gpu": entry["job"]["gpu"],           # GPUs it used
            "runtime": entry["job"]["runtime"],   # how long it ran
            "submit_time": entry["job"]["submit_time"],   # when it arrived
            "start_time": entry["start"],         # when it started
            "finish_time": self.now,              # when it finished (= now)
            "wait_time": entry["start"] - entry["job"]["submit_time"],   # time spent waiting in the queue
            "node_id": entry["node"].node_id,     # node it ran on
            "node_type": entry["node"].node_type, # CPU, GPU or HYBRID
            "backfilled": bool(entry["job"].get("backfilled", False)),   # did it jump ahead (EASY)?
            "planned_estimate": entry["job"].get("aees_estimate", entry["job"].get("user_estimate")),   # estimate used
        })                                        # end of the result row

    def _start(self, job, node):                  # starts a job on the chosen node
        if not (gpu_ok(job, node) and node.can_allocate(job)):   # safety check: does the job really fit?
            raise RuntimeError(f"Policy {self.policy.name} chose infeasible node "   # if not, the policy
                               f"{node.node_id} for job {job['id']}")                # has a bug: stop
        node.allocate(job)                        # take its cores and GPUs (Node.allocate from resource_model)
        del self.queue[job["id"]]                 # it is no longer waiting
        self.running[job["id"]] = {"job": job, "node": node, "start": self.now}   # it is now running
        self._seq += 1                            # next sequence number for the heap
        heapq.heappush(self.completions, (self.now + job["runtime"], self._seq, job["id"]))  # schedule its end
                                                  # (uses the ACTUAL runtime, never the prediction)

    # ---------------- main loop ----------------

    def run(self):                                # runs the whole simulation
        jobs, n_jobs, i = self.jobs, len(self.jobs), 0   # job list, number of jobs, next job to arrive
        inf = math.inf                            # "never" (used when no event of a kind is left)
        while i < n_jobs or self.completions:     # repeat while jobs still arrive or still run
            t_arr = jobs[i]["submit_time"] if i < n_jobs else inf            # time of the next arrival
            t_cmp = self.completions[0][0] if self.completions else inf      # time of the next completion
            self._advance(min(t_arr, t_cmp))      # jump the clock to whichever comes first

            while self.completions and self.completions[0][0] <= self.now:   # 1) all jobs ending now:
                _, _, job_id = heapq.heappop(self.completions)               #    take the next one
                self._complete(job_id)                                       #    and free its resources

            while i < n_jobs and jobs[i]["submit_time"] <= self.now:         # 2) all jobs arriving now:
                job = jobs[i]                     #    the arriving job
                i += 1                            #    move on to the following job
                if self._fits_empty_node(job):    #    if it can ever run ...
                    self.queue[job["id"]] = job   #       ... it joins the end of the queue
                else:                             #    otherwise ...
                    self.rejected.append(job["id"])   #   ... it is rejected (too big for every node)

            if self.queue:                        # 3) if jobs are waiting, ask the policy
                decisions = self.policy.select(self.now, self.queue.values(),   # which jobs start now,
                                               self.cluster, self.running)      # and on which node
                for job, node in decisions:       #    for every decision ...
                    self._start(job, node)        #       ... start that job on that node

        if self.queue:                            # all events done, but jobs still waiting?
            raise RuntimeError(f"{len(self.queue)} jobs never started (deadlock)")   # should never happen
        return self.results()                     # collect and return the results

    def results(self):                            # packs all results into one dictionary
        makespan = self.now                       # the clock stops at the last completion = makespan
        nodes = [{                                # one row per node:
            "node_id": n.node_id,                 # node name
            "node_type": n.node_type,             # CPU, GPU or HYBRID
            "total_cpu": n.total_cpu,             # cores of the node
            "total_gpu": n.total_gpu,             # GPUs of the node
            "busy_core_s": self.busy_core_s[n.node_id],   # total busy core-seconds
            "busy_gpu_s": self.busy_gpu_s[n.node_id],     # total busy GPU-seconds
        } for n in self.cluster.nodes]            # ... for every node
        return {                                  # the result dictionary:
            "policy": self.policy.name,           # which policy was used
            "makespan": makespan,                 # makespan in seconds
            "jobs": pd.DataFrame(self.records),   # table with one row per job
            "nodes": pd.DataFrame(nodes),         # table with one row per node
            "rejected": list(self.rejected),      # ids of rejected jobs
            "reservations": dict(getattr(self.policy, "first_shadow", {})),   # first promised start per reserved job
        }                                         # end of the result dictionary


# ============================================================
# Command line
# ============================================================

def main():                                       # runs when the file is started from the terminal
    ap = argparse.ArgumentParser(description="Run the AEES scheduling simulator.")   # option parser
    ap.add_argument("--workload", required=True)  # workload CSV to replay (required)
    ap.add_argument("--policy", default="fcfs", choices=sorted(POLICIES))   # which policy to use
    ap.add_argument("--out", required=True)       # folder where the results are written (required)
    ap.add_argument("--unlimited-cap", default="max",                          # EASY only: estimate for
                    help="EASY: estimate for jobs without a user estimate: "  # jobs that have no
                         "'max' (largest finite estimate in the workload) or e.g. '7d'")   # user estimate
    ap.add_argument("--margin-quantile", type=float, default=0.90,   # AEES safety level
                    help="AEES: share of recent jobs the safety margin must cover (default 0.90)")
    ap.add_argument("--margin-window", type=int, default=500,       # AEES learning window
                    help="AEES: number of recently finished jobs per source to learn from (default 500)")
    ap.add_argument("--predictions", default=None,                            # optional prediction file
                    help="CSV from predictors_sim.py (needed by prediction-based policies)")
    args = ap.parse_args()                        # read the options typed by the user

    jobs = load_workload(args.workload)           # load the jobs
    if args.policy.startswith("aees") and not args.predictions:   # AEES cannot run without predictions
        raise SystemExit("AEES policies need --predictions workloads/predictions.csv")   # stop with a hint
    if args.predictions:                          # if a prediction file was given ...
        attach_predictions(jobs, args.predictions)   # ... attach the predictions to the jobs
    if args.policy == "easy":                     # EASY needs its unlimited-estimate setting:
        cap = unlimited_cap(jobs, args.unlimited_cap)            # turn "max" or "7d" into seconds
        policy = POLICIES["easy"](unlimited_estimate=cap)        # create the EASY policy
        policy.name = f"EASY (unlimited cap {args.unlimited_cap} = {cap / 86400:.1f} days)"  # label
    elif args.policy in ("aees", "aees-typed"):   # full AEES:
        cap = unlimited_cap(jobs, args.unlimited_cap)            # estimate for jobs without a user estimate
        policy = POLICIES[args.policy](unlimited_estimate=cap, typed=(args.policy == "aees-typed"),
                                       quantile=args.margin_quantile, window=args.margin_window)
    else:                                         # any other policy ...
        policy = POLICIES[args.policy]()          # ... is created without settings

    t0 = time.time()                              # start the stopwatch
    res = Simulator(jobs, policy).run()           # run the simulation
    elapsed = time.time() - t0                    # how long it took (seconds)

    out = Path(args.out)                          # the output folder
    out.mkdir(parents=True, exist_ok=True)        # create it if it does not exist
    res["jobs"].to_csv(out / "jobs.csv", index=False)     # save the per-job results
    res["nodes"].to_csv(out / "nodes.csv", index=False)   # save the per-node results

    metrics = compute_metrics(res)                # compute waiting times, utilization, ...
    metrics["meta"] = {"workload": args.workload, "policy": res["policy"],        # remember how
                       "jobs_in_workload": len(jobs), "wall_clock_s": round(elapsed, 1)}   # this run was made
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))   # save metrics (machine-readable)
    text = format_metrics(metrics)                # turn the metrics into a readable table
    (out / "metrics.txt").write_text(text + "\n") # save the readable table
    print(text)                                   # show it on screen
    print(f"\nSimulated {len(jobs):,} jobs in {elapsed:.1f} s. Results in {out.resolve()}")   # summary line


if __name__ == "__main__":                        # only when started directly (not when imported):
    main()                                        # run main()