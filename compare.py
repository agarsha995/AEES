"""
AEES Simulation - compare.py
Prints one compact comparison table from the metrics.json files of several runs.
Usage:  python3 compare.py results/w2_*_load90
"""
import json
import sys
from pathlib import Path


def short_name(m):
    p = m["policy"]
    if p.startswith("EASY"):
        return "EASY"
    if p.startswith("FCFS"):
        return "FCFS"
    name = "AEES"
    if "Option B" in p:
        name += "-B"
    elif "Option A" in p:
        name += "-A"
    for tag, label in (("energy-first packing", " energy-first"), ("energy-aware packing", " packing"),
                       ("energy-aware", " energy-aware")):
        if tag in p:
            return name + label
    return name


def main():
    rows = []
    for d in sorted(Path(x) for x in sys.argv[1:]):
        f = d / "metrics.json"
        if not f.exists():
            continue
        m = json.loads(f.read_text())
        e = m.get("energy", {})
        est = m.get("estimates", {})
        rows.append([
            d.name, short_name(m), "on" if e.get("power_save") else "off",
            f"{m['all']['wait_mean_s'] / 3600:.2f}",
            f"{m['gpu_jobs']['wait_mean_s'] / 3600:.1f}",
            f"{m['makespan_days']:.1f}",
            f"{e['total_kwh']:,.0f}" if e else "-",
            f"{e['sleep_share']:.1%}" if e else "-",
            f"{est['reserved_started_late_share']:.0%}" if "reserved_started_late_share" in est else "-",
        ])
    head = ["run", "scheduler", "power save", "wait all (h)", "wait GPU (h)", "makespan (d)",
            "energy (kWh)", "asleep", "promises late"]
    widths = [max(len(str(r[i])) for r in rows + [head]) for i in range(len(head))]
    line = lambda r: "  ".join(str(v).ljust(w) if i < 2 else str(v).rjust(w)
                               for i, (v, w) in enumerate(zip(r, widths)))
    print(line(head))
    print("-" * len(line(head)))
    for r in rows:
        print(line(r))


if __name__ == "__main__":
    main()
