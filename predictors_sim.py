"""
============================================================
AEES Simulation
File: predictors_sim.py

Purpose:
    Simulation-ready runtime predictors for the AEES evaluation.

    MIT jobs   -> V3Sim : same logic as mit_runtime_predictor.py
                          (Adaptive Similar Job Median, V3)
    HPC2N jobs -> V2Sim : same logic as runtime_predictor.py,
                          EnhancedSimilarJobMedianPredictor
                          .predict_with_confidence
                          (Enhanced V2, threshold 225,000 s)

    Both return the same fields, so AdaptiveScheduler and EAS
    receive identical information for every job:
        predicted_runtime, uncertainty, relative_uncertainty,
        confidence, similar_jobs, prediction_level

    The original predictor files are NOT modified.

Differences from the original files (by design)
-----------------------------------------------
1. History rule (no information leakage):
       history(job) = jobs of the SAME source whose original end
                      time <= the job's original submit time
   i.e. only jobs that had finished when the job was submitted.
   (V3 originally used "started earlier"; V2 a fixed 80/20 split.)
2. Indexed history lookups instead of full scans, so the full
   workload can be predicted in minutes. Predictions are
   identical to the originals for the same history (tested in
   test_predictors.py, up to floating-point rounding).
3. Quiet: nothing is printed per prediction.
4. V2 uncertainty and confidence use the user's own formulas from
   runtime_predictor.py (predict_with_confidence):
       uncertainty = (max - min runtime of the similar-job group) / 2
       confidence  = 1 / (1 + uncertainty / 1000), clipped to [0, 1]
   The similar-job group is the enhanced group (same CPU + requested
   time +/-20%, else same CPU, else all history), as in the original.
   relative_uncertainty = uncertainty / max(prediction, 1) is added
   only so both predictors return the same fields.
5. V3: if no prediction is possible, a documented fallback is used
   (user estimate, else median runtime of the source history),
   with confidence 0 and relative uncertainty 1.
   V2 without any history follows the original: requested time,
   uncertainty 0, confidence 1.

Predictions depend only on the original traces, not on the
scheduler, so every scheduler sees exactly the same predictions.

Usage:
    python3 predictors_sim.py \
        --workload workloads/workload_load70.csv \
        --mit-csv scheduler_data.csv \
        --hpc2n-pool workloads/hpc2n_pool.csv \
        --out workloads/predictions.csv
============================================================
"""


import argparse                                   # reads the command-line options
import time                                       # measures how long the predictions took
from bisect import bisect_left, bisect_right, insort   # fast search/insert in sorted lists
from collections import defaultdict               # dictionary that creates empty entries automatically

import numpy as np                                # fast maths: median, standard deviation
import pandas as pd                               # reads and writes tables (CSV)

V2_THRESHOLD_S = 225_000            # Enhanced V2 threshold adopted in Chapter 3
V3_MIN_MATCHES = 3                                # V3 needs at least 3 similar past jobs per level
LEVEL_FACTOR = {1: 1.00, 2: 0.90, 3: 0.75, 4: 0.60}   # confidence factor per level (from V3)


# ============================================================
# Shared V3 statistics (mit_runtime_predictor.calculate_prediction)
# ============================================================

def prediction_stats(runtimes, level):            # turns similar past runtimes into a prediction
    r = np.asarray(runtimes, dtype=float)         # the runtimes as a number array
    pred = float(np.median(r))                    # prediction = median runtime
    unc = float(r.std(ddof=0)) if len(r) >= 2 else 0.0   # uncertainty = population std (0 if only 1 job)
    rel = unc / max(pred, 1.0)                    # relative uncertainty = uncertainty / prediction
    confidence = (1.0 / (1.0 + rel)) * min(1.0, len(r) / 20.0) * LEVEL_FACTOR.get(level, 0.50)   # V3 formula:
                                                  # (spread factor) x (sample-size factor) x (level factor)
    return {                                      # the prediction fields:
        "predicted_runtime": pred,                # predicted runtime (s)
        "uncertainty": unc,                       # spread of similar jobs (s)
        "relative_uncertainty": rel,              # spread / prediction
        "confidence": confidence,                 # trust in the prediction (0..1)
        "similar_jobs": int(len(r)),              # how many past jobs were used
        "prediction_level": level,                # which matching level produced it
    }                                             # end of the prediction fields


