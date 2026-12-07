# # """
# # ============================================================
# # AEES Simulation
# # File: run_confidence.py

# # Purpose:
# #     The extra experiment asked for by Prof. Li, built on the
# #     result of reservation_analysis.py:

# #       - 99.5% of the late reservations of AEES come from ONE
# #         term of the estimate  min(T_hat * f, user limit):
# #         T_hat * f was too short;
# #       - the jobs that ran too long had a prediction confidence
# #         of about 0.01, i.e. AEES already KNEW that these
# #         predictions were unreliable, but the estimate ignores
# #         the confidence.

# #     The fix tested here lets the confidence kappa decide how far
# #     AEES trusts T_hat * f (policies_sim.py, AEES.current_estimate):

# #       threshold version  kappa < k_min  ->  estimate = user limit
# #                          otherwise      ->  estimate = min(T_hat * f, user limit)
# #       blended version    estimate = limit - kappa * (limit - T_hat * f)
# #                          (kappa = 1: T_hat * f, kappa = 0: user limit)
# #       promise-only       the rule above only for promised start times
# #       reservation-aware  estimate unchanged; jobs with kappa < k_min keep
# #                          off the node the head job's reservation is on,
# #                          if another suitable node is free (node choice)

# #     The six-policy score is not changed; only the runtime
# #     estimate used for planning. Every variant runs in the six
# #     cases (3 windows x 70/90% load), with power saving, and is
# #     compared with EASY and the current AEES (energy-first).

# #     Needs the runs of run_scaling.py (EASY and AEES of the same
# #     cluster size). Existing runs are reused.

# # Results:
# #     confidence_results.txt   readable tables (upload this)
# #     confidence.png           line graphs: case on the x axis

# # Usage (inside the AEES folder):
# #     nohup python3 run_confidence.py --parallel 3 > run_confidence.log 2>&1 &
# #     python3 run_confidence.py --nodes 8 16 32 --parallel 3   (also the larger clusters)
# # ============================================================
# # """

# # import argparse                                   # reads the command-line options
# # import json                                       # reads metrics.json
# # import subprocess                                 # runs the simulator
# # import sys                                        # the Python interpreter that runs this file
# # from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
# # from pathlib import Path                          # folder and file handling

# # import pandas as pd                               # reads jobs.csv

# # from run_scaling import WINDOWS, LOADS, workload_dir, result_dir   # the same cases and folders as the scaling runs
# # from run_extras import wasted                     # idle capacity while jobs wait

# # PY = sys.executable                               # the same Python for every step
# # CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)

# # # Variants: short name, extra simulator options, label
# # VARIANTS = [("conf_t02", ["--conf-threshold", "0.02"], "AEES, limit if conf < 0.02"),
# #             ("conf_t05", ["--conf-threshold", "0.05"], "AEES, limit if conf < 0.05"),
# #             ("conf_t10", ["--conf-threshold", "0.10"], "AEES, limit if conf < 0.10"),
# #             ("conf_blend", ["--conf-blend"], "AEES, confidence-weighted"),
# #             ("conf_p10", ["--conf-threshold", "0.10", "--conf-promise-only"], "AEES, promises: conf < 0.10"),
# #             ("conf_pblend", ["--conf-blend", "--conf-promise-only"], "AEES, promises: conf-weighted"),
# #             ("res_10", ["--res-aware", "0.10"], "AEES, reservation-aware 0.10"),
# #             ("res_30", ["--res-aware", "0.30"], "AEES, reservation-aware 0.30")]
# # AEES_OPTS = ["--policy", "aees-typed", "--energy-first"]   # the AEES configuration of the thesis


# # def say(text):                                    # prints a progress line immediately
# #     print(text, flush=True)                       # flush: appears at once, also in a log file


# # def run_sim(job):                                 # one simulation; skipped if it already exists
# #     out, args = job                               # result folder and simulator options
# #     if (Path(out) / "metrics.json").exists():     # finished earlier?
# #         return f"  (exists) {out}"                # then reuse it
# #     r = subprocess.run([PY, "simulator.py", *args, "--out", out], capture_output=True, text=True)   # run it
# #     return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


# # def metrics(run):                                 # the numbers of one run (None if missing)
# #     p = Path(run)                                 # the folder
# #     if not (p / "metrics.json").exists():         # not finished
# #         return None                               # missing
# #     m = json.loads((p / "metrics.json").read_text())   # all metrics
# #     j = pd.read_csv(p / "jobs.csv")               # one row per job
# #     idle_gpu = wasted(j)[0]                       # idle GPUs while GPU jobs wait (%)
# #     return {"wait": m["all"]["wait_mean_s"] / 3600,                       # mean waiting time (h)
# #             "bsld": m["all"]["bounded_slowdown_mean"],                    # mean bounded slowdown
# #             "energy": m["energy"]["total_kwh"],                           # total energy (kWh)
# #             "late": 100 * m["estimates"].get("reserved_started_late_share", 0.0),   # late reservations (%)
# #             "lateness": m["estimates"].get("reserved_mean_delay_h", 0.0), # mean lateness of late ones (h)
# #             "short": 100 * float((j["runtime"] > j["planned_estimate"] + 1.0).mean()),   # too-short estimates (%)
# #             "idle_gpu": idle_gpu,                 # idle GPUs while GPU jobs wait (%)
# #             "moved": 100 * float(j["avoided_reserved_node"].mean()) if "avoided_reserved_node" in j else 0.0}   # kept off the reserved node (%)


# # def change(x, b):                                 # change compared with EASY in percent
# #     return None if x is None or b in (None, 0) else 100 * (x - b) / b


# # def cell(x, sign=True):                           # one table cell
# #     if x is None:                                 # missing
# #         return f"{'-':>9}"
# #     return f"{x:+8.1f}%" if sign else f"{x:8.1f}%"


# # def main():                                       # run, read, report
# #     ap = argparse.ArgumentParser(description="Confidence-aware runtime estimate for AEES")
# #     ap.add_argument("--nodes", type=int, nargs="+", default=[8], help="cluster sizes (default 8)")
# #     ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time")
# #     args = ap.parse_args()                        # read the options

# #     jobs = []                                     # the simulations to run
# #     for n in args.nodes:                          # every cluster size
# #         for win in WINDOWS:                       # every window
# #             wd = workload_dir(n, win)             # its workload folder
# #             if not Path(wd, "predictions.csv").exists():   # built by run_scaling.py
# #                 say(f"  {wd} missing: run run_scaling.py first")
# #                 continue
# #             for load_ in LOADS:                   # both loads
# #                 for short, opts, _ in VARIANTS:   # every variant
# #                     jobs.append((result_dir(n, win, short, load_),
# #                                  ["--workload", f"{wd}/workload_load{load_}.csv",
# #                                   "--predictions", f"{wd}/predictions.csv",
# #                                   *AEES_OPTS, *opts, *CAP, "--power-save", "--nodes", str(n)]))
# #     say(f"=== {len(jobs)} runs needed (existing ones are reused)")
# #     with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
# #         for message in pool.map(run_sim, jobs):   # results in order
# #             say(message)

