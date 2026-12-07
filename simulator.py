# """
# ============================================================
# AEES Simulation
# File: simulator.py

# Purpose:
#     Event-driven batch scheduling simulator for the AEES
#     evaluation. It replays a workload (from workload_builder.py)
#     on the heterogeneous cluster in cluster_config.py using a
#     scheduling policy (from policies_sim.py).

# Simulation rules
# ----------------
# - Jobs arrive at their (rescaled) submit_time and wait in a
#   queue in arrival order.
# - At every event (arrival or completion) the policy decides
#   which waiting jobs start and on which node.
# - A started job occupies its CPU cores and GPUs on ONE node
#   for its ACTUAL runtime. Predicted runtimes may drive policy
#   decisions, but never the actual finish time.
# - At equal times, completions are processed before arrivals,
#   and both before the scheduling decision.
# - Every run uses a fresh deep copy of the cluster, so runs of
#   different policies never share state.
# - Jobs that cannot fit any node even when it is empty are
#   rejected on arrival and reported.

# Recorded for later analysis (including energy accounting):
# - per job : submit, start, finish, node, wait
# - per node: busy core-seconds and busy GPU-seconds over
#             [0, makespan]

# Usage:
#     python3 simulator.py --workload workloads/workload_load70.csv \
#                          --policy fcfs --out results/fcfs_load70
# ============================================================
# """

# import argparse                      # reads the command-line options (--workload, --policy, ...)
# import copy                          # makes an independent copy of the cluster for every run
# import heapq                         # priority queue: always gives the job that finishes next
# import json                          # saves the metrics in a machine-readable file
# import math                          # provides math.inf ("infinitely far in the future")
# import time                          # measures how long the simulation took (wall clock)
# from collections import OrderedDict  # dictionary that remembers insertion order (= arrival order)
# from pathlib import Path             # convenient handling of folders and file paths

# import pandas as pd                  # reads and writes CSV tables

# from cluster_config import cluster as base_cluster          # the user's 8-node cluster (never modified)
# from metrics import compute_metrics, format_metrics          # computes and prints the results
# from policies_sim import POLICIES, gpu_ok, unlimited_cap
# from energy_sim import PowerParams                 # power model of the simulated cluster     # scheduling policies and helpers
# from baselines_sim import BASELINES               # UARP-, ASA- and EcoSched-style comparison policies
# from cluster_scaled import scaled_cluster         # 16- and 32-node versions of the cluster (scaling experiment)


# # ============================================================
# # Workload loading
# # ============================================================

# def load_workload(path):                          # reads a workload CSV and returns a list of job dictionaries
#     df = pd.read_csv(path)                        # load the whole CSV file as a table
#     jobs = []                                     # the jobs will be collected here
#     for r in df.itertuples(index=False):          # go through the table row by row (one row = one job)
#         est = r.user_estimate                     # user's own runtime estimate (may be empty)
#         jobs.append({                             # build one job dictionary
#             "id": r.job_id,                     # Node.allocate/release use job["id"]
#             "source": r.source,                   # "MIT" (GPU job) or "HPC2N" (CPU job)
#             "submit_time": float(r.submit_time),  # arrival time in the simulation (rescaled), seconds
#             "orig_submit_time": float(r.orig_submit_time),  # arrival time in the original trace
#             "orig_end_time": float(r.orig_end_time),        # end time in the original trace
#             "runtime": float(r.runtime),          # ACTUAL runtime in seconds (decides when the job ends)
#             "cpu": int(r.cpu),                    # number of CPU cores the job needs
#             "gpu": int(r.gpu),                    # number of GPUs the job needs (0 for CPU jobs)
#             "resource_type": r.resource_type,     # "CPU" or "CPU+GPU"
#             "partition": r.partition,             # partition/queue name from the original trace
#             "user_estimate": None if pd.isna(est) else float(est),  # empty value -> None (no estimate)
#         })                                        # end of the job dictionary
#     jobs.sort(key=lambda j: (j["submit_time"], j["id"]))  # order by arrival time (ties: by job id)
#     if df["job_id"].duplicated().any():           # every job id must be unique
#         raise SystemExit(f"{int(df['job_id'].duplicated().sum())} repeated job ids in {path}; "   # stop with
#                          "rebuild the workload with the current workload_builder.py")             # a hint
#     return jobs                                   # give the job list back to the caller


# PREDICTION_FIELDS = ("predicted_runtime", "uncertainty", "relative_uncertainty",   # names of the
#                      "confidence", "similar_jobs", "prediction_level")             # prediction columns


# def attach_predictions(jobs, path):               # adds the precomputed predictions to every job
#     """
#     Attach precomputed runtime predictions (predictors_sim.py) to the jobs,
#     using the field names AdaptiveScheduler.apply_runtime_prediction sets.
#     """
#     p = pd.read_csv(path)                         # load the predictions
#     if p["job_id"].duplicated().any():            # one prediction per job, never two
#         raise SystemExit(f"{int(p['job_id'].duplicated().sum())} repeated job ids in {path}; "   # stop with
#                          "rebuild the workload and the predictions")                             # a hint
#     p = p.set_index("job_id")                     # look rows up by job id
#     missing = [j["id"] for j in jobs if j["id"] not in p.index]   # jobs that have no prediction
#     if missing:                                   # if any job is missing a prediction ...
#         raise SystemExit(f"{len(missing)} jobs have no prediction (e.g. {missing[0]}); "   # ... stop
#                          "were the predictions made for this workload?")              # with a hint
#     for j in jobs:                                # for every job in the workload
#         r = p.loc[j["id"]]                        # find its prediction row
#         j["predicted_runtime"] = float(r["predicted_runtime"])        # predicted runtime (s)
#         j["prediction_confidence"] = float(r["confidence"])           # how much to trust it (0..1)
#         j["prediction_uncertainty"] = float(r["uncertainty"])         # spread of similar jobs (s)
#         j["prediction_relative_uncertainty"] = float(r["relative_uncertainty"])  # spread / prediction
#         j["similar_jobs"] = int(r["similar_jobs"])                    # how many past jobs were used
#         j["prediction_level"] = int(r["prediction_level"])            # which matching level was used
#     return jobs                                   # same list, now with predictions attached


# # ============================================================
# # Simulator
# # ============================================================

# class Simulator:                                  # replays one workload with one policy