def fallback(user_estimate, history_median):      # used when no prediction is possible
    pred = user_estimate if user_estimate is not None else (    # 1st choice: the user's estimate
        history_median if history_median is not None else 3600.0)   # 2nd: history median; last: 1 hour
    return {                                      # the fallback prediction:
        "predicted_runtime": float(pred),         # the chosen value
        "uncertainty": float(pred),               # uncertainty as large as the prediction itself
        "relative_uncertainty": 1.0,              # = 100% relative uncertainty
        "confidence": 0.0,                        # no trust
        "similar_jobs": 0,                        # no similar jobs
        "prediction_level": 0,                    # level 0 = fallback
    }                                             # end of the fallback


def _range_keys(sorted_keys, lo, hi):             # all keys between lo and hi in a sorted list
    return sorted_keys[bisect_left(sorted_keys, lo):bisect_right(sorted_keys, hi)]   # fast slice


# ============================================================
# V3Sim: MIT Adaptive Similar Job Median (V3)
# ============================================================

class V3Sim:                                      # the V3 predictor, with fast indexes
    """
    Level 1: same resource type, CPU, GPU and partition
    Level 2: same resource type and GPU, similar CPU
    Level 3: same resource type, similar CPU
    Level 4: same resource type
    Similar CPU: equal, or |difference| <= max(1, 0.2 * CPU).
    The first level with >= 3 matches is used.
    """

    def __init__(self):                           # start with an empty history
        self.l1 = defaultdict(list)                         # (rt, cpu, gpu, part) -> runtimes
        self.l2 = defaultdict(lambda: defaultdict(list))    # (rt, gpu) -> cpu -> runtimes
        self.l2_keys = defaultdict(list)                    # sorted CPU values per (rt, gpu)
        self.l3 = defaultdict(lambda: defaultdict(list))    # rt -> cpu -> runtimes
        self.l3_keys = defaultdict(list)                    # sorted CPU values per rt
        self.l4 = defaultdict(list)                         # rt -> runtimes
        self.all = []                                       # every runtime in the history

    def add(self, h):                             # adds one finished job to the history
        rt, cpu, gpu, part, r = h["resource_type"], h["cpu"], h["gpu"], h["partition"], h["runtime"]   # its features
        self.l1[(rt, cpu, gpu, part)].append(r)   # level 1 index: exact match
        d2 = self.l2[(rt, gpu)]                   # level 2 index for this (type, GPUs)
        if cpu not in d2:                         # new CPU value?
            insort(self.l2_keys[(rt, gpu)], cpu)  # add it to the sorted CPU list
        d2[cpu].append(r)                         # store the runtime under its CPU value
        d3 = self.l3[rt]                          # level 3 index for this type
        if cpu not in d3:                         # new CPU value?
            insort(self.l3_keys[rt], cpu)         # add it to the sorted CPU list
        d3[cpu].append(r)                         # store the runtime under its CPU value
        self.l4[rt].append(r)                     # level 4 index: same type only
        self.all.append(r)                        # overall list (used by the fallback)

    @staticmethod
    def _similar(cpu_index, keys, cpu):           # runtimes of jobs with a SIMILAR CPU count
        if cpu <= 0:                              # (original rule: CPU <= 0 only matches itself)
            return list(cpu_index.get(cpu, []))   # only exactly equal CPU counts
        tol = max(1.0, 0.20 * cpu)                # tolerance: 20% of the CPU count, at least 1
        out = []                                  # collected runtimes
        for k in _range_keys(keys, cpu - tol, cpu + tol):   # every CPU value within the tolerance
            out.extend(cpu_index[k])              # add its runtimes
        return out                                # all similar runtimes

    def predict(self, q):                         # predicts the runtime of job q
        rt, cpu, gpu = q["resource_type"], q["cpu"], q["gpu"]   # the job's features
        m = self.l1.get((rt, cpu, gpu, q["partition"]), [])     # level 1: exact matches
        if len(m) >= V3_MIN_MATCHES:              # enough of them?
            return prediction_stats(m, 1)         # predict from level 1
        if (rt, gpu) in self.l2:                  # level 2: same type and GPUs ...
            m = self._similar(self.l2[(rt, gpu)], self.l2_keys[(rt, gpu)], cpu)   # ... similar CPU
            if len(m) >= V3_MIN_MATCHES:          # enough?
                return prediction_stats(m, 2)     # predict from level 2
        if rt in self.l3:                         # level 3: same type ...
            m = self._similar(self.l3[rt], self.l3_keys[rt], cpu)   # ... similar CPU
            if len(m) >= V3_MIN_MATCHES:          # enough?
                return prediction_stats(m, 3)     # predict from level 3
        m = self.l4.get(rt, [])                   # level 4: same type only
        if len(m) >= V3_MIN_MATCHES:              # enough?
            return prediction_stats(m, 4)         # predict from level 4
        return fallback(q.get("user_estimate"), float(np.median(self.all)) if self.all else None)   # none: fallback


