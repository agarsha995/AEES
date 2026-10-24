"""
============================================================
AEES Simulation
File: test_energy_size.py

Tests for the two new energy-aware placement options:
    size-aware      (--energy-size):  if an EMPTY node must be
                    used, take the one with the lowest base power
    cheapest-first  (--energy-cheap): prefer the node with the
                    lowest base power also among busy nodes
The six-policy AEES score itself is not changed.
Run:  python3 test_energy_size.py
============================================================
"""

import hashlib                                    # checksums of the user's files
import random                                     # random workloads

from energy_sim import PowerParams                # the power model
from policies_sim import AEES, AEESFCFSTyped      # policies under test
from resource_model import Node, Cluster          # small test clusters
from simulator import Simulator                   # the simulator


def checksum(path):                               # fingerprint of a file
    return hashlib.md5(open(path, "rb").read()).hexdigest()   # MD5 of the file contents


def check(name, cond):                            # prints PASS/FAIL, stops on failure
    print(("PASS  " if cond else "FAIL  ") + name)   # show the result
    if not cond:                                  # a failed check ...
        raise SystemExit(1)                       # ... stops the test run


def make_cluster(*specs):                         # a small cluster from (id, type, cpu, gpu)
    c = Cluster()                                 # empty cluster
    for node_id, ntype, cpu, gpu in specs:        # every node
        c.add_node(Node(node_id=node_id, node_type=ntype, total_cpu=cpu, total_gpu=gpu, total_memory=64))
    for n in c.nodes:                             # power saving is on in these tests:
        n.power_state = "AWAKE"                   # every node starts awake
    return c                                      # the test cluster


def job(jid, cpu, gpu=0, runtime=1000.0, submit=0.0):   # a test job with a prediction
    return {"id": jid, "source": "MIT" if gpu else "HPC2N", "submit_time": float(submit),
            "runtime": float(runtime), "cpu": cpu, "gpu": gpu,
            "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p", "user_estimate": float(runtime),
            "orig_submit_time": 0.0, "orig_end_time": 0.0,
            "predicted_runtime": float(runtime), "prediction_confidence": 0.5,
            "prediction_uncertainty": 0.0, "prediction_relative_uncertainty": 0.0,
            "similar_jobs": 5, "prediction_level": 1}


before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py")}   # original files, before
P = PowerParams()                                 # main power values (core base 2.5 W, GPU idle 17.8 W)

# Cluster used below: base power = cores x 2.5 W + GPUs x 17.8 W
#   SMALL  32 cores           ->  80.0 W
#   BIG   128 cores           -> 320.0 W
#   GPUS   64 cores, 2 GPUs   -> 195.6 W
#   GPUB  240 cores, 4 GPUs   -> 671.2 W
SPECS = (("SMALL", "CPU", 32, 0), ("BIG", "CPU", 128, 0), ("GPUS", "GPU", 64, 2), ("GPUB", "HYBRID", 240, 4))

# 1. Size-aware, all nodes empty: a 16-core CPU job goes to the cheapest node (SMALL, 80 W)
c = make_cluster(*SPECS)
p = AEESFCFSTyped(size_aware=True, power=P)       # Option B + size-aware
check("size-aware: empty cluster, CPU job -> cheapest node SMALL", p.place(job("a", 16), c).node_id == "SMALL")

# 2. Size-aware, a busy node with room exists: it keeps priority (busy awake node first)
c = make_cluster(*SPECS)
nodes = {n.node_id: n for n in c.nodes}           # nodes by name
nodes["BIG"].allocate(job("x", 8))                # BIG is busy with 8 of 128 cores
check("size-aware: busy node with room is used before an empty cheap node",
      p.place(job("b", 16), c).node_id == "BIG")

# 3. Cheapest-first: two busy nodes with room -> the cheaper one (SMALL)
c = make_cluster(*SPECS)
nodes = {n.node_id: n for n in c.nodes}
nodes["BIG"].allocate(job("x", 8))                # BIG busy (8 / 128 cores)
nodes["SMALL"].allocate(job("y", 8))              # SMALL busy (8 / 32 cores)
pc = AEESFCFSTyped(cheap_first=True, power=P)     # Option B + cheapest-first
check("cheapest-first: among busy nodes the cheaper SMALL is chosen", pc.place(job("c", 16), c).node_id == "SMALL")

# 4. GPU job, all nodes empty: cheapest GPU-capable node (GPUS, 195.6 W)
c = make_cluster(*SPECS)
check("size-aware: GPU job -> cheapest GPU node GPUS", p.place(job("g", 4, gpu=1), c).node_id == "GPUS")

# 5. The job only fits the big node: size-aware never blocks a job
c = make_cluster(*SPECS)
check("size-aware: a 100-core job still starts on BIG", p.place(job("d", 100), c).node_id == "BIG")

# 6. Sleeping vs awake: an awake empty node is used before waking a cheaper sleeping node
c = make_cluster(*SPECS)
nodes = {n.node_id: n for n in c.nodes}
nodes["SMALL"].power_state = "SLEEP"              # the cheap node is asleep
check("size-aware: no wake-up if an awake node fits (BIG chosen, SMALL keeps sleeping)",
      p.place(job("e", 16), c).node_id == "BIG")

# 7. Option names in the results
check("names: size-aware and cheapest-first are labelled",
      "size-aware" in AEES(1e6, typed=True, size_aware=True).name
      and "cheapest-first" in AEES(1e6, typed=True, cheap_first=True).name)

# 8. Full simulation: random workloads complete, reproducible, energy adds up
random.seed(7)                                    # fixed random numbers
ok = True                                         # all runs fine so far
for trial in range(20):                           # 20 random workloads
    jobs = []                                     # the workload
    t = 0.0                                       # arrival clock
    for i in range(120):                          # 120 jobs each
        t += random.expovariate(1 / 300)          # arrivals about every 5 minutes
        gpu = random.random() < 0.2               # 20% GPU jobs
        jobs.append(job(f"j{i}", random.choice([1, 4, 16, 32, 64]), gpu=1 if gpu else 0,
                        runtime=random.uniform(60, 7200), submit=t))
    for opt in ({"size_aware": True}, {"cheap_first": True}):   # both new options
        runs = []                                 # two identical runs
        for _ in range(2):
            pol = AEES(7 * 86400, typed=True, power=P, **opt)   # full AEES, Option B
            runs.append(Simulator([dict(j) for j in jobs], pol, cluster=make_cluster(*SPECS),
                                  power=P, power_save=True).run())
        r1, r2 = runs                             # the two results
        done = len(r1["jobs"]) == len(jobs) and not r1["rejected"]   # every job ran
        same = r1["jobs"].equals(r2["jobs"])      # identical results
        total = sum(r1["energy"]["energy_j"].values())   # total energy (J)
        per_node = r1["nodes"]["energy_kwh"].sum() * 3.6e6   # energy summed over the nodes (J)
        ok = ok and done and same and abs(total - per_node) < 1e-3 * total
check("20 random workloads x 2 options: all jobs run, reproducible, node energies add up", ok)

# 9. The user's files are unchanged
after = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py")}
check("policies.py and adaptive_scheduler.py unchanged (checksums)", before == after)

print("\nAll size-aware / cheapest-first tests passed.")