# #     cases = [(w, l) for w in WINDOWS for l in LOADS]   # the six cases
# #     labels = [f"{w[0]}, {l}%" for w, l in cases] # their names
# #     rows = [("easy", "EASY"), ("aees_first", "AEES (current)")] + [(s, lab) for s, _, lab in VARIANTS]
# #     lines = ["Confidence-aware estimate: AEES variants compared with EASY and the current AEES",
# #              "(energy-first, power saving on). wait/slowdown/energy: change vs EASY; other rows: values.", ""]
# #     curves = {}                                   # (nodes, metric, label) -> values per case
# #     for n in args.nodes:                          # every cluster size
# #         lines.append(f"================ {n} nodes ================")
# #         data = {s: [metrics(result_dir(n, w, s, l)) for w, l in cases] for s, _ in rows}   # all runs
# #         for key, title, rel in (("wait", "Mean waiting time (change vs EASY)", True),
# #                                 ("bsld", "Mean bounded slowdown (change vs EASY)", True),
# #                                 ("energy", "Total energy (change vs EASY)", True),
# #                                 ("late", "Reserved jobs started late (%)", False),
# #                                 ("lateness", "Mean lateness of late reserved jobs (h)", False),
# #                                 ("short", "Estimates too short (%)", False),
# #                                 ("idle_gpu", "Idle GPUs while GPU jobs wait (%)", False),
# #                                 ("moved", "Jobs kept off the reserved node (%)", False)):
# #             lines += ["", f"--- {title}", f"  {'':30}" + "".join(f"{c:>10}" for c in labels) + "      mean"]
# #             for s, lab in rows:                   # every scheduler
# #                 if rel and s == "easy":           # EASY is the reference of the changes
# #                     continue
# #                 vals = []                         # the values of this row
# #                 for i, m in enumerate(data[s]):   # every case
# #                     x = None if m is None else m[key]   # its value
# #                     if rel:                       # change compared with EASY
# #                         b = data["easy"][i]       # EASY in the same case
# #                         x = change(x, None if b is None else b[key])
# #                     vals.append(x)
# #                 ok = [v for v in vals if v is not None]   # existing values
# #                 mean = sum(ok) / len(ok) if ok else None  # mean over the cases
# #                 if key == "lateness":             # hours, not percent
# #                     lines.append(f"  {lab:30}" + "".join(f"{v:10.2f}" if v is not None else f"{'-':>10}" for v in vals)
# #                                  + (f"{mean:10.2f}" if mean is not None else ""))
# #                 else:
# #                     lines.append(f"  {lab:30}" + "".join(cell(v, rel) for v in vals) + "  " + cell(mean, rel))
# #                 curves[(n, key, lab)] = vals      # for the figure
# #         lines.append("")
# #     text = "\n".join(lines)                       # the report
# #     Path("confidence_results.txt").write_text(text + "\n")   # save it
# #     say(text)                                     # show it

# #     try:                                          # figure (optional)
# #         import matplotlib                         # plotting library
# #         matplotlib.use("Agg")                     # draw to a file
# #         import matplotlib.pyplot as plt           # plotting functions
# #     except ImportError:                           # no matplotlib
# #         return
# #     n = args.nodes[0]                             # the figure shows the first cluster size
# #     panels = [("late", "Reserved jobs started late (%)"), ("wait", "Waiting time: change vs EASY (%)"),
# #               ("energy", "Total energy: change vs EASY (%)")]
# #     colors = {"EASY": "#6b7280", "AEES (current)": "#2a78d6", "AEES, limit if conf < 0.02": "#1baf7a",
# #               "AEES, limit if conf < 0.05": "#eb6834", "AEES, limit if conf < 0.10": "#9b59b6",
# #               "AEES, confidence-weighted": "#c0392b", "AEES, promises: conf < 0.10": "#16a085",
# #               "AEES, promises: conf-weighted": "#2c3e50", "AEES, reservation-aware 0.10": "#d4a017",
# #               "AEES, reservation-aware 0.30": "#8e44ad"}
# #     fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))   # three panels
# #     x = list(range(len(labels)))                  # x positions
# #     for ax, (key, title) in zip(axes, panels):    # every panel
# #         if key != "late":                         # change panels: EASY is the zero line
# #             ax.axhline(0, color="#9ca3af", linewidth=1)
# #         for _, lab in rows:                       # every scheduler
# #             ys = curves.get((n, key, lab))        # its values
# #             if ys:                                # draw if present
# #                 ax.plot(x, [v if v is not None else float("nan") for v in ys], marker="o", linewidth=2,
# #                         color=colors.get(lab, "#000000"), label=lab,
# #                         linestyle="--" if lab in ("EASY", "AEES (current)") else "-")
# #         ax.set_title(title, fontsize=10, loc="left")
# #         ax.set_xticks(x)
# #         ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)
# #         ax.set_xlabel("Case (window, load)", fontsize=9)
# #         ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
# #         for side in ("top", "right"):
# #             ax.spines[side].set_visible(False)
# #     axes[0].legend(fontsize=8, frameon=False)     # one legend
# #     fig.suptitle(f"Confidence-aware estimate for AEES ({n} nodes, power saving on)", fontsize=11, x=0.01, ha="left")
# #     fig.tight_layout(rect=(0, 0, 1, 0.93))
# #     fig.savefig("confidence.png", dpi=180)
# #     say("saved confidence_results.txt and confidence.png (upload them)")


# # if __name__ == "__main__":                        # only when started directly
# #     main()                                        # run it

# """
# ============================================================
# AEES Simulation
# File: run_confidence.py

# Purpose:
#     The extra experiment asked for by Prof. Li, built on the
#     result of reservation_analysis.py:

#       - 99.5% of the late reservations of AEES come from ONE
#         term of the estimate  min(T_hat * f, user limit):
#         T_hat * f was too short;
#       - the jobs that ran too long had a prediction confidence
#         of about 0.01, i.e. AEES already KNEW that these
#         predictions were unreliable, but the estimate ignores
#         the confidence.

#     The fix tested here lets the confidence kappa decide how far
#     AEES trusts T_hat * f (policies_sim.py, AEES.current_estimate):

#       threshold version  kappa < k_min  ->  estimate = user limit
#                          otherwise      ->  estimate = min(T_hat * f, user limit)
#       blended version    estimate = limit - kappa * (limit - T_hat * f)
#                          (kappa = 1: T_hat * f, kappa = 0: user limit)
#       promise-only       the rule above only for promised start times
#       reservation-aware  estimate unchanged; jobs with kappa < k_min keep
#                          off the node the head job's reservation is on,
#                          if another suitable node is free (node choice)

#     The six-policy score is not changed; only the runtime
#     estimate used for planning. Every variant runs in the six
#     cases (3 windows x 70/90% load), with power saving, and is
#     compared with EASY and the current AEES (energy-first).

#     Needs the runs of run_scaling.py (EASY and AEES of the same
#     cluster size). Existing runs are reused.

# Results:
#     confidence_results.txt   readable tables (upload this)
#     confidence.png           line graphs: case on the x axis

# Usage (inside the AEES folder):
#     nohup python3 run_confidence.py --parallel 3 > run_confidence.log 2>&1 &
#     python3 run_confidence.py --nodes 8 16 32 --parallel 3   (also the larger clusters)
# ============================================================
# """

# import argparse                                   # reads the command-line options
# import json                                       # reads metrics.json
# import subprocess                                 # runs the simulator
# import sys                                        # the Python interpreter that runs this file
# from concurrent.futures import ThreadPoolExecutor # several simulations at the same time
# from pathlib import Path                          # folder and file handling

