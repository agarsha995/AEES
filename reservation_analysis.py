"""
============================================================
AEES Simulation
File: reservation_analysis.py

Purpose:
    Prof. Li's suggestion (meeting on 11 November 2026): look at
    the equations behind every reserved job and find WHICH TERM
    makes reserved jobs start later than promised.

    A reserved job R is promised a start time t_p on node N_r.
    The promise holds only if every job that occupies N_r at t_p
    has finished by then. For such a job J, the scheduler used

        planned end of J = start_J + estimate_J
        estimate_J       = min( T_hat_J * f , user limit )     (AEES)
        estimate_J       = user limit or 7-day cap             (EASY)

    and the promise breaks when J's actual runtime is longer
    than estimate_J. For every late reserved job this script
    finds the cause and, for the jobs that ran too long, which
    term of the estimate was too small:

      wake-up       N_r was asleep; the 600 s boot delayed R
      margin        T_hat * f was too short (f did not cover J)
      user limit    the estimate was the user limit (no margin
                    yet, or T_hat * f above the limit), and J ran
                    longer than that limit
      other         no job on N_r overran its estimate (e.g. R
                    started on another node, or the plan changed)

    For the jobs that ran too long it also shows WHERE they come
    from: GPU or CPU jobs, backfilled or started in queue order,
    their prediction confidence and predicted length, and by
    how much T_hat had to be multiplied to cover them.

    Reads only the result folders (jobs.csv, reservations.csv);
    nothing is simulated. Needs runs made with the current
    simulator (reservations.csv), e.g. from run_scaling.py.

Results:
    reservation_analysis.txt   (upload this)

Usage (inside the AEES folder):
    python3 reservation_analysis.py                      all scale runs found (8, 16, 32 nodes)
    python3 reservation_analysis.py --nodes 8            only one cluster size
    python3 reservation_analysis.py --runs results/x results/y   any run folders
============================================================
"""

import argparse                                   # reads the command-line options
from pathlib import Path                          # folder and file handling

import numpy as np                                # quantiles and means
import pandas as pd                               # reads the result tables

EPS = 1.0                                         # tolerance in seconds (rounding of times)
CASES = [(w, l) for w in ("w1", "w2", "w3") for l in (70, 90)]   # the six cases
SCHEDS = [("easy", "EASY"), ("aees_first", "AEES energy-first")]  # schedulers analysed by default


_CACHE = {}                                       # run folder -> analysis (each run is read only once)


def analyse(run):                                 # analysis of one run folder; None if files are missing
    key = str(run)                                # cache key
    if key not in _CACHE:                         # not analysed yet
        print(f"  analysing {key}", flush=True)   # progress line
        _CACHE[key] = _analyse(Path(run))         # analyse it once
    return _CACHE[key]                            # the stored result


