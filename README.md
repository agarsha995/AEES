# AEES Scheduler

## Adaptive Error-aware Energy-efficient Scheduler

AEES is a proposed HPC scheduling framework that integrates:

- Adaptive Scheduling (ASA)
- Uncertainty-aware Runtime Prediction (UARP)
- Energy-efficient Co-Scheduling (EcoSched)

The scheduler aims to optimize resource utilization in heterogeneous CPU-GPU environments while improving reliability through error-aware monitoring and adaptive re-scheduling.

---

## Project Goals

- Reduce waiting time
- Reduce makespan
- Improve CPU/GPU utilization
- Reduce energy consumption
- Detect scheduling errors
- Support adaptive re-scheduling

---

## Current Development Stage

Phase 1: Scheduler Prototype

Features:

- Job submission
- Job classification
- CPU/GPU node assignment
- Basic scheduling logic

Future Features:

- Runtime prediction
- Uncertainty estimation
- Energy-aware scheduling
- Error-aware monitoring
- Adaptive re-scheduling

---

## Environment

Python Version:

```
Python 3.12
```

Packages:

```bash
pip install numpy pandas matplotlib simpy
```

---

## Project Structure

```text
AEES/
│
├── README.md
├── scheduler.py
├── jobs/
├── results/
├── plots/
└── venv/
```

---

## First Test

Run:

```bash
python scheduler.py
```

Expected Output:

```text
J1 -> CPU1
J2 -> GPU1
J3 -> HYB1
```

---

## Thesis Topic

Adaptive Error-aware Energy-efficient Scheduler (AEES) for Resource Optimization in Heterogeneous HPC Systems.

