"""
============================================================
AEES Simulation
File: demo_storyline_11nov.py

Purpose:
    Step-by-step demo for the meeting on 11 November 2026.
    Tells the work since 28 October as one connected story:
    where each step comes from, what it shows, its merit and
    its demerit, and which figure of the thesis belongs to it.
    Nothing is simulated: the demo runs only scripts that read
    existing results, and prints saved result files.

Needs (inside the AEES folder, from the earlier runs):
    results/...                  the simulation runs of W1-W3
    baselines_results.txt        from run_baselines.py
    extras_results.txt           from run_extras.py

Usage (inside the AEES folder):
    python3 demo_storyline_11nov.py              press Enter for the next step
    python3 demo_storyline_11nov.py --nopause    all steps without stopping
    python3 demo_storyline_11nov.py --from 4     start at step 4
============================================================
"""

import argparse                                   # command-line options
import subprocess                                 # runs the other scripts
import sys                                        # exit and the current Python
from pathlib import Path                          # file handling

PY = sys.executable                               # the same Python that runs this demo
NOPAUSE = False                                   # set from --nopause in main()


def title(number, text):                          # heading for a step
    print()                                       # empty line before
    print("=" * 70)                               # top line
    print(f"  STEP {number}: {text}")             # the heading text
    print("=" * 70)                               # bottom line


def say(*lines):                                  # print the explanation of a step
    for line in lines:                            # one line after the other
        print("   " + line)                       # indented, so it reads like notes


def pause():                                      # wait for Enter (unless --nopause)
    if not NOPAUSE:                               # interactive mode
        input("\n   [Enter] next step ... ")      # wait for the key
    print()                                       # empty line after


def run(*args):                                   # run a read-only script and show its output
    cmd = [PY if a == "python3" else a for a in args]   # use this same Python
    print("\n   $ " + " ".join(args) + "\n")      # show the command, like in a terminal
    if not Path(args[1]).exists():                # the script is not in this folder
        print(f"   (skipped: {args[1]} not found; run the demo inside the AEES folder)")
        return                                    # go on with the next step
    result = subprocess.run(cmd)                  # run it; output appears directly
    if result.returncode != 0:                    # the script failed
        print(f"\n   (the command failed; show the saved file or the thesis figure instead)")


def show_file(path, start=None, stop=None):       # print a saved result file, or one part of it
    print(f"\n   $ show {path}" + (f"  (part: {start.strip()})" if start else "") + "\n")
    p = Path(path)                                # the file
    if not p.exists():                            # not there
        print(f"   (skipped: {path} not found; run the demo inside the AEES folder)")
        return                                    # go on with the next step
    inside = start is None                        # without a start marker, show from the top
    for line in p.read_text().splitlines():       # line by line
        if start and line.startswith(start):      # the wanted part begins
            inside = True                         # start showing
        elif stop and inside and start and line.startswith(stop):   # the next part begins
            break                                 # stop showing
        if inside:                                # inside the wanted part
            print(line)                           # show the line


def figure(*names):                               # remind which thesis figures belong to the step
    say("", "Show in the thesis: " + ", ".join(names))


def merit(*lines):                                # the merits of a step
    say("", "Merit:")                             # heading
    for line in lines:                            # each merit
        say("  + " + line)                        # with a plus sign


def demerit(*lines):                              # the demerits of a step
    say("", "Demerit / limit:")                   # heading
    for line in lines:                            # each demerit
        say("  - " + line)                        # with a minus sign


# ------------------------------------------------------------------
# The steps
# ------------------------------------------------------------------

# def step1():                                      # where the story starts
#     title(1, "Where we were on 28 October, and what you asked for")
#     say("On 28 October AEES with energy-first placement waited less than EASY",
#         "and used about the same energy. You asked for six things:",
#         "  1. a comparison with UARP, ASA and EcoSched (a must)",
#         "  2. clear explanations where the results are discussed",
#         "  3. GPU sharing as future work",
#         "  4. line graphs: x axis = the six cases, y axis = the change",
#         "  5. the energy result written as an achievement",
#         "  6. the other metrics shown the same way as waiting time",
#         "",
#         "Before comparing with other methods, I first checked that every",
#         "metric is measured fairly. That check found one error (step 2).")


def step2():                                      # the measurement fix
    title(2, "First a fair measurement: estimate error on the same jobs")
    # say("Where it comes from: preparing request 6, I noticed that EASY's",
    #     "estimate error left out the jobs without a user limit, while AEES",
    #     "counted all jobs. So the schedulers were measured on different jobs.",
    #     "The fix: every scheduler on the same jobs; jobs without a limit are",
    #     "counted with the 7-day cap, which is what EASY really plans with.")
    run("python3", "estimate_errors_fixed.py")    # recomputes from the saved jobs.csv files
    # merit("AEES estimates are 48.0% more accurate than EASY's (was -40.2%),",
    #       "better in all six cases; the comparison is now fair for everyone.")
    # demerit("Found late; all affected tables and figures had to be updated.")


def step3():                                      # all metrics vs EASY
    title(3, "All metrics, AEES (energy-first) vs EASY, in the six cases")
    # say("Where it comes from: your requests 4 and 6. With the fair",
    #     "measurement, every metric is shown as change vs EASY per case.")
    run("python3", "final_metrics_vs_easy.py")    # reads the existing runs only
    # figure("Figure 4.3 (change per case)", "Figure 4.4 (all metrics), Section 4.6")
    # merit("Waiting -2.6%, slowdown -5.4%, estimate error -48.0% on average.",
    #       "Up to -7.9% waiting at 90% load (W2), where GPU jobs queue most.")
    # demerit("Not better in every case: waiting +1.3% in W2 at 70% load.",
    #         "Makespan, throughput and utilisation hardly change (step 5 explains why).")


