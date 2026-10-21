"""
============================================================
AEES Simulation
File: test_predictors.py

Checks that the simulation predictors give the SAME predictions
as the original predictors when both see the same history:

  V3Sim  vs  MITRuntimePredictor (mit_runtime_predictor.py, unchanged)
  V2Sim  vs  enhanced_prediction / similar_job_median, copied
             verbatim from enhanced_v2_threshold_test.py
             (that script runs its analysis on import, so the two
             functions are reproduced here)

Usage:
    python3 test_predictors.py --mit-csv scheduler_data.csv \
        --hpc2n-pool workloads/hpc2n_pool.csv \
        --workload workloads/workload_load70.csv --sample 300
============================================================
"""

import argparse
import contextlib
import io
import math
import random
from statistics import median

import pandas as pd

from mit_runtime_predictor import MITRuntimePredictor
from predictors_sim import (V2Sim, V3Sim, V2_THRESHOLD_S, load_hpc2n_history,
                            load_mit_history, run_predictor)


# ---------- verbatim from enhanced_v2_threshold_test.py ----------

def similar_job_median(new_job, history):
    similar = []
    for job in history:
        if job["cpu"] == new_job["cpu"]:
            similar.append(job["runtime"])
    if len(similar) == 0:
        similar = [job["runtime"] for job in history]
    return median(similar)


def enhanced_prediction(new_job, history):
    if len(history) == 0:
        return (new_job["requested_time"], [])
    requested = new_job["requested_time"]
    cpu = new_job["cpu"]
    lower = requested * 0.80
    upper = requested * 1.20
    similar = []
    for job in history:
        if job["cpu"] == cpu and lower <= job["requested_time"] <= upper:
            similar.append(job)
    if len(similar) == 0:
        for job in history:
            if job["cpu"] == cpu:
                similar.append(job)
    if len(similar) == 0:
        similar = history
    runtimes = [job["runtime"] for job in similar]
    return (median(runtimes), similar)


def v2_reference(new_job, history, threshold):
    enh, matches = enhanced_prediction(new_job, history)
    spread = (max(j["runtime"] for j in matches) - min(j["runtime"] for j in matches)) if matches else 0
    return enh if spread <= threshold else similar_job_median(new_job, history)

# ---------- verbatim from runtime_predictor.py (the real Enhanced V2) ----------

class EnhancedSimilarJobMedianPredictor:
    TOLERANCE = 0.20
    MAX_RUNTIME_SPREAD = 225000

    def _get_similar_jobs(self, new_job, history):
        requested = new_job["requested_time"]
        lower = requested * (1 - self.TOLERANCE)
        upper = requested * (1 + self.TOLERANCE)
        similar = []
        for job in history:
            if job["cpu"] == new_job["cpu"] and lower <= job["requested_time"] <= upper:
                similar.append(job)
        if len(similar) == 0:
            for job in history:
                if job["cpu"] == new_job["cpu"]:
                    similar.append(job)
        if len(similar) == 0:
            similar = history
        return similar

    def _similar_job_median(self, new_job, history):
        same_cpu = []
        for job in history:
            if job["cpu"] == new_job["cpu"]:
                same_cpu.append(job["runtime"])
        if len(same_cpu) == 0:
            same_cpu = [job["runtime"] for job in history]
        return median(same_cpu)

    def predict(self, new_job, history):
        if len(history) == 0:
            return new_job["requested_time"]
        similar = self._get_similar_jobs(new_job, history)
        runtimes = [job["runtime"] for job in similar]
        if len(runtimes) <= 1:
            runtime_spread = 0
        else:
            runtime_spread = max(runtimes) - min(runtimes)
        if runtime_spread <= self.MAX_RUNTIME_SPREAD:
            return median(runtimes)
        return self._similar_job_median(new_job, history)

    def predict_with_confidence(self, new_job, history):
        prediction = self.predict(new_job, history)
        if len(history) == 0:
            return {"predicted_runtime": prediction, "uncertainty": 0, "confidence": 1.0}
        similar = self._get_similar_jobs(new_job, history)
        runtimes = [job["runtime"] for job in similar]
        if len(runtimes) <= 1:
            uncertainty = 0
        else:
            uncertainty = (max(runtimes) - min(runtimes)) / 2
        confidence = 1 / (1 + (uncertainty / 1000))
        confidence = max(0.0, min(confidence, 1.0))
        return {"predicted_runtime": prediction, "uncertainty": uncertainty, "confidence": confidence}

