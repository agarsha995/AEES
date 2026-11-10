# AEES: Adaptive Error-Aware Energy-Efficient Scheduler

Code of the Master's thesis
**"A Lightweight Adaptive Error-Aware Energy-efficient Scheduling Approach for Improving Job Duration and Resource Utilization in HPC Systems"**
Agarsha Merin John Thettayil, MSc High Performance Computing and Quantum Computing,
Technische Hochschule Deggendorf. Supervisor: Prof. Dr. Rui Li.

AEES is a lightweight scheduler for HPC clusters with CPU, GPU and hybrid CPU-GPU nodes. It needs no training phase.

- **Runtime prediction:** predicts each job's runtime from jobs that have already finished, and gives every prediction a confidence.
- **Adaptive safety margin:** enlarges each prediction by a margin learned while the system runs. The margin is the 90% quantile of the last 500 actual/predicted runtime ratios.
- **Backfilling:** plans EASY-style backfilling with these estimates instead of the users' runtime limits.
- **Node choice:** chooses a node with a fixed six-policy score:
  `0.25 ARS + 0.18 ALBS + 0.12 Util + 0.18 RAS + 0.12 RPS + 0.15 EAS`
- **CPU jobs on CPU nodes first** (Option B), so that GPU nodes stay free for GPU jobs.
- **Energy-first placement:** fills nodes that are already awake, so that empty nodes can sleep. No energy term is added to the score.

The ideas behind it come from the literature: the safety margin from UARP, the online learning of the margin from ASA, and energy-aware placement from EcoSched and node-centric scheduling. AEES itself is a new combination for heterogeneous clusters.

---

## Main results

The results come from a trace-driven simulation of a cluster with 8 nodes, 848 cores and 12 GPUs. The workload is real GPU jobs from MIT Supercloud plus CPU jobs from HPC2N, in three time windows at 70% and 90% load. Power saving is on.

Mean change of AEES (energy-first) compared with EASY backfilling over the six cases:

| Metric | Change vs EASY |
|---|---|
| Median error of runtime estimates | **-48.0%** (better in all six cases) |
| Mean bounded slowdown | **-5.4%** |
| Mean waiting time | **-2.6%** (up to -7.9% at 90% load) |
| Total energy | +0.2% on average; -1.4% at 90% load |
| Makespan, throughput, utilisation | within ±0.1% |

- **Energy-first vs plain AEES:** energy-first placement uses 3.0% less energy than AEES without it.
- **Comparison with other approaches:** AEES was also compared with simplified UARP-, ASA- and EcoSched-style versions in the same simulator. It had the lowest slowdown and, together with the ASA-style version, the shortest waits.
- **Main weakness:** reserved jobs start later than promised more often than with EASY.

---

## Requirements

- Python 3.10 or newer
- Packages:

```bash
pip install numpy pandas matplotlib
```

### Data (not included in this repository)

Put both files in the main folder:

| File | Content | Source |
|---|---|---|
| `scheduler_data.csv` | MIT Supercloud scheduler records (GPU jobs) | https://supercloud.mit.edu/ (MIT Supercloud Dataset) |
| `HPC2N-2002-2.2-cln.swf` | HPC2N trace (CPU jobs) | https://www.cs.huji.ac.il/labs/parallel/workload/l_hpc2n/ |

The original data files are never changed. All scripts write new files.

---

## Project structure

### Original AEES modules (unchanged)

| File | Content |
|---|---|
| `policies.py` | The six policies (ARS, ALBS, Util, RAS, RPS, EAS) and the AEES score |
| `adaptive_scheduler.py` | Adaptive scheduling layer: job type, feasible nodes, scoring, node choice |
| `cluster_config.py` | The 8-node cluster: CPU1-4, GPU1-2, HYB1-2 |
| `resource_model.py` | Compute node and cluster classes |
| `energy_model.py` | Energy utilities |
| `runtime_predictor.py` | HPC2N runtime predictors (Enhanced V2 with confidence) |
| `mit_runtime_predictor.py` | MIT Supercloud runtime predictor (V3) |