# ============================================================
# V2Sim: HPC2N Enhanced V2
# ============================================================

class V2Sim:                                      # the Enhanced V2 predictor, with fast indexes
    """
    Enhanced prediction: median runtime of jobs with the same CPU
        and requested time within +/-20% (fallback: same CPU,
        then all history).
    Similar Job Median: median runtime of jobs with the same CPU
        (fallback: all history).
    If the spread (max - min) of the enhanced matches is <= the
    threshold, the enhanced prediction is used, otherwise the
    Similar Job Median.
    Uncertainty and confidence (runtime_predictor.py,
    predict_with_confidence): from the enhanced group,
        uncertainty = (max - min) / 2
        confidence  = 1 / (1 + uncertainty / 1000)
    prediction_level records which enhanced group was used:
    1 = CPU + requested time, 2 = same CPU, 4 = all history.
    """

    def __init__(self, threshold=V2_THRESHOLD_S): # start with an empty history
        self.threshold = threshold                # spread threshold (225,000 s)
        self.by_cpu_req = defaultdict(lambda: defaultdict(list))   # cpu -> req -> runtimes
        self.req_keys = defaultdict(list)         # sorted requested-time values per CPU count
        self.by_cpu = defaultdict(list)           # cpu -> runtimes
        self.all = []                             # every runtime in the history

    def add(self, h):                             # adds one finished job to the history
        cpu, req, r = h["cpu"], h["user_estimate"], h["runtime"]   # its CPU count, requested time, runtime
        if req is not None:                       # only jobs with a requested time:
            d = self.by_cpu_req[cpu]              # index for this CPU count
            if req not in d:                      # new requested-time value?
                insort(self.req_keys[cpu], req)   # add it to the sorted list
            d[req].append(r)                      # store the runtime under (CPU, requested time)
        self.by_cpu[cpu].append(r)                # store the runtime under its CPU count
        self.all.append(r)                        # and in the overall list

    def predict(self, q):                         # predicts the runtime of job q
        cpu, req = q["cpu"], q.get("user_estimate")   # its CPU count and requested time
        if not self.all:                          # no history at all? (original behaviour:)
            return {"predicted_runtime": float(req) if req is not None else 3600.0,   # requested time
                    "uncertainty": 0.0, "relative_uncertainty": 0.0,                   # uncertainty 0
                    "confidence": 1.0, "similar_jobs": 0, "prediction_level": 0,       # confidence 1
                    "v2_method": "no-history", "v2_spread": 0.0}

        # ---- enhanced prediction ----
        enh, enh_level = [], None                 # matching runtimes and their level
        if req is not None and cpu in self.by_cpu_req:   # jobs with the same CPU count exist:
            d = self.by_cpu_req[cpu]              # their (requested time -> runtimes) index
            for k in _range_keys(self.req_keys[cpu], req * 0.80, req * 1.20):   # requested time within +/-20%
                enh.extend(d[k])                  # collect their runtimes
            enh_level = 1                         # level 1 = same CPU + similar requested time
        if not enh:                               # none found?
            enh, enh_level = (self.by_cpu[cpu], 2) if cpu in self.by_cpu else (self.all, 4)   # same CPU, else all
        enh_arr = np.asarray(enh, dtype=float)    # matching runtimes as a number array
        spread = float(enh_arr.max() - enh_arr.min())   # spread = longest - shortest

        # ---- V2 decision ----
        if spread <= self.threshold:              # spread small enough?
            pred = float(np.median(enh_arr))      # use the enhanced prediction
            method = "enhanced"                   # remember which method was used
        else:                                     # spread too large:
            sim = self.by_cpu[cpu] if cpu in self.by_cpu else self.all   # same CPU, else all history
            pred = float(np.median(np.asarray(sim, dtype=float)))       # use the Similar Job Median
            method = "similar"                    # remember which method was used

        # ---- uncertainty and confidence (runtime_predictor.py) ----
        unc = spread / 2.0 if len(enh_arr) > 1 else 0.0   # half the spread of the enhanced group
        conf = max(0.0, min(1.0 / (1.0 + unc / 1000.0), 1.0))   # 1 / (1 + uncertainty / 1000), in [0, 1]
        out = {                                   # the prediction fields:
            "predicted_runtime": pred,            # predicted runtime (s)
            "uncertainty": unc,                   # uncertainty (s)
            "relative_uncertainty": unc / max(pred, 1.0),   # uncertainty / prediction (same field as V3)
            "confidence": conf,                   # trust in the prediction (0..1)
            "similar_jobs": int(len(enh_arr)),    # size of the enhanced group
            "prediction_level": enh_level,        # which enhanced group was used (1, 2 or 4)
            "v2_method": method,                  # enhanced or similar
        }                                         # end of the prediction fields
        out["v2_spread"] = spread                 # also store the spread
        return out                                # the prediction


