"""
============================================================
AEES Simulation
File: story_tables.py

Small tables for the storyline demo (demo_storyline.sh).

    python3 story_tables.py estimates                 user estimates vs predictions
    python3 story_tables.py nodes RUN_A RUN_B         per-node sleep time and energy
    python3 story_tables.py final                     AEES energy-first vs EASY, both windows
============================================================
"""

import json                                       # reads metrics.json
import sys                                        # command-line arguments
from pathlib import Path                          # folder handling

import pandas as pd                               # tables


def estimates():                                  # how good are user estimates vs predictions?
    w = pd.read_csv("workloads/workload_load70.csv").set_index("job_id")     # the workload
    p = pd.read_csv("workloads/predictions.csv").set_index("job_id")         # the predictions
    w["pred"] = p["predicted_runtime"]            # predicted runtime per job
    w["est"] = w["user_estimate"].fillna(7 * 86400)   # user estimate (unlimited -> 7 days, as in EASY)
    print(f"{'jobs':10}{'estimate source':18}{'typical error':>15}{'too short':>12}")
    for src, label in (("MIT", "GPU jobs"), ("HPC2N", "CPU jobs")):
        g = w[w["source"] == src]                 # jobs of one source
        for name, col in (("user estimate", "est"), ("prediction", "pred")):
            err = (g[col] - g["runtime"]).abs()   # absolute error per job
            print(f"{label:10}{name:18}{err.median() / 3600:>13.2f} h{(g[col] < g['runtime']).mean():>12.1%}")


def nodes(run_a, run_b):                          # which nodes sleep under two schedulers?
    a = pd.read_csv(Path(run_a) / "nodes.csv").set_index("node_id")
    b = pd.read_csv(Path(run_b) / "nodes.csv").set_index("node_id")
    la, lb = Path(run_a).name, Path(run_b).name   # labels
    t = pd.DataFrame({"type": a["node_type"], "cores": a["total_cpu"], "GPUs": a["total_gpu"],
                      f"asleep {la}": a["asleep_share"].map("{:.0%}".format),
                      f"asleep {lb}": b["asleep_share"].map("{:.0%}".format),
                      f"kWh {la}": a["energy_kwh"].round(0).astype(int),
                      f"kWh {lb}": b["energy_kwh"].round(0).astype(int)})
    print(t.to_string())
    print(f"\ntotal kWh: {la} {a['energy_kwh'].sum():,.0f}   {lb} {b['energy_kwh'].sum():,.0f}")


def load(run):                                    # mean wait (h) and total energy (kWh) of a run
    m = json.loads((Path(run) / "metrics.json").read_text())
    return m["all"]["wait_mean_s"] / 3600, m["energy"]["total_kwh"]


def final():                                      # the final comparison table (all windows that exist)
    cases = [("Window 1, 70%", "results/ps_easy_load70", "results/ps_aees_energy-first_load70"),
             ("Window 1, 90%", "results/ps_easy_load90", "results/ps_aees_energy-first_load90"),
             ("Window 2, 70%", "results/w2_ps_easy_load70", "results/w2_ps_aees_first_load70"),
             ("Window 2, 90%", "results/w2_ps_easy_load90", "results/w2_ps_aees_first_load90"),
             ("Window 3, 70%", "results/w3_ps_easy_load70", "results/w3_ps_aees_first_load70"),
             ("Window 3, 90%", "results/w3_ps_easy_load90", "results/w3_ps_aees_first_load90")]   # 6 cases
    print(f"{'case':16}{'wait EASY':>11}{'wait AEES':>11}{'change':>9}"
          f"{'kWh EASY':>11}{'kWh AEES':>11}{'change':>9}")   # table head
    dw, de = [], []                               # changes of every case (for the mean)
    for label, e, a in cases:                     # every case
        if not (Path(e) / "metrics.json").exists() or not (Path(a) / "metrics.json").exists():
            continue                              # this window was not run: skip it
        we, ee = load(e)                          # EASY: wait (h) and energy (kWh)
        wa, ea = load(a)                          # AEES energy-first: wait (h) and energy (kWh)
        dw.append(wa / we - 1)                    # change in waiting time
        de.append(ea / ee - 1)                    # change in energy
        print(f"{label:16}{we:>9.2f} h{wa:>9.2f} h{(wa / we - 1):>+9.1%}"
              f"{ee:>11,.0f}{ea:>11,.0f}{(ea / ee - 1):>+9.1%}")   # one row
    if dw:                                        # at least one case was shown
        print(f"{'Mean':16}{'':>22}{sum(dw) / len(dw):>+9.1%}{'':>22}{sum(de) / len(de):>+9.1%}")   # mean
    print("\n(negative change = AEES better than EASY)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "estimates":
        estimates()
    elif cmd == "nodes":
        nodes(sys.argv[2], sys.argv[3])
    elif cmd == "final":
        final()
    else:
        print(__doc__)