`original_checksums.txt` holds the checksums that show these files were not modified by the simulation work.

### Simulation

| File | Content |
|---|---|
| `workload_builder.py` | Builds the mixed MIT + HPC2N workload for one time window at 70% and 90% load |
| `predictors_sim.py` | Runtime predictions for every job, from finished jobs only |
| `simulator.py` | Event-driven trace simulator (queue, nodes, power states, energy) |
| `policies_sim.py` | FCFS, EASY and AEES policies for the simulator |
| `baselines_sim.py` | UARP-style, ASA-style and EcoSched-style versions |
| `energy_sim.py` | Node power model (RTX A5000 values measured for this thesis) |
| `metrics.py` | Waiting time, slowdown, makespan, throughput, utilisation, energy, estimate error |

### Experiments and analysis

| File | Content |
|---|---|
| `metrics_table.py` | All metrics for FCFS, EASY and AEES in the three windows |
| `run_baselines.py` | Comparison with the UARP-, ASA- and EcoSched-style versions |
| `run_extras.py` | Margin test, margin over time, wasted capacity |
| `estimate_errors_fixed.py` | Runtime estimate errors on the same jobs for every scheduler |
| `final_metrics_vs_easy.py` | All metrics of AEES (energy-first) compared with EASY |
| `gpu_only_variant.py` | Test with all three job types (CPU-only, GPU-only, CPU+GPU) |
| `compare.py`, `story_tables.py` | Small comparison tables |
| `plot_margin_over_time.py` | Figure of the adaptive margin over time |


### Tests

`test_*.py`: tests for the simulator, EASY, AEES, energy, predictors, the reference versions and the extra analyses.

---

## How to run

All commands are run inside the main folder.

**1. Build the workloads** (window 1; windows 2 and 3 use other weeks):

```bash
python3 workload_builder.py --mit-weeks 24 25 --hpc2n-start-week 26 --out workloads
```

| Window | MIT weeks | HPC2N start week |
|---|---|---|
| W1 | 24-25 | 26 |
| W2 | 28-29 | 60 |
| W3 | 32-33 | 100 |

**2. Predict the runtimes:**

```bash
python3 predictors_sim.py --workload workloads/workload_load70.csv --out workloads/predictions.csv
```

**3. Run one simulation**, for example AEES with energy-first placement and power saving at 90% load:

```bash
python3 simulator.py --workload workloads/workload_load90.csv \
    --predictions workloads/predictions.csv \
    --policy aees-typed --power-save --energy-first \
    --out results/ps_aees_energy-first_load90
```

**Policies:**
- `fcfs`, `easy`, `aees`, `aees-typed`
- `uarp-style`, `asa-style`, `ecosched-style`

**4. Run all experiments of the thesis:**

```bash
python3 metrics_table.py --parallel 3      # FCFS, EASY, AEES in all windows
python3 run_baselines.py --parallel 3      # comparison with the reference versions
python3 run_extras.py --parallel 3         # margin test and wasted capacity
python3 estimate_errors_fixed.py           # estimate errors (reads existing runs)
python3 final_metrics_vs_easy.py           # final comparison with EASY (reads existing runs)
```

Existing runs are reused, so every script can be restarted.

**5. Run the tests:**

```bash
python3 test_simulator.py
python3 test_baselines.py
python3 test_extras.py
```

---

## Results

Every run writes a folder `results/<name>/` with:

- `metrics.json`: all metrics of the run
- `jobs.csv`: start, end, node and estimate of every job
- `nodes.csv`: energy and sleep time of every node

The analysis scripts write readable tables: `metrics_table.txt`, `baselines_results.txt`, `extras_results.txt`, `estimate_errors_fixed.txt` and `final_metrics.txt`.

---

## Limitations

- The results come from simulation with a power model, not from a real cluster.
- The simulated cluster has 8 nodes.
- One GPU runs one job at a time; GPU sharing (MIG/MPS) is future work.
- The UARP-, ASA- and EcoSched-style versions are simplified and keep only each approach's main idea.