#     def __init__(self, jobs, policy, cluster=None, power=None, power_save=False):   # set up a new simulation
#         self.jobs = jobs                          # the jobs to replay (sorted by arrival)
#         for j in self.jobs:                       # for every job ...
#             j.pop("backfilled", None)          # flags from an earlier run must not leak
#             j.pop("avoided_reserved_node", None)  # (also the reservation-aware flag)
#             j.pop("aees_estimate", None)          # AEES estimates from an earlier run must not leak
#             j.pop("aees_promise_estimate", None)  # (also the estimate used for promises)
#         self.policy = policy                      # the scheduling policy (FCFS, EASY, AEES, ...)
#         self.cluster = copy.deepcopy(cluster if cluster is not None else base_cluster)  # private copy
#         self._reset_nodes()                       # make sure every node starts completely free
#         self.power = power if power is not None else PowerParams()   # power model (energy_sim.py)
#         self.power_save = power_save              # True: idle nodes go to sleep (same rule for every policy)

#         self.queue = OrderedDict()        # job_id -> job, arrival order
#         self.running = {}                 # job_id -> {"job", "node", "start"}
#         self.completions = []             # heap of (finish_time, seq, job_id)
#         self.timers = []                          # heap of (time, seq, kind, node_id): sleep checks, boot ends
#         self.records = []                         # one result row per finished job
#         self.rejected = []                        # ids of jobs too big for every node
#         self.now = 0.0                            # the simulation clock, in seconds
#         self._seq = 0                             # counter that keeps the heap order stable
#         self.busy_core_s = {n.node_id: 0.0 for n in self.cluster.nodes}   # busy core-seconds per node
#         self.busy_gpu_s = {n.node_id: 0.0 for n in self.cluster.nodes}    # busy GPU-seconds per node
#         self.energy_j = {k: 0.0 for k in ("active", "awake_base", "boot", "sleep")}   # energy by kind (J)
#         self.state_s = {k: 0.0 for k in ("AWAKE", "BOOT", "SLEEP")}       # node-seconds spent per state
#         self.node_sleep_s = {n.node_id: 0.0 for n in self.cluster.nodes}  # seconds asleep, per node
#         self.node_energy_j = {n.node_id: 0.0 for n in self.cluster.nodes} # energy, per node
#         self.boots = 0                            # how many times a node was woken up
#         self.state = {n.node_id: "AWAKE" for n in self.cluster.nodes}     # power state per node
#         self.boot_end = {}                        # node_id -> time its wake-up finishes
#         self.idle_since = {}                      # node_id -> time it became idle (no jobs)
#         if self.power_save:                       # power saving on:
#             for n in self.cluster.nodes:          # every node starts awake and idle at t = 0
#                 n.power_state = "AWAKE"           # visible to the policies (awake nodes first)
#                 self._mark_idle(n)                # ... and may go to sleep after the suspend time

#     def _reset_nodes(self):                       # empties every node of the private cluster copy
#         for n in self.cluster.nodes:              # for every node ...
#             n.available_cpu = n.total_cpu         # all cores free
#             n.available_gpu = n.total_gpu         # all GPUs free
#             n.available_memory = n.total_memory   # all memory free
#             n.running_jobs = []                   # no jobs running
#             n.status = "IDLE"                     # node is idle

#     # ---------------- power states ----------------

#     def _set_state(self, node, state):            # changes a node's power state
#         self.state[node.node_id] = state          # remember it
#         if self.power_save:                       # tell the policies (only when power saving is on)
#             node.power_state = state

#     def _mark_idle(self, node):                   # a node has just become empty
#         self.idle_since[node.node_id] = self.now  # remember since when
#         self._seq += 1                            # check again after the suspend time
#         heapq.heappush(self.timers, (self.now + self.power.suspend_time, self._seq, "sleep", node.node_id))

#     def _timer(self, kind, node_id):              # a sleep check or a finished wake-up
#         node = self._node[node_id]                # the node concerned
#         if kind == "boot":                        # wake-up finished:
#             self._set_state(node, "AWAKE")        # the node is awake; its jobs are running now
#         elif kind == "sleep":                     # sleep check:
#             since = self.idle_since.get(node_id)  # since when it has been empty (None if busy)
#             if (self.state[node_id] == "AWAKE" and not node.running_jobs and since is not None
#                     and self.now - since >= self.power.suspend_time - 1e-9):   # empty long enough?
#                 self._set_state(node, "SLEEP")    # power it down

#     # ---------------- accounting ----------------

#     def _advance(self, t):                        # moves the clock forward to time t
#         dt = t - self.now                         # how much time passes
#         if dt > 0:                                # only if time actually moves forward
#             p = self.power                        # power parameters
#             for n in self.cluster.nodes:          # for every node, add the busy time and energy of this interval:
#                 st = self.state[n.node_id]        # its power state
#                 self.state_s[st] += dt            # time spent in this state
#                 if st == "SLEEP":                 # sleeping: standby power only
#                     self.energy_j["sleep"] += p.sleep_power * dt
#                     self.node_sleep_s[n.node_id] += dt           # per-node sleep time
#                     self.node_energy_j[n.node_id] += p.sleep_power * dt
#                     continue
#                 base = p.base_power(n) * dt       # awake or booting: base power
#                 self.node_energy_j[n.node_id] += base            # per-node energy (base part)
#                 if st == "BOOT":                  # booting: base power, nothing runs yet
#                     self.energy_j["boot"] += base
#                     continue
#                 cores = n.total_cpu - n.available_cpu   # cores in use
#                 gpus = n.total_gpu - n.available_gpu    # GPUs in use
#                 self.busy_core_s[n.node_id] += cores * dt   # used cores x time
#                 self.busy_gpu_s[n.node_id] += gpus * dt     # used GPUs x time
#                 self.energy_j["awake_base"] += base         # base power of an awake node
#                 self.energy_j["active"] += p.active_power(cores, gpus) * dt   # extra power of running jobs
#                 self.node_energy_j[n.node_id] += p.active_power(cores, gpus) * dt   # per-node energy (active)
#         self.now = t                              # the clock is now at t

#     def _fits_empty_node(self, job):              # could this job EVER run on some node?
#         return any(gpu_ok(job, n) and job["cpu"] <= n.total_cpu and job["gpu"] <= n.total_gpu  # fits
#                    for n in self.cluster.nodes)   # ... on at least one node when that node is empty

#     # ---------------- events ----------------

