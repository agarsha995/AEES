"""
============================================================
AEES Simulation
File: run_more.py

Purpose:
    New experiments (Python version of run_more.sh).

    Part A  the two new energy options on windows 1 and 2
            (size-aware, cheapest-first), power saving on
    Part B  two new time windows (3 and 4), built exactly
            like window 2, with all schedulers

Results:
    results/<name>/   one folder per simulation run
    more_results.txt  all comparison tables in one file

Usage (inside the AEES folder):
    nohup python3 run_more.py > run_more.log 2>&1 &
    (takes a few hours; check progress with: tail run_more.log)
============================================================
"""

import subprocess                                 # runs the other Python scripts
import sys                                        # the Python interpreter that runs this file
from pathlib import Path                          # folder and file handling

PY = sys.executable                               # use the same Python for every step
CAP = ["--unlimited-cap", "7d"]                   # jobs without a user limit are planned with 7 days (as before)

# New windows: name, MIT weeks, HPC2N start week (no overlap with windows 1 and 2)
NEW_WINDOWS = [("w3", 32, 33, 100),
               ("w4", 36, 37, 135)]


def say(text):                                    # prints a progress line immediately
    print(text, flush=True)                       # flush: appears in the log file at once


def run_sim(out, *args):                          # one simulation; skipped if it already exists
    out = Path(out)                               # the result folder
    if (out / "metrics.json").exists():           # finished earlier?
        say(f"  (exists) {out}")                  # then do not run it again
        return
    cmd = [PY, "simulator.py", *args, "--out", str(out)]   # the simulator command
    result = subprocess.run(cmd, capture_output=True, text=True)   # run it, catch its output
    if result.returncode == 0:                    # it worked
        say(f"  done {out}")
    else:                                         # it failed: show why, but continue with the next run
        say(f"  FAILED {out}\n{result.stderr[-500:]}")


def compare(*folders):                            # the comparison table of several runs (as text)
    result = subprocess.run([PY, "compare.py", *map(str, folders)], capture_output=True, text=True)
    return result.stdout                          # the printed table


# ---------------- Part A: new options on windows 1 and 2 ----------------
say("=== Part A: size-aware and cheapest-first on windows 1 and 2")
for L in (70, 90):                                # both load levels
    for wl_dir, prefix in (("workloads", "results/ps_aees"),          # window 1
                           ("workloads_w2", "results/w2_ps_aees")):   # window 2
        wl = f"{wl_dir}/workload_load{L}.csv"     # the workload
        pr = f"{wl_dir}/predictions.csv"          # its predictions
        run_sim(f"{prefix}_size_load{L}", "--workload", wl, "--predictions", pr,
                "--policy", "aees-typed", *CAP, "--power-save", "--energy-size")    # size-aware
        run_sim(f"{prefix}_cheap_load{L}", "--workload", wl, "--predictions", pr,
                "--policy", "aees-typed", *CAP, "--power-save", "--energy-cheap")   # cheapest-first

# ---------------- Part B: new windows 3 and 4 ----------------
built = []                                        # windows that could be built
for name, m0, m1, h in NEW_WINDOWS:               # every new window
    out = Path(f"workloads_{name}")               # its own workload folder
    say(f"=== Part B: window {name} (MIT weeks {m0}-{m1}, HPC2N from week {h})")
    if not (out / "predictions.csv").exists():    # build it only once
        b = subprocess.run([PY, "workload_builder.py", "--mit-csv", "scheduler_data.csv",
                            "--swf", "HPC2N-2002-2.2-cln.swf", "--mit-weeks", str(m0), str(m1),
                            "--hpc2n-start-week", str(h), "--loads", "0.7", "0.9", "--out", str(out)],
                           capture_output=True, text=True)   # build the workload
        if b.returncode != 0:                     # e.g. the trace is too short for this window
            say(f"  window {name} could not be built, skipped: {b.stderr.strip()[-200:]}")
            continue                              # go on with the next window
        subprocess.run([PY, "predictors_sim.py", "--workload", str(out / "workload_load70.csv"),
                        "--mit-csv", "scheduler_data.csv", "--hpc2n-pool", str(out / "hpc2n_pool.csv"),
                        "--out", str(out / "predictions.csv")], capture_output=True, text=True)   # predictions
    built.append(name)                            # this window is usable
    for L in (70, 90):                            # both load levels
        wl = str(out / f"workload_load{L}.csv")   # the workload
        pr = str(out / "predictions.csv")         # its predictions
        r = f"results/{name}"                     # prefix of the result folders
        # waiting-time comparison, no power saving
        run_sim(f"{r}_fcfs_load{L}", "--workload", wl, "--policy", "fcfs")
        run_sim(f"{r}_easy_load{L}", "--workload", wl, "--policy", "easy", *CAP)
        run_sim(f"{r}_aees_load{L}", "--workload", wl, "--predictions", pr, "--policy", "aees-typed", *CAP)
        # energy comparison, power saving on
        run_sim(f"{r}_ps_fcfs_load{L}", "--workload", wl, "--policy", "fcfs", "--power-save")
        run_sim(f"{r}_ps_easy_load{L}", "--workload", wl, "--policy", "easy", *CAP, "--power-save")
        for suffix, option in (("", None), ("_first", "--energy-first"),
                               ("_size", "--energy-size"), ("_cheap", "--energy-cheap")):   # AEES variants
            extra = [option] if option else []    # the energy option (none for plain AEES)
            run_sim(f"{r}_ps_aees{suffix}_load{L}", "--workload", wl, "--predictions", pr,
                    "--policy", "aees-typed", *CAP, "--power-save", *extra)

# ---------------- Summary ----------------
parts = []                                        # text blocks of the summary
for L in (70, 90):                                # one block per load level
    parts.append(f"\n=== WINDOW 1, LOAD {L}% (power saving)\n" + compare(
        f"results/ps_easy_load{L}", f"results/ps_aees_load{L}", f"results/ps_aees_energy-first_load{L}",
        f"results/ps_aees_size_load{L}", f"results/ps_aees_cheap_load{L}"))
    parts.append(f"\n=== WINDOW 2, LOAD {L}% (power saving)\n" + compare(
        f"results/w2_ps_easy_load{L}", f"results/w2_ps_aees_load{L}", f"results/w2_ps_aees_first_load{L}",
        f"results/w2_ps_aees_size_load{L}", f"results/w2_ps_aees_cheap_load{L}"))
    for name in built:                            # the new windows that could be built
        r = f"results/{name}"
        parts.append(f"\n=== WINDOW {name[1:]}, LOAD {L}%\n" + compare(
            f"{r}_fcfs_load{L}", f"{r}_easy_load{L}", f"{r}_aees_load{L}",
            f"{r}_ps_fcfs_load{L}", f"{r}_ps_easy_load{L}", f"{r}_ps_aees_load{L}",
            f"{r}_ps_aees_first_load{L}", f"{r}_ps_aees_size_load{L}", f"{r}_ps_aees_cheap_load{L}"))
for name in built:                                # workload facts of the new windows
    text = Path(f"workloads_{name}/workload_summary.txt").read_text()   # the builder's summary
    parts.append(f"\n=== WORKLOAD {name}\n" + text[text.find("--- Workload"):])   # only the window part

summary = "".join(parts)                          # everything in one text
Path("more_results.txt").write_text(summary)      # save it
say(summary)                                      # and show it
say("\nUpload more_results.txt")