def _analyse(run):                                # the actual analysis of one run folder
    if not (run / "jobs.csv").exists() or not (run / "reservations.csv").exists():   # files needed
        return None                               # cannot analyse this run
    jobs = pd.read_csv(run / "jobs.csv")          # one row per job
    res = pd.read_csv(run / "reservations.csv")   # one row per reserved job
    if res.empty:                                 # no reservations at all
        return {"reserved": 0, "late": 0, "causes": {}, "over": pd.DataFrame(), "delay_h": {}, "k": [], "too_short": 0.0}
    j = jobs.set_index("job_id")                  # look jobs up by id
    res = res[res["job_id"].isin(j.index)].copy() # reserved jobs that finished (all of them normally)
    res["start"] = res["job_id"].map(j["start_time"])   # actual start of the reserved job
    res["boot"] = res["job_id"].map(j["boot_wait"]).fillna(0)   # part of its wait caused by a wake-up
    res["submit"] = res["job_id"].map(j["submit_time"])   # when the reserved job arrived
    res["delay"] = res["start"] - res["promised_start"]   # how late it started (s)
    jobs["planned_end"] = jobs["start_time"] + jobs["planned_estimate"]   # when the scheduler expected it to end
    nodes = {}                                    # node -> numpy arrays of its jobs (fast masks)
    for n, g in jobs.groupby("node_id"):          # every node
        nodes[n] = {"row": g.index.to_numpy(), "id": g["job_id"].to_numpy(),
                    "start": g["start_time"].to_numpy(float), "fin": g["finish_time"].to_numpy(float),
                    "pend": g["planned_end"].to_numpy(float)}   # its jobs as plain arrays
    causes, delays, over_rows, k_all = {}, {}, [], []   # cause counts, delays, overrunning jobs, jobs per promise
    for jid, node, tp, sub, delay, boot in zip(res["job_id"], res["reserved_node"], res["promised_start"],
                                               res["submit"], res["delay"], res["boot"]):   # every reserved job
        a = nodes.get(node)                       # the jobs of its reserved node
        if a is None:                             # node unknown (should not happen)
            continue                              # skip it
        planned_by_tp = (a["start"] <= tp + EPS) & (a["pend"] <= tp + EPS) & (a["id"] != jid)   # planned to be done by t_p
        k_all.append(int((planned_by_tp & (a["fin"] > sub)).sum()))   # ... and running while R waited
        if delay <= EPS:                          # kept its promise
            continue                              # nothing more to explain
        over = a["row"][planned_by_tp & (a["fin"] > tp + EPS)]   # still running at t_p although planned to end
        if len(over):                             # someone overran its estimate
            terms = []                            # which estimate term was too small, per overrunning job
            for _, o in jobs.loc[over].iterrows():   # every overrunning job (few)
                f = o.get("margin_factor")        # AEES margin factor (NaN for EASY and before learning)
                t_hat = o.get("predicted_runtime")   # prediction
                user = o.get("user_estimate")     # user's limit
                if pd.notna(f) and pd.notna(t_hat) and (pd.isna(user) or t_hat * f < user - EPS):   # T_hat*f was used
                    term = "margin"               # T_hat * f too short
                else:                             # the user limit (or the 7-day cap) was used
                    term = "user limit"           # the limit itself was too short
                terms.append(term)                # remember it
                need = o["runtime"] / max(float(t_hat), 1.0) if pd.notna(t_hat) else np.nan   # factor that would have covered it
                over_rows.append({"term": term, "source": o["source"], "backfilled": bool(o["backfilled"]),
                                  "confidence": o.get("prediction_confidence"), "predicted": t_hat,
                                  "factor_used": f, "factor_needed": need, "node_type": o["node_type"],
                                  "overrun_h": (o["finish_time"] - o["planned_end"]) / 3600})   # one row per overrunning job
            cause = "margin" if "margin" in terms else "user limit"   # a margin case counts first
        elif boot > EPS and delay <= boot + EPS:  # only the wake-up made it late
            cause = "wake-up"                     # node was asleep
        else:                                     # no overrun on the reserved node
            cause = "other"                       # plan changed or started elsewhere
        causes[cause] = causes.get(cause, 0) + 1  # count it
        delays.setdefault(cause, []).append(delay / 3600)   # its delay in hours
    too_short = float((jobs["runtime"] > jobs["planned_estimate"] + EPS).mean())   # share of estimates that were too short
    return {"reserved": len(res), "late": int((res["delay"] > EPS).sum()), "causes": causes, "k": k_all,
            "too_short": too_short, "over": pd.DataFrame(over_rows),
            "delay_h": {c: float(np.mean(v)) for c, v in delays.items()}}


def pct(a, b):                                    # a as share of b in percent
    return 100.0 * a / b if b else 0.0            # 0 if nothing to share