# ------------------------------------------------------------------


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mit-csv", required=True)
    ap.add_argument("--hpc2n-pool", required=True)
    ap.add_argument("--workload", required=True)
    ap.add_argument("--sample", type=int, default=300)
    args = ap.parse_args()
    random.seed(0)

    w = pd.read_csv(args.workload)
    w["user_estimate"] = w["user_estimate"].astype(object).where(w["user_estimate"].notna(), None)
    queries = w.to_dict("records")

    # ---------------- V3 ----------------
    mh = load_mit_history(args.mit_csv)
    mq = [q for q in queries if q["source"] == "MIT"]
    mq = random.sample(mq, min(args.sample, len(mq)))
    fast = run_predictor(V3Sim(), mh, mq)
    hist_records = mh.to_dict("records")
    bad = 0
    for q in mq:
        hist = [{"id": i, "runtime": h["runtime"], "resource_type": h["resource_type"],
                 "cpu": h["cpu"], "gpu": h["gpu"], "partition": h["partition"]}
                for i, h in enumerate(hist_records) if h["end"] <= q["orig_submit_time"]]
        orig = MITRuntimePredictor([])
        orig.get_historical_jobs = lambda _job, hist=hist: hist
        with contextlib.redirect_stdout(io.StringIO()):
            ref = orig.predict({"id": -1, "resource_type": q["resource_type"], "cpu": q["cpu"],
                                "gpu": q["gpu"], "partition": q["partition"]})
        f = fast[q["job_id"]]
        if ref["predicted_runtime"] is None:
            same = f["prediction_level"] == 0
        else:
            same = all(close(f[k], ref[k]) for k in
                       ("predicted_runtime", "uncertainty", "relative_uncertainty", "confidence")) \
                and f["similar_jobs"] == ref["similar_jobs"] and f["prediction_level"] == ref["prediction_level"]
        bad += not same
    print(f"{'PASS' if bad == 0 else 'FAIL'}  V3Sim = original MITRuntimePredictor "
          f"on {len(mq)} MIT jobs ({bad} differences)")

    # ---------------- V2 ----------------
    hh = load_hpc2n_history(args.hpc2n_pool)
    hq = [q for q in queries if q["source"] == "HPC2N"]
    hq = random.sample(hq, min(args.sample, len(hq)))
    fast = run_predictor(V2Sim(V2_THRESHOLD_S), hh, hq)
    hist_records = hh.to_dict("records")
    bad2 = bad3 = 0
    real_v2 = EnhancedSimilarJobMedianPredictor()
    for q in hq:
        hist = [{"cpu": h["cpu"], "runtime": h["runtime"], "requested_time": h["user_estimate"]}
                for h in hist_records if h["end"] <= q["orig_submit_time"]]
        new = {"cpu": q["cpu"], "requested_time": q["user_estimate"]}
        f = fast[q["job_id"]]
        ref = v2_reference(new, hist, V2_THRESHOLD_S)                 # threshold-analysis script
        bad2 += not close(f["predicted_runtime"], ref)
        real = real_v2.predict_with_confidence(new, hist)            # runtime_predictor.py
        bad3 += not all(close(f[k], real[k]) for k in ("predicted_runtime", "uncertainty", "confidence"))
    print(f"{'PASS' if bad2 == 0 else 'FAIL'}  V2Sim runtime = Enhanced V2 threshold script "
          f"({V2_THRESHOLD_S:,} s) on {len(hq)} HPC2N jobs ({bad2} differences)")
    print(f"{'PASS' if bad3 == 0 else 'FAIL'}  V2Sim runtime, uncertainty and confidence = "
          f"runtime_predictor.py predict_with_confidence on {len(hq)} HPC2N jobs ({bad3} differences)")
    bad2 += bad3

    # ---------------- no leakage ----------------
    # Record, for every prediction, the latest end time in the history it used.
    class Watch(V3Sim):
        def __init__(self):
            super().__init__()
            self.latest_end, self.violations = -math.inf, 0

        def add(self, h):
            self.latest_end = max(self.latest_end, h["end"])
            super().add(h)

        def predict(self, q):
            self.violations += self.latest_end > q["orig_submit_time"]
            return super().predict(q)

    watch = Watch()
    run_predictor(watch, mh, mq)
    ok = watch.violations == 0
    print(f"{'PASS' if ok else 'FAIL'}  every prediction used only jobs finished before submission")

    # ---------------- rare paths ----------------
    p = V3Sim()
    for r in (100.0, 200.0):                                   # only 2 jobs: below 3 matches
        p.add({"resource_type": "CPU+GPU", "cpu": 4, "gpu": 1, "partition": "g", "runtime": r})
    f = p.predict({"resource_type": "CPU+GPU", "cpu": 4, "gpu": 1, "partition": "g",
                   "user_estimate": 900.0})
    rare1 = f["prediction_level"] == 0 and f["predicted_runtime"] == 900.0 and f["confidence"] == 0.0
    f = p.predict({"resource_type": "CPU+GPU", "cpu": 4, "gpu": 1, "partition": "g",
                   "user_estimate": None})
    rare1 &= f["predicted_runtime"] == 150.0                    # median of source history
    print(f"{'PASS' if rare1 else 'FAIL'}  V3 fallback: user estimate, else history median, confidence 0")

    v = V2Sim()
    hist = [{"cpu": 1, "user_estimate": 100.0, "runtime": 10.0},
            {"cpu": 1, "user_estimate": 100.0, "runtime": 30.0},
            {"cpu": 2, "user_estimate": 500.0, "runtime": 50.0}]
    for h in hist:
        v.add(h)
    new = {"cpu": 7, "user_estimate": 100.0}                   # CPU count never seen
    f = v.predict(new)
    ref = v2_reference({"cpu": 7, "requested_time": 100.0},
                       [{"cpu": h["cpu"], "runtime": h["runtime"], "requested_time": h["user_estimate"]}
                        for h in hist], V2_THRESHOLD_S)
    rare2 = f["predicted_runtime"] == ref and f["prediction_level"] == 4
    print(f"{'PASS' if rare2 else 'FAIL'}  V2 unseen CPU count: all-history median, level 4")

    if bad or bad2 or not ok or not rare1 or not rare2:
        raise SystemExit(1)
    print("\nAll predictor tests passed.")


if __name__ == "__main__":
    main()