"""
============================================================
AEES Simulation
File: compare.py

Purpose:
    Prints one compact comparison table from the metrics.json
    files of several simulation runs (one row per run).

Usage:
    python3 compare.py results/ps_*_load90
    python3 compare.py results/w2_*            (all runs of a window)
============================================================
"""

import json                                       # reads metrics.json
import sys                                        # command-line arguments
from pathlib import Path                          # folder handling


def short_name(m):                                # a short label for a run
    p = m["policy"]                               # full policy name
    if p.startswith("EASY"):
        return "EASY"
    if p.startswith("FCFS"):
        return "FCFS"
    for tag in ("UARP-style", "ASA-style", "EcoSched-style"):   # the comparison policies
        if p.startswith(tag):                     # this run used one of them
            return tag                            # its name is the label
    if p.startswith("AEES-FCFS"):                 # AEES node choice with FCFS order
        return "AEES-FCFS B" if "type preference" in p else "AEES-FCFS A"
    name = "AEES"                                 # full AEES (Option A/B, margin, energy options)
    if "Option B" in p:
        name += "-B"
    elif "Option A" in p:
        name += "-A"
    for tag, label in (("cheapest-first", " cheapest-first"), ("size-aware energy-first", " size-aware"),
                       ("energy-first packing", " energy-first"), ("energy-aware packing", " packing"),
                       ("energy-aware", " energy-aware")):
        if tag in p:
            return name + label
    return name


def main():
    dirs = [Path(d) for d in sys.argv[1:]]        # run folders given on the command line
    rows = []                                     # one row per run
    for d in dirs:                                # in the order given (story order)
        f = d / "metrics.json"                    # its metrics file
        if not f.exists():                        # skip folders without results
            continue
        m = json.loads(f.read_text())             # load the metrics
        e = m.get("energy", {})                   # energy part (may be missing)
        est = m.get("estimates", {})              # reservation part (may be missing)
        rows.append([
            d.name,                               # folder name
            short_name(m),                        # scheduler
            "on" if e.get("power_save") else "off",   # power saving
            f"{m['all']['wait_mean_s'] / 3600:.2f}",        # mean wait, all jobs (h)
            f"{m['gpu_jobs']['wait_mean_s'] / 3600:.1f}",   # mean wait, GPU jobs (h)
            f"{m['makespan_days']:.1f}",          # makespan (days)
            f"{e['total_kwh']:,.0f}" if e else "-",          # total energy (kWh)
            f"{e['sleep_share']:.1%}" if e else "-",         # node time asleep
            f"{est['reserved_started_late_share']:.0%}" if "reserved_started_late_share" in est else "-",
        ])
    if not rows:                                  # none of the folders has results
        print("(no results)")                     # say so instead of crashing
        return
    head = ["run", "scheduler", "power save", "wait all (h)", "wait GPU (h)", "makespan (d)",
            "energy (kWh)", "asleep", "promises late"]
    widths = [max(len(str(r[i])) for r in rows + [head]) for i in range(len(head))]   # column widths
    line = lambda r: "  ".join(str(v).ljust(w) if i < 2 else str(v).rjust(w)
                               for i, (v, w) in enumerate(zip(r, widths)))
    print(line(head))                             # header
    print("-" * len(line(head)))                  # separator
    for r in rows:                                # one line per run
        print(line(r))


if __name__ == "__main__":
    main()