#!/bin/bash
set -e
python3 test_energy.py | tail -1
for L in 70 90; do
  W=workloads/workload_load$L.csv; PR=workloads/predictions.csv
  for OPT in energy-pack energy-first; do
    python3 simulator.py --workload $W --predictions $PR --policy aees-typed --unlimited-cap 7d \
        --power-save --$OPT --out results/ps_aees_${OPT}_load$L > /dev/null
    echo "done: $OPT, load $L"
  done
done
for f in results/ps_*/metrics.txt; do echo "=== $f"; cat "$f"; done > energy_results.txt
for f in results/ps_*/nodes.csv;   do echo "=== $f"; cat "$f"; done > energy_nodes.txt
echo "Upload energy_results.txt and energy_nodes.txt"
