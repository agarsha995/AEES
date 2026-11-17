"""
============================================================
AEES Simulation
File: test_scaling.py

Tests for the scaling experiment and the reservation analysis:
  1. the 16- and 32-node clusters are exact copies of the
     8-node cluster (same node mix, 2x and 4x the capacity)
  2. 8 nodes through cluster_scaled gives the same results as
     the original cluster_config.py
  3. every reservation now records a node of the cluster
  4. the user's original files are unchanged

Usage:
    python3 test_scaling.py
============================================================
"""

import copy                                       # independent copies of the job lists
from cluster_config import cluster as base        # the user's 8-node cluster
from cluster_scaled import scaled_cluster, capacity   # the larger clusters
from simulator import Simulator                   # the simulator
from policies_sim import AEES                     # the full AEES policy
from energy_sim import PowerParams                # the power model
from test_baselines import random_jobs, check, CAP, checksum   # helpers of the earlier tests

before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py", "cluster_config.py")}   # the user's files now

# ---- 1. node mix of the larger clusters ----
for k in (16, 32):                                # both larger sizes
    c = scaled_cluster(k)                         # build it
    check(f"{k} nodes: right number of nodes", len(c.nodes) == k)
    check(f"{k} nodes: {k // 8}x the cores", sum(n.total_cpu for n in c.nodes) == k // 8 * 848)
    check(f"{k} nodes: {k // 8}x the GPUs", sum(n.total_gpu for n in c.nodes) == k // 8 * 12)
    check(f"{k} nodes: unique node ids", len({n.node_id for n in c.nodes}) == k)
    for t in ("CPU", "GPU", "HYBRID"):            # same share of every node type
        check(f"{k} nodes: {t} nodes x{k // 8}",
              sum(n.node_type == t for n in c.nodes) == k // 8 * sum(n.node_type == t for n in base.nodes))
    check(f"{k} nodes: capacity for the workload builder", capacity(k)["total_gpu"] == k // 8 * 12)
check("8 nodes: the original cluster object is used", scaled_cluster(8) is base)

# ---- 2. 8 nodes via cluster_scaled = original results ----
jobs = random_jobs(400, 21)                       # a random workload
r1 = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True), power=PowerParams(), power_save=True).run()
r2 = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True), cluster=scaled_cluster(8),
               power=PowerParams(), power_save=True).run()
check("8 nodes: identical start times", list(r1["jobs"]["start_time"]) == list(r2["jobs"]["start_time"]))

# ---- 3. reservations record their node ----
r3 = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True), cluster=scaled_cluster(16),
               power=PowerParams(), power_save=True).run()
ids = {n.node_id for n in scaled_cluster(16).nodes}   # node ids of the 16-node cluster
check("16 nodes: every reservation has a node", set(r3["reservations"]) == set(r3["reserved_nodes"]))
check("16 nodes: reserved nodes belong to the cluster", set(r3["reserved_nodes"].values()) <= ids)
check("16 nodes: jobs ran on all node ids of the larger cluster only", set(r3["jobs"]["node_id"]) <= ids)
used = r3["jobs"].dropna(subset=["margin_factor"])   # jobs that were planned with prediction x margin
check("margin factor recorded for AEES jobs", len(used) > 0)

# ---- 4. original files unchanged ----
after = {f: checksum(f) for f in before}          # the user's files after all runs above
check("original files (policies.py, adaptive_scheduler.py, cluster_config.py) unchanged", before == after)
print("\nAll scaling tests passed.")              # reached only if every check passed