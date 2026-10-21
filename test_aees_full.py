"""
============================================================
AEES Simulation
File: test_aees_full.py

Tests for the full AEES policy (prediction-based backfilling
with an adaptive safety margin + AEES node choice).
Run:  python3 test_aees_full.py
============================================================
"""

import copy                                       # independent copies
import hashlib                                    # checksums of the user's files
import random                                     # random test situations

from cluster_config import cluster as base_cluster    # the user's 8-node cluster
from policies_sim import AEES, EASY               # the policies under test
from resource_model import Node, Cluster          # to build small test clusters
from simulator import Simulator                   # the simulator


def checksum(path):                               # fingerprint of a file
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def check(name, cond):                            # prints PASS/FAIL, stops on failure
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


def make_cluster(*specs):                         # a small cluster from (id, type, cpu, gpu)
    c = Cluster()
    for node_id, ntype, cpu, gpu in specs:
        c.add_node(Node(node_id=node_id, node_type=ntype, total_cpu=cpu, total_gpu=gpu, total_memory=64))
    return c


def job(jid, submit, cpu, runtime, pred, user, gpu=0):   # a test job
    return {"id": jid, "source": "MIT" if gpu else "HPC2N", "submit_time": float(submit),
            "runtime": float(runtime), "cpu": cpu, "gpu": gpu,
            "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p",
            "user_estimate": None if user is None else float(user),
            "orig_submit_time": 0.0, "orig_end_time": 0.0,
            "predicted_runtime": float(pred), "prediction_confidence": 0.5,
            "prediction_uncertainty": 0.0, "prediction_relative_uncertainty": 0.0,
            "similar_jobs": 5, "prediction_level": 1}


def warm(policy, source, ratio, n=20):            # pretend n jobs finished with a given actual/predicted ratio
    for i in range(n):
        policy.on_complete({"source": source, "runtime": 100.0 * ratio, "predicted_runtime": 100.0}, 0.0)


before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py")}

# 1. The margin is learned only after enough jobs, then equals the 90% quantile
p = AEES(unlimited_estimate=1000)
check("no margin before 20 finished jobs", p.factor("HPC2N") is None)
for r in [0.5, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 2.0, 3.0] * 2:   # the example from the explanation, twice
    p.on_complete({"source": "HPC2N", "runtime": 100.0 * r, "predicted_runtime": 100.0}, 0.0)
check("margin = 2.0: 90% of recent jobs ran at most 2.0 x their prediction", abs(p.factor("HPC2N") - 2.0) < 1e-9)
check("each source learns separately", p.factor("MIT") is None)

p = AEES(unlimited_estimate=1000, window=20)
warm(p, "HPC2N", 5.0)
warm(p, "HPC2N", 1.0)                             # 20 newer ratios push the old ones out
check("only the last N ratios count (window)", abs(p.factor("HPC2N") - 1.0) < 1e-9)

# 2. Estimates: user estimate until learned, then prediction x margin, capped by the user
p = AEES(unlimited_estimate=1000)
j = job("e", 0, 1, 50, pred=50, user=400)
check("before learning: estimate = user estimate", p.current_estimate(j) == 400)
warm(p, "HPC2N", 2.0)
check("after learning: estimate = prediction x margin (50 x 2 = 100)", p.current_estimate(j) == 100)
j2 = job("f", 0, 1, 50, pred=300, user=400)
check("never longer than the user's estimate (300 x 2 capped at 400)", p.current_estimate(j2) == 400)
j3 = job("g", 0, 1, 50, pred=300, user=None)
check("no user estimate: capped at the unlimited cap", p.current_estimate(j3) == 600)

# 3. The key case: EASY cannot backfill (user estimates far too long), AEES can
#    a: 3 of 4 cores, really 10 s, user says 1000 s; b needs all 4 cores; c: 1 core, 5 s, user says 1000 s
def scenario():
    return [job("a", 0, 3, 10, pred=10, user=1000), job("b", 1, 4, 5, pred=5, user=1000),
            job("c", 2, 1, 5, pred=5, user=1000)]


