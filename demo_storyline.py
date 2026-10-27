"""
============================================================
AEES Simulation
File: demo_storyline.py

Purpose:
    Step-by-step demo: shows only the output of each step
    (saved results, and live simulator runs at steps 6 and 8).

Usage (inside the AEES folder, after the runs of windows 1-3,
       metrics_table.txt and gpu_only_results.txt):
    python3 demo_storyline.py              press Enter for the next step
    python3 demo_storyline.py --nopause    run all steps without stopping
    python3 demo_storyline.py --from 6     start at step 6
============================================================
"""

import argparse                                   # command-line options
import subprocess                                 # runs the other scripts
import sys                                        # exit and the current Python


PY = sys.executable                               # the same Python that runs this demo
NOPAUSE = False                                   # set from --nopause in main()


def title(text):                                  # heading for a step
    print()                                       # empty line before
    print("=" * 64)                               # top line
    print("  " + text)                            # the heading text
    print("=" * 64)                               # bottom line


def pause():                                      # wait for Enter (unless --nopause)
    if not NOPAUSE:                               # interactive mode
        input("\n   [Enter] next step ... ")      # wait for the key
    print()                                       # empty line after


def run(*args):                                   # run a command and show all its output
    cmd = [PY if a == "python3" else a for a in args]   # use this same Python
    print("\n   $ " + " ".join(args) + "\n")      # show the command, like in a terminal
    result = subprocess.run(cmd)                  # run it; output appears directly
    if result.returncode != 0:                    # the command failed
        sys.exit(f"\n   Stopped: command failed ({' '.join(args)})")   # stop the demo


def keep_line(line, inside_energy):               # which lines of a live simulator run to show
    if line.startswith("Energy"):                 # start of the energy block
        return True, True                         # show it; now inside the block
    if inside_energy:                             # inside the energy block
        return True, "wake-ups" not in line       # show it; the block ends at "wake-ups"
    if line.startswith("Policy") or line.startswith("Simulated") or "Mean wait" in line:
        return True, False                        # the key lines outside the block
    return False, False                           # everything else is hidden


def live(*args):                                  # run the simulator live, show only the key lines
    cmd = [PY if a == "python3" else a for a in args]   # use this same Python
    print("\n   $ " + " ".join(args) + "\n")      # show the command
    result = subprocess.run(cmd, capture_output=True, text=True)   # run it and catch the output
    if result.returncode != 0:                    # the run failed
        print(result.stderr)                      # show the error message
        sys.exit(f"\n   Stopped: command failed ({' '.join(args)})")   # stop the demo
    inside = False                                # not in the energy block yet
    for line in result.stdout.splitlines():       # go through the output line by line
        show, inside = keep_line(line, inside)    # decide for this line
        if show:                                  # a key line
            print(line)                           # print it


def grep(pattern_words, path):                    # show lines of a text file that contain any word
    print(f"\n   $ show lines of {path}\n")       # what is being shown
    try:
        f = open(path)                            # open the file
    except FileNotFoundError:                     # file not there (wrong folder?)
        sys.exit(f"   Stopped: {path} not found. Run the demo inside the AEES folder.")
    with f:                                       # closes the file at the end
        for line in f:                            # line by line
            if any(w in line for w in pattern_words):   # line contains one of the words
                print(line.rstrip())              # print it without the line break


# ------------------------------------------------------------
# The twelve steps, each one a function (only output, no explanation)
# ------------------------------------------------------------

W90 = "workloads/workload_load90.csv"             # window 1 workload, 90% load
PRED = "workloads/predictions.csv"                # window 1 predictions


def step1():                                      # the workload
    title("STEP 1  Workload")
    grep(["MIT weeks", "HPC2N from", "Offered", "Total jobs"], "workloads/workload_summary.txt")


def step2():                                      # user estimates vs predictions
    title("STEP 2  Runtime prediction")
    run("python3", "story_tables.py", "estimates")


def step3():                                      # the baselines
    title("STEP 3  FCFS vs EASY (90% load)")
    run("python3", "compare.py", "results/fcfs_load90", "results/easy_7d_load90")


def step4():                                      # AEES node choice, Option A and B
    title("STEP 4  AEES node choice: Option A vs Option B (90% load)")
    run("python3", "compare.py", "results/fcfs_load90", "results/aees_fcfs_load90",
        "results/aees_fcfs_typed_load90")


