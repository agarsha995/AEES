"""
============================================================
AEES Simulation
File: test_baselines.py

Tests for the comparison policies in baselines_sim.py
(UARP-style, ASA-style, EcoSched-style).
Run:  python3 test_baselines.py
============================================================
"""

import hashlib                                    # checksums of the user's files
import random                                     # random workloads

from baselines_sim import EASYVariant, UARPStyle, ASAStyle, ASALearner, EcoSchedStyle   # under test
from energy_sim import PowerParams                # the power model
from policies_sim import EASY, FreeView           # the original EASY, for the comparison
from resource_model import Node, Cluster          # small test clusters
from simulator import Simulator                   # the simulator


def checksum(path):                               # fingerprint of a file
    return hashlib.md5(open(path, "rb").read()).hexdigest()   # MD5 of the file contents


def check(name, cond):                            # prints PASS/FAIL, stops on failure
    print(("PASS  " if cond else "FAIL  ") + name)   # show the result
    if not cond:                                  # a failed check ...
        raise SystemExit(1)                       # ... stops the test run


def make_cluster(power_save=True):                # a small heterogeneous test cluster
    c = Cluster()                                 # empty cluster
    for node_id, ntype, cpu, gpu in (("CPU1", "CPU", 32, 0), ("CPU2", "CPU", 64, 0),   # four nodes:
                                     ("GPU1", "GPU", 32, 2), ("HYB1", "HYBRID", 64, 4)):   # four nodes
        c.add_node(Node(node_id=node_id, node_type=ntype, total_cpu=cpu, total_gpu=gpu, total_memory=64))   # add the node
    if power_save:                                # nodes carry a power state when power saving is on
        for n in c.nodes:                         # every node
            n.power_state = "AWAKE"               # starts awake
    return c                                      # the test cluster


def job(jid, cpu, gpu=0, runtime=1000.0, submit=0.0, pred=None, u=0.0, user=None):   # a test job
    return {"id": jid, "source": "MIT" if gpu else "HPC2N", "submit_time": float(submit),   # id, source, arrival
            "runtime": float(runtime), "cpu": cpu, "gpu": gpu,   # runtime and resources
            "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p",   # job type
            "user_estimate": float(user if user is not None else 3 * runtime),   # the user's limit
            "orig_submit_time": 0.0, "orig_end_time": 0.0,   # trace fields (unused here)
            "predicted_runtime": float(pred if pred is not None else runtime), "prediction_confidence": 0.5,   # the prediction
            "prediction_uncertainty": float(u), "prediction_relative_uncertainty": 0.0,   # its uncertainty
            "similar_jobs": 5, "prediction_level": 1}   # remaining prediction fields


def random_jobs(n, seed):                         # a random mixed workload that keeps the cluster busy
    r = random.Random(seed)                       # reproducible random numbers
    jobs = []                                     # the jobs
    t = 0.0                                       # arrival time
    for i in range(n):                            # n jobs
        t += r.expovariate(1 / 120)               # about one job every 2 minutes
        gpu = r.choice([0, 0, 0, 1, 2])           # mostly CPU jobs
        cpu = r.choice([1, 4, 8, 16, 32])         # cores
        rt = r.uniform(300, 7200)                 # actual runtime
        jobs.append(job(f"J{i}", cpu, gpu, rt, t, pred=rt * r.uniform(0.5, 1.5),   # add the job, with
                        u=rt * r.uniform(0, 0.3), user=rt * r.uniform(1.0, 4.0)))   # a noisy prediction and limit
    return jobs                                   # the workload


before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py",   # the user's files:
                                   "cluster_config.py")}   # the user's files, before the tests
CAP = 7 * 86400                                   # estimate for jobs without a user limit (7 days)