#     def _complete(self, job_id):                  # a running job has finished
#         entry = self.running.pop(job_id)          # remove it from the running jobs
#         entry["node"].release(entry["job"])       # free its cores and GPUs (Node.release from resource_model)
#         if hasattr(self.policy, "on_complete"):   # policies that learn from finished jobs (AEES) ...
#             self.policy.on_complete(entry["job"], self.now)   # ... are told about it now
#         if self.power_save and not entry["node"].running_jobs:   # the node is now empty:
#             self._mark_idle(entry["node"])        # it may go to sleep after the suspend time
#         job = entry["job"]                        # the finished job
#         self.records.append({                     # store one result row for this job
#             "job_id": job_id,                     # which job
#             "source": job["source"],              # MIT (GPU) or HPC2N (CPU)
#             "cpu": job["cpu"],                    # cores it used
#             "gpu": job["gpu"],                    # GPUs it used
#             "runtime": job["runtime"],            # how long it ran
#             "submit_time": job["submit_time"],    # when it arrived
#             "start_time": entry["start"],         # when it started running (after any wake-up)
#             "finish_time": self.now,              # when it finished (= now)
#             "wait_time": entry["start"] - job["submit_time"],   # time spent waiting (incl. wake-up)
#             "boot_wait": entry["boot_wait"],      # part of the wait caused by waking a node
#             "node_id": entry["node"].node_id,     # node it ran on
#             "node_type": entry["node"].node_type, # CPU, GPU or HYBRID
#             "backfilled": bool(job.get("backfilled", False)),   # did it jump ahead (EASY)?
#             "predicted_runtime": job.get("predicted_runtime"),   # prediction (AEES and comparison versions)
#             "prediction_confidence": job.get("prediction_confidence"),   # confidence of the prediction
#             "user_estimate": job.get("user_estimate"),   # the user's limit (None = no limit)
#             "margin_factor": job.get("aees_factor"),   # AEES margin factor f used when the job started
#             "avoided_reserved_node": bool(job.get("avoided_reserved_node", False)),   # kept off the reserved node?
#             "planned_estimate": (job["aees_estimate"] if job.get("aees_estimate") is not None   # estimate used:
#                                  else self.policy.estimate(job) if hasattr(self.policy, "estimate")   # EASY: user limit or cap
#                                  else job.get("user_estimate")),   # FCFS: the user's limit (not used for planning)
#             "active_energy_j": job["runtime"] * self.power.active_power(job["cpu"], job["gpu"]),   # its extra energy
#         })                                        # end of the result row

#     def _start(self, job, node):                  # starts a job on the chosen node
#         if not (gpu_ok(job, node) and node.can_allocate(job)):   # safety check: does the job really fit?
#             raise RuntimeError(f"Policy {self.policy.name} chose infeasible node "   # if not, the policy
#                                f"{node.node_id} for job {job['id']}")                # has a bug: stop
#         node.allocate(job)                        # take its cores and GPUs (Node.allocate from resource_model)
#         del self.queue[job["id"]]                 # it is no longer waiting
#         self.idle_since.pop(node.node_id, None)   # the node is no longer empty
#         st = self.state[node.node_id]             # the node's power state
#         if st == "SLEEP":                         # asleep: wake it up first
#             self._set_state(node, "BOOT")         # it is booting now
#             self.boot_end[node.node_id] = self.now + self.power.boot_time   # ready at this time
#             self.boots += 1                       # count the wake-up
#             self._seq += 1                        # schedule the end of the wake-up
#             heapq.heappush(self.timers, (self.boot_end[node.node_id], self._seq, "boot", node.node_id))
#             run_start = self.boot_end[node.node_id]   # the job runs once the node is awake
#         elif st == "BOOT":                        # already waking up:
#             run_start = self.boot_end[node.node_id]   # the job runs once the node is awake
#         else:                                     # awake:
#             run_start = self.now                  # the job runs immediately
#         self.running[job["id"]] = {"job": job, "node": node, "start": run_start,   # it is now running
#                                    "boot_wait": run_start - self.now}            # (or about to)
#         self._seq += 1                            # next sequence number for the heap
#         heapq.heappush(self.completions, (run_start + job["runtime"], self._seq, job["id"]))  # schedule its end
#                                                   # (uses the ACTUAL runtime, never the prediction)

#     # ---------------- main loop ----------------

#     def run(self):                                # runs the whole simulation
#         self._node = {n.node_id: n for n in self.cluster.nodes}   # look nodes up by id
#         jobs, n_jobs, i = self.jobs, len(self.jobs), 0   # job list, number of jobs, next job to arrive
#         inf = math.inf                            # "never" (used when no event of a kind is left)
#         while i < n_jobs or self.completions:     # repeat while jobs still arrive or still run
#             t_arr = jobs[i]["submit_time"] if i < n_jobs else inf            # time of the next arrival
#             t_cmp = self.completions[0][0] if self.completions else inf      # time of the next completion
#             t_tim = self.timers[0][0] if self.timers else inf                # time of the next timer
#             self._advance(min(t_arr, t_cmp, t_tim))   # jump the clock to whichever comes first

#             while self.timers and self.timers[0][0] <= self.now:             # 0) timers due now:
#                 _, _, kind, node_id = heapq.heappop(self.timers)             #    wake-ups end,
#                 self._timer(kind, node_id)                                   #    idle nodes go to sleep

#             while self.completions and self.completions[0][0] <= self.now:   # 1) all jobs ending now:
#                 _, _, job_id = heapq.heappop(self.completions)               #    take the next one
#                 self._complete(job_id)                                       #    and free its resources

#             while i < n_jobs and jobs[i]["submit_time"] <= self.now:         # 2) all jobs arriving now:
#                 job = jobs[i]                     #    the arriving job
#                 i += 1                            #    move on to the following job
#                 if self._fits_empty_node(job):    #    if it can ever run ...
#                     self.queue[job["id"]] = job   #       ... it joins the end of the queue
#                 else:                             #    otherwise ...
#                     self.rejected.append(job["id"])   #   ... it is rejected (too big for every node)

#             if self.queue:                        # 3) if jobs are waiting, ask the policy
#                 decisions = self.policy.select(self.now, self.queue.values(),   # which jobs start now,
#                                                self.cluster, self.running)      # and on which node
#                 for job, node in decisions:       #    for every decision ...
#                     self._start(job, node)        #       ... start that job on that node

#         if self.queue:                            # all events done, but jobs still waiting?
#             raise RuntimeError(f"{len(self.queue)} jobs never started (deadlock)")   # should never happen
#         return self.results()                     # collect and return the results

