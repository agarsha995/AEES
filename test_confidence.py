# """
# ============================================================
# AEES Simulation
# File: test_confidence.py

# Tests for the confidence-aware runtime estimate of AEES:
#   1. without the new options the estimate is unchanged
#   2. threshold: low confidence -> user limit, high -> T_hat * f
#   3. blend: kappa = 1 -> T_hat * f, kappa = 0 -> user limit,
#      in between a weighted value; never below T_hat * f
#   4. promise-only and reservation-aware EAS (keeps untrusted
#      jobs off the reserved node) behave as intended
#   5. a full simulation runs and the user's files stay unchanged

# Usage:
#     python3 test_confidence.py
# ============================================================
# """

# import copy                                       # independent copies of the job lists
# from policies_sim import AEES                     # the full AEES policy
# from simulator import Simulator                   # the simulator
# from energy_sim import PowerParams                # the power model
# from test_baselines import random_jobs, check, CAP, checksum   # helpers of the earlier tests

# before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py", "cluster_config.py")}   # the user's files now


# def job(kappa, pred=1000.0, user=10000.0):        # a waiting job with a given confidence
#     return {"id": 1, "source": "HPC2N", "predicted_runtime": pred, "user_estimate": user,
#             "prediction_confidence": kappa}


# def learned(policy, f=2.0):                       # give a policy a learned margin factor f
#     policy._factor["HPC2N"] = f                   # as if enough jobs had finished
#     return policy


# # ---- 1. default unchanged ----
# p = learned(AEES(CAP))                            # AEES without the new options
# check("default: estimate = T_hat * f", p.current_estimate(job(0.01)) == 2000.0)

# # ---- 2. threshold ----
# p = learned(AEES(CAP, conf_threshold=0.05))       # threshold 0.05
# check("threshold: confidence 0.01 -> user limit", p.current_estimate(job(0.01)) == 10000.0)
# check("threshold: confidence 0.50 -> T_hat * f", p.current_estimate(job(0.50)) == 2000.0)
# check("threshold: name shows the option", "confidence <" in p.name)

# # ---- 3. blend ----
# p = learned(AEES(CAP, conf_blend=True))           # blended estimate
# check("blend: confidence 1 -> T_hat * f", abs(p.current_estimate(job(1.0)) - 2000.0) < 1e-9)
# check("blend: confidence 0 -> user limit", abs(p.current_estimate(job(0.0)) - 10000.0) < 1e-9)
# check("blend: confidence 0.5 -> halfway", abs(p.current_estimate(job(0.5)) - 6000.0) < 1e-9)
# check("blend: never below T_hat * f when the limit is smaller",
#       p.current_estimate(job(0.5, pred=1000.0, user=1500.0)) == 1500.0)

# # ---- 3b. promise-only ----
# p = learned(AEES(CAP, conf_blend=True, conf_promise_only=True))   # rule only for promises
# j = job(0.0)                                      # an untrusted prediction
# check("promise-only: backfilling check keeps T_hat * f", p.current_estimate(j) == 2000.0)
# check("promise-only: promise uses the user limit", p.current_estimate(j, for_promise=True) == 10000.0)
# p._take(j, type("N", (), {"allocate": lambda self, x: None})(), type("F", (), {"take": lambda self, a, b: None})(), [])
# check("promise-only: running job's promise estimate is the cautious one", p.estimate(j) == 10000.0)
# check("promise-only: running job's own estimate stays T_hat * f", j["aees_estimate"] == 2000.0)

# # ---- 3c. reservation-aware EAS ----
# p = AEES(CAP, res_aware=0.10)                     # untrusted jobs keep off the reserved node
# check("res-aware: name shows the option", "reservation-aware" in p.name)
# check("res-aware: confidence 0.01 avoids the reserved node", p.avoid_node(job(0.01), "R") == "R")
# check("res-aware: confidence 0.50 is placed normally", p.avoid_node(job(0.50), "R") is None)
# check("res-aware: no reservation -> nothing to avoid", p.avoid_node(job(0.01), None) is None)
# check("res-aware: option off -> nothing to avoid", AEES(CAP).avoid_node(job(0.01), "R") is None)