# import pandas as pd                               # reads jobs.csv

# from run_scaling import WINDOWS, LOADS, workload_dir, result_dir   # the same cases and folders as the scaling runs
# from run_extras import wasted                     # idle capacity while jobs wait

# PY = sys.executable                               # the same Python for every step
# CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)

# # Variants: short name, extra simulator options, label
# VARIANTS = [("conf_t02", ["--conf-threshold", "0.02"], "AEES, limit if conf < 0.02"),
#             ("conf_t05", ["--conf-threshold", "0.05"], "AEES, limit if conf < 0.05"),
#             ("conf_t10", ["--conf-threshold", "0.10"], "AEES, limit if conf < 0.10"),
#             ("conf_blend", ["--conf-blend"], "AEES, confidence-weighted"),
#             ("conf_p10", ["--conf-threshold", "0.10", "--conf-promise-only"], "AEES, promises: conf < 0.10"),
#             ("conf_pblend", ["--conf-blend", "--conf-promise-only"], "AEES, promises: conf-weighted"),
#             ("res_10", ["--res-aware", "0.10"], "AEES, reservation-aware 0.10"),
#             ("res_30", ["--res-aware", "0.30"], "AEES, reservation-aware 0.30")]
# AEES_OPTS = ["--policy", "aees-typed", "--energy-first"]   # the AEES configuration of the thesis


# def say(text):                                    # prints a progress line immediately
#     print(text, flush=True)                       # flush: appears at once, also in a log file


# def run_sim(job):                                 # one simulation; skipped if it already exists
#     out, args = job                               # result folder and simulator options
#     if (Path(out) / "metrics.json").exists():     # finished earlier?
#         return f"  (exists) {out}"                # then reuse it
#     r = subprocess.run([PY, "simulator.py", *args, "--out", out], capture_output=True, text=True)   # run it
#     return f"  done {out}" if r.returncode == 0 else f"  FAILED {out}\n{r.stderr[-500:]}"   # report


# def metrics(run):                                 # the numbers of one run (None if missing)
#     p = Path(run)                                 # the folder
#     if not (p / "metrics.json").exists():         # not finished
#         return None                               # missing
#     m = json.loads((p / "metrics.json").read_text())   # all metrics
#     j = pd.read_csv(p / "jobs.csv")               # one row per job
#     idle_gpu = wasted(j)[0]                       # idle GPUs while GPU jobs wait (%)
#     return {"wait": m["all"]["wait_mean_s"] / 3600,                       # mean waiting time (h)
#             "bsld": m["all"]["bounded_slowdown_mean"],                    # mean bounded slowdown
#             "energy": m["energy"]["total_kwh"],                           # total energy (kWh)
#             "late": 100 * m["estimates"].get("reserved_started_late_share", 0.0),   # late reservations (%)
#             "lateness": m["estimates"].get("reserved_mean_delay_h", 0.0), # mean lateness of late ones (h)
#             "short": 100 * float((j["runtime"] > j["planned_estimate"] + 1.0).mean()),   # too-short estimates (%)
#             "idle_gpu": idle_gpu,                 # idle GPUs while GPU jobs wait (%)
#             "moved": 100 * float(j["avoided_reserved_node"].mean()) if "avoided_reserved_node" in j else 0.0}   # kept off the reserved node (%)


# def change(x, b):                                 # change compared with EASY in percent
#     return None if x is None or b in (None, 0) else 100 * (x - b) / b


# def cell(x, sign=True):                           # one table cell
#     if x is None:                                 # missing
#         return f"{'-':>9}"
#     return f"{x:+8.1f}%" if sign else f"{x:8.1f}%"


# def main():                                       # run, read, report
#     ap = argparse.ArgumentParser(description="Confidence-aware runtime estimate for AEES")
#     ap.add_argument("--nodes", type=int, nargs="+", default=[8], help="cluster sizes (default 8)")
#     ap.add_argument("--parallel", type=int, default=1, help="simulations at the same time")
#     args = ap.parse_args()                        # read the options

#     jobs = []                                     # the simulations to run
#     for n in args.nodes:                          # every cluster size
#         for win in WINDOWS:                       # every window
#             wd = workload_dir(n, win)             # its workload folder
#             if not Path(wd, "predictions.csv").exists():   # built by run_scaling.py
#                 say(f"  {wd} missing: run run_scaling.py first")
#                 continue
#             for load_ in LOADS:                   # both loads
#                 for short, opts, _ in VARIANTS:   # every variant
#                     jobs.append((result_dir(n, win, short, load_),
#                                  ["--workload", f"{wd}/workload_load{load_}.csv",
#                                   "--predictions", f"{wd}/predictions.csv",
#                                   *AEES_OPTS, *opts, *CAP, "--power-save", "--nodes", str(n)]))
#     say(f"=== {len(jobs)} runs needed (existing ones are reused)")
#     with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:   # several at a time
#         for message in pool.map(run_sim, jobs):   # results in order
#             say(message)

#     cases = [(w, l) for w in WINDOWS for l in LOADS]   # the six cases
#     labels = [f"{w[0]}, {l}%" for w, l in cases] # their names
#     rows = [("easy", "EASY"), ("aees_first", "AEES (current)")] + [(s, lab) for s, _, lab in VARIANTS]
#     lines = ["Confidence-aware estimate: AEES variants compared with EASY and the current AEES",
#              "(energy-first, power saving on). wait/slowdown/energy: change vs EASY; other rows: values.", ""]
#     curves = {}                                   # (nodes, metric, label) -> values per case
#     for n in args.nodes:                          # every cluster size
#         lines.append(f"================ {n} nodes ================")
#         data = {s: [metrics(result_dir(n, w, s, l)) for w, l in cases] for s, _ in rows}   # all runs
#         for key, title, rel in (("wait", "Mean waiting time (change vs EASY)", True),
#                                 ("bsld", "Mean bounded slowdown (change vs EASY)", True),
#                                 ("energy", "Total energy (change vs EASY)", True),
#                                 ("late", "Reserved jobs started late (%)", False),
#                                 ("lateness", "Mean lateness of late reserved jobs (h)", False),
#                                 ("short", "Estimates too short (%)", False),
#                                 ("idle_gpu", "Idle GPUs while GPU jobs wait (%)", False),
#                                 ("moved", "Jobs kept off the reserved node (%)", False)):
#             lines += ["", f"--- {title}", f"  {'':30}" + "".join(f"{c:>10}" for c in labels) + "      mean"]
#             for s, lab in rows:                   # every scheduler
#                 if rel and s == "easy":           # EASY is the reference of the changes
#                     continue
#                 vals = []                         # the values of this row
#                 for i, m in enumerate(data[s]):   # every case
#                     x = None if m is None else m[key]   # its value
#                     if rel:                       # change compared with EASY
#                         b = data["easy"][i]       # EASY in the same case
#                         x = change(x, None if b is None else b[key])
#                     vals.append(x)
#                 ok = [v for v in vals if v is not None]   # existing values
#                 mean = sum(ok) / len(ok) if ok else None  # mean over the cases
#                 if key == "lateness":             # hours, not percent
#                     lines.append(f"  {lab:30}" + "".join(f"{v:10.2f}" if v is not None else f"{'-':>10}" for v in vals)
#                                  + (f"{mean:10.2f}" if mean is not None else ""))
#                 else:
#                     lines.append(f"  {lab:30}" + "".join(cell(v, rel) for v in vals) + "  " + cell(mean, rel))
#                 curves[(n, key, lab)] = vals      # for the figure
#         lines.append("")
#     text = "\n".join(lines)                       # the report
#     Path("confidence_results.txt").write_text(text + "\n")   # save it
#     say(text)                                     # show it