#     def results(self):                            # packs all results into one dictionary
#         makespan = self.now                       # the clock stops at the last completion = makespan
#         nodes = [{                                # one row per node:
#             "node_id": n.node_id,                 # node name
#             "node_type": n.node_type,             # CPU, GPU or HYBRID
#             "total_cpu": n.total_cpu,             # cores of the node
#             "total_gpu": n.total_gpu,             # GPUs of the node
#             "busy_core_s": self.busy_core_s[n.node_id],   # total busy core-seconds
#             "busy_gpu_s": self.busy_gpu_s[n.node_id],     # total busy GPU-seconds
#             "asleep_share": self.node_sleep_s[n.node_id] / makespan if makespan > 0 else 0.0,   # time asleep
#             "energy_kwh": self.node_energy_j[n.node_id] / 3.6e6,          # energy of this node
#         } for n in self.cluster.nodes]            # ... for every node
#         return {                                  # the result dictionary:
#             "policy": self.policy.name,           # which policy was used
#             "makespan": makespan,                 # makespan in seconds
#             "jobs": pd.DataFrame(self.records),   # table with one row per job
#             "nodes": pd.DataFrame(nodes),         # table with one row per node
#             "rejected": list(self.rejected),      # ids of rejected jobs
#             "reservations": dict(getattr(self.policy, "first_shadow", {})),   # first promised start per reserved job
#             "reserved_nodes": dict(getattr(self.policy, "first_reserved_node", {})),   # node of that first promise
#             "energy": {                           # energy results:
#                 "power_save": self.power_save,    # was power saving on?
#                 "parameters": self.power.as_dict(),   # the power values used
#                 "energy_j": dict(self.energy_j),  # energy by kind (J)
#                 "state_node_s": dict(self.state_s),   # node-seconds per power state
#                 "boots": self.boots,              # number of wake-ups
#             },                                    # end of the energy results
#         }                                         # end of the result dictionary


# # ============================================================
# # Command line
# # ============================================================

# def main():                                       # runs when the file is started from the terminal
#     ap = argparse.ArgumentParser(description="Run the AEES scheduling simulator.")   # option parser
#     ap.add_argument("--workload", required=True)  # workload CSV to replay (required)
#     ap.add_argument("--policy", default="fcfs", choices=sorted(list(POLICIES) + list(BASELINES)))   # which policy to use
#     ap.add_argument("--out", required=True)       # folder where the results are written (required)
#     ap.add_argument("--nodes", type=int, default=8,   # cluster size: 8 (original), 16 or 32
#                     help="cluster size: 8 (cluster_config.py), 16 or 32 (copies of it)")
#     ap.add_argument("--unlimited-cap", default="max",                          # EASY only: estimate for
#                     help="EASY: estimate for jobs without a user estimate: "  # jobs that have no
#                          "'max' (largest finite estimate in the workload) or e.g. '7d'")   # user estimate
#     ap.add_argument("--margin-quantile", type=float, default=0.90,   # AEES safety level
#                     help="AEES: share of recent jobs the safety margin must cover (default 0.90)")
#     ap.add_argument("--margin-window", type=int, default=500,       # AEES learning window
#                     help="AEES: number of recently finished jobs per source to learn from (default 500)")
#     ap.add_argument("--conf-threshold", type=float, default=None,   # AEES: confidence below this -> user limit
#                     help="AEES: plan jobs whose prediction confidence is below this value with the user limit")
#     ap.add_argument("--conf-blend", action="store_true",             # AEES: confidence-weighted estimate
#                     help="AEES: estimate = limit - confidence x (limit - prediction x margin)")
#     ap.add_argument("--conf-promise-only", action="store_true",      # AEES: confidence rule only for promises
#                     help="AEES: use the confidence-aware estimate only to compute promised start times")
#     ap.add_argument("--res-aware", type=float, default=None,        # AEES: reservation-aware EAS
#                     help="AEES: jobs with prediction confidence below this keep off the reserved node if possible")
#     ap.add_argument("--margin-fixed", type=float, default=None,     # AEES margin test
#                     help="AEES: use this fixed factor instead of the adaptive margin (1.0 = raw prediction)")
#     ap.add_argument("--power-save", action="store_true",          # idle nodes go to sleep (all policies)
#                     help="Power saving: nodes idle for --suspend-time sleep and need --boot-time to wake up")
#     ap.add_argument("--energy-aware", action="store_true",        # AEES only: prefer busy awake nodes
#                     help="AEES only: among awake nodes prefer those already running jobs (needs --power-save)")
#     ap.add_argument("--energy-pack", action="store_true",         # AEES only: energy-aware + packing
#                     help="AEES only: energy-aware tiers plus packing (fullest node first, by ARS); "
#                          "needs --power-save")
#     ap.add_argument("--energy-first", action="store_true",        # AEES only: power tier before node type
#                     help="AEES only: packing, with awake busy nodes of ANY type before waking a node of the "
#                          "preferred type; needs --power-save")
#     ap.add_argument("--energy-size", action="store_true",         # AEES only: energy-first + size-aware
#                     help="AEES only: energy-first packing, and when an empty node must be used, the node "
#                          "with the lowest base power is chosen; needs --power-save")
#     ap.add_argument("--energy-cheap", action="store_true",        # AEES only: cheapest node first, always
#                     help="AEES only: like --energy-size, but the node with the lowest base power is preferred "
#                          "also among busy nodes; needs --power-save")
#     ap.add_argument("--energy-eco", action="store_true",          # AEES only: EcoSched-style packing
#                     help="AEES: energy-first, 'fullest' counts free cores and GPUs (needs --power-save)")
#     for name, default, unit in (("gpu-active-extra", 181.0, "W"), ("gpu-idle", 17.8, "W"),   # power values
#                                 ("core-active-extra", 7.5, "W"), ("core-base", 2.5, "W"),     # (defaults =
#                                 ("sleep-power", 9.0, "W"), ("suspend-time", 600.0, "s"),      #  main values,
#                                 ("boot-time", 600.0, "s")):                                   #  energy_sim.py)
#         ap.add_argument(f"--{name}", type=float, default=default, help=f"power model ({unit})")
#     ap.add_argument("--predictions", default=None,                            # optional prediction file
#                     help="CSV from predictors_sim.py (needed by prediction-based policies)")
#     args = ap.parse_args()                        # read the options typed by the user

