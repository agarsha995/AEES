"""
============================================================
AEES Simulation
File: test_weights.py

Purpose:
    Checks for the weight sensitivity analysis (weights_sim.py,
    simulator.py --weights) before the long runs start:

      1. the weights are read and rescaled correctly
      2. with the ORIGINAL weights, WeightedScheduler gives exactly
         the same AEES score as the user's AdaptiveScheduler, for
         every node and every decision of a short simulation
      3. with the original weights, the short simulation places
         and starts every job exactly as before (both set-ups)
      4. multiplying all weights by the same number changes nothing
         (information)
      5. other weights really reach the node choice (information)

Usage (inside the AEES folder):
    python3 test_weights.py
============================================================
"""

import copy                                       # independent copies of the jobs for every run
from pathlib import Path                          # file handling

from cluster_scaled import scaled_cluster         # the 8-node cluster
from energy_sim import PowerParams                # power model
from policies_sim import AEES, unlimited_cap      # full AEES and the 7-day cap
from run_scaling import WINDOWS, workload_dir     # the workload folders
from simulator import Simulator, load_workload, attach_predictions   # the simulator
from weights_sim import (ORIGINAL, WeightedScheduler, parse_weights,   # the code under test
                         shifted, KEYS)
from adaptive_scheduler import AdaptiveScheduler  # the user's scheduler (reference)

N_JOBS = 400                                      # jobs in the short simulation (enough for many decisions)


class CheckingScheduler(WeightedScheduler):       # compares the new score with the original at every call
    calls = 0                                     # how many scores were compared

    def calculate_aees_score(self, job, node):    # new score, checked against the original
        new = super().calculate_aees_score(job, node)                    # WeightedScheduler
        old = AdaptiveScheduler.calculate_aees_score(self, job, node)    # the user's original code
        assert abs(new["aees_score"] - old["aees_score"]) < 1e-12, (new, old)   # must be identical
        CheckingScheduler.calls += 1              # one more comparison
        return new


def short_jobs():                                 # the first N_JOBS jobs of window 2 at 90% load, with predictions
    wd = workload_dir(8, WINDOWS[1])              # window 2 workload folder
    jobs = load_workload(f"{wd}/workload_load90.csv")   # all jobs
    attach_predictions(jobs, f"{wd}/predictions.csv")   # with predictions
    return jobs[:N_JOBS]                          # the first ones


def simulate(jobs, energy_first, scheduler=None): # one short simulation; returns job_id -> (node, start)
    jobs = copy.deepcopy(jobs)                    # never share job dictionaries between runs
    power = PowerParams()                         # main power values
    policy = AEES(unlimited_estimate=unlimited_cap(jobs, "7d"), typed=True,
                  energy_first=energy_first, power=power)   # the thesis AEES (or without energy-first)
    if scheduler is not None:                     # other scorer:
        policy.placer.scheduler = scheduler       # replace it, as simulator.py --weights does
    res = Simulator(jobs, policy, cluster=scaled_cluster(8), power=power, power_save=True).run()
    j = res["jobs"]                               # one row per job
    return {r.job_id: (r.node_id, round(r.start_time, 6)) for r in j.itertuples()}


def main():
    # 1. reading the weights
    w = parse_weights("0.25,0.18,0.12,0.18,0.12,0.15")   # the thesis weights
    assert abs(sum(w) - 1) < 1e-12                # add up to 1
    assert all(abs(a - b) < 1e-12 for a, b in zip(w, ORIGINAL))   # unchanged
    w2 = parse_weights("2,2,2,2,2,2")             # equal weights, any scale
    assert all(abs(x - 1 / 6) < 1e-12 for x in w2)   # rescaled to 1/6 each
    s = shifted(0, +0.05)                         # ARS + 0.05
    assert abs(sum(s) - 1) < 1e-12 and s[0] > ORIGINAL[0]   # rescaled, ARS larger
    for bad in ("1,2,3", "1,1,1,1,1,-1", "0,0,0,0,0,0"):     # wrong inputs must be refused
        try:
            parse_weights(bad)
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass
    print("1. weights read and rescaled correctly")

    jobs = short_jobs()                           # the short workload
    for ef, label in ((True, "thesis AEES (energy-first)"), (False, "AEES without energy-first")):
        # 2. + 3. original weights: same scores, same schedule
        CheckingScheduler.calls = 0
        ref = simulate(jobs, ef)                  # unchanged scheduler
        new = simulate(jobs, ef, CheckingScheduler(ORIGINAL))   # WeightedScheduler, original weights
        assert CheckingScheduler.calls > 0, "no score was computed"
        assert ref == new, "the original weights changed the schedule"
        print(f"2.+3. {label}: {CheckingScheduler.calls} scores identical, all {len(ref)} jobs placed and "
              "started exactly as before")

        # 4. all weights x 3: the ranking cannot change (only ties within 1e-6 may be judged differently)
        big = simulate(jobs, ef, WeightedScheduler(tuple(3 * x for x in ORIGINAL)))
        same = sum(1 for k in ref if big.get(k) == ref[k])   # jobs with the same node and start
        print(f"4.    {label}: all weights x 3 -> {same} of {len(ref)} jobs unchanged "
              "(runs always rescale to 1, so this only shows that the scale does not matter)")

        # 5. information: does another weighting change any node choice?
        other = simulate(jobs, ef, WeightedScheduler((1, 0, 0, 0, 0, 0)))   # ARS only
        moved = sum(1 for k in ref if k in other and other[k][0] != ref[k][0])   # jobs on another node
        print(f"5.    {label}: with ARS only, {moved} of {len(ref)} jobs go to another node (information)")

    print("\nAll weight tests passed.")


if __name__ == "__main__":                        # only when started directly
    main()