#     try:                                          # figure (optional)
#         import matplotlib                         # plotting library
#         matplotlib.use("Agg")                     # draw to a file
#         import matplotlib.pyplot as plt           # plotting functions
#     except ImportError:                           # no matplotlib
#         return
#     n = args.nodes[0]                             # the figure shows the first cluster size
#     panels = [("late", "Reserved jobs started late (%)"), ("wait", "Waiting time: change vs EASY (%)"),
#               ("energy", "Total energy: change vs EASY (%)")]
#     colors = {"EASY": "#6b7280", "AEES (current)": "#2a78d6", "AEES, limit if conf < 0.02": "#1baf7a",
#               "AEES, limit if conf < 0.05": "#eb6834", "AEES, limit if conf < 0.10": "#9b59b6",
#               "AEES, confidence-weighted": "#c0392b", "AEES, promises: conf < 0.10": "#16a085",
#               "AEES, promises: conf-weighted": "#2c3e50", "AEES, reservation-aware 0.10": "#d4a017",
#               "AEES, reservation-aware 0.30": "#8e44ad"}
#     fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))   # three panels
#     x = list(range(len(labels)))                  # x positions
#     for ax, (key, title) in zip(axes, panels):    # every panel
#         if key != "late":                         # change panels: EASY is the zero line
#             ax.axhline(0, color="#9ca3af", linewidth=1)
#         for _, lab in rows:                       # every scheduler
#             ys = curves.get((n, key, lab))        # its values
#             if ys:                                # draw if present
#                 ax.plot(x, [v if v is not None else float("nan") for v in ys], marker="o", linewidth=2,
#                         color=colors.get(lab, "#000000"), label=lab,
#                         linestyle="--" if lab in ("EASY", "AEES (current)") else "-")
#         ax.set_title(title, fontsize=10, loc="left")
#         ax.set_xticks(x)
#         ax.set_xticklabels([l.replace(", ", "\n") for l in labels], fontsize=8)
#         ax.set_xlabel("Case (window, load)", fontsize=9)
#         ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
#         for side in ("top", "right"):
#             ax.spines[side].set_visible(False)
#     axes[0].legend(fontsize=8, frameon=False)     # one legend
#     fig.suptitle(f"Confidence-aware estimate for AEES ({n} nodes, power saving on)", fontsize=11, x=0.01, ha="left")
#     fig.tight_layout(rect=(0, 0, 1, 0.93))
#     fig.savefig("confidence.png", dpi=180)
#     say("saved confidence_results.txt and confidence.png (upload them)")


# if __name__ == "__main__":                        # only when started directly
#     main()                                        # run it

"""
============================================================
AEES Simulation
File: policies_sim.py

Purpose:
    Scheduling policies for the AEES simulator.

    Every policy answers one question at every scheduling
    point: "Which waiting jobs start now, and on which node?"

    Interface:
        policy.select(now, queue, cluster, running)
            -> list of (job, node) pairs to start now

        now      current simulated time (s)
        queue    waiting jobs in arrival order (iterable of dicts)
        cluster  the simulated Cluster (fresh copy per run)
        running  dict job_id -> {"job", "node", "start"}

    The simulator allocates the returned jobs in the returned
    order. A policy must therefore only return pairs that are
    feasible after all earlier pairs in the same list have
    been allocated; helpers below track that.

    This file does NOT modify policies.py (the six AEES
    policies). The AEES policy added later will call the
    existing AEES scoring through adaptive_scheduler.py.

Policies in this file:
    FCFS        strict first come, first served, first-fit placement
    EASY        EASY backfilling on user estimates, first-fit placement
    AEES-FCFS   strict FCFS order, node chosen by the user's AEES
                scheduler (adaptive_scheduler.py + policies.py,
                both unchanged)                         (Option A)
    AEES-FCFS (type preference)
                as AEES-FCFS, but CPU jobs are scored on CPU
                nodes first; GPU/hybrid nodes only if no CPU
                node fits                               (Option B)
============================================================
"""

import contextlib                                 # temporarily silences printed output
import math                                       # ceil() for the safety-margin quantile
import io                                         # an in-memory "screen" that swallows printed text


# ============================================================
# Helpers
# ============================================================

def fits(job, free_cpu, free_gpu):                # do the free resources cover the job's needs?
    return job["cpu"] <= free_cpu and job["gpu"] <= free_gpu   # enough cores AND enough GPUs


def gpu_ok(job, node):                            # is the node the right TYPE for this job?
    """GPU jobs need a GPU-capable node; CPU jobs may run anywhere."""
    return job["gpu"] == 0 or node.total_gpu > 0  # CPU job: any node; GPU job: node must have GPUs


POWER_RANK = {"AWAKE": 0, "BOOT": 1, "SLEEP": 2}   # Slurm order: powered up, powering up, powered down


def ordered_nodes(cluster):                       # node order used by first-fit
    """
    With power saving on (nodes carry a power_state), awake nodes
    come first, then booting, then sleeping nodes, as Slurm does
    ("allocate from powered up nodes first, powering up nodes
    second and lastly powered down nodes"). Within a state the
    cluster order is kept. Without power saving: cluster order.
    """
    nodes = cluster.nodes                         # all nodes in cluster order
    if not nodes or not hasattr(nodes[0], "power_state"):   # power saving off:
        return nodes                              # unchanged order
    return sorted(nodes, key=lambda n: POWER_RANK[n.power_state])   # stable sort: awake first


class FreeView:                                   # a scratch copy of the free resources
    """
    Tracks free resources while a policy plans several starts
    at the same instant, without touching the real nodes.
    """

    def __init__(self, cluster):                  # take a snapshot of what is free right now
        self.cpu = {n.node_id: n.available_cpu for n in cluster.nodes}   # free cores per node
        self.gpu = {n.node_id: n.available_gpu for n in cluster.nodes}   # free GPUs per node

    def can_place(self, job, node):               # could the job start on this node (in the snapshot)?
        return gpu_ok(job, node) and fits(job, self.cpu[node.node_id], self.gpu[node.node_id])  # type + space

    def take(self, job, node):                    # mark the job's resources as used (in the snapshot)
        self.cpu[node.node_id] -= job["cpu"]      # fewer free cores
        self.gpu[node.node_id] -= job["gpu"]      # fewer free GPUs


# ============================================================
# Base class
# ============================================================

class Policy:                                     # the common shape of every scheduling policy

    name = "base"                                 # name shown in the results

    def select(self, now, queue, cluster, running):   # every policy must provide this method
        raise NotImplementedError                 # the base class itself cannot schedule


# ============================================================
# FCFS with first-fit placement
# ============================================================