#     jobs = load_workload(args.workload)           # load the jobs
#     energy_opt = args.energy_aware or args.energy_pack or args.energy_first or args.energy_size or args.energy_cheap or args.energy_eco   # any energy option?
#     power = PowerParams(gpu_active_extra=args.gpu_active_extra, gpu_idle=args.gpu_idle,   # power model
#                         core_active_extra=args.core_active_extra, core_base=args.core_base,
#                         sleep_power=args.sleep_power, suspend_time=args.suspend_time,
#                         boot_time=args.boot_time)   # (created first: size-aware AEES needs the base powers)
#     if energy_opt and not args.power_save:        # only useful with sleeping nodes
#         raise SystemExit("--energy-aware / --energy-pack / --energy-first / --energy-size / --energy-cheap need --power-save")
#     if energy_opt and not args.policy.startswith("aees"):   # AEES only
#         raise SystemExit("--energy-aware / --energy-pack / --energy-first / --energy-size / --energy-cheap are only available for the AEES policies")
#     if args.policy in ("uarp-style", "asa-style") and not args.predictions:   # these need predictions too
#         raise SystemExit(f"{args.policy} needs --predictions workloads/predictions.csv")   # stop with a hint
#     if args.policy.startswith("aees") and not args.predictions:   # AEES cannot run without predictions
#         raise SystemExit("AEES policies need --predictions workloads/predictions.csv")   # stop with a hint
#     if args.predictions:                          # if a prediction file was given ...
#         attach_predictions(jobs, args.predictions)   # ... attach the predictions to the jobs
#     if args.policy == "easy":                     # EASY needs its unlimited-estimate setting:
#         cap = unlimited_cap(jobs, args.unlimited_cap)            # turn "max" or "7d" into seconds
#         policy = POLICIES["easy"](unlimited_estimate=cap)        # create the EASY policy
#         policy.name = f"EASY (unlimited cap {args.unlimited_cap} = {cap / 86400:.1f} days)"  # label
#     elif args.policy in BASELINES:                # UARP-, ASA- or EcoSched-style comparison policy:
#         cap = unlimited_cap(jobs, args.unlimited_cap)            # estimate for jobs without a user estimate
#         policy = BASELINES[args.policy](unlimited_estimate=cap)  # create it
#     elif args.policy in ("aees", "aees-typed"):   # full AEES:
#         cap = unlimited_cap(jobs, args.unlimited_cap)            # estimate for jobs without a user estimate
#         policy = POLICIES[args.policy](unlimited_estimate=cap, typed=(args.policy == "aees-typed"),
#                                        quantile=args.margin_quantile, window=args.margin_window, fixed_factor=args.margin_fixed,
#                                        energy_aware=args.energy_aware, pack=args.energy_pack,
#                                        energy_first=args.energy_first,
#                                        size_aware=args.energy_size, power=power,
#                                        cheap_first=args.energy_cheap, eco_pack=args.energy_eco,
#                                        conf_threshold=args.conf_threshold, conf_blend=args.conf_blend,
#                                        conf_promise_only=args.conf_promise_only,
#                                        res_aware=args.res_aware)
#     elif args.policy.startswith("aees"):          # AEES-FCFS variants:
#         policy = POLICIES[args.policy](energy_aware=args.energy_aware, pack=args.energy_pack,
#                                        energy_first=args.energy_first,
#                                        size_aware=args.energy_size, power=power,
#                                        cheap_first=args.energy_cheap, eco_pack=args.energy_eco)
#     else:                                         # any other policy ...
#         policy = POLICIES[args.policy]()          # ... is created without settings

#     t0 = time.time()                              # start the stopwatch
#     cluster = scaled_cluster(args.nodes)          # 8 nodes = the original cluster; 16/32 = copies of it
#     res = Simulator(jobs, policy, cluster=cluster, power=power, power_save=args.power_save).run()   # run the simulation
#     elapsed = time.time() - t0                    # how long it took (seconds)

#     out = Path(args.out)                          # the output folder
#     out.mkdir(parents=True, exist_ok=True)        # create it if it does not exist
#     res["jobs"].to_csv(out / "jobs.csv", index=False)     # save the per-job results
#     res["nodes"].to_csv(out / "nodes.csv", index=False)   # save the per-node results
#     pd.DataFrame([{"job_id": j, "promised_start": t, "reserved_node": res["reserved_nodes"].get(j)}   # one row per
#                   for j, t in res["reservations"].items()],
#                  columns=["job_id", "promised_start", "reserved_node"]).to_csv(out / "reservations.csv", index=False)   # reserved job

#     metrics = compute_metrics(res)                # compute waiting times, utilization, ...
#     metrics["meta"] = {"workload": args.workload, "policy": res["policy"],        # remember how
#                        "jobs_in_workload": len(jobs), "wall_clock_s": round(elapsed, 1), "nodes": args.nodes}   # this run was made
#     (out / "metrics.json").write_text(json.dumps(metrics, indent=2))   # save metrics (machine-readable)
#     text = format_metrics(metrics)                # turn the metrics into a readable table
#     (out / "metrics.txt").write_text(text + "\n") # save the readable table
#     print(text)                                   # show it on screen
#     print(f"\nSimulated {len(jobs):,} jobs in {elapsed:.1f} s. Results in {out.resolve()}")   # summary line


