"""
============================================================
AEES Simulation
File: test_extras.py

Tests for run_extras.py (wasted capacity, margin curve) and
the fixed-factor option of AEES (--margin-fixed).
Run:  python3 test_extras.py
============================================================
"""

import random                                     # random workloads

import pandas as pd                               # small job tables

import run_extras as rx                           # the functions under test
from energy_sim import PowerParams                # the power model
from policies_sim import AEES                     # AEES with the fixed-factor option
from test_baselines import make_cluster, random_jobs, check, CAP   # helpers of the baseline tests


# ---- 1. wasted capacity on a hand-made example ----
rx.TOTAL_GPUS, rx.TOTAL_CORES = 4, 10             # a tiny cluster: 4 GPUs, 10 cores
j = pd.DataFrame([                                # three jobs, times in seconds
    {"job_id": "a", "source": "MIT", "cpu": 1, "gpu": 3, "runtime": 100, "submit_time": 0, "start_time": 0, "finish_time": 100},
    {"job_id": "b", "source": "MIT", "cpu": 1, "gpu": 2, "runtime": 50, "submit_time": 0, "start_time": 100, "finish_time": 150},
    {"job_id": "c", "source": "HPC2N", "cpu": 8, "gpu": 0, "runtime": 50, "submit_time": 0, "start_time": 0, "finish_time": 50},
])                                                # end of the table
g, c, e = rx.wasted(j)                            # the three measures
# b waits 0..100; GPUs: 3 busy, 1 idle -> 25% idle while a GPU job waits
check("wasted: idle GPU share while a GPU job waits", abs(g - 25.0) < 1e-9)
# b needs 2 GPUs but only 1 is idle during its wait -> 0% of its waiting time with enough GPUs
check("wasted: no waiting time with enough idle GPUs", abs(e - 0.0) < 1e-9)
check("wasted: no CPU job waits -> 0% idle cores counted", abs(c - 0.0) < 1e-9)
j.loc[0, "gpu"] = 1                               # now a uses only 1 GPU: 3 idle while b waits
g, c, e = rx.wasted(j)                            # again
check("wasted: b waited although enough GPUs were idle (100%)", abs(e - 100.0) < 1e-9)
check("wasted: 75% of the GPUs idle while b waits", abs(g - 75.0) < 1e-9)
rx.TOTAL_GPUS, rx.TOTAL_CORES = 12, 848           # back to the real cluster

# ---- 2. fixed factor ----
a1 = AEES(CAP, typed=True, energy_first=True, fixed_factor=1.0)   # raw prediction
job = {"source": "HPC2N", "predicted_runtime": 1000.0, "user_estimate": 5000.0}   # a job
check("fixed factor 1.0: plans with the raw prediction", a1.current_estimate(job) == 1000.0)
a2 = AEES(CAP, typed=True, energy_first=True, fixed_factor=1.5)   # fixed 50% margin
check("fixed factor 1.5: plans with 1.5 x prediction", a2.current_estimate(job) == 1500.0)
check("fixed factor: still capped by the user's limit",
      a2.current_estimate(dict(job, user_estimate=1200.0)) == 1200.0)
check("fixed factor: shown in the name", "fixed factor 1.5" in a2.name and "energy-first" in a2.name)

# ---- 3. the rebuilt margin curve equals the factor AEES used ----
from simulator import Simulator                   # the simulator
jobs = random_jobs(300, 11)                       # a random workload
pol = AEES(CAP, typed=True, energy_first=True)    # adaptive AEES
res = Simulator([dict(x) for x in jobs], pol, cluster=make_cluster(), power=PowerParams(), power_save=True).run()
df = res["jobs"].merge(pd.DataFrame([{"job_id": x["id"], "predicted_runtime": x["predicted_runtime"]}
                                     for x in jobs]), on="job_id")   # add the predictions
for src in ("MIT", "HPC2N"):                      # both sources
    t, f = rx.margin_curve(df, src)               # rebuilt curve
    check(f"margin curve ({src}): last value equals AEES's own factor", f and abs(f[-1] - pol.factor(src)) < 1e-12)

print("\nAll extras tests passed.")               # all checks passed