class FCFS(Policy):                               # First Come, First Served
    """
    Strict FCFS: jobs start in arrival order. If the job at the
    head of the queue cannot start, no later job may start
    (no backfilling). Placement: the first node in cluster order
    with enough free CPU and GPU.
    """

    name = "FCFS"                                 # name shown in the results

    def place(self, job, cluster, free):          # choose a node: the first one that fits ("first fit")
        for node in ordered_nodes(cluster):       # go through the nodes (awake first if power saving)
            if free.can_place(job, node):         # if the job fits on this node ...
                return node                       # ... take it
        return None                               # no node fits right now

    def select(self, now, queue, cluster, running):   # decide which jobs start now
        free = FreeView(cluster)                  # snapshot of the free resources
        decisions = []                            # (job, node) pairs to start
        for job in queue:                         # go through the waiting jobs in arrival order
            node = self.place(job, cluster, free) # find a node for this job
            if node is None:                      # if it does not fit anywhere ...
                break                      # head of queue blocks everything behind it
            free.take(job, node)                  # reserve its resources in the snapshot
            decisions.append((job, node))         # remember: start this job on this node
        return decisions                          # hand the decisions to the simulator


# ============================================================
# EASY backfilling with first-fit placement
# ============================================================

class EASY(Policy):                               # EASY backfilling
    """
    EASY backfilling (one reservation, for the job at the head
    of the queue).

    1. Start jobs from the head of the queue in FCFS order,
       first-fit, while they fit.
    2. When the head job H cannot start, reserve for it the
       earliest time (shadow time) and node at which enough
       resources become free, according to the ESTIMATED end
       times of running jobs.
    3. Later jobs may start now ("backfill") on any node except
       the reserved one. On the reserved node they may start
       only if they are estimated to finish by the shadow time,
       or if they fit into the resources H does not need there
       at the shadow time.

    Estimates: the user estimate (MIT timelimit, HPC2N requested
    time). Jobs without one get `unlimited_estimate`. A running
    job that has passed its estimate is assumed to end now.
    """

    name = "EASY"                                 # name shown in the results

    def __init__(self, unlimited_estimate):       # create EASY with its one setting
        self.unlimited_estimate = float(unlimited_estimate)   # estimate (s) for jobs without one
        self.name = "EASY"                        # name shown in the results
        self.first_shadow = {}                    # job id -> first start time promised by a reservation
        self.first_reserved_node = {}             # job id -> node of that first promise (reservation analysis)

    # ---------------- estimates ----------------

    def estimate(self, job):                      # how long EASY THINKS the job will run
        est = job.get("user_estimate")            # the user's own estimate (may be None)
        return self.unlimited_estimate if est is None else est   # no estimate -> use the cap

    @staticmethod
    def estimated_end(start, estimate, now):      # when EASY thinks a running job will end
        """Overrun rule: a job past its estimate is assumed to end now."""
        return max(start + estimate, now)         # start + estimate, but never earlier than now

    # ---------------- reservation ----------------

    def reservation(self, head, now, cluster, running, planned, free):   # find the head job's reservation
        """
        Earliest (shadow_time, node, extra_cpu, extra_gpu) for the
        head job, or None if no node can ever host it.
        """
        ends = {n.node_id: [] for n in cluster.nodes}   # per node: list of (expected end, cores, GPUs)
        for entry in running.values():            # for every job that is already running ...
            j = entry["job"]                      # ... the job itself
            ends[entry["node"].node_id].append(   # ... record when it is expected to free what:
                (self.estimated_end(entry["start"], self.estimate(j), now), j["cpu"], j["gpu"]))
        for j, node in planned:                   # jobs EASY already decided to start now
            ends[node.node_id].append((now + self.estimate(j), j["cpu"], j["gpu"]))   # they free later

        best = None                               # best reservation found so far
        for node in ordered_nodes(cluster):       # try every node (awake first if power saving):
            if not gpu_ok(head, node) or head["cpu"] > node.total_cpu or head["gpu"] > node.total_gpu:
                continue                          # skip nodes that can never host the head job
            cpu, gpu = free.cpu[node.node_id], free.gpu[node.node_id]   # what is free right now
            t = now                               # earliest possible start, starting from now
            for end, c, g in sorted(ends[node.node_id]):   # walk through expected releases, earliest first
                if fits(head, cpu, gpu):          # enough free already?
                    break                         # then the head job could start at time t
                cpu, gpu, t = cpu + c, gpu + g, end   # otherwise wait for the next release
            if not fits(head, cpu, gpu):          # still not enough after all releases?
                continue                          # this node cannot help
            if best is None or t < best[0]:       # earliest start so far?
                best = (t, node, cpu - head["cpu"], gpu - head["gpu"])   # keep it, plus the leftover
                                                  # ("extra") cores/GPUs the head job does not need
        return best                               # (shadow time, node, extra cores, extra GPUs) or None

    # ---------------- selection ----------------

    def select(self, now, queue, cluster, running):   # decide which jobs start now
        free = FreeView(cluster)                  # snapshot of the free resources
        decisions = []                            # (job, node) pairs to start
        queue = iter(queue)                       # walk through the queue only once, in order

        # Step 1: FCFS starts from the head of the queue
        head = None                               # the first job that cannot start (if any)
        for job in queue:                         # jobs in arrival order
            node = next((n for n in ordered_nodes(cluster) if free.can_place(job, n)), None)   # first node that fits
            if node is None:                      # it does not fit anywhere right now:
                head = job                        # this is the blocked head job
                break                             # stop the FCFS part here
            free.take(job, node)                  # it fits: reserve its resources
            decisions.append((job, node))         # and start it
        if head is None:                          # every waiting job could start?
            return decisions                      # then we are done

        # Step 2: reservation for the blocked head job
        res = self.reservation(head, now, cluster, running, decisions, free)   # when/where can it start?
        if res is None:                           # no reservation possible
            return decisions                      # only start what step 1 decided
        shadow, rnode, extra_cpu, extra_gpu = res # reserved time, reserved node, leftover resources
        self.first_shadow.setdefault(head["id"], shadow)   # remember the FIRST promise (for the metrics)
        self.first_reserved_node.setdefault(head["id"], rnode.node_id)   # and the node it was made on

        # Step 3: backfilling
        for job in queue:                         # the remaining jobs behind the head job
            if max(free.cpu.values()) == 0:       # no free core anywhere?
                break                                  # nothing left to fill
            ends_by = now + self.estimate(job) <= shadow   # would it finish before the reserved time?
            chosen = None                         # node chosen for this job (none yet)
            for node in ordered_nodes(cluster):   # try the nodes (awake first if power saving)
                if not free.can_place(job, node): # does not fit here right now
                    continue                      # try the next node
                if node is not rnode:             # any node other than the reserved one is fine
                    chosen = node
                    break
                if ends_by or (job["cpu"] <= extra_cpu and job["gpu"] <= extra_gpu):   # on the reserved
                    chosen = node                 # node only if it ends in time, or uses only resources
                    break                         # the head job will not need
            if chosen is None:                    # no allowed node for this job
                continue                          # it keeps waiting; look at the next job
            if chosen is rnode and not ends_by:   # it uses the head job's leftover resources:
                extra_cpu -= job["cpu"]           # fewer leftover cores remain
                extra_gpu -= job["gpu"]           # fewer leftover GPUs remain
            free.take(job, chosen)                # reserve its resources in the snapshot
            job["backfilled"] = True              # mark it as a backfilled job (for the metrics)
            decisions.append((job, chosen))       # start it
        return decisions                          # hand the decisions to the simulator