# if __name__ == "__main__":                        # only when started directly (not when imported):
#     main()                                        # run main()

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
from policies_sim import POLICIES, gpu_ok, unlimited_cap
from energy_sim import PowerParams                 # power model of the simulated cluster     # scheduling policies and helpers
from baselines_sim import BASELINES               # UARP-, ASA- and EcoSched-style comparison policies
from cluster_scaled import scaled_cluster         # 16- and 32-node versions of the cluster (scaling experiment)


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

    def __init__(self, jobs, policy, cluster=None, power=None, power_save=False):   # set up a new simulation
        self.jobs = jobs                          # the jobs to replay (sorted by arrival)
        for j in self.jobs:                       # for every job ...
            j.pop("backfilled", None)          # flags from an earlier run must not leak
            j.pop("avoided_reserved_node", None)  # (also the reservation-aware flag)
            j.pop("aees_estimate", None)          # AEES estimates from an earlier run must not leak
            j.pop("aees_promise_estimate", None)  # (also the estimate used for promises)
        self.policy = policy                      # the scheduling policy (FCFS, EASY, AEES, ...)
        self.cluster = copy.deepcopy(cluster if cluster is not None else base_cluster)  # private copy
        self._reset_nodes()                       # make sure every node starts completely free
        self.power = power if power is not None else PowerParams()   # power model (energy_sim.py)
        self.power_save = power_save              # True: idle nodes go to sleep (same rule for every policy)

        self.queue = OrderedDict()        # job_id -> job, arrival order
        self.running = {}                 # job_id -> {"job", "node", "start"}
        self.completions = []             # heap of (finish_time, seq, job_id)
        self.timers = []                          # heap of (time, seq, kind, node_id): sleep checks, boot ends
        self.records = []                         # one result row per finished job
        self.rejected = []                        # ids of jobs too big for every node
        self.now = 0.0                            # the simulation clock, in seconds
        self._seq = 0                             # counter that keeps the heap order stable
        self.busy_core_s = {n.node_id: 0.0 for n in self.cluster.nodes}   # busy core-seconds per node
        self.busy_gpu_s = {n.node_id: 0.0 for n in self.cluster.nodes}    # busy GPU-seconds per node
        self.energy_j = {k: 0.0 for k in ("active", "awake_base", "boot", "sleep")}   # energy by kind (J)
        self.state_s = {k: 0.0 for k in ("AWAKE", "BOOT", "SLEEP")}       # node-seconds spent per state
        self.node_sleep_s = {n.node_id: 0.0 for n in self.cluster.nodes}  # seconds asleep, per node
        self.node_energy_j = {n.node_id: 0.0 for n in self.cluster.nodes} # energy, per node
        self.boots = 0                            # how many times a node was woken up
        self.state = {n.node_id: "AWAKE" for n in self.cluster.nodes}     # power state per node
        self.boot_end = {}                        # node_id -> time its wake-up finishes
        self.idle_since = {}                      # node_id -> time it became idle (no jobs)
        if self.power_save:                       # power saving on:
            for n in self.cluster.nodes:          # every node starts awake and idle at t = 0
                n.power_state = "AWAKE"           # visible to the policies (awake nodes first)
                self._mark_idle(n)                # ... and may go to sleep after the suspend time

    def _reset_nodes(self):                       # empties every node of the private cluster copy
        for n in self.cluster.nodes:              # for every node ...
            n.available_cpu = n.total_cpu         # all cores free
            n.available_gpu = n.total_gpu         # all GPUs free
            n.available_memory = n.total_memory   # all memory free
            n.running_jobs = []                   # no jobs running
            n.status = "IDLE"                     # node is idle

    # ---------------- power states ----------------

    def _set_state(self, node, state):            # changes a node's power state
        self.state[node.node_id] = state          # remember it
        if self.power_save:                       # tell the policies (only when power saving is on)
            node.power_state = state

    def _mark_idle(self, node):                   # a node has just become empty
        self.idle_since[node.node_id] = self.now  # remember since when
        self._seq += 1                            # check again after the suspend time
        heapq.heappush(self.timers, (self.now + self.power.suspend_time, self._seq, "sleep", node.node_id))

    def _timer(self, kind, node_id):              # a sleep check or a finished wake-up
        node = self._node[node_id]                # the node concerned
        if kind == "boot":                        # wake-up finished:
            self._set_state(node, "AWAKE")        # the node is awake; its jobs are running now
        elif kind == "sleep":                     # sleep check:
            since = self.idle_since.get(node_id)  # since when it has been empty (None if busy)
            if (self.state[node_id] == "AWAKE" and not node.running_jobs and since is not None
                    and self.now - since >= self.power.suspend_time - 1e-9):   # empty long enough?
                self._set_state(node, "SLEEP")    # power it down

    # ---------------- accounting ----------------

    def _advance(self, t):                        # moves the clock forward to time t
        dt = t - self.now                         # how much time passes
        if dt > 0:                                # only if time actually moves forward
            p = self.power                        # power parameters
            for n in self.cluster.nodes:          # for every node, add the busy time and energy of this interval:
                st = self.state[n.node_id]        # its power state
                self.state_s[st] += dt            # time spent in this state
                if st == "SLEEP":                 # sleeping: standby power only
                    self.energy_j["sleep"] += p.sleep_power * dt
                    self.node_sleep_s[n.node_id] += dt           # per-node sleep time
                    self.node_energy_j[n.node_id] += p.sleep_power * dt
                    continue
                base = p.base_power(n) * dt       # awake or booting: base power
                self.node_energy_j[n.node_id] += base            # per-node energy (base part)
                if st == "BOOT":                  # booting: base power, nothing runs yet
                    self.energy_j["boot"] += base
                    continue
                cores = n.total_cpu - n.available_cpu   # cores in use
                gpus = n.total_gpu - n.available_gpu    # GPUs in use
                self.busy_core_s[n.node_id] += cores * dt   # used cores x time
                self.busy_gpu_s[n.node_id] += gpus * dt     # used GPUs x time
                self.energy_j["awake_base"] += base         # base power of an awake node
                self.energy_j["active"] += p.active_power(cores, gpus) * dt   # extra power of running jobs
                self.node_energy_j[n.node_id] += p.active_power(cores, gpus) * dt   # per-node energy (active)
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
        if self.power_save and not entry["node"].running_jobs:   # the node is now empty:
            self._mark_idle(entry["node"])        # it may go to sleep after the suspend time
        job = entry["job"]                        # the finished job
        self.records.append({                     # store one result row for this job
            "job_id": job_id,                     # which job
            "source": job["source"],              # MIT (GPU) or HPC2N (CPU)
            "cpu": job["cpu"],                    # cores it used
            "gpu": job["gpu"],                    # GPUs it used
            "runtime": job["runtime"],            # how long it ran
            "submit_time": job["submit_time"],    # when it arrived
            "start_time": entry["start"],         # when it started running (after any wake-up)
            "finish_time": self.now,              # when it finished (= now)
            "wait_time": entry["start"] - job["submit_time"],   # time spent waiting (incl. wake-up)
            "boot_wait": entry["boot_wait"],      # part of the wait caused by waking a node
            "node_id": entry["node"].node_id,     # node it ran on
            "node_type": entry["node"].node_type, # CPU, GPU or HYBRID
            "backfilled": bool(job.get("backfilled", False)),   # did it jump ahead (EASY)?
            "predicted_runtime": job.get("predicted_runtime"),   # prediction (AEES and comparison versions)
            "prediction_confidence": job.get("prediction_confidence"),   # confidence of the prediction
            "user_estimate": job.get("user_estimate"),   # the user's limit (None = no limit)
            "margin_factor": job.get("aees_factor"),   # AEES margin factor f used when the job started
            "avoided_reserved_node": bool(job.get("avoided_reserved_node", False)),   # kept off the reserved node?
            "planned_estimate": (job["aees_estimate"] if job.get("aees_estimate") is not None   # estimate used:
                                 else self.policy.estimate(job) if hasattr(self.policy, "estimate")   # EASY: user limit or cap
                                 else job.get("user_estimate")),   # FCFS: the user's limit (not used for planning)
            "active_energy_j": job["runtime"] * self.power.active_power(job["cpu"], job["gpu"]),   # its extra energy
        })                                        # end of the result row

    def _start(self, job, node):                  # starts a job on the chosen node
        if not (gpu_ok(job, node) and node.can_allocate(job)):   # safety check: does the job really fit?
            raise RuntimeError(f"Policy {self.policy.name} chose infeasible node "   # if not, the policy
                               f"{node.node_id} for job {job['id']}")                # has a bug: stop
        node.allocate(job)                        # take its cores and GPUs (Node.allocate from resource_model)
        del self.queue[job["id"]]                 # it is no longer waiting
        self.idle_since.pop(node.node_id, None)   # the node is no longer empty
        st = self.state[node.node_id]             # the node's power state
        if st == "SLEEP":                         # asleep: wake it up first
            self._set_state(node, "BOOT")         # it is booting now
            self.boot_end[node.node_id] = self.now + self.power.boot_time   # ready at this time
            self.boots += 1                       # count the wake-up
            self._seq += 1                        # schedule the end of the wake-up
            heapq.heappush(self.timers, (self.boot_end[node.node_id], self._seq, "boot", node.node_id))
            run_start = self.boot_end[node.node_id]   # the job runs once the node is awake
        elif st == "BOOT":                        # already waking up:
            run_start = self.boot_end[node.node_id]   # the job runs once the node is awake
        else:                                     # awake:
            run_start = self.now                  # the job runs immediately
        self.running[job["id"]] = {"job": job, "node": node, "start": run_start,   # it is now running
                                   "boot_wait": run_start - self.now}            # (or about to)
        self._seq += 1                            # next sequence number for the heap
        heapq.heappush(self.completions, (run_start + job["runtime"], self._seq, job["id"]))  # schedule its end
                                                  # (uses the ACTUAL runtime, never the prediction)

    # ---------------- main loop ----------------

    def run(self):                                # runs the whole simulation
        self._node = {n.node_id: n for n in self.cluster.nodes}   # look nodes up by id
        jobs, n_jobs, i = self.jobs, len(self.jobs), 0   # job list, number of jobs, next job to arrive
        inf = math.inf                            # "never" (used when no event of a kind is left)
        while i < n_jobs or self.completions:     # repeat while jobs still arrive or still run
            t_arr = jobs[i]["submit_time"] if i < n_jobs else inf            # time of the next arrival
            t_cmp = self.completions[0][0] if self.completions else inf      # time of the next completion
            t_tim = self.timers[0][0] if self.timers else inf                # time of the next timer
            self._advance(min(t_arr, t_cmp, t_tim))   # jump the clock to whichever comes first

            while self.timers and self.timers[0][0] <= self.now:             # 0) timers due now:
                _, _, kind, node_id = heapq.heappop(self.timers)             #    wake-ups end,
                self._timer(kind, node_id)                                   #    idle nodes go to sleep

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
            "asleep_share": self.node_sleep_s[n.node_id] / makespan if makespan > 0 else 0.0,   # time asleep
            "energy_kwh": self.node_energy_j[n.node_id] / 3.6e6,          # energy of this node
        } for n in self.cluster.nodes]            # ... for every node
        return {                                  # the result dictionary:
            "policy": self.policy.name,           # which policy was used
            "makespan": makespan,                 # makespan in seconds
            "jobs": pd.DataFrame(self.records),   # table with one row per job
            "nodes": pd.DataFrame(nodes),         # table with one row per node
            "rejected": list(self.rejected),      # ids of rejected jobs
            "reservations": dict(getattr(self.policy, "first_shadow", {})),   # first promised start per reserved job
            "reserved_nodes": dict(getattr(self.policy, "first_reserved_node", {})),   # node of that first promise
            "energy": {                           # energy results:
                "power_save": self.power_save,    # was power saving on?
                "parameters": self.power.as_dict(),   # the power values used
                "energy_j": dict(self.energy_j),  # energy by kind (J)
                "state_node_s": dict(self.state_s),   # node-seconds per power state
                "boots": self.boots,              # number of wake-ups
            },                                    # end of the energy results
        }                                         # end of the result dictionary


