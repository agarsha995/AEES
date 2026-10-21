"""
============================================================
AEES Simulation
File: test_simulator.py

Hand-calculated test cases for simulator.py, policies_sim.py
(FCFS) and metrics.py. Run:  python3 test_simulator.py
============================================================
"""

import copy

from cluster_config import cluster as base_cluster
from metrics import compute_metrics
from policies_sim import FCFS
from resource_model import Node, Cluster
from simulator import Simulator


def make_cluster(*specs):
    c = Cluster()
    for node_id, ntype, cpu, gpu in specs:
        c.add_node(Node(node_id=node_id, node_type=ntype, total_cpu=cpu,
                        total_gpu=gpu, total_memory=64))
    return c


def job(jid, submit, cpu, runtime, gpu=0, source="HPC2N", predicted=None):
    j = {"id": jid, "source": source, "submit_time": float(submit),
         "runtime": float(runtime), "cpu": cpu, "gpu": gpu,
         "resource_type": "CPU+GPU" if gpu else "CPU", "partition": "p",
         "user_estimate": None, "orig_submit_time": 0.0, "orig_end_time": 0.0}
    if predicted is not None:
        j["predicted_runtime"] = float(predicted)
    return j


def run(jobs, cluster):
    return Simulator(sorted(jobs, key=lambda j: (j["submit_time"], j["id"])), FCFS(), cluster).run()


def rec(res, jid):
    return res["jobs"].set_index("job_id").loc[jid]


def check(name, cond):
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        raise SystemExit(1)


# 1. Two full-node jobs run one after the other
c = make_cluster(("N1", "CPU", 4, 0))
r = run([job("a", 0, 4, 10), job("b", 0, 4, 5)], c)
check("serial: b waits for a (wait = 10 s)", rec(r, "b").wait_time == 10)
check("serial: makespan = 15 s", r["makespan"] == 15)
m = compute_metrics(r)
check("serial: core utilization = 100%", abs(m["utilization"]["cores_all"] - 1.0) < 1e-12)

# 2. FCFS blocking: c would fit, but must wait behind b (no backfilling)
c = make_cluster(("N1", "CPU", 4, 0))
r = run([job("a", 0, 3, 10), job("b", 1, 4, 5), job("c", 2, 1, 1)], c)
check("FCFS: b starts when a finishes (t = 10)", rec(r, "b").start_time == 10)
check("FCFS: c is blocked behind b, starts at t = 15", rec(r, "c").start_time == 15)

# 3. A completion and an arrival at the same time: release first
c = make_cluster(("N1", "CPU", 4, 0))
r = run([job("a", 0, 4, 10), job("b", 10, 4, 1)], c)
check("equal times: b starts immediately at t = 10", rec(r, "b").wait_time == 0)

# 4. GPU jobs never land on CPU nodes; CPU jobs may use GPU nodes
c = make_cluster(("C1", "CPU", 8, 0), ("G1", "GPU", 4, 1))
r = run([job("g", 0, 2, 10, gpu=1, source="MIT"), job("x", 0, 8, 10), job("y", 0, 2, 10)], c)
check("GPU job placed on the GPU node", rec(r, "g").node_id == "G1")
check("CPU job x placed first-fit on the CPU node", rec(r, "x").node_id == "C1")
check("CPU job y spills onto the GPU node", rec(r, "y").node_id == "G1")

# 5. A job too large for every node is rejected, not deadlocked
c = make_cluster(("N1", "CPU", 4, 0))
r = run([job("big", 0, 100, 10), job("ok", 0, 1, 10)], c)
check("oversized job rejected", r["rejected"] == ["big"])
check("other jobs still run", len(r["jobs"]) == 1)

# 6. GPU utilization
c = make_cluster(("G1", "GPU", 4, 1))
r = run([job("g", 0, 1, 10, gpu=1, source="MIT"), job("h", 20, 1, 10, gpu=1, source="MIT")], c)
m = compute_metrics(r)
check("GPU busy 20 s of a 30 s makespan = 66.7%", abs(m["utilization"]["gpu_all"] - 20 / 30) < 1e-12)

# 7. The actual runtime decides the finish time, never the prediction
c = make_cluster(("N1", "CPU", 4, 0))
r = run([job("a", 0, 4, 100, predicted=5)], c)
check("finish uses actual runtime (100 s), not prediction (5 s)", rec(r, "a").finish_time == 100)

# 8. Every run uses a fresh cluster; the shared base cluster is untouched
before = [(n.available_cpu, n.available_gpu) for n in base_cluster.nodes]
jobs = [job(f"j{i}", i, 16, 50, gpu=i % 2, source="MIT" if i % 2 else "HPC2N") for i in range(40)]
r1 = Simulator(copy.deepcopy(jobs), FCFS()).run()
r2 = Simulator(copy.deepcopy(jobs), FCFS()).run()
after = [(n.available_cpu, n.available_gpu) for n in base_cluster.nodes]
check("two identical runs give identical results",
      r1["jobs"].equals(r2["jobs"]) and r1["makespan"] == r2["makespan"])
check("base cluster unchanged after runs", before == after)

print("\nAll tests passed.")