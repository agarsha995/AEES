"""
============================================================
AEES Simulation
File: test_aees.py

Tests for the AEES-FCFS policy (policies_sim.AEESFCFS).
Run:  python3 test_aees.py
============================================================
"""

import copy                                       # independent copies of clusters and jobs
import hashlib                                    # checksums, to prove the user's files are unchanged
import random                                     # random test situations

from cluster_config import cluster as base_cluster    # the user's 8-node cluster
from policies import aees_score                   # the user's own AEES formula (independent check)
from policies_sim import AEESFCFS                 # the policy under test
from simulator import Simulator                   # the simulator


def checksum(path):                               # fingerprint of a file's contents
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def check(name, cond):                            # prints PASS/FAIL and stops on failure
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


def job(jid, submit, cpu, gpu, runtime, pred=None, conf=0.5):   # a test job with a prediction
    return {"id": jid, "source": "MIT" if gpu else "HPC2N", "submit_time": float(submit),
            "runtime": float(runtime), "cpu": cpu, "gpu": gpu,
            "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p", "user_estimate": None,
            "orig_submit_time": 0.0, "orig_end_time": 0.0,
            "predicted_runtime": float(pred if pred is not None else runtime),
            "prediction_confidence": conf, "prediction_uncertainty": 0.0,
            "prediction_relative_uncertainty": 0.0, "similar_jobs": 5, "prediction_level": 1}


before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py")}
random.seed(11)

# 1. The chosen node always has the highest aees_score() among feasible nodes
ok, cases = True, 0
for trial in range(300):
    c = copy.deepcopy(base_cluster)
    for n in c.nodes:                             # random partly-busy cluster
        n.available_cpu = random.randint(0, n.total_cpu)
        n.available_gpu = random.randint(0, n.total_gpu)
    g = random.choice([0, 0, 1, 2, 4])
    j = job("t", 0, random.choice([1, 2, 8, 16, 64]), g, 100, pred=random.choice([300, 2000, 9000]))
    pol = AEESFCFS()
    node = pol.place(j, c)
    feasible = [n for n in c.nodes if n.available_cpu >= j["cpu"]
                and (j["gpu"] == 0 or (n.total_gpu > 0 and n.available_gpu >= j["gpu"]))]
    if not feasible:
        ok &= node is None
        continue
    cases += 1
    best = max(aees_score(j, n, c) for n in feasible)
    ok &= node in feasible and abs(aees_score(j, node, c) - best) <= 1e-6
check(f"{cases} random situations: AEES picks a node with the highest policies.aees_score()", ok)

# 2. GPU jobs never on CPU nodes
c = copy.deepcopy(base_cluster)
check("GPU job is never placed on a CPU node",
      AEESFCFS().place(job("g", 0, 4, 1, 100), c).node_type in ("GPU", "HYBRID"))

# 3. select() leaves the cluster exactly as it found it
c = copy.deepcopy(base_cluster)
state = [(n.available_cpu, n.available_gpu, list(n.running_jobs), n.status) for n in c.nodes]
q = [job(f"j{i}", 0, 8, i % 3, 50) for i in range(12)]
dec = AEESFCFS().select(0.0, q, c, {})
check("select() undoes its temporary allocations",
      state == [(n.available_cpu, n.available_gpu, list(n.running_jobs), n.status) for n in c.nodes])
check("select() decided several starts at once", len(dec) > 1)

# 4. Jobs started in the same instant see each other's resources (no over-allocation)
used = {}
for jb, n in dec:
    used.setdefault(n.node_id, [0, 0])
    used[n.node_id][0] += jb["cpu"]
    used[n.node_id][1] += jb["gpu"]
check("decisions in one instant never exceed a node's capacity",
      all(used[n.node_id][0] <= n.total_cpu and used[n.node_id][1] <= n.total_gpu
          for n in c.nodes if n.node_id in used))

# 5. Strict FCFS order: nothing starts behind a blocked head job
c = copy.deepcopy(base_cluster)
q = [job("big", 0, 240, 4, 100), job("big2", 0, 240, 4, 100), job("small", 0, 1, 0, 1)]
dec = AEESFCFS().select(0.0, q, c, {})
check("blocked head job stops everything behind it", [j["id"] for j, _ in dec] == ["big"])

# 6. A missing prediction is reported, not silently ignored
bad = job("x", 0, 1, 0, 10)
bad["predicted_runtime"] = None
try:
    AEESFCFS().select(0.0, [bad], copy.deepcopy(base_cluster), {})
    check("missing prediction raises an error", False)
except RuntimeError:
    check("missing prediction raises an error", True)

# 7. Full random workloads: every job runs, results are reproducible
jobs = [job(f"w{i}", random.uniform(0, 3000), random.choice([1, 4, 16, 64]),
            random.choice([0, 0, 1, 2]), random.uniform(10, 900)) for i in range(400)]
jobs.sort(key=lambda j: (j["submit_time"], j["id"]))
r1 = Simulator(copy.deepcopy(jobs), AEESFCFS()).run()
r2 = Simulator(copy.deepcopy(jobs), AEESFCFS()).run()
check("400-job workload: every job completes", len(r1["jobs"]) == 400 and not r1["rejected"])
check("two identical runs give identical results", r1["jobs"].equals(r2["jobs"]))

# 8. Option B (type preference)
from policies_sim import AEESFCFSTyped            # the Option B policy

c = copy.deepcopy(base_cluster)
n = AEESFCFSTyped().place(job("c1", 0, 8, 0, 100), c)
check("Option B: CPU job goes to a CPU node when one fits", n.node_type == "CPU")

c = copy.deepcopy(base_cluster)
for nd in c.nodes:
    if nd.node_type == "CPU":
        nd.available_cpu = 0                      # every CPU node full
n = AEESFCFSTyped().place(job("c2", 0, 8, 0, 100), c)
check("Option B: CPU job falls back to a GPU/hybrid node when no CPU node fits",
      n is not None and n.node_type in ("GPU", "HYBRID"))

ok_b, ok_g = True, True
for trial in range(300):
    c = copy.deepcopy(base_cluster)
    for nd in c.nodes:
        nd.available_cpu = random.randint(0, nd.total_cpu)
        nd.available_gpu = random.randint(0, nd.total_gpu)
    g = random.choice([0, 0, 1, 2])
    j = job("r", 0, random.choice([1, 4, 16, 64]), g, 100, pred=random.choice([300, 2000, 9000]))
    nb = AEESFCFSTyped().place(j, c)
    na = AEESFCFS().place(j, c)
    if g:
        ok_g &= nb is na                          # GPU jobs: identical to Option A
    elif nb is not None:
        feas = [x for x in c.nodes if x.available_cpu >= j["cpu"]]
        pool = [x for x in feas if x.node_type == "CPU"] or feas
        ok_b &= nb in pool and abs(aees_score(j, nb, c) - max(aees_score(j, x, c) for x in pool)) <= 1e-6
check("Option B: GPU jobs placed exactly as in Option A (300 random situations)", ok_g)
check("Option B: CPU jobs get the best aees_score() within the preferred node type", ok_b)

r_b = Simulator(copy.deepcopy(jobs), AEESFCFSTyped()).run()
check("Option B: 400-job workload completes", len(r_b["jobs"]) == 400)

# 9. The user's files were not changed
after = {f: checksum(f) for f in before}
check("policies.py and adaptive_scheduler.py unchanged (checksums)", before == after)

print("\nAll AEES-FCFS tests passed.")