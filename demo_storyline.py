"""
============================================================
AEES Simulation
File: demo_storyline.py

Purpose:
    Storyline demo for the supervisor meeting (Python version of
    demo_storyline.sh). Walks through the work step by step: what
    was done, what came out, what the problem was, how it was
    solved, and the final result. Uses the saved results and runs
    the simulator LIVE at the energy steps.

Usage (inside the AEES folder, after window 1 and window 2 runs):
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


def title(text):                                  # big heading for a step
    print()                                       # empty line before
    print("=" * 64)                               # top line
    print("  " + text)                            # the heading text
    print("=" * 64)                               # bottom line


def say(text=""):                                 # one line of explanation
    print("   " + text)                           # indented a little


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
# The ten steps, each one a function
# ------------------------------------------------------------

def step0():                                      # introduction
    title("AEES: Adaptive Error-Aware Energy-Efficient Scheduler")
    say("Question: can AEES schedule jobs on a heterogeneous CPU/GPU cluster")
    say("with shorter waiting times AND without wasting energy?")
    say()
    say("Simulated cluster (cluster_config.py): 8 nodes, 848 cores, 12 GPUs")
    say("  CPU1-CPU4 (CPU only), GPU1-GPU2, HYB1-HYB2 (CPU + GPU)")
    say("Compared with: FCFS and EASY backfilling (standard baselines)")


def step1():                                      # the workload
    title("STEP 1  Building a realistic workload")
    say("Start: use the MIT Supercloud trace (GPU) for CPU and GPU jobs.")
    say("PROBLEM: all 69,211 MIT CPU-only records had impossible runtimes")
    say("         (median 95 days, 97% longer than their own time limit).")
    say("SOLUTION: GPU jobs from MIT + CPU jobs from HPC2N, rescaled to")
    say("          70% and 90% cluster load. Same jobs for every scheduler.")
    grep(["MIT weeks", "HPC2N from", "Offered", "Total jobs"], "workloads/workload_summary.txt")


def step2():                                      # the predictors
    title("STEP 2  Runtime prediction (no look into the future)")
    say("Predictors: Enhanced V2 (HPC2N, threshold 225,000 s) and V3 (MIT),")
    say("rebuilt to learn ONLY from jobs finished before submission,")
    say("tested identical to the original code (0 differences).")
    say("FINDING: GPU users overestimate runtimes by days; predictions are")
    say("         far closer, but too short about half the time.")
    run("python3", "story_tables.py", "estimates")
    say()
    say("=> Opportunity: better planning than user estimates.")
    say("=> Risk: too-short predictions -> UARP-inspired safety margin.")


def step3():                                      # the baselines
    title("STEP 3  Baselines: FCFS and EASY (90% load)")
    say("FCFS: one GPU job waiting at the front blocks everyone behind it.")
    say("EASY: lets small jobs jump ahead without delaying the first job.")
    run("python3", "compare.py", "results/fcfs_load90", "results/easy_7d_load90")
    say()
    say("=> EASY solves CPU waiting; GPU jobs (only 12 GPUs) still wait long.")


def step4():                                      # AEES node choice
    title("STEP 4  AEES node choice (six-policy score, FCFS order)")
    say("First try (Option A): plain six-policy score.")
    say("PROBLEM: AEES put over half of the CPU jobs on GPU/hybrid nodes,")
    say("         taking cores the GPU jobs needed -> worse at 90% load.")
    say("SOLUTION (Option B): CPU jobs try CPU nodes first.")
    say("         The six-policy formula and weights are unchanged.")
    run("python3", "compare.py", "results/fcfs_load90", "results/aees_fcfs_load90",
        "results/aees_fcfs_typed_load90")


def step5():                                      # full AEES
    title("STEP 5  Full AEES: prediction-based backfilling + safety margin")
    say("AEES plans with predictions x adaptive safety margin (learned from")
    say("finished jobs, 90% level), capped by the user's estimate.")
    run("python3", "compare.py", "results/easy_7d_load90", "results/aees-typed_q0.90_load90")
    say()
    say("=> Shorter waiting than EASY at 90% load.")
    say("=> Cost: start times promised to reserved jobs slip more often.")


def step6():                                      # energy, live
    title("STEP 6  Energy integrated into the scheduler (LIVE RUN)")
    say("Power model (energy_sim.py), every value with a source:")
    say("  GPU 199 W busy / 17.8 W idle (own RTX A5000 measurement)")
    say("  CPU core 7.5 W (Xeon Gold 6248), node base 2.5 W/core (TU Dresden)")
    say("  sleep 9 W, sleep after 10 min idle, 10 min wake-up (Slurm, SPARS)")
    say("Every scheduler: awake nodes first (Slurm rule).")
    say("Running EASY and AEES with power saving now ...")
    live("python3", "simulator.py", "--workload", "workloads/workload_load90.csv", "--policy", "easy",
         "--unlimited-cap", "7d", "--power-save", "--out", "results/demo_easy")
    pause()                                       # extra stop between the two live runs
    live("python3", "simulator.py", "--workload", "workloads/workload_load90.csv",
         "--predictions", "workloads/predictions.csv", "--policy", "aees-typed",
         "--unlimited-cap", "7d", "--power-save", "--out", "results/demo_aees")
    run("python3", "compare.py", "results/demo_easy", "results/demo_aees")
    say()
    say("PROBLEM: AEES used MORE energy than EASY.")


def step7():                                      # node analysis
    title("STEP 7  Why? Node-by-node analysis")
    say("The energy of the jobs themselves is identical for every scheduler.")
    say("Energy can only be saved by letting EMPTY nodes sleep.")
    run("python3", "story_tables.py", "nodes", "results/demo_easy", "results/demo_aees")
    say()
    say("=> EASY fills nodes in a fixed order, so some nodes stay empty and sleep.")
    say("=> AEES's score spreads jobs over all nodes, so few nodes can sleep.")


def step8():                                      # the fix, live
    title("STEP 8  The fix: energy-first packing (LIVE RUN)")
    say("AEES now: 1) busy awake nodes of any type first (wake nothing),")
    say("          2) among them CPU jobs prefer CPU nodes,")
    say("          3) fill the fullest node (ARS), six-policy score breaks ties.")
    live("python3", "simulator.py", "--workload", "workloads/workload_load90.csv",
         "--predictions", "workloads/predictions.csv", "--policy", "aees-typed",
         "--unlimited-cap", "7d", "--power-save", "--energy-first", "--out", "results/demo_first")
    run("python3", "compare.py", "results/demo_easy", "results/demo_aees", "results/demo_first")


def step9():                                      # second window
    title("STEP 9  Verification on a second, independent time window")
    say("Window 2: MIT weeks 28-29, HPC2N from week 60 (no overlap).")
    run("python3", "compare.py", "results/w2_ps_easy_load90", "results/w2_ps_aees_load90",
        "results/w2_ps_aees_pack_load90", "results/w2_ps_aees_first_load90")


def step10():                                     # final result
    title("STEP 10  Final result: AEES energy-first vs EASY")
    run("python3", "story_tables.py", "final")
    say()
    say("CONCLUSION")
    say(" - Waiting time: AEES is better at 90% load in both windows")
    say("   (-4.5%, -7.9%) and on par with EASY at 70% load.")
    say(" - Energy: AEES stays within about 1-3% of EASY; it is not reliably lower.")
    say(" - The energy-aware design is the best AEES variant in 4 of 4 cases")
    say("   (1.4-3.2% less energy than AEES without it).")
    say(" - Trade-off: promised start times slip more often than with EASY.")
    say(" - Larger / heterogeneous cluster, where energy-aware choices")
    say("   have more room to save energy.")
    print()                                       # empty line at the end


STEPS = [step0, step1, step2, step3, step4, step5, step6, step7, step8, step9, step10]   # in story order


def main():
    global NOPAUSE                                # changes the setting used by pause()
    ap = argparse.ArgumentParser(description="AEES storyline demo")   # the options
    ap.add_argument("--nopause", action="store_true", help="do not wait for Enter")
    ap.add_argument("--from", dest="start", type=int, default=0, help="start at this step (0-10)")
    a = ap.parse_args()                           # read the options
    NOPAUSE = a.nopause                           # remember the choice
    if a.start in (7, 8):                         # steps 7 and 8 use the runs of step 6
        print("   Note: steps 7 and 8 need results/demo_easy and results/demo_aees from step 6.")
    for i, step in enumerate(STEPS):              # go through the steps
        if i < a.start:                           # skip steps before the chosen start
            continue
        step()                                    # show this step
        if i < len(STEPS) - 1:                    # no pause after the last step
            pause()


if __name__ == "__main__":                        # run only when called directly
    try:
        main()
    except KeyboardInterrupt:                     # Ctrl+C ends the demo quietly
        print("\n   Demo stopped.")