# ============================================================
# AEES-FCFS: FCFS order, AEES node selection
# ============================================================

class AEESFCFS(Policy):                           # AEES placement with strict FCFS order
    """
    Jobs start in strict FCFS order (as FCFS). The node for each
    job is chosen by the user's AdaptiveScheduler, unchanged:
        determine_resource_type -> find_feasible_nodes
        -> evaluate_nodes (six-policy AEES score)
        -> select_best_node (EAS, ALBS, Util, node-ID tie-breaks)
    Jobs need predictions attached (simulator --predictions),
    because RAS uses predicted_runtime and EAS uses
    prediction_confidence.

    The scheduler scores nodes from their CURRENT free resources,
    so every job started in the same instant is allocated
    immediately (the next job sees the updated nodes) and all are
    released again before returning; the simulator then performs
    the real allocations. The cluster is left exactly as found.
    """

    name = "AEES-FCFS"                            # name shown in the results

    def __init__(self, energy_aware=False, pack=False, energy_first=False,
                 size_aware=False, power=None, cheap_first=False, eco_pack=False):   # create the policy
        from adaptive_scheduler import AdaptiveScheduler   # the user's scheduler (imported, never changed)
        from policies import adaptive_resource_selection   # the user's ARS policy (imported, never changed)
        from energy_sim import PowerParams        # the power model (for the base power of each node)
        self.scheduler = AdaptiveScheduler()      # one scheduler object, reused for every decision
        self.ars = adaptive_resource_selection    # ARS = 1 - share of the node left free after placing the job
        self.cheap_first = cheap_first            # True: ALWAYS keep the node(s) with the lowest base power first
        size_aware = size_aware or cheap_first    # cheapest-first is a stronger form of size-aware placement
        self.size_aware = size_aware              # True: if an EMPTY node must be used, take the cheapest one
        self.power = power if power is not None else PowerParams()   # power values (main values by default)
        self.eco_pack = eco_pack                  # True: "fullest" counts free cores AND free GPUs (EcoSched-style)
        energy_first = energy_first or size_aware or eco_pack   # size-aware and eco packing build on energy-first
        self.pack = pack or energy_first          # True: fill the fullest suitable node first (packing)
        self.energy_first = energy_first          # True: power tier BEFORE the node-type preference
        self.energy_aware = energy_aware or self.pack   # packing includes the energy-aware power tiers
        if eco_pack:                              # show it in the results
            self.name = self.name + " + EcoSched-style energy-first packing"
        elif cheap_first:                         # show it in the results
            self.name = self.name + " + cheapest-first energy-first packing"
        elif size_aware:                          # show it in the results
            self.name = self.name + " + size-aware energy-first packing"
        elif energy_first:                        # show it in the results
            self.name = self.name + " + energy-first packing"
        elif pack:
            self.name = self.name + " + energy-aware packing"
        elif energy_aware:
            self.name = self.name + " + energy-aware"

    def pack_filter(self, job, feasible):         # packing: keep the node(s) that will be fullest
        if not self.pack or len(feasible) <= 1:   # packing off, or nothing to choose
            return feasible                       # unchanged
        if self.eco_pack:                         # EcoSched-style: free cores AND free GPUs count
            fit = {n.node_id: -self.free_share(job, n) for n in feasible}   # higher = fuller after placement
        else:                                     # default: the share of the resource the job uses
            fit = {n.node_id: self.ars(job, n) for n in feasible}   # ARS: higher = fuller after placement
        best = max(fit.values())                  # the fullest result possible
        return [n for n in feasible if fit[n.node_id] >= best - 1e-9]   # the six-policy score breaks ties

    @staticmethod
    def free_share(job, node):                    # free cores share + free GPU share left after placement
        c = (node.available_cpu - job["cpu"]) / node.total_cpu   # share of cores left free
        g = (node.available_gpu - job["gpu"]) / node.total_gpu if node.total_gpu else 0.0   # share of GPUs left free
        return c + g                              # smaller = fuller (a CPU job on a GPU node keeps g high)

    def power_tier(self, node):                   # lower tier = preferred (only with power saving)
        state = node.power_state                  # AWAKE, BOOT or SLEEP
        if state == "AWAKE":                      # awake nodes:
            if self.energy_aware and not node.running_jobs:   # energy-aware AEES: an EMPTY awake node
                return 1                          # comes after busy ones, so it can fall asleep
            return 0                              # busy awake node (or any awake node without energy-awareness)
        return 2 if state == "BOOT" else 3        # then booting, then sleeping nodes

    def power_filter(self, feasible):             # keep only the best power tier
        if not feasible or not hasattr(feasible[0], "power_state"):   # power saving off:
            return feasible                       # unchanged
        best = min(self.power_tier(n) for n in feasible)              # best tier available
        return [n for n in feasible if self.power_tier(n) == best]    # AEES scores only these

    def size_filter(self, feasible):              # keep the node(s) with the lowest base power
        """
        Size-aware: when the job cannot go to a node that is already
        running jobs, it must use an empty node (awake, waking or
        asleep). Keeping such a node busy costs its whole base power,
        so the node with the LOWEST base power is chosen; large nodes
        such as the hybrid nodes can then stay asleep. Busy nodes are
        not filtered (their base power is paid anyway).
        Cheapest-first: the lowest-base-power node is preferred ALSO
        among busy nodes, so work collects on small nodes and large
        nodes empty out and can fall asleep.
        """
        if not self.size_aware or len(feasible) <= 1:   # option off, or nothing to choose
            return feasible                       # unchanged
        if not hasattr(feasible[0], "power_state"):     # power saving off: no sleeping nodes
            return feasible                       # unchanged
        if any(n.running_jobs for n in feasible) and not self.cheap_first:   # busy candidates (size-aware):
            return feasible                       # packing decides among those (unchanged)
        base = {n.node_id: self.power.base_power(n) for n in feasible}   # base power (W) of every empty node
        lowest = min(base.values())               # the cheapest empty node(s)
        return [n for n in feasible if base[n.node_id] <= lowest + 1e-9]   # the six-policy score breaks ties

    def candidates(self, job, feasible):          # which feasible nodes AEES may score
        return feasible                           # plain AEES: every feasible node (Option A)

    def place(self, job, cluster, allowed=None, avoid=None):   # the AEES node choice for one job, or None
        self.scheduler.cluster = cluster          # let it score the SIMULATED cluster (not the global one)
        rtype = self.scheduler.determine_resource_type(job)          # CPU / GPU / CPU+GPU
        feasible = self.scheduler.find_feasible_nodes(job, rtype)    # nodes with enough free resources now
        if allowed is not None:                   # backfilling may forbid some nodes (reserved node):
            feasible = [n for n in feasible if n in allowed]         # keep only the allowed ones
        if self.energy_first:                     # energy-first: power tier first, then node type
            feasible = self.power_filter(feasible)   # busy awake nodes of any type first
            feasible = self.candidates(job, feasible)   # among those, CPU jobs prefer CPU nodes
        else:                                     # otherwise: node type first, then power tier
            feasible = self.candidates(job, feasible) # which of them may be scored (all, in plain AEES)
            feasible = self.power_filter(feasible)    # awake first; energy-aware: busy awake nodes first
        if avoid is not None:                     # reservation-aware EAS: keep this job off the reserved node ...
            others = [n for n in feasible if n is not avoid]   # ... if another suitable node is available
            if others and len(others) < len(feasible):   # the reserved node was a candidate and there is another
                feasible = others                 # the reserved node is left out
                job["avoided_reserved_node"] = True   # remember it (for the analysis)
        feasible = self.size_filter(feasible)     # size-aware: an empty node must be used -> the cheapest one
        feasible = self.pack_filter(job, feasible)   # packing: fullest node first (ties: AEES score)
        if not feasible:                          # nothing fits right now
            return None                           # the job has to wait
        with contextlib.redirect_stdout(io.StringIO()):   # select_best_node prints every tie; keep it quiet
            evaluated = self.scheduler.evaluate_nodes(job, feasible)   # six-policy AEES score per node
            best = self.scheduler.select_best_node(evaluated)          # highest score + tie-breaks
        return best["node"] if best else None     # the chosen node

    def select(self, now, queue, cluster, running):   # decide which jobs start now
        decisions = []                            # (job, node) pairs to start
        try:                                      # (the "finally" below always undoes the test allocations)
            for job in queue:                     # waiting jobs in arrival order
                if job.get("predicted_runtime") is None:   # AEES needs a prediction for every job
                    raise RuntimeError("AEES-FCFS needs predictions: run the simulator with --predictions")
                node = self.place(job, cluster)   # AEES chooses the node
                if node is None:                  # the head job does not fit anywhere:
                    break                         # strict FCFS, everything behind it waits
                node.allocate(job)                # occupy it now, so the next job sees the new state
                decisions.append((job, node))     # remember: start this job on this node
        finally:                                  # in every case:
            for job, node in reversed(decisions): # undo the temporary allocations, newest first
                node.release(job)                 # the cluster is exactly as before
        return decisions                          # the simulator performs the real allocations


