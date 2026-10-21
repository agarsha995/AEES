"""
============================================================
AEES Simulation
File: test_easy.py

Hand-calculated test cases for the EASY backfilling policy.
Run:  python3 test_easy.py
============================================================
"""

import copy
import random

from policies_sim import EASY, FCFS, unlimited_cap
from resource_model import Node, Cluster
from simulator import Simulator


def make_cluster(*specs):
    c = Cluster()
    for node_id, ntype, cpu, gpu in specs:
        c.add_node(Node(node_id=node_id, node_type=ntype, total_cpu=cpu,
                        total_gpu=gpu, total_memory=64))
    return c


def job(jid, submit, cpu, runtime, estimate, gpu=0, source="HPC2N"):
    return {"id": jid, "source": source, "submit_time": float(submit),
            "runtime": float(runtime), "cpu": cpu, "gpu": gpu,
            "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p",
            "user_estimate": None if estimate is None else float(estimate),
            "orig_submit_time": 0.0, "orig_end_time": 0.0}


def run(jobs, cluster, policy):
    return Simulator(sorted(jobs, key=lambda j: (j["submit_time"], j["id"])), policy, cluster).run()


def start(res, jid):
    return res["jobs"].set_index("job_id").loc[jid].start_time


def check(name, cond):
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


easy = lambda: EASY(unlimited_estimate=1000)

# 1. A short job backfills into the gap before the reservation
#    a uses 3 of 4 cores until t=10; b needs all 4 -> reserved at t=10;
#    c needs 1 core for 5 s, starts at t=2 and ends at 7 <= 10.
c = make_cluster(("N1", "CPU", 4, 0))
jobs = [job("a", 0, 3, 10, 10), job("b", 1, 4, 5, 5), job("c", 2, 1, 5, 5)]
r = run(jobs, c, easy())
check("backfill: c starts at t = 2 (FCFS would start it at t = 15)", start(r, "c") == 2)
check("backfill: b still starts at its reservation t = 10", start(r, "b") == 10)
check("backfill: c is marked as backfilled",
      bool(r["jobs"].set_index("job_id").loc["c"].backfilled))

# 2. A long job may NOT backfill if it would delay the reservation
c = make_cluster(("N1", "CPU", 4, 0))
jobs = [job("a", 0, 3, 10, 10), job("b", 1, 4, 5, 5), job("c", 2, 1, 20, 20)]
r = run(jobs, c, easy())
check("no backfill: c (ends at 22 > 10) waits until b finishes, t = 15", start(r, "c") == 15)

# 3. A long job MAY backfill into resources the head job does not need
#    8 cores: a uses 6 until t=10; b needs 4 -> at t=10 all 8 free,
#    so 4 cores are "extra". c needs 2 for 100 s -> fits into the extra.
c = make_cluster(("N1", "CPU", 8, 0))
jobs = [job("a", 0, 6, 10, 10), job("b", 1, 4, 5, 5), job("c", 2, 2, 100, 100)]
r = run(jobs, c, easy())
check("extra resources: c starts at t = 2", start(r, "c") == 2)
check("extra resources: b is not delayed, starts at t = 10", start(r, "b") == 10)

# 4. Backfilling on a node other than the reserved one is always allowed
c = make_cluster(("N1", "CPU", 4, 0), ("N2", "CPU", 2, 0))
jobs = [job("a", 0, 4, 10, 10), job("b", 1, 4, 5, 5), job("c", 2, 2, 100, 100)]
r = run(jobs, c, easy())
check("other node: long job c starts at t = 2 on N2",
      start(r, "c") == 2 and r["jobs"].set_index("job_id").loc["c"].node_id == "N2")

# 5. Overrun rule: a job past its estimate is assumed to end now
check("overrun rule: estimated end = now once the estimate has passed",
      EASY.estimated_end(start=0, estimate=5, now=8) == 8)
check("overrun rule: estimated end = start + estimate before that",
      EASY.estimated_end(start=0, estimate=5, now=3) == 5)

# 6. Jobs without an estimate use the cap
p = EASY(unlimited_estimate=777)
check("unlimited estimate uses the cap", p.estimate(job("u", 0, 1, 1, None)) == 777)
jl = [job("x", 0, 1, 1, 100), job("y", 0, 1, 1, 300), job("z", 0, 1, 1, None)]
check("cap 'max' = largest finite estimate (300 s)", unlimited_cap(jl, "max") == 300)
check("cap '7d' = 604800 s", unlimited_cap(jl, "7d") == 7 * 86400)

# 7. EASY's guarantee: with exact estimates, backfilling never delays the
#    job holding the reservation. Checked on 200 random workloads by
#    recording the FIRST shadow time computed for every head job and
#    verifying that the job starts no later than that.
#    (Note: EASY does NOT guarantee a shorter makespan than FCFS in every
#    case; backfilling reorders work, so that is not tested.)

class RecordingEASY(EASY):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.first_shadow = {}

    def reservation(self, head, *args):
        res = super().reservation(head, *args)
        if res is not None:
            self.first_shadow.setdefault(head["id"], res[0])
        return res


random.seed(3)
ok, all_ran, reservations = True, True, 0
for trial in range(200):
    c = make_cluster(("N1", "CPU", 8, 0), ("G1", "GPU", 8, 2))
    jobs = []
    for i in range(25):
        rt = random.choice([1, 3, 5, 10, 20])
        g = random.choice([0, 0, 1, 2])
        jobs.append(job(f"j{i}", random.randint(0, 30), random.randint(1, 8), rt, rt,
                        gpu=g, source="MIT" if g else "HPC2N"))
    pol = RecordingEASY(unlimited_estimate=1000)
    r = run(copy.deepcopy(jobs), copy.deepcopy(c), pol)
    all_ran &= len(r["jobs"]) == 25
    starts = r["jobs"].set_index("job_id")["start_time"]
    for jid, shadow in pol.first_shadow.items():
        reservations += 1
        if starts[jid] > shadow + 1e-9:
            ok = False
check("200 random workloads: every job runs", all_ran)
check(f"{reservations} reservations: no head job started later than its first shadow time", ok)

print("\nAll EASY tests passed.")