"""
============================================================
AEES Simulation
File: test_energy.py

Hand-calculated tests for the power model, node sleep/wake-up
and the energy-aware AEES node choice.
Run:  python3 test_energy.py
============================================================
"""

import copy                                       # independent copies
import hashlib                                    # checksums of the user's files
import random                                     # random workloads

from energy_sim import PowerParams                # the power model
from metrics import compute_metrics               # metrics incl. energy
from policies_sim import AEES, AEESFCFS, EASY, FCFS, ordered_nodes   # policies under test
from resource_model import Node, Cluster          # small test clusters
from simulator import Simulator                   # the simulator


def checksum(path):                               # fingerprint of a file
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def check(name, cond):                            # prints PASS/FAIL, stops on failure
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


def close(a, b):                                  # equal up to rounding
    return abs(a - b) < 1e-6 * max(1.0, abs(b))


def make_cluster(*specs):                         # a small cluster from (id, type, cpu, gpu)
    c = Cluster()
    for node_id, ntype, cpu, gpu in specs:
        c.add_node(Node(node_id=node_id, node_type=ntype, total_cpu=cpu, total_gpu=gpu, total_memory=64))
    return c


def job(jid, submit, cpu, runtime, gpu=0, pred=None):   # a test job (with a prediction for AEES)
    return {"id": jid, "source": "MIT" if gpu else "HPC2N", "submit_time": float(submit),
            "runtime": float(runtime), "cpu": cpu, "gpu": gpu,
            "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p", "user_estimate": float(runtime),
            "orig_submit_time": 0.0, "orig_end_time": 0.0,
            "predicted_runtime": float(pred if pred is not None else runtime),
            "prediction_confidence": 0.5, "prediction_uncertainty": 0.0,
            "prediction_relative_uncertainty": 0.0, "similar_jobs": 5, "prediction_level": 1}


before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py")}
P = PowerParams()                                 # main values: core base 2.5 W, core extra 7.5 W, sleep 9 W,
                                                  # suspend 600 s, boot 600 s, GPU idle 17.8 W, GPU extra 181 W

# 1. Energy without power saving: base + active power, by hand
#    1 node, 4 cores: base = 4 x 2.5 = 10 W. Job: 2 cores for 100 s: extra 2 x 7.5 = 15 W.
#    Energy = (10 + 15) W x 100 s = 2500 J
r = Simulator([job("a", 0, 2, 100)], FCFS(), make_cluster(("N1", "CPU", 4, 0)), P, power_save=False).run()
e = r["energy"]["energy_j"]
check("no power saving: 2 cores x 100 s on a 4-core node = 2500 J", close(sum(e.values()), 2500.0))
check("  split: active 1500 J + base 1000 J", close(e["active"], 1500) and close(e["awake_base"], 1000))

# 2. GPU energy: node 8 cores + 1 GPU, job 1 core + 1 GPU for 10 s
#    base = 8 x 2.5 + 17.8 = 37.8 W; extra = 7.5 + 181 = 188.5 W; energy = 226.3 W x 10 s = 2263 J
r = Simulator([job("g", 0, 1, 10, gpu=1)], FCFS(), make_cluster(("G1", "GPU", 8, 1)), P).run()
check("GPU job: (37.8 + 188.5) W x 10 s = 2263 J", close(sum(r["energy"]["energy_j"].values()), 2263.0))

# 3. Sleep and wake-up, by hand. 1 node, 4 cores (base 10 W). One job, 1 core, 100 s, arrives at t = 1000.
#    0-600 s awake idle: 10 W x 600 = 6000 J;  600-1000 s asleep: 9 W x 400 = 3600 J
#    1000-1600 s booting: 10 W x 600 = 6000 J; 1600-1700 s running: (10 + 7.5) W x 100 = 1750 J
#    Total 17350 J; the job waits 600 s (wake-up) and starts at t = 1600.
r = Simulator([job("s", 1000, 1, 100)], FCFS(), make_cluster(("N1", "CPU", 4, 0)), P, power_save=True).run()
e = r["energy"]["energy_j"]
rec = r["jobs"].iloc[0]
check("node sleeps after 600 s idle and wakes for the job: 17350 J in total", close(sum(e.values()), 17350.0))
check("  split: sleep 3600 J, boot 6000 J", close(e["sleep"], 3600) and close(e["boot"], 6000))
check("  the job starts after the wake-up (t = 1600, wait 600 s)", rec.start_time == 1600 and rec.boot_wait == 600)
check("  one wake-up counted", r["energy"]["boots"] == 1)