class AEESFCFSTyped(AEESFCFS):                    # Option B: AEES-FCFS with a node-type preference
    """
    Identical to AEES-FCFS, with one step before scoring:
    a CPU-only job is scored only on CPU nodes when at least one
    CPU node can take it now; only if no CPU node fits are GPU
    and hybrid nodes considered. GPU jobs are unchanged (they can
    only use GPU-capable nodes anyway). The six-policy formula,
    weights and tie-breaks are untouched; only the candidate set
    changes, as in the earlier type-matching find_feasible_nodes.
    """

    name = "AEES-FCFS (type preference)"          # name shown in the results

    def candidates(self, job, feasible):          # which feasible nodes AEES may score
        if job["gpu"] > 0:                        # GPU job:
            return feasible                       # unchanged
        cpu_nodes = [n for n in feasible if n.node_type == "CPU"]   # feasible CPU nodes
        return cpu_nodes if cpu_nodes else feasible   # CPU nodes first; GPU/hybrid only as a fallback


# ============================================================
# Full AEES: prediction-based backfilling + AEES placement
# ============================================================

class AEES(EASY):                                 # the full AEES scheduler
    """
    Queue order: EASY-style backfilling (one reservation for the
    head job), but every runtime estimate comes from the runtime
    PREDICTION plus an adaptive safety margin (UARP-inspired),
    instead of the user's estimate.

    Safety margin, learned online and per job source (MIT/HPC2N):
        ratio  = actual runtime / predicted runtime of each job that
                 has FINISHED in this simulation (no future data)
        factor = the q-quantile (default 0.90) of the last N
                 (default 500) ratios
        estimate = min(prediction x factor, user estimate)
    Until 20 jobs of a source have finished, the user estimate is
    used (as EASY). The estimate of a job is fixed when it starts.

    Node choice: the user's AEES scheduler (six-policy score),
    via AEESFCFS (Option A) or AEESFCFSTyped (Option B), for both
    normal starts and backfilled jobs.
    """

    MIN_SAMPLES = 20                              # finished jobs needed before the margin is trusted

    def __init__(self, unlimited_estimate, typed=False, quantile=0.90, window=500,
                 energy_aware=False, pack=False, energy_first=False,
                 size_aware=False, power=None, cheap_first=False, eco_pack=False,
                 fixed_factor=None, conf_threshold=None, conf_blend=False,
                 conf_promise_only=False, res_aware=None):   # create AEES (fixed_factor: margin test)
        super().__init__(unlimited_estimate)      # EASY part (reservation logic, unlimited cap)
        self.placer = (AEESFCFSTyped if typed else AEESFCFS)(energy_aware=energy_aware, pack=pack,
                                                              energy_first=energy_first,
                                                              size_aware=size_aware,
                                                              power=power,
                                                              cheap_first=cheap_first,
                                                              eco_pack=eco_pack)   # Option B or A
        self.fixed_factor = fixed_factor          # None: adaptive margin; a number: always this factor
        self.conf_threshold = conf_threshold      # confidence below this: plan with the user limit (None = off)
        self.conf_blend = conf_blend              # True: estimate moves from the limit to T_hat*f as confidence grows
        self.conf_promise_only = conf_promise_only   # True: the confidence rule is used only to compute promises
        self.res_aware = res_aware                # reservation-aware EAS: confidence below this avoids the reserved node (None = off)
        self.protected = None                     # the node the current head job's reservation is on (None = none)
        self.quantile = quantile                  # safety level, e.g. 0.90
        self.window = window                      # how many recent finished jobs to learn from
        self.ratios = {}                          # source -> recent (actual / predicted) ratios
        self._factor = {}                         # source -> current margin factor (cached)
        option = "B, type preference" if typed else "A"
        self.name = f"AEES (Option {option}, margin q={quantile:.2f}, N={window})"   # name in the results
        if fixed_factor is not None:              # margin test: no learning
            self.name = f"AEES (Option {option}, fixed factor {fixed_factor:g})"   # name in the results
        if conf_threshold is not None:            # confidence-aware estimate, threshold version
            self.name += f", user limit if confidence < {conf_threshold:g}"
        if conf_blend:                            # confidence-aware estimate, blended version
            self.name += ", confidence-weighted estimate"
        if conf_promise_only:                     # ... used only for the promised start times
            self.name += " (for promises only)"
        if res_aware is not None:                 # reservation-aware node choice
            self.name += f", reservation-aware EAS (confidence < {res_aware:g})"
        if eco_pack:                              # show the energy-aware node choice in the name
            self.name += " + EcoSched-style energy-first packing"
        elif cheap_first:                         # (one label per option)
            self.name += " + cheapest-first energy-first packing"
        elif size_aware:
            self.name += " + size-aware energy-first packing"
        elif energy_first:
            self.name += " + energy-first packing"
        elif pack:
            self.name += " + energy-aware packing"
        elif energy_aware:
            self.name += " + energy-aware"

    # ---------------- learning the margin ----------------

    def on_complete(self, job, now):              # called by the simulator when a job finishes
        from collections import deque             # fixed-length list: the oldest ratio drops out
        r = self.ratios.setdefault(job["source"], deque(maxlen=self.window))   # this source's ratios
        r.append(job["runtime"] / max(job["predicted_runtime"], 1.0))          # actual / predicted
        self._factor.pop(job["source"], None)     # the margin must be recomputed

    def factor(self, source):                     # current safety factor for a source (or None)
        if self.fixed_factor is not None:         # margin test: the same factor for every job, from the start
            return self.fixed_factor              # 1.0 = raw prediction, e.g. 1.5 = fixed 50% margin
        if source not in self._factor:            # not computed since the last finished job?
            r = self.ratios.get(source, ())       # its recent ratios
            if len(r) < self.MIN_SAMPLES:         # too few to trust
                self._factor[source] = None       # -> no factor yet
            else:                                 # enough:
                s = sorted(r)                     # sort the ratios
                k = max(0, math.ceil(self.quantile * len(s)) - 1)  # smallest value covering q of the jobs
                self._factor[source] = s[k]       # e.g. 90% of recent jobs had ratio <= this
        return self._factor[source]               # the factor (or None)

    # ---------------- estimates ----------------

    def current_estimate(self, job, for_promise=False):   # AEES runtime estimate for a job that has not started
        user = job.get("user_estimate")           # the user's own estimate (may be None)
        cap = self.unlimited_estimate if user is None else user   # never plan longer than this
        f = self.factor(job["source"])            # current safety factor
        if f is None:                             # not enough experience yet:
            return cap                            # behave like EASY
        base = max(1.0, min(job["predicted_runtime"] * f, cap))   # prediction x margin, capped by the user
        kappa = job.get("prediction_confidence")  # how much the prediction can be trusted (0..1)
        if kappa is None or kappa != kappa:       # no confidence (or NaN): keep the normal estimate
            return base                           # prediction x margin
        if self.conf_promise_only and not for_promise:   # backfilling check: keep the normal estimate
            return base                           # prediction x margin
        if self.conf_threshold is not None and kappa < self.conf_threshold:   # prediction not trusted:
            return cap                            # plan with the user's limit, as EASY does
        if self.conf_blend:                       # move between the limit and T_hat*f with the confidence:
            return max(base, cap - kappa * (cap - base))   # kappa = 1 -> T_hat*f, kappa = 0 -> user limit
        return base                               # prediction x margin

    def estimate(self, job):                      # used by the reservation logic (EASY part): promised start times
        if self.conf_promise_only:                # promises use the confidence-aware estimate
            est = job.get("aees_promise_estimate")   # fixed when the job started ...
            return est if est is not None else self.current_estimate(job, for_promise=True)   # ... or computed now
        est = job.get("aees_estimate")            # fixed when the job started ...
        return est if est is not None else self.current_estimate(job)   # ... otherwise computed now

    # ---------------- selection ----------------

    def select(self, now, queue, cluster, running):   # decide which jobs start now
        free = FreeView(cluster)                  # snapshot of the free resources
        decisions = []                            # (job, node) pairs to start
        queue = iter(queue)                       # walk through the queue once, in arrival order
        try:                                      # (the "finally" below always undoes test allocations)
            # Step 1: FCFS starts from the head, node chosen by AEES
            head = None                           # the first job that cannot start (if any)
            for job in queue:                     # jobs in arrival order
                node = self.placer.place(job, cluster, avoid=self.avoid_node(job, self.protected))   # AEES node choice
                if node is None:                  # does not fit anywhere right now:
                    head = job                    # this is the blocked head job
                    break                         # stop the FCFS part
                self._take(job, node, free, decisions)   # start it
            if head is None:                      # every waiting job could start
                self.protected = None             # no reservation any more
                return decisions                  # done

            # Step 2: reservation for the head job, using AEES estimates
            res = self.reservation(head, now, cluster, running, decisions, free)   # when/where?
            if res is None:                       # no reservation possible
                self.protected = None             # no reserved node to protect
                return decisions                  # only start what step 1 decided
            shadow, rnode, extra_cpu, extra_gpu = res   # reserved time, node, leftover resources
            self.protected = rnode                # protect this node (also in the next rounds' step 1)
            self.first_shadow.setdefault(head["id"], shadow)   # remember the first promise
            self.first_reserved_node.setdefault(head["id"], rnode.node_id)   # and the node it was made on

            # Step 3: backfilling, node chosen by AEES among the allowed nodes
            for job in queue:                     # the jobs behind the head job
                if max(free.cpu.values()) == 0:   # no free core anywhere
                    break                         # nothing left to fill
                ends_by = now + self.current_estimate(job) <= shadow   # done before the reserved time?
                may_use_rnode = ends_by or (job["cpu"] <= extra_cpu and job["gpu"] <= extra_gpu)
                allowed = [n for n in cluster.nodes if n is not rnode or may_use_rnode]   # allowed nodes
                node = self.placer.place(job, cluster, allowed, avoid=self.avoid_node(job, rnode))   # AEES picks among them
                if node is None:                  # no allowed node fits
                    continue                      # it keeps waiting
                if node is rnode and not ends_by: # it uses the head job's leftover resources:
                    extra_cpu -= job["cpu"]       # fewer leftover cores
                    extra_gpu -= job["gpu"]       # fewer leftover GPUs
                job["backfilled"] = True          # mark it as backfilled (for the metrics)
                self._take(job, node, free, decisions)   # start it
            return decisions                      # hand the decisions to the simulator
        finally:                                  # in every case:
            for job, node in reversed(decisions): # undo the temporary allocations, newest first
                node.release(job)                 # the cluster is exactly as before

    def avoid_node(self, job, rnode):             # reservation-aware EAS: the node this job should keep off
        if self.res_aware is None or rnode is None:   # option off, or no reservation
            return None                           # no node to avoid
        kappa = job.get("prediction_confidence")  # how much the prediction can be trusted (0..1)
        if kappa is None or kappa != kappa or kappa >= self.res_aware:   # unknown or trusted enough:
            return None                           # normal AEES choice
        return rnode                              # untrusted: keep it off the reserved node if possible

    def _take(self, job, node, free, decisions):  # plan one start
        job["aees_estimate"] = self.current_estimate(job)   # fix its estimate now (used while it runs)
        job["aees_promise_estimate"] = self.current_estimate(job, for_promise=True)   # and the one used for promises
        job["aees_factor"] = self.factor(job["source"])   # the margin factor f used for it (None = user limit)
        node.allocate(job)                        # occupy it temporarily, so the next job sees it
        free.take(job, node)                      # keep the snapshot in step
        decisions.append((job, node))             # start this job on this node


def unlimited_cap(jobs, rule):                    # turns the --unlimited-cap option into seconds
    """Estimate used for jobs without a user estimate."""
    if rule == "max":                             # "max": the longest estimate any job gave
        finite = [j["user_estimate"] for j in jobs if j.get("user_estimate") is not None]   # all estimates
        return max(finite)                        # the largest one
    if rule.endswith("d"):                        # e.g. "7d" = 7 days
        return float(rule[:-1]) * 86400           # days -> seconds
    raise ValueError(f"Unknown unlimited-cap rule: {rule}")   # anything else is an error


POLICIES = {                                      # the policies the simulator can use, by name:
    "fcfs": FCFS,                                 # --policy fcfs
    "easy": EASY,                                 # --policy easy
    "aees-fcfs": AEESFCFS,                        # --policy aees-fcfs (needs --predictions), Option A
    "aees-fcfs-typed": AEESFCFSTyped,             # --policy aees-fcfs-typed (needs --predictions), Option B
    "aees": AEES,                                 # --policy aees        full AEES, Option A placement
    "aees-typed": AEES,                           # --policy aees-typed  full AEES, Option B placement
}