#!/bin/bash
# ============================================================
# AEES Simulation: second evaluation window
#
#   MIT GPU jobs  : weeks 28-29  (first window: 24-25)
#   HPC2N CPU jobs: from week 60 (first window: from 26, no overlap)
#   Loads         : 70% and 90%
#   Same schedulers, settings and power model as the first window.
# ============================================================
set -e                                            # stop at the first error

OUT=workloads_w2                                  # separate folder: the first window stays untouched
python3 workload_builder.py --mit-csv scheduler_data.csv --swf HPC2N-2002-2.2-cln.swf \
    --mit-weeks 28 29 --hpc2n-start-week 60 --loads 0.7 0.9 --out $OUT > /dev/null
echo "workload built: $OUT/workload_summary.txt"

python3 predictors_sim.py --workload $OUT/workload_load70.csv --mit-csv scheduler_data.csv \
    --hpc2n-pool $OUT/hpc2n_pool.csv --out $OUT/predictions.csv > /dev/null
echo "predictions done: $OUT/predictions_summary.txt"

for L in 70 90; do
  W=$OUT/workload_load$L.csv; PR=$OUT/predictions.csv; R=results/w2
  # without power saving (waiting-time comparison, as in the first window)
  python3 simulator.py --workload $W --policy fcfs --out ${R}_fcfs_load$L > /dev/null
  python3 simulator.py --workload $W --policy easy --unlimited-cap 7d --out ${R}_easy_load$L > /dev/null
  python3 simulator.py --workload $W --predictions $PR --policy aees-typed --unlimited-cap 7d \
      --out ${R}_aees_load$L > /dev/null
  # with power saving (energy comparison)
  python3 simulator.py --workload $W --policy fcfs --power-save --out ${R}_ps_fcfs_load$L > /dev/null
  python3 simulator.py --workload $W --policy easy --unlimited-cap 7d --power-save \
      --out ${R}_ps_easy_load$L > /dev/null
  python3 simulator.py --workload $W --predictions $PR --policy aees-typed --unlimited-cap 7d \
      --power-save --out ${R}_ps_aees_load$L > /dev/null
  python3 simulator.py --workload $W --predictions $PR --policy aees-typed --unlimited-cap 7d \
      --power-save --energy-pack --out ${R}_ps_aees_pack_load$L > /dev/null
  python3 simulator.py --workload $W --predictions $PR --policy aees-typed --unlimited-cap 7d \
      --power-save --energy-first --out ${R}_ps_aees_first_load$L > /dev/null
  echo "load $L% done"
done

{
  echo "=== WORKLOAD";    cat $OUT/workload_summary.txt
  echo; echo "=== PREDICTIONS"; cat $OUT/predictions_summary.txt
  for L in 70 90; do
    echo; echo "=== WINDOW 2, LOAD $L%"
    python3 compare.py results/w2_*_load$L
  done
} > window2_results.txt
cat window2_results.txt
echo
echo "Upload window2_results.txt"