# 4. A node that is used again before 600 s does NOT fall asleep
r = Simulator([job("x", 0, 1, 100), job("y", 500, 1, 100)], FCFS(), make_cluster(("N1", "CPU", 4, 0)),
              P, power_save=True).run()
check("idle gap of 400 s (< 600 s): no sleep, no wake-up", r["energy"]["boots"] == 0 and
      r["jobs"].set_index("job_id").loc["y"].start_time == 500)

# 5. Slurm rule for every scheduler: awake nodes are used before sleeping ones
c = make_cluster(("N1", "CPU", 4, 0), ("N2", "CPU", 4, 0))
c.nodes[0].power_state, c.nodes[1].power_state = "SLEEP", "AWAKE"
check("awake-first order: awake N2 before sleeping N1", [n.node_id for n in ordered_nodes(c)] == ["N2", "N1"])
check("FCFS picks the awake node", FCFS().place(job("f", 0, 1, 10), c, __import__("policies_sim").FreeView(c)).node_id == "N2")
c.nodes[0].power_state = "AWAKE"
check("all awake: cluster order is kept", [n.node_id for n in ordered_nodes(c)] == ["N1", "N2"])

# 6. Energy-aware AEES prefers an awake node that is already running jobs
c = make_cluster(("N1", "CPU", 64, 0), ("N2", "CPU", 64, 0))
for n in c.nodes:
    n.power_state = "AWAKE"
c.nodes[1].allocate(job("busy", 0, 8, 10))        # N2 is running a job, N1 is empty
plain = AEESFCFS(energy_aware=False).place(job("n", 0, 2, 10), c)
aware = AEESFCFS(energy_aware=True).place(job("n", 0, 2, 10), c)
check("energy-aware AEES picks the busy node N2 (empty N1 can fall asleep)", aware.node_id == "N2")
from policies import aees_score                   # the user's formula, for an independent check
best = max(aees_score(job("n", 0, 2, 10), n, c) for n in c.nodes)
check("plain AEES picks the node with the highest policies.aees_score() among awake nodes",
      abs(aees_score(job("n", 0, 2, 10), plain, c) - best) <= 1e-6)

# 6b. A case where the two differ: the empty node scores higher, energy-aware still packs
c = make_cluster(("N1", "CPU", 64, 0), ("N2", "CPU", 64, 0))
for n in c.nodes:
    n.power_state = "AWAKE"
c.nodes[1].allocate(job("busy", 0, 60, 10))       # N2 almost full (4 cores left), N1 empty
j6 = job("m", 0, 4, 10)
s1, s2 = aees_score(j6, c.nodes[0], c), aees_score(j6, c.nodes[1], c)
plain = AEESFCFS(energy_aware=False).place(j6, c)
aware = AEESFCFS(energy_aware=True).place(j6, c)
check(f"plain AEES follows the score (N1 {s1:.3f} vs N2 {s2:.3f})",
      plain.node_id == ("N1" if s1 > s2 else "N2"))
check("energy-aware AEES packs onto the busy node N2 regardless", aware.node_id == "N2")

# 6c. Packing: among busy awake nodes, the one that will be FULLEST wins (by ARS)
c = make_cluster(("N1", "CPU", 64, 0), ("N2", "CPU", 64, 0), ("N3", "CPU", 64, 0))
for n in c.nodes:
    n.power_state = "AWAKE"