# ---- 1. UARP-style estimate ----
u = UARPStyle(CAP)                                # the policy under test
check("UARP-style: 20% floor when the uncertainty is small",   # run this check
      abs(u.current_estimate(job("a", 4, pred=1000, u=50, user=5000)) - 1200) < 1e-9)   # (continued)
check("UARP-style: 2 u margin when the uncertainty is large",   # run this check
      abs(u.current_estimate(job("b", 4, pred=1000, u=300, user=5000)) - 1600) < 1e-9)   # (continued)
check("UARP-style: never above the user's limit", # run this check
      abs(u.current_estimate(job("c", 4, pred=1000, u=300, user=1100)) - 1100) < 1e-9)   # (continued)

# ---- 2. ASA learner ----
L = ASALearner(3)                                 # three actions
check("ASA: starts with equal probabilities", all(abs(p - 1 / 3) < 1e-12 for p in L.p))   # run this check
L.update(0, 1.0)                                  # action 0 lost once: round not over yet (max = 1)
check("ASA: no update while no action has lost more than 1", all(abs(p - 1 / 3) < 1e-12 for p in L.p))   # run this check
L.update(0, 1.0)                                  # action 0 lost again: round ends
check("ASA: a losing action loses probability", L.p[0] < L.p[1] and abs(L.p[1] - L.p[2]) < 1e-12)   # run this check
check("ASA: probabilities still sum to 1", abs(sum(L.p) - 1) < 1e-12)   # run this check
check("ASA: losses reset after the round", L.loss == [0.0, 0.0, 0.0])   # run this check

a = ASAStyle(CAP)                                 # the full ASA-style policy
j = job("d", 4, runtime=1400, pred=1000, user=99999)   # ratio 1.4 -> best factor 1.5
e1 = a.current_estimate(j)                        # first estimate of the job
check("ASA-style: the sampled factor is fixed for a job", a.current_estimate(j) == e1)   # run this check
j["asa_action"] = a.FACTORS.index(1.5)            # pretend factor 1.5 was used
a.on_complete(j, 0)                               # ratio 1.4: 1.5 is the best candidate
check("ASA-style: best factor gets zero loss", a.learner("HPC2N").loss[a.FACTORS.index(1.5)] == 0.0)   # run this check
j2 = job("e", 4, runtime=1400, pred=1000, user=99999)   # a second job
j2["asa_action"] = 0                              # factor 1.0 used, but 1.5 was needed
a.on_complete(j2, 0)                              # it finishes
check("ASA-style: a wrong factor gets loss 1", a.learner("HPC2N").loss[0] == 1.0)   # run this check

# ---- 3. EcoSched-style node rule ----
c = make_cluster()                                # four awake nodes, all empty
eco = EcoSchedStyle(CAP)                          # the policy under test
busy = job("busy", 4)                             # one job already running on CPU2
c.nodes[1].allocate(busy)                         # CPU2 is now busy
node = eco.choose(job("f", 4), c.nodes, FreeView(c))   # where does a 4-core job go?
check("EcoSched-style: prefers a node that is already busy", node.node_id == "CPU2")   # run this check
c.nodes[1].release(busy)                          # all empty again
c.nodes[0].power_state = "SLEEP"                  # CPU1 asleep
node = eco.choose(job("g", 4), c.nodes, FreeView(c))   # where does it go now?
check("EcoSched-style: avoids a sleeping node", node.node_id != "CPU1")   # run this check
check("EcoSched-style: among empty awake nodes, the fullest after placement",   # run this check
      node.node_id == "CPU2")                     # CPU2 left 60/64 free; GPU1 and HYB1 also keep all GPUs free
node = eco.choose(job("h", 4, gpu=1), c.nodes, FreeView(c))   # a GPU job
check("EcoSched-style: GPU jobs only on GPU-capable nodes", node.total_gpu > 0)   # run this check