# ============================================================
# History loading
# ============================================================

def parse_gpu(gres):                              # number of GPUs from the gres_req text
    if pd.isna(gres):                             # empty field?
        return 0                                  # no GPUs
    v = str(gres).lower().strip()                 # clean up the text
    if "gpu" not in v:                            # no GPU mentioned?
        return 0                                  # no GPUs
    try:                                          # the number is after the last ":"
        return int(v.split(":")[-1])              # e.g. "gpu:volta:2" -> 2
    except ValueError:                            # not a number?
        return 0                                  # treat as no GPUs


def load_mit_history(path):                       # the MIT history the V3 predictor learns from
    """All MIT records with a valid runtime, as MITSupercloudReader builds them."""
    d = pd.read_csv(path)                         # load scheduler_data.csv
    start, end = d["time_start"], d["time_end"]   # start and end times
    ok = (start >= 0) & (end >= 0) & (end >= start) & ((end - start) > 0)   # same validity rule as the reader
    d = d[ok].copy()                              # keep valid records only
    cpu = pd.to_numeric(d["cpus_req"], errors="coerce").fillna(0).astype(int)   # cores (invalid -> 0)
    gpu = d["gres_req"].apply(parse_gpu)          # GPUs
    rt = np.where((cpu > 0) & (gpu > 0), "CPU+GPU", np.where(gpu > 0, "GPU", "CPU"))   # resource type, as the reader
    return pd.DataFrame({                         # the history table:
        "end": d["time_end"].astype(float),       # original end time (decides when it enters the history)
        "runtime": (d["time_end"] - d["time_start"]).astype(float),   # runtime (s)
        "cpu": cpu, "gpu": gpu, "resource_type": rt,                  # features used for matching
        "partition": d["partition"].astype(str),  # partition (level 1 matching)
        "user_estimate": None,                    # not used by V3
    })                                            # end of the history table


def load_hpc2n_history(pool_path):                # the HPC2N history the V2 predictor learns from
    p = pd.read_csv(pool_path)                    # load hpc2n_pool.csv (from workload_builder.py)
    est = p["user_estimate"].astype(object).where(p["user_estimate"].notna(), None)   # empty -> None
    return pd.DataFrame({                         # the history table:
        "end": p["orig_end_time"].astype(float),  # original end time
        "runtime": p["runtime"].astype(float),    # runtime (s)
        "cpu": p["cpu"].astype(int), "gpu": 0, "resource_type": "CPU",   # features
        "partition": p["partition"].astype(str),  # queue (not used by V2)
        "user_estimate": est,                     # requested time (used by V2)
    })                                            # end of the history table


# ============================================================
# Prediction run
# ============================================================

def run_predictor(predictor, history, queries):   # predicts every query job, without looking ahead
    """
    queries: list of dicts with job_id, orig_submit_time and features.
    History jobs are added in end-time order until their end time
    passes the query's submit time.
    """
    hist = history.sort_values("end").to_dict("records")   # history jobs, earliest end first
    queries = sorted(queries, key=lambda q: q["orig_submit_time"])   # jobs to predict, earliest submit first
    out, i = {}, 0                                # predictions; position in the history
    for q in queries:                             # for every job to predict:
        while i < len(hist) and hist[i]["end"] <= q["orig_submit_time"]:   # all jobs finished by its submit
            predictor.add(hist[i])                # enter the history
            i += 1                                # move on
        out[q["job_id"]] = predictor.predict(q)   # predict from what is known at that moment
    return out                                    # job id -> prediction