def step4():                                      # energy as achievement
    title(4, "Energy: what AEES achieved, and what it did not")
    # say("Where it comes from: your request 5. Energy-first placement fills",
    #     "nodes that are already awake, so empty nodes can sleep.")
    run("python3", "story_tables.py", "final")    # energy and waiting per case
    # say("",
    #     "Achievement:",
    #     "  - Energy-first uses 3.0% less energy than AEES without it (1.4-5.6%).",
    #     "  - At 90% load the three windows together used 1.4% less energy",
    #     "    than EASY (-973 kWh), while waiting less in all three.",
    #     "  - For a 1 MW system, 1% is 87.6 MWh per year.")
    # figure("Section 4.5 (Energy at heavy load, why a few percent matter)")
    # merit("Energy no longer rises with AEES; it is lower at heavy load.")
    # demerit("On average over all six cases energy is at EASY's level (+0.2%).",
    #         "At 90% load, lower in 2 of the 3 windows, not in all three.")


def step5():                                      # wasted capacity
    title(5, "Why makespan, throughput and utilisation cannot improve much")
    # say("Where it comes from: the question of step 3. If AEES waits less,",
    #     "why does utilisation not rise? I measured how much capacity was",
    #     "idle while jobs were waiting.")
    show_file("extras_results.txt",  stop="Cases:")   # part C of the saved results
    # figure("Section 4.11 (Wasted capacity while jobs wait)")
    # merit("Shows that only about 4% of the GPUs were idle while GPU jobs",
    #       "waited, with every scheduler: there is little left to gain.",
    #       "AEES waits less because it starts the right jobs earlier.")
    # demerit("AEES does not use idle resources better than EASY (4.3% vs 4.4%).",
    #         "Its gain in resource use is placement: CPU jobs stay off GPU nodes.")


def step6():                                      # margin test
    title(6, "Is the adaptive margin really needed? (ASA's adaptive rule)")
    # say("Where it comes from: the margin follows ASA's adaptive rule. To show",
    #     "what the rule adds, AEES was run three times: raw prediction (x1.0),",
    #     "fixed margin (x1.5) and the adaptive margin.")
    show_file("extras_results.txt", start="=== A", stop="=== C")   # part A of the saved results
    # figure("Figure 4.6 (margin test)", "Figure 4.7 (margin over time), Section 4.10")
    # merit("Only the adaptive margin gives shorter waits (-2.6%) and lower",
    #       "slowdown (-5.4%); raw and fixed margins do not beat EASY.",
    #       "It proves that the 'adaptive' part of AEES is needed.")
    # demerit("Even with the adaptive margin, 15-17% of estimates are too short,",
    #         "so 55-98% of reserved jobs start later than promised (EASY 10-68%).")


def step7():                                      # comparison
    title(7, "Comparison with UARP-, ASA- and EcoSched-style versions")
    # say("Where it comes from: your request 1. Each approach was rebuilt in a",
    #     "simplified form that keeps its main idea, in the same simulator:",
    #     "same jobs, same cluster, same power model, EASY backfilling.",
    #     "  UARP-style:     prediction + uncertainty margin, first-fit",
    #     "  ASA-style:      ASA's learning rule picks the margin factor",
    #     "  EcoSched-style: user limits, prefers busy nodes so others sleep")
    show_file("baselines_results.txt")            # the saved comparison table
    # figure("Figure 4.8, Section 4.12")
    # merit("AEES has the lowest slowdown (-5.4%) and, with ASA-style, the",
    #       "shortest waits (-2.6%), with steadier results and about half as",
    #       "many too-short estimates as ASA-style.")
    # demerit("EcoSched-style saves more energy (-1.3% vs +0.2%) but its jobs",
    #         "wait longer (+1.2%). The versions are simplified, not the full",
    #         "published methods (listed as future work).")


# def step8():                                      # conclusion
#     title(8, "What this means for the thesis title")
#     say("Lightweight       achieved   no training, fixed six-policy score",
#         "Adaptive          achieved   margin learned online; needed (step 6)",
#         "Error-aware       achieved   estimates 48.0% more accurate (step 2)",
#         "Energy-efficient  partly     -3.0% vs plain AEES, -1.4% at 90% load,",
#         "                             EASY level on average (step 4)",
#         "Job duration      achieved   waiting -2.6%, slowdown -5.4% (step 3)",
#         "Resource use      partly     equal utilisation; better placement (step 5)",
#         "",
#         "Main weakness: reserved jobs start later than promised more often",
#         "than with EASY. Possible next test, if you agree:",
#         "  1. other margin quantile (80/95/99%)",
#         "  2. stricter margin only for jobs that could delay the reserved job",
#         "  3. margin based on each job's confidence (also improves RQ6)")
#     figure("Section 4.13 (answers to the research questions)", "Chapter 5")


STEPS = [step2, step3, step4, step5, step6, step7]   # in the order of the story


def main():                                       # runs the demo
    global NOPAUSE                                # changed from the command line
    parser = argparse.ArgumentParser(description="AEES demo for the meeting on 11 November")
    parser.add_argument("--nopause", action="store_true", help="run all steps without stopping")
    parser.add_argument("--from", dest="start", type=int, default=1, help="first step to show")
    args = parser.parse_args()                    # read the options
    NOPAUSE = args.nopause                        # interactive or not
    for number, step in enumerate(STEPS, start=1):   # go through the story
        if number < args.start:                   # skip the steps before --from
            continue
        step()                                    # show the step
        if number < len(STEPS):                   # not after the last step
            pause()                               # wait for Enter
    # print("\n   End of the demo.\n")              # done


if __name__ == "__main__":                        # only when started directly
    main()                                        # run it