# ============================================================
# Command line
# ============================================================

def main():                                       # runs when the file is started from the terminal
    ap = argparse.ArgumentParser(description="Run the AEES scheduling simulator.")   # option parser
    ap.add_argument("--workload", required=True)  # workload CSV to replay (required)
    ap.add_argument("--policy", default="fcfs", choices=sorted(list(POLICIES) + list(BASELINES)))   # which policy to use
    ap.add_argument("--out", required=True)       # folder where the results are written (required)
    ap.add_argument("--nodes", type=int, default=8,   # cluster size: 8 (original), 16 or 32
                    help="cluster size: 8 (cluster_config.py), 16 or 32 (copies of it)")
    ap.add_argument("--unlimited-cap", default="max",                          # EASY only: estimate for
                    help="EASY: estimate for jobs without a user estimate: "  # jobs that have no
                         "'max' (largest finite estimate in the workload) or e.g. '7d'")   # user estimate
    ap.add_argument("--margin-quantile", type=float, default=0.90,   # AEES safety level
                    help="AEES: share of recent jobs the safety margin must cover (default 0.90)")
    ap.add_argument("--margin-window", type=int, default=500,       # AEES learning window
                    help="AEES: number of recently finished jobs per source to learn from (default 500)")
    ap.add_argument("--conf-threshold", type=float, default=None,   # AEES: confidence below this -> user limit
                    help="AEES: plan jobs whose prediction confidence is below this value with the user limit")
    ap.add_argument("--conf-blend", action="store_true",             # AEES: confidence-weighted estimate
                    help="AEES: estimate = limit - confidence x (limit - prediction x margin)")
    ap.add_argument("--conf-promise-only", action="store_true",      # AEES: confidence rule only for promises
                    help="AEES: use the confidence-aware estimate only to compute promised start times")
    ap.add_argument("--res-aware", type=float, default=None,        # AEES: reservation-aware EAS
                    help="AEES: jobs with prediction confidence below this keep off the reserved node if possible")
    ap.add_argument("--weights", default=None,                    # AEES: other weights (sensitivity analysis)
                    help="AEES: six weights ARS,ALBS,Util,RAS,RPS,EAS, e.g. 0.25,0.18,0.12,0.18,0.12,0.15 "
                         "(rescaled to add up to 1; default: the weights in adaptive_scheduler.py)")
    ap.add_argument("--margin-fixed", type=float, default=None,     # AEES margin test
                    help="AEES: use this fixed factor instead of the adaptive margin (1.0 = raw prediction)")
    ap.add_argument("--power-save", action="store_true",          # idle nodes go to sleep (all policies)
                    help="Power saving: nodes idle for --suspend-time sleep and need --boot-time to wake up")
    ap.add_argument("--energy-aware", action="store_true",        # AEES only: prefer busy awake nodes
                    help="AEES only: among awake nodes prefer those already running jobs (needs --power-save)")
    ap.add_argument("--energy-pack", action="store_true",         # AEES only: energy-aware + packing
                    help="AEES only: energy-aware tiers plus packing (fullest node first, by ARS); "
                         "needs --power-save")
    ap.add_argument("--energy-first", action="store_true",        # AEES only: power tier before node type
                    help="AEES only: packing, with awake busy nodes of ANY type before waking a node of the "
                         "preferred type; needs --power-save")
    ap.add_argument("--energy-size", action="store_true",         # AEES only: energy-first + size-aware
                    help="AEES only: energy-first packing, and when an empty node must be used, the node "
                         "with the lowest base power is chosen; needs --power-save")
    ap.add_argument("--energy-cheap", action="store_true",        # AEES only: cheapest node first, always
                    help="AEES only: like --energy-size, but the node with the lowest base power is preferred "
                         "also among busy nodes; needs --power-save")
    ap.add_argument("--energy-eco", action="store_true",          # AEES only: EcoSched-style packing
                    help="AEES: energy-first, 'fullest' counts free cores and GPUs (needs --power-save)")
    for name, default, unit in (("gpu-active-extra", 181.0, "W"), ("gpu-idle", 17.8, "W"),   # power values
                                ("core-active-extra", 7.5, "W"), ("core-base", 2.5, "W"),     # (defaults =
                                ("sleep-power", 9.0, "W"), ("suspend-time", 600.0, "s"),      #  main values,
                                ("boot-time", 600.0, "s")):                                   #  energy_sim.py)
        ap.add_argument(f"--{name}", type=float, default=default, help=f"power model ({unit})")
    ap.add_argument("--predictions", default=None,                            # optional prediction file
                    help="CSV from predictors_sim.py (needed by prediction-based policies)")
    args = ap.parse_args()                        # read the options typed by the user

    jobs = load_workload(args.workload)           # load the jobs
    energy_opt = args.energy_aware or args.energy_pack or args.energy_first or args.energy_size or args.energy_cheap or args.energy_eco   # any energy option?
    power = PowerParams(gpu_active_extra=args.gpu_active_extra, gpu_idle=args.gpu_idle,   # power model
                        core_active_extra=args.core_active_extra, core_base=args.core_base,
                        sleep_power=args.sleep_power, suspend_time=args.suspend_time,
                        boot_time=args.boot_time)   # (created first: size-aware AEES needs the base powers)
    if energy_opt and not args.power_save:        # only useful with sleeping nodes
        raise SystemExit("--energy-aware / --energy-pack / --energy-first / --energy-size / --energy-cheap need --power-save")
    if energy_opt and not args.policy.startswith("aees"):   # AEES only
        raise SystemExit("--energy-aware / --energy-pack / --energy-first / --energy-size / --energy-cheap are only available for the AEES policies")
    if args.policy in ("uarp-style", "asa-style") and not args.predictions:   # these need predictions too
        raise SystemExit(f"{args.policy} needs --predictions workloads/predictions.csv")   # stop with a hint
    if args.policy.startswith("aees") and not args.predictions:   # AEES cannot run without predictions
        raise SystemExit("AEES policies need --predictions workloads/predictions.csv")   # stop with a hint
    if args.predictions:                          # if a prediction file was given ...
        attach_predictions(jobs, args.predictions)   # ... attach the predictions to the jobs
    if args.policy == "easy":                     # EASY needs its unlimited-estimate setting:
        cap = unlimited_cap(jobs, args.unlimited_cap)            # turn "max" or "7d" into seconds
        policy = POLICIES["easy"](unlimited_estimate=cap)        # create the EASY policy
        policy.name = f"EASY (unlimited cap {args.unlimited_cap} = {cap / 86400:.1f} days)"  # label
    elif args.policy in BASELINES:                # UARP-, ASA- or EcoSched-style comparison policy:
        cap = unlimited_cap(jobs, args.unlimited_cap)            # estimate for jobs without a user estimate
        policy = BASELINES[args.policy](unlimited_estimate=cap)  # create it
    elif args.policy in ("aees", "aees-typed"):   # full AEES:
        cap = unlimited_cap(jobs, args.unlimited_cap)            # estimate for jobs without a user estimate
        policy = POLICIES[args.policy](unlimited_estimate=cap, typed=(args.policy == "aees-typed"),
                                       quantile=args.margin_quantile, window=args.margin_window, fixed_factor=args.margin_fixed,
                                       energy_aware=args.energy_aware, pack=args.energy_pack,
                                       energy_first=args.energy_first,
                                       size_aware=args.energy_size, power=power,
                                       cheap_first=args.energy_cheap, eco_pack=args.energy_eco,
                                       conf_threshold=args.conf_threshold, conf_blend=args.conf_blend,
                                       conf_promise_only=args.conf_promise_only,
                                       res_aware=args.res_aware)
    elif args.policy.startswith("aees"):          # AEES-FCFS variants:
        policy = POLICIES[args.policy](energy_aware=args.energy_aware, pack=args.energy_pack,
                                       energy_first=args.energy_first,
                                       size_aware=args.energy_size, power=power,
                                       cheap_first=args.energy_cheap, eco_pack=args.energy_eco)
    else:                                         # any other policy ...
        policy = POLICIES[args.policy]()          # ... is created without settings

    if args.weights:                              # sensitivity analysis: score with other weights
        from weights_sim import WeightedScheduler, parse_weights, weights_text   # (weights_sim.py)
        w = parse_weights(args.weights)           # six weights, rescaled to add up to 1
        target = getattr(policy, "placer", policy)   # full AEES scores through its placer; AEES-FCFS itself
        if not hasattr(target, "scheduler"):      # only the AEES policies have a six-policy score
            raise SystemExit("--weights is only available for the AEES policies")
        target.scheduler = WeightedScheduler(w)   # same scheduler, other weights
        policy.name += f", weights {weights_text(w)}"   # show them in the results

    t0 = time.time()                              # start the stopwatch
    cluster = scaled_cluster(args.nodes)          # 8 nodes = the original cluster; 16/32 = copies of it
    res = Simulator(jobs, policy, cluster=cluster, power=power, power_save=args.power_save).run()   # run the simulation
    elapsed = time.time() - t0                    # how long it took (seconds)

    out = Path(args.out)                          # the output folder
    out.mkdir(parents=True, exist_ok=True)        # create it if it does not exist
    res["jobs"].to_csv(out / "jobs.csv", index=False)     # save the per-job results
    res["nodes"].to_csv(out / "nodes.csv", index=False)   # save the per-node results
    pd.DataFrame([{"job_id": j, "promised_start": t, "reserved_node": res["reserved_nodes"].get(j)}   # one row per
                  for j, t in res["reservations"].items()],
                 columns=["job_id", "promised_start", "reserved_node"]).to_csv(out / "reservations.csv", index=False)   # reserved job

    metrics = compute_metrics(res)                # compute waiting times, utilization, ...
    metrics["meta"] = {"workload": args.workload, "policy": res["policy"],        # remember how
                       "jobs_in_workload": len(jobs), "wall_clock_s": round(elapsed, 1), "nodes": args.nodes}   # this run was made
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))   # save metrics (machine-readable)
    text = format_metrics(metrics)                # turn the metrics into a readable table
    (out / "metrics.txt").write_text(text + "\n") # save the readable table
    print(text)                                   # show it on screen
    print(f"\nSimulated {len(jobs):,} jobs in {elapsed:.1f} s. Results in {out.resolve()}")   # summary line


if __name__ == "__main__":                        # only when started directly (not when imported):
    main()                                        # run main()