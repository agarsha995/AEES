"""
============================================================
AEES Simulation
File: estimate_errors_fixed.py

Purpose:
    Recomputes the runtime-estimate metrics on the SAME jobs
    for every scheduler, from the existing jobs.csv files
    (nothing is simulated again).

    Why: in the earlier runs, EASY's planned estimate was saved
    only for jobs that have a user limit. Jobs without one,
    which EASY plans with the 7-day cap, were left out of
    EASY's numbers, while AEES and the comparison versions
    were measured on all jobs. Here every job is counted for
    every scheduler: a missing estimate is the 7-day cap,
    which is what EASY actually planned with.

Results:
    estimate_errors_fixed.txt  (upload this)

Usage (inside the AEES folder):
    python3 estimate_errors_fixed.py
============================================================
"""

from pathlib import Path                          # folder and file handling

import pandas as pd                               # reads the jobs.csv files

CAP_S = 7 * 86400                                 # the 7-day cap EASY plans with for jobs without a limit

CASES = [("W1, 70%", "results/", 70, "results/ps_aees_energy-first_load70"),   # label, prefix, load,
         ("W1, 90%", "results/", 90, "results/ps_aees_energy-first_load90"),   # existing energy-first run
         ("W2, 70%", "results/w2_", 70, "results/w2_ps_aees_first_load70"),
         ("W2, 90%", "results/w2_", 90, "results/w2_ps_aees_first_load90"),
         ("W3, 70%", "results/w3_", 70, "results/w3_ps_aees_first_load70"),
         ("W3, 90%", "results/w3_", 90, "results/w3_ps_aees_first_load90")]

SCHEDULERS = [("EASY", "ps_easy"), ("AEES energy-first", None), ("UARP-style", "ps_uarp"),   # name, run prefix
              ("ASA-style", "ps_asa"), ("EcoSched-style", "ps_eco"),                         # (None: see CASES)
              ("AEES eco-packing", "ps_aees_eco")]                                          # AEES + eco packing


def stats(run):                                   # median error (h) and share too short (%) of one run
    p = Path(run) / "jobs.csv"                    # the per-job results
    if not p.exists():                            # run not found
        return None, None, None                   # no values
    j = pd.read_csv(p)                            # one line per job
    planned = j["planned_estimate"].fillna(CAP_S) # a missing estimate = the 7-day cap EASY planned with
    err = (planned - j["runtime"]).abs()          # size of the error of every job
    missing = int(j["planned_estimate"].isna().sum())   # how many jobs had no saved estimate
    return err.median() / 3600, 100 * (j["runtime"] > planned).mean(), missing   # median (h), too short (%), count


def main():                                       # builds the table
    labels = [c[0] for c in CASES]                # case names
    table = {}                                    # scheduler -> list of (median, too short, missing)
    for name, prefix in SCHEDULERS:               # every scheduler
        table[name] = [stats(first if prefix is None else f"{pre}{prefix}_load{load}")
                       for _, pre, load, first in CASES]   # one entry per case
    lines = ["Runtime estimates on the same jobs for every scheduler (missing estimate = 7-day cap)", ""]
    lines.append("--- Median error of the planned estimate (h)")   # first block: absolute values
    for name in table:                            # every scheduler
        lines.append(f"  {name:20}" + "".join(f"{m:>10.2f}" if m is not None else f"{'-':>10}"
                                               for m, _, _ in table[name]))
    lines += ["", "--- Change of the median error compared with EASY (%)"]   # second block: changes
    base = [m for m, _, _ in table["EASY"]]       # EASY values
    lines.append(f"  {'EASY (reference)':20}" + "".join(f"{'0.0%':>10}" for _ in base)
                 + "   (the line all others are compared with)")   # EASY shown as the zero line
    for name in table:                            # every scheduler except EASY
        if name == "EASY":
            continue
        ch = [100 * (m - b) / b if m is not None and b else None for (m, _, _), b in zip(table[name], base)]
        valid = [c for c in ch if c is not None]  # the changes that exist
        mean = f"   mean {sum(valid) / len(valid):+.1f}%" if valid else ""   # mean over the cases
        lines.append(f"  {name:20}" + "".join(f"{c:>+9.1f}%" if c is not None else f"{'-':>10}"
                                               for c in ch) + mean)
    lines += ["", "--- Share of jobs that ran longer than planned (%)"]   # third block: too short
    for name in table:                            # every scheduler
        lines.append(f"  {name:20}" + "".join(f"{s:>9.1f}%" if s is not None else f"{'-':>10}"
                                               for _, s, _ in table[name]))
    lines += ["", "--- Jobs whose estimate was missing in jobs.csv (counted with the 7-day cap)"]
    for name in table:                            # every scheduler
        lines.append(f"  {name:20}" + "".join(f"{n:>10}" if n is not None else f"{'-':>10}"
                                               for _, _, n in table[name]))
    lines += ["", "Cases: " + ", ".join(labels)]  # column order
    text = "\n".join(lines) + "\n"                # the complete text
    Path("estimate_errors_fixed.txt").write_text(text)   # save it
    print(text)                                   # and show it
    print("Upload estimate_errors_fixed.txt")     # what to send back


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it