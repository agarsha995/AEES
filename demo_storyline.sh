#!/bin/bash
# ============================================================
# AEES: storyline demo for the supervisor meeting
#
# Walks through the work step by step: what was done, what came
# out, what the problem was, how it was solved, and the final
# result. Uses the saved results and runs the simulator LIVE at
# the energy steps. Press Enter to go to the next step.
#
#   ./demo_storyline.sh               interactive (pauses)
#   DEMO_NOPAUSE=1 ./demo_storyline.sh   no pauses
#
# Run inside ~/AEES after the first and second window runs.
# ============================================================
set -e

pause() { [ -n "$DEMO_NOPAUSE" ] || read -r -p $'\n   [Enter] next step ... ' _; echo; }
title() { echo; echo "================================================================"; echo "  $1"; echo "================================================================"; }
say()   { echo "   $1"; }
run()   { echo; echo "   \$ $*"; echo; "$@"; }
live()  { echo; echo "   \$ $*"; echo; "$@" | sed -n '/^Policy/p;/Mean wait/p;/^Energy/,/wake-ups/p;/^Simulated/p'; }

title "AEES: Adaptive Error-Aware Energy-Efficient Scheduler"
say "Question: can AEES schedule jobs on a heterogeneous CPU/GPU cluster"
say "with shorter waiting times AND without wasting energy?"
say ""
say "Simulated cluster (cluster_config.py): 8 nodes, 848 cores, 12 GPUs"
say "  CPU1-CPU4 (CPU only), GPU1-GPU2, HYB1-HYB2 (CPU + GPU)"
say "Compared with: FCFS and EASY backfilling (standard baselines)"
pause

# ------------------------------------------------------------
title "STEP 1  Building a realistic workload"
say "Start: use the MIT Supercloud trace (GPU) for CPU and GPU jobs."
say "PROBLEM: all 69,211 MIT CPU-only records had impossible runtimes"
say "         (median 95 days, 97% longer than their own time limit)."
say "SOLUTION: GPU jobs from MIT + CPU jobs from HPC2N, rescaled to"
say "          70% and 90% cluster load. Same jobs for every scheduler."
run grep -E "MIT weeks|HPC2N from|Offered|Total jobs" workloads/workload_summary.txt
pause

# ------------------------------------------------------------
title "STEP 2  Runtime prediction (no look into the future)"
say "Predictors: Enhanced V2 (HPC2N, threshold 225,000 s) and V3 (MIT),"
say "rebuilt to learn ONLY from jobs finished before submission,"
say "tested identical to the original code (0 differences)."
say "FINDING: GPU users overestimate runtimes by days; predictions are"
say "         far closer, but too short about half the time."
run python3 story_tables.py estimates
say ""
say "=> Opportunity: better planning than user estimates."
say "=> Risk: too-short predictions -> UARP-inspired safety margin."
pause

# ------------------------------------------------------------
title "STEP 3  Baselines: FCFS and EASY (90% load)"
say "FCFS: one GPU job waiting at the front blocks everyone behind it."
say "EASY: lets small jobs jump ahead without delaying the first job."
run python3 compare.py results/fcfs_load90 results/easy_7d_load90
say ""
say "=> EASY solves CPU waiting; GPU jobs (only 12 GPUs) still wait long."
pause

# ------------------------------------------------------------
title "STEP 4  AEES node choice (six-policy score, FCFS order)"
say "First try (Option A): plain six-policy score."
say "PROBLEM: AEES put over half of the CPU jobs on GPU/hybrid nodes,"
say "         taking cores the GPU jobs needed -> worse at 90% load."
say "SOLUTION (Option B): CPU jobs try CPU nodes first."
say "         The six-policy formula and weights are unchanged."
run python3 compare.py results/fcfs_load90 results/aees_fcfs_load90 results/aees_fcfs_typed_load90
pause

# ------------------------------------------------------------
title "STEP 5  Full AEES: prediction-based backfilling + safety margin"
say "AEES plans with predictions x adaptive safety margin (learned from"
say "finished jobs, 90% level), capped by the user's estimate."
run python3 compare.py results/easy_7d_load90 results/aees-typed_q0.90_load90
say ""
say "=> Shorter waiting than EASY at 90% load."
say "=> Cost: start times promised to reserved jobs slip more often."
pause

# ------------------------------------------------------------
title "STEP 6  Energy integrated into the scheduler (LIVE RUN)"
say "Power model (energy_sim.py), every value with a source:"
say "  GPU 199 W busy / 17.8 W idle (own RTX A5000 measurement)"
say "  CPU core 7.5 W (Xeon Gold 6248), node base 2.5 W/core (TU Dresden)"
say "  sleep 9 W, sleep after 10 min idle, 10 min wake-up (Slurm, SPARS)"
say "Every scheduler: awake nodes first (Slurm rule)."
say "Running EASY and AEES with power saving now ..."
live python3 simulator.py --workload workloads/workload_load90.csv --policy easy --unlimited-cap 7d \
    --power-save --out results/demo_easy
pause
live python3 simulator.py --workload workloads/workload_load90.csv --predictions workloads/predictions.csv \
    --policy aees-typed --unlimited-cap 7d --power-save --out results/demo_aees
run python3 compare.py results/demo_easy results/demo_aees
say ""
say "PROBLEM: AEES used MORE energy than EASY."
pause

# ------------------------------------------------------------
title "STEP 7  Why? Node-by-node analysis"
say "The energy of the jobs themselves is identical for every scheduler."
say "Energy can only be saved by letting EMPTY nodes sleep."
run python3 story_tables.py nodes results/demo_easy results/demo_aees
say ""
say "=> EASY fills nodes in a fixed order, so some nodes stay empty and sleep."
say "=> AEES's score spreads jobs over all nodes, so few nodes can sleep."
pause

# ------------------------------------------------------------
title "STEP 8  The fix: energy-first packing (LIVE RUN)"
say "AEES now: 1) busy awake nodes of any type first (wake nothing),"
say "          2) among them CPU jobs prefer CPU nodes,"
say "          3) fill the fullest node (ARS), six-policy score breaks ties."
live python3 simulator.py --workload workloads/workload_load90.csv --predictions workloads/predictions.csv \
    --policy aees-typed --unlimited-cap 7d --power-save --energy-first --out results/demo_first
run python3 compare.py results/demo_easy results/demo_aees results/demo_first
pause

# ------------------------------------------------------------
title "STEP 9  Verification on a second, independent time window"
say "Window 2: MIT weeks 28-29, HPC2N from week 60 (no overlap)."
run python3 compare.py results/w2_ps_easy_load90 results/w2_ps_aees_load90 results/w2_ps_aees_pack_load90 \
    results/w2_ps_aees_first_load90
pause

# ------------------------------------------------------------
title "STEP 10  Final result: AEES energy-first vs EASY"
run python3 story_tables.py final
say ""
say "CONCLUSION"
say " - Waiting time: AEES is better at 90% load in both windows"
say "   (-4.5%, -7.9%) and on par with EASY at 70% load."
say " - Energy: AEES stays within about 1-3% of EASY; it is not reliably lower."
say " - The energy-aware design is the best AEES variant in 4 of 4 cases"
say "   (1.4-3.2% less energy than AEES without it)."
say " - Trade-off: promised start times slip more often than with EASY."
say " - Next: larger / heterogeneous cluster, where energy-aware choices"
say "   have more room to save energy."
echo