def predict_workload(workload_path, mit_csv, hpc2n_pool, threshold=V2_THRESHOLD_S):   # predictions for all jobs
    w = pd.read_csv(workload_path)                # load the workload
    if w["job_id"].duplicated().any():            # predictions are stored per job id, so ids must be unique
        raise SystemExit(f"{int(w['job_id'].duplicated().sum())} repeated job ids in {workload_path}; "
                         "rebuild the workload with the current workload_builder.py")   # stop with a hint
    est = w["user_estimate"].astype(object).where(w["user_estimate"].notna(), None)   # empty -> None
    w["user_estimate"] = est                      # store the cleaned estimates
    queries = w.to_dict("records")                # one dictionary per job
    mit_q = [q for q in queries if q["source"] == "MIT"]      # GPU jobs (MIT)
    hpc_q = [q for q in queries if q["source"] == "HPC2N"]    # CPU jobs (HPC2N)

    preds = {}                                    # all predictions
    if mit_q:                                     # MIT jobs -> V3, learning from MIT history
        preds.update(run_predictor(V3Sim(), load_mit_history(mit_csv), mit_q))
    if hpc_q:                                     # HPC2N jobs -> V2, learning from HPC2N history
        preds.update(run_predictor(V2Sim(threshold), load_hpc2n_history(hpc2n_pool), hpc_q))

    rows = []                                     # one output row per job
    for q in queries:                             # for every job:
        p = preds[q["job_id"]]                    # its prediction
        rows.append({                             # the output row:
            "job_id": q["job_id"],                # job id
            "source": q["source"],                # MIT or HPC2N
            "predictor": "V3" if q["source"] == "MIT" else "V2",   # which predictor
            "actual_runtime": q["runtime"],       # true runtime (for the accuracy check only)
            **p,                                  # all prediction fields
        })                                        # end of the row
    return pd.DataFrame(rows)                     # table of predictions


def accuracy_summary(p):                          # how good the predictions are (text table)
    lines = ["Prediction accuracy on the workload (actual vs predicted runtime)", "=" * 64,   # title
             f"{'':12}{'jobs':>8}{'MAE (h)':>10}{'MedAE (h)':>11}{'under-pred':>12}"         # column
             f"{'fallback':>10}{'mean conf':>11}"]                                          # titles
    for name, part in [("all", p)] + list(p.groupby("source")):   # all jobs, then per source:
        err = (part["predicted_runtime"] - part["actual_runtime"]).abs()   # absolute error per job
        lines.append(                             # one line:
            f"{name:12}{len(part):>8,}{err.mean() / 3600:>10.2f}{err.median() / 3600:>11.2f}"   # MAE, MedAE (h)
            f"{(part['predicted_runtime'] < part['actual_runtime']).mean():>12.1%}"            # share predicted too low
            f"{(part['prediction_level'] == 0).mean():>10.1%}{part['confidence'].mean():>11.3f}")   # fallback, confidence
    lines += ["", "Prediction level counts:"]     # section title
    for name, part in p.groupby("source"):        # per source:
        lines.append(f"  {name:8}{part['prediction_level'].value_counts().sort_index().to_dict()}")   # jobs per level
    if "v2_method" in p:                          # V2 jobs present?
        lines.append(f"  V2 method: {p['v2_method'].value_counts().to_dict()}")   # enhanced vs similar
    return "\n".join(lines)                       # the whole text


def main():                                       # runs when the file is started from the terminal
    ap = argparse.ArgumentParser(description="Precompute runtime predictions for a workload.")   # option parser
    ap.add_argument("--workload", required=True)  # workload CSV
    ap.add_argument("--mit-csv", default="scheduler_data.csv")          # MIT data (history for V3)
    ap.add_argument("--hpc2n-pool", default="workloads/hpc2n_pool.csv") # HPC2N history for V2
    ap.add_argument("--threshold", type=float, default=V2_THRESHOLD_S)  # V2 threshold (225,000 s)
    ap.add_argument("--out", default="workloads/predictions.csv")       # output file
    args = ap.parse_args()                        # read the options

    t0 = time.time()                              # start the stopwatch
    p = predict_workload(args.workload, args.mit_csv, args.hpc2n_pool, args.threshold)   # predict every job
    p.to_csv(args.out, index=False)               # save the predictions
    text = accuracy_summary(p)                    # accuracy table
    with open(args.out.replace(".csv", "_summary.txt"), "w") as f:   # save it next to the predictions
        f.write(text + "\n")
    print(text)                                   # show it on screen
    print(f"\n{len(p):,} predictions in {time.time() - t0:.1f} s, written to {args.out}")   # summary line


if __name__ == "__main__":                        # only when started directly (not when imported):
    main()                                        # run main()