r_easy = Simulator(scenario(), EASY(unlimited_estimate=1000), make_cluster(("N1", "CPU", 4, 0))).run()
pa = AEES(unlimited_estimate=1000)
warm(pa, "HPC2N", 1.0)                            # AEES has learned that predictions are accurate
r_aees = Simulator(scenario(), pa, make_cluster(("N1", "CPU", 4, 0))).run()
st = lambda r, i: r["jobs"].set_index("job_id").loc[i].start_time
check("EASY: c cannot jump ahead (user estimate 1000 s), starts at t = 15", st(r_easy, "c") == 15)
check("AEES: c jumps ahead at t = 2 (predicted 5 s fits before b)", st(r_aees, "c") == 2)
check("AEES: b is not delayed (starts at t = 10)", st(r_aees, "b") == 10)

# 4. Estimates are fixed when a job starts, and learning uses only finished jobs
p = AEES(unlimited_estimate=1000)
seen = {}
orig_on_complete = p.on_complete


def spy(jb, now):                                 # records when each job is learned from
    seen[jb["id"]] = now
    orig_on_complete(jb, now)


p.on_complete = spy
random.seed(4)
jobs = [job(f"w{i}", random.uniform(0, 500), random.choice([1, 2, 4]), random.uniform(1, 60),
            pred=random.uniform(1, 60), user=200) for i in range(150)]
jobs.sort(key=lambda x: (x["submit_time"], x["id"]))
r = Simulator(copy.deepcopy(jobs), p, make_cluster(("N1", "CPU", 8, 0))).run()
fin = r["jobs"].set_index("job_id")["finish_time"]
check("learning happens exactly at each job's finish time (no future data)",
      all(abs(seen[i] - fin[i]) < 1e-9 for i in fin.index))
pe = r["jobs"]["planned_estimate"]
check("every job was planned with a fixed estimate", pe.notna().all())

# 5. With exact predictions and estimates, no reserved job is ever started late
random.seed(9)
ok, total = True, 0
for trial in range(150):
    jobs = []
    for i in range(25):
        rt = random.choice([1, 3, 5, 10, 20])
        g = random.choice([0, 0, 1, 2])
        jobs.append(job(f"j{i}", random.randint(0, 30), random.randint(1, 8), rt, pred=rt, user=rt, gpu=g))
    jobs.sort(key=lambda x: (x["submit_time"], x["id"]))
    p = AEES(unlimited_estimate=1000)
    warm(p, "HPC2N", 1.0)
    warm(p, "MIT", 1.0)
    r = Simulator(copy.deepcopy(jobs), p, make_cluster(("N1", "CPU", 8, 0), ("G1", "GPU", 8, 2))).run()
    ok &= len(r["jobs"]) == 25
    starts = r["jobs"].set_index("job_id")["start_time"]
    for jid, shadow in r["reservations"].items():
        total += 1
        ok &= starts[jid] <= shadow + 1e-9
check(f"150 random workloads, exact estimates: all jobs run, {total} reservations all kept", ok)

# 6. Full-size behaviour on the user's cluster: cluster untouched, both options run, reproducible
c = copy.deepcopy(base_cluster)
state = [(n.available_cpu, n.available_gpu, list(n.running_jobs)) for n in c.nodes]
p = AEES(unlimited_estimate=1000)
p.select(0.0, [job(f"q{i}", 0, 16, 50, 50, 100, gpu=i % 3) for i in range(15)], c, {})
check("select() leaves the cluster exactly as it found it",
      state == [(n.available_cpu, n.available_gpu, list(n.running_jobs)) for n in c.nodes])
random.seed(2)
jobs = [job(f"z{i}", random.uniform(0, 4000), random.choice([1, 4, 16, 64]), random.uniform(10, 900),
            pred=random.uniform(10, 900), user=random.choice([None, 2000, 5000]),
            gpu=random.choice([0, 0, 1, 2])) for i in range(500)]
jobs.sort(key=lambda x: (x["submit_time"], x["id"]))
for typed in (False, True):
    r1 = Simulator(copy.deepcopy(jobs), AEES(7 * 86400, typed=typed)).run()
    r2 = Simulator(copy.deepcopy(jobs), AEES(7 * 86400, typed=typed)).run()
    check(f"Option {'B' if typed else 'A'}: 500 jobs complete and results are reproducible",
          len(r1["jobs"]) == 500 and r1["jobs"].equals(r2["jobs"]))

# 7. The user's files were not changed
check("policies.py and adaptive_scheduler.py unchanged (checksums)",
      before == {f: checksum(f) for f in before})

print("\nAll full-AEES tests passed.")