def step5():                                      # full AEES
    title("STEP 5  Full AEES vs EASY (90% load)")
    run("python3", "compare.py", "results/easy_7d_load90", "results/aees-typed_q0.90_load90")


def step6():                                      # energy, live
    title("STEP 6  Energy: EASY vs AEES, power saving on (LIVE RUN)")
    live("python3", "simulator.py", "--workload", W90, "--policy", "easy",
         "--unlimited-cap", "7d", "--power-save", "--out", "results/demo_easy")
    pause()                                       # stop between the two live runs
    live("python3", "simulator.py", "--workload", W90, "--predictions", PRED, "--policy", "aees-typed",
         "--unlimited-cap", "7d", "--power-save", "--out", "results/demo_aees")
    run("python3", "compare.py", "results/demo_easy", "results/demo_aees")


def step7():                                      # node analysis
    title("STEP 7  Node-by-node analysis")
    run("python3", "story_tables.py", "nodes", "results/demo_easy", "results/demo_aees")


def step8():                                      # the fix, live
    title("STEP 8  AEES energy-first (LIVE RUN)")
    live("python3", "simulator.py", "--workload", W90, "--predictions", PRED, "--policy", "aees-typed",
         "--unlimited-cap", "7d", "--power-save", "--energy-first", "--out", "results/demo_first")
    run("python3", "compare.py", "results/demo_easy", "results/demo_aees", "results/demo_first")


def show_part(path, start, stop):                 # show a text file from the line with 'start' to 'stop'
    print(f"\n   $ show {path}\n")             # what is being shown
    try:
        lines = open(path).read().splitlines()   # all lines of the file
    except FileNotFoundError:                     # result file not there yet
        sys.exit(f"   Stopped: {path} not found. Run the script that makes it first.")
    inside = False                                # not yet in the wanted part
    for line in lines:                            # line by line
        if start in line:                         # the wanted part begins
            inside = True
        elif inside and stop and stop in line:    # the wanted part ends
            break
        if inside:                                # inside the wanted part
            print(line)                           # print it


def step9():                                      # windows 2 and 3
    title("STEP 9  Independent checks: windows 2 and 3 (90% load, power saving on)")
    run("python3", "compare.py", "results/w2_ps_easy_load90", "results/w2_ps_aees_load90",
        "results/w2_ps_aees_first_load90")       # window 2
    run("python3", "compare.py", "results/w3_ps_easy_load90", "results/w3_ps_aees_load90",
        "results/w3_ps_aees_first_load90")       # window 3


def step10():                                     # all six metrics
    title("STEP 10  All six metrics, three windows, two loads")
    show_part("metrics_table.txt", "Case", "=== Raw")   # the main table of metrics_table.txt


def step11():                                     # three job types
    title("STEP 11  All three job types: CPU, GPU-only, CPU+GPU")
    show_part("gpu_only_results.txt", "Job counts", "=== W1, 70%")   # how many jobs of each type
    show_part("gpu_only_results.txt", "=== W1, 90%", "=== W2, 70%")  # one case in detail


def step12():                                     # final result
    title("STEP 12  Final: AEES energy-first vs EASY")
    run("python3", "story_tables.py", "final")
    print()                                       # empty line at the end


STEPS = [step1, step2, step3, step4, step5, step6, step7, step8, step9, step10,
         step11, step12]                          # in story order


def main():
    global NOPAUSE                                # changes the setting used by pause()
    ap = argparse.ArgumentParser(description="AEES step-by-step demo")   # the options
    ap.add_argument("--nopause", action="store_true", help="do not wait for Enter")
    ap.add_argument("--from", dest="start", type=int, default=1, help="start at this step (1-12)")
    a = ap.parse_args()                           # read the options
    NOPAUSE = a.nopause                           # remember the choice
    if a.start in (7, 8):                         # steps 7 and 8 use the runs of step 6
        print("   Note: steps 7 and 8 need results/demo_easy and results/demo_aees from step 6.")
    for n, step in enumerate(STEPS, start=1):     # go through the steps, numbered 1-12
        if n < a.start:                           # skip steps before the chosen start
            continue
        step()                                    # show this step
        if n < len(STEPS):                        # no pause after the last step
            pause()


if __name__ == "__main__":                        # run only when called directly
    try:
        main()
    except KeyboardInterrupt:                     # Ctrl+C ends the demo quietly
        print("\n   Demo stopped.")