# # ---- 4. full run ----
# jobs = random_jobs(300, 5)                        # a random workload
# for k, j in enumerate(jobs):                      # give every job a confidence
#     j["prediction_confidence"] = (k % 10) / 10    # 0.0, 0.1, ... 0.9
# for opts in ({"conf_threshold": 0.3}, {"conf_blend": True}, {"conf_blend": True, "conf_promise_only": True}):   # variants
#     r = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True, **opts),
#                   power=PowerParams(), power_save=True).run()  # run it
#     check(f"full run with {opts}: all jobs finished", len(r["jobs"]) == len(jobs))
# base = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True),
#                  power=PowerParams(), power_save=True).run()   # normal AEES
# same = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True, res_aware=0.0),
#                  power=PowerParams(), power_save=True).run()   # switch on, but no job is below 0
# check("res-aware: never triggered -> identical start times",
#       list(base["jobs"]["start_time"]) == list(same["jobs"]["start_time"]))
# r = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True, res_aware=0.5),
#               power=PowerParams(), power_save=True).run()      # switch on
# check("res-aware: all jobs finished", len(r["jobs"]) == len(jobs))
# moved = r["jobs"][r["jobs"]["avoided_reserved_node"]]          # jobs kept off the reserved node
# check("res-aware: only low-confidence jobs were moved", bool((moved["prediction_confidence"] < 0.5).all()))
# print(f"      (jobs kept off the reserved node: {len(moved)} of {len(jobs)})")
# after = {f: checksum(f) for f in before}          # the user's files after the runs
# check("original files (policies.py, adaptive_scheduler.py, cluster_config.py) unchanged", before == after)
# print("\nAll confidence tests passed.")           # reached only if every check passed


"""
============================================================
AEES Simulation
File: test_confidence.py

Tests for the confidence-aware runtime estimate of AEES:
  1. without the new options the estimate is unchanged
  2. threshold: low confidence -> user limit, high -> T_hat * f
  3. blend: kappa = 1 -> T_hat * f, kappa = 0 -> user limit,
     in between a weighted value; never below T_hat * f
  4. promise-only and reservation-aware EAS (keeps untrusted
     jobs off the reserved node) behave as intended
  5. a full simulation runs and the user's files stay unchanged

Usage:
    python3 test_confidence.py
============================================================
"""

import copy                                       # independent copies of the job lists
from policies_sim import AEES                     # the full AEES policy
from simulator import Simulator                   # the simulator
from energy_sim import PowerParams                # the power model
from test_baselines import random_jobs, check, CAP, checksum   # helpers of the earlier tests

before = {f: checksum(f) for f in ("policies.py", "adaptive_scheduler.py", "cluster_config.py")}   # the user's files now


def job(kappa, pred=1000.0, user=10000.0):        # a waiting job with a given confidence
    return {"id": 1, "source": "HPC2N", "predicted_runtime": pred, "user_estimate": user,
            "prediction_confidence": kappa}


def learned(policy, f=2.0):                       # give a policy a learned margin factor f
    policy._factor["HPC2N"] = f                   # as if enough jobs had finished
    return policy


# ---- 1. default unchanged ----
p = learned(AEES(CAP))                            # AEES without the new options
check("default: estimate = T_hat * f", p.current_estimate(job(0.01)) == 2000.0)

# ---- 2. threshold ----
p = learned(AEES(CAP, conf_threshold=0.05))       # threshold 0.05
check("threshold: confidence 0.01 -> user limit", p.current_estimate(job(0.01)) == 10000.0)
check("threshold: confidence 0.50 -> T_hat * f", p.current_estimate(job(0.50)) == 2000.0)
check("threshold: name shows the option", "confidence <" in p.name)