c.nodes[0].allocate(job("b1", 0, 10, 10))         # N1: 54 cores free
c.nodes[1].allocate(job("b2", 0, 56, 10))         # N2:  8 cores free  -> fullest after placing 4 cores
c.nodes[2].allocate(job("b3", 0, 30, 10))         # N3: 34 cores free
j7 = job("p", 0, 4, 10)
check("packing picks the node that will be fullest (N2)",
      AEESFCFS(pack=True).place(j7, c).node_id == "N2")
check("packing still uses awake nodes before sleeping ones",
      AEESFCFS(pack=True).place(j7, c).power_state == "AWAKE")

c = make_cluster(("N1", "CPU", 64, 0), ("N2", "CPU", 64, 0))
for n in c.nodes:
    n.power_state = "AWAKE"
    n.allocate(job("same" + n.node_id, 0, 32, 10))   # both equally full: a tie in ARS
j8 = job("t", 0, 4, 10)
best = max(aees_score(j8, n, c) for n in c.nodes)
check("equal fullness: the six-policy AEES score breaks the tie",
      abs(aees_score(j8, AEESFCFS(pack=True).place(j8, c), c) - best) <= 1e-6)

# 6d. Energy-first: a CPU job uses spare cores on an awake, busy GPU node instead of an empty CPU node
from policies_sim import AEESFCFSTyped            # Option B (type preference)
c = make_cluster(("C1", "CPU", 64, 0), ("G1", "GPU", 64, 2))
for n in c.nodes:
    n.power_state = "AWAKE"
c.nodes[1].allocate(job("gpujob", 0, 8, 10, gpu=1))   # G1 busy, C1 empty (could fall asleep)
j9 = job("cpu", 0, 4, 10)
check("type-first packing (Option B): CPU job goes to the empty CPU node C1",
      AEESFCFSTyped(pack=True).place(j9, c).node_id == "C1")
check("energy-first packing: CPU job uses the busy, awake GPU node G1 (C1 can sleep)",
      AEESFCFSTyped(energy_first=True).place(j9, c).node_id == "G1")
c.nodes[0].allocate(job("cpujob", 0, 8, 10))       # now C1 is busy too
check("energy-first packing: with a busy CPU node available, the CPU job still prefers it",
      AEESFCFSTyped(energy_first=True).place(j9, c).node_id == "C1")

# 7. Energy bookkeeping is consistent on random workloads, for every policy
random.seed(5)
jobs = [job(f"w{i}", random.uniform(0, 20000), random.choice([1, 4, 16]), random.uniform(50, 3000),
            gpu=random.choice([0, 0, 1])) for i in range(300)]
jobs.sort(key=lambda j: (j["submit_time"], j["id"]))
cl = make_cluster(("C1", "CPU", 32, 0), ("C2", "CPU", 32, 0), ("G1", "GPU", 32, 2), ("H1", "HYBRID", 64, 2))
ok = True
for name, pol in (("FCFS", lambda: FCFS()), ("EASY", lambda: EASY(5000)),
                  ("AEES", lambda: AEES(5000, typed=True)),
                  ("AEES energy-aware", lambda: AEES(5000, typed=True, energy_aware=True)),
                  ("AEES packing", lambda: AEES(5000, typed=True, pack=True)),
                  ("AEES energy-first", lambda: AEES(5000, typed=True, energy_first=True))):
    r = Simulator(copy.deepcopy(jobs), pol(), copy.deepcopy(cl), P, power_save=True).run()
    m = compute_metrics(r)
    st = r["energy"]["state_node_s"]
    ok &= len(r["jobs"]) == 300                                   # every job ran
    ok &= close(sum(st.values()), r["makespan"] * len(cl.nodes))  # every node accounted for the whole time
    active = (r["jobs"]["active_energy_j"]).sum()                 # sum of per-job active energy
    ok &= close(active, r["energy"]["energy_j"]["active"])        # = cluster active energy
    ok &= (r["jobs"]["wait_time"] >= -1e-9).all()                 # no job starts before it arrives
check("6 policies x 300 jobs with power saving: all jobs run, node time and job energy add up", ok)

# 8. The user's files were not changed
check("policies.py and adaptive_scheduler.py unchanged (checksums)",
      before == {f: checksum(f) for f in before})

print("\nAll energy tests passed.")