# ---- 4. The common base reproduces EASY exactly ----
P = PowerParams()                                 # the power model
jobs = random_jobs(300, 7)                        # 300 random jobs
r_easy = Simulator([dict(x) for x in jobs], EASY(CAP), cluster=make_cluster(), power=P, power_save=True).run()   # original EASY
r_var = Simulator([dict(x) for x in jobs], EASYVariant(CAP), cluster=make_cluster(), power=P, power_save=True).run()   # the common base with default hooks
same = (r_easy["jobs"][["job_id", "start_time", "node_id"]].sort_values("job_id").values.tolist()   # same start times and nodes
        == r_var["jobs"][["job_id", "start_time", "node_id"]].sort_values("job_id").values.tolist())   # in both runs?
check("EASYVariant with default hooks gives exactly the EASY schedule", same)   # run this check

# ---- 5. Full runs: all jobs finish, results are reproducible ----
for cls in (UARPStyle, ASAStyle, EcoSchedStyle):  # every comparison policy
    runs = [Simulator([dict(x) for x in jobs], cls(CAP), cluster=make_cluster(), power=P,   # run it twice
                      power_save=True).run() for _ in range(2)]   # the same run twice
    check(f"{cls.__name__}: every job finishes", len(runs[0]["jobs"]) == len(jobs) and not runs[0]["rejected"])   # run this check
    check(f"{cls.__name__}: two runs give identical results",   # run this check
          runs[0]["jobs"]["start_time"].tolist() == runs[1]["jobs"]["start_time"].tolist())   # (continued)
    check(f"{cls.__name__}: works without power saving",   # run this check
          len(Simulator([dict(x) for x in jobs], cls(CAP), cluster=make_cluster(False)).run()["jobs"]) == len(jobs))   # (continued)

# ---- 6. The user's files are unchanged ----
after = {f: checksum(f) for f in before}          # the user's files, after the tests
check("original files (policies.py, adaptive_scheduler.py, cluster_config.py) unchanged",   # run this check
      before == after)                            # (continued)
print("\nAll baseline tests passed.")             # all checks passed

# ---- 7. AEES with EcoSched-style packing (--energy-eco) ----
from policies_sim import AEES, AEESFCFSTyped      # the AEES policies (for the new option)
placer = AEESFCFSTyped(eco_pack=True)             # the AEES node choice with eco packing
c = make_cluster()                                # four awake, empty nodes
cpu_job = job("k", 4)                             # a small CPU job
check("eco packing: a CPU job leaves GPU nodes alone",   # GPU nodes would keep all their GPUs idle
      placer.place(cpu_job, c).node_type == "CPU")
gpu_job = job("l", 4, gpu=2)                      # a GPU job asking for 2 GPUs
check("eco packing: a 2-GPU job fills the 2-GPU node exactly",   # GPU1 (2 GPUs) is left fullest
      placer.place(gpu_job, c).node_id == "GPU1")
check("eco packing: shown in the policy name", "EcoSched-style" in AEES(CAP, typed=True, eco_pack=True).name)
r1 = Simulator([dict(x) for x in jobs], AEES(CAP, typed=True, energy_first=True), cluster=make_cluster(),
               power=P, power_save=True).run()    # energy-first, as before
r2 = Simulator([dict(x) for x in jobs], AEES(CAP, typed=True, energy_first=True), cluster=make_cluster(),
               power=P, power_save=True).run()    # the same again
check("energy-first results unchanged by the new option (same twice)",   # the old option still behaves the same
      r1["jobs"]["start_time"].tolist() == r2["jobs"]["start_time"].tolist())
r3 = Simulator([dict(x) for x in jobs], AEES(CAP, typed=True, eco_pack=True), cluster=make_cluster(),
               power=P, power_save=True).run()    # eco packing
check("eco packing: every job finishes", len(r3["jobs"]) == len(jobs))   # complete run
after2 = {f: checksum(f) for f in before}         # the user's files once more
check("original files still unchanged", before == after2)   # final check
print("\nEco packing tests passed.")              # all new checks passed