# ---- 3. blend ----
p = learned(AEES(CAP, conf_blend=True))           # blended estimate
check("blend: confidence 1 -> T_hat * f", abs(p.current_estimate(job(1.0)) - 2000.0) < 1e-9)
check("blend: confidence 0 -> user limit", abs(p.current_estimate(job(0.0)) - 10000.0) < 1e-9)
check("blend: confidence 0.5 -> halfway", abs(p.current_estimate(job(0.5)) - 6000.0) < 1e-9)
check("blend: never below T_hat * f when the limit is smaller",
      p.current_estimate(job(0.5, pred=1000.0, user=1500.0)) == 1500.0)

# ---- 3b. promise-only ----
p = learned(AEES(CAP, conf_blend=True, conf_promise_only=True))   # rule only for promises
j = job(0.0)                                      # an untrusted prediction
check("promise-only: backfilling check keeps T_hat * f", p.current_estimate(j) == 2000.0)
check("promise-only: promise uses the user limit", p.current_estimate(j, for_promise=True) == 10000.0)
p._take(j, type("N", (), {"allocate": lambda self, x: None})(), type("F", (), {"take": lambda self, a, b: None})(), [])
check("promise-only: running job's promise estimate is the cautious one", p.estimate(j) == 10000.0)
check("promise-only: running job's own estimate stays T_hat * f", j["aees_estimate"] == 2000.0)

# ---- 3c. reservation-aware EAS ----
p = AEES(CAP, res_aware=0.10)                     # untrusted jobs keep off the reserved node
check("res-aware: name shows the option", "reservation-aware" in p.name)
check("res-aware: confidence 0.01 avoids the reserved node", p.avoid_node(job(0.01), "R") == "R")
check("res-aware: confidence 0.50 is placed normally", p.avoid_node(job(0.50), "R") is None)
check("res-aware: no reservation -> nothing to avoid", p.avoid_node(job(0.01), None) is None)
check("res-aware: option off -> nothing to avoid", AEES(CAP).avoid_node(job(0.01), "R") is None)

# ---- 4. full run ----
jobs = random_jobs(300, 5)                        # a random workload
for k, j in enumerate(jobs):                      # give every job a confidence
    j["prediction_confidence"] = (k % 10) / 10    # 0.0, 0.1, ... 0.9
for opts in ({"conf_threshold": 0.3}, {"conf_blend": True}, {"conf_blend": True, "conf_promise_only": True}):   # variants
    r = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True, **opts),
                  power=PowerParams(), power_save=True).run()  # run it
    check(f"full run with {opts}: all jobs finished", len(r["jobs"]) == len(jobs))
base = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True),
                 power=PowerParams(), power_save=True).run()   # normal AEES
same = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True, res_aware=0.0),
                 power=PowerParams(), power_save=True).run()   # switch on, but no job is below 0
check("res-aware: never triggered -> identical start times",
      list(base["jobs"]["start_time"]) == list(same["jobs"]["start_time"]))
r = Simulator(copy.deepcopy(jobs), AEES(CAP, typed=True, energy_first=True, res_aware=0.5),
              power=PowerParams(), power_save=True).run()      # switch on
check("res-aware: all jobs finished", len(r["jobs"]) == len(jobs))
moved = r["jobs"][r["jobs"]["avoided_reserved_node"]]          # jobs kept off the reserved node
check("res-aware: only low-confidence jobs were moved", bool((moved["prediction_confidence"] < 0.5).all()))
print(f"      (jobs kept off the reserved node: {len(moved)} of {len(jobs)})")
after = {f: checksum(f) for f in before}          # the user's files after the runs
check("original files (policies.py, adaptive_scheduler.py, cluster_config.py) unchanged", before == after)
print("\nAll confidence tests passed.")           # reached only if every check passed