def report(label, results, lines):                # adds the tables for one group of runs
    total = {"reserved": 0, "late": 0}            # sums over the runs
    causes, delays, overs = {}, {}, []            # summed causes, delays and overrunning jobs
    ks, shorts = [], []                           # jobs per promise, too-short shares
    for a in results:                             # every analysed run
        if a is None:                             # missing run
            continue                              # skip it
        total["reserved"] += a["reserved"]        # reserved jobs
        total["late"] += a["late"]                # late reserved jobs
        ks += a.get("k", [])                      # jobs each promise relied on
        if "too_short" in a:                      # share of too-short estimates of this run
            shorts.append(a["too_short"])         # keep it
        for c, k in a["causes"].items():          # every cause
            causes[c] = causes.get(c, 0) + k      # add its count
            delays.setdefault(c, []).append(a["delay_h"].get(c, 0.0))   # mean delay of this run
        if not a["over"].empty:                   # overrunning jobs of this run
            overs.append(a["over"])               # keep them
    lines += [f"--- {label}",
              f"  reserved jobs {total['reserved']:,}, started late {total['late']:,} "
              f"({pct(total['late'], total['reserved']):.1f}%)"]   # overall share
    if ks and shorts:                             # why a small too-short share breaks many promises
        p = float(np.mean(shorts))                # chance that one estimate is too short
        k = float(np.mean(ks))                    # jobs a promise relies on, on average
        lines.append(f"  estimates too short: {100 * p:.1f}% of jobs; a promise relies on {k:.1f} jobs on its node "
                     f"on average -> expected share of broken promises 1-(1-p)^k = {100 * (1 - (1 - p) ** k):.0f}%")
    if not total["late"]:                         # nothing late
        lines.append("")                          # empty line
        return                                    # done
    lines.append("  cause of the late start                  share of late    mean delay (h)")
    for c in ("margin", "user limit", "wake-up", "other"):   # fixed order
        if c in causes:                           # only causes that occurred
            lines.append(f"    {c:36}{pct(causes[c], total['late']):10.1f}%{np.mean(delays[c]):14.2f}")
    if overs:                                     # details of the jobs that ran too long
        o = pd.concat(overs, ignore_index=True)   # all of them
        lines.append(f"  jobs that ran longer than planned on the reserved node: {len(o):,}")
        for name, col in (("source (MIT = GPU job, HPC2N = CPU job)", "source"),
                          ("started by backfilling", "backfilled"), ("node type", "node_type")):
            shares = o[col].value_counts(normalize=True)   # share per value
            lines.append(f"    {name:40}" + ", ".join(f"{k}: {100 * v:.0f}%" for k, v in shares.items()))
        m = o[o["term"] == "margin"]              # the margin cases
        if not m.empty:                           # details of the margin term
            conf = m["confidence"].dropna()       # their prediction confidence
            pred = m["predicted"].dropna()        # their predicted runtime
            ratio = (m["factor_needed"] / m["factor_used"]).replace([np.inf, -np.inf], np.nan).dropna()   # how far f fell short
            lines += [f"    margin cases: confidence median {conf.median():.2f} "
                      f"(share below 0.3: {100 * (conf < 0.3).mean():.0f}%)",
                      f"    margin cases: predicted runtime short (<=600 s) {100 * (pred <= 600).mean():.0f}%, "
                      f"medium {100 * ((pred > 600) & (pred <= 3600)).mean():.0f}%, long {100 * (pred > 3600).mean():.0f}%",
                      f"    margin cases: needed factor / used factor, median {ratio.median():.2f}, "
                      f"90th percentile {ratio.quantile(0.9):.2f}",
                      f"    margin cases: mean overrun {m['overrun_h'].mean():.2f} h"]
    lines.append("")                              # empty line after the group


def main():                                       # finds the runs, analyses them, writes the report
    ap = argparse.ArgumentParser(description="Why do reserved jobs start late?")   # options
    ap.add_argument("--nodes", type=int, nargs="+", default=[8, 16, 32], help="cluster sizes of the scale runs")
    ap.add_argument("--runs", nargs="+", help="analyse these run folders instead")
    args = ap.parse_args()                        # read the options
    lines = ["Late reservations: which term of the estimate is responsible?",
             "A reserved job is late when a job on its reserved node runs longer than planned",
             "(start + estimate), or when the node first has to wake up.", ""]
    if args.runs:                                 # explicit folders
        for r in args.runs:                       # every folder
            report(r, [analyse(r)], lines)        # one group per folder
    else:                                         # the scale runs of run_scaling.py
        for n in args.nodes:                      # every cluster size
            lines.append(f"================ {n} nodes ================")
            for short, label in SCHEDS:           # EASY and AEES
                runs = [f"results/scale_n{n}_{w}_{short}_load{l}" for w, l in CASES]   # its six runs
                found = [r for r in runs if Path(r, "reservations.csv").exists()]   # those that exist
                if not found:                     # none yet
                    lines += [f"--- {label}: no runs found (run run_scaling.py first)", ""]
                    continue                      # next scheduler
                report(f"{label} ({len(found)} of 6 cases)", [analyse(r) for r in found], lines)
                if short == "aees_first":         # AEES: also per load level
                    for l in (70, 90):            # both loads
                        sub = [r for r in found if r.endswith(f"load{l}")]   # runs at this load
                        report(f"  AEES energy-first, {l}% load only", [analyse(r) for r in sub], lines)
    text = "\n".join(lines)                       # the whole report
    Path("reservation_analysis.txt").write_text(text + "\n")   # save it
    print(text)                                   # show it
    print("saved reservation_analysis.txt (upload it)")   # what to send back


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it