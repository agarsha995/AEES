
"""
============================================================
AEES Version 0.6

File:
main_scheduler.py

Purpose
-------
Main controller of the Adaptive Error-aware
Energy-efficient Scheduler (AEES).

Workflow

1. Load HPC2N jobs
2. Build workload profile
3. Predict runtime
4. Analyze job
5. Find feasible nodes
6. Calculate AEES Score
7. Select best node
8. Allocate job

============================================================
"""

# ============================================================
# Imports
# ============================================================

import random

from read_hpc2n import jobs

from workload_analysis import WorkloadAnalyzer

from adaptive_scheduler import AdaptiveScheduler

from runtime_predictor import EnhancedSimilarJobMedianPredictor


# ============================================================
# Reproducibility
# ============================================================

random.seed(42)


# ============================================================
# Experimental Configuration
# ============================================================

NUMBER_OF_JOBS = 100


# ============================================================
# Select Experimental Jobs
# ============================================================

selected_jobs = random.sample(

    jobs,

    NUMBER_OF_JOBS

)


# ============================================================
# Historical Database
# ============================================================

history = []


# ============================================================
# Create Components
# ============================================================

analyzer = WorkloadAnalyzer(jobs)

workload_profile = analyzer.build_workload_profile()

scheduler = AdaptiveScheduler()

predictor = EnhancedSimilarJobMedianPredictor()


# ============================================================
# Start AEES
# ============================================================

print()

print("=" * 70)
print("AEES VERSION 0.6")
print("Adaptive Error-aware Energy-efficient Scheduler")
print("=" * 70)

print()

print("Selected Jobs :", len(selected_jobs))

print()


# ============================================================
# Schedule Every Job
# ============================================================

for job in selected_jobs:

    # Current scheduler time
    current_time = job["submit_time"]

# Release completed jobs
    scheduler.release_finished_jobs(current_time)

    # --------------------------------------------------------
    # Runtime Prediction
    # --------------------------------------------------------

    # predicted_runtime = predictor.predict(

    #     job,

    #     history

    # )

    # job["predicted_runtime"] = predicted_runtime

    # --------------------------------------------------------
    # Runtime Prediction
    # --------------------------------------------------------

    prediction = predictor.predict_with_confidence(
    job,
    history
    )

    predicted_runtime = prediction["predicted_runtime"]

    job["predicted_runtime"] = predicted_runtime

    job["prediction_uncertainty"] = prediction["uncertainty"]

    job["prediction_confidence"] = prediction["confidence"]

    # --------------------------------------------------------
    # Analyze Job
    # --------------------------------------------------------

    analysis = scheduler.analyze_job(

        job,

        workload_profile

    )


    # --------------------------------------------------------
    # Find Feasible Nodes
    # --------------------------------------------------------

    feasible_nodes = scheduler.find_feasible_nodes(

        job,

        analysis["preferred_resource"]

    )


    # --------------------------------------------------------
    # Evaluate Nodes
    # --------------------------------------------------------

    evaluated_nodes = scheduler.evaluate_nodes(

        job,

        feasible_nodes

    )


    # --------------------------------------------------------
    # Select Best Node
    # --------------------------------------------------------

    selected = scheduler.select_best_node(

        evaluated_nodes

    )


    print()

    print("=" * 70)

    # print("Job ID              :", job["id"])

    # print("CPU Required        :", job["cpu"])

    # print("Predicted Runtime   :", round(predicted_runtime, 2), "sec")

    # print("Job Size            :", analysis["job_size"])

    # print("Runtime Class       :", analysis["runtime_class"])

    # print("Preferred Resource  :", analysis["preferred_resource"])

    # print("======================================================================")
    print("Job ID                  :", job["id"])
    print("CPU Required            :", job["cpu"])
    print("Predicted Runtime       :", round(job["predicted_runtime"], 2), "sec")
    print("Prediction Uncertainty  :", round(job["prediction_uncertainty"], 2), "sec")
    print("Prediction Confidence   :", round(job["prediction_confidence"], 3))
    print("Job Size                :", analysis["job_size"])
    print("Runtime Class           :", analysis["runtime_class"])
    print("Preferred Resource      :", analysis["preferred_resource"])
    print("======================================================================")

    print("=" * 70)

    print()

    if selected is None:

        print("No feasible node found.")

        continue


    # --------------------------------------------------------
    # Node Evaluation
    # --------------------------------------------------------

    print("{:<8} {:>8} {:>8} {:>8} {:>8} {:>8} {:>8} {:>8}".format(
            "Node",
            "ARS",
            "ALBS",
            "Util",
            "RAS",
            "RPS",
            "EAS",
            "AEES"
        ))

    print("-" * 70)

    for item in evaluated_nodes:

        print("{:<8} {:>8.2f} {:>8.2f} {:>8.2f} {:>8.2f} {:>8.2f} {:>8.2f} {:>8.3f}".format(
            item["node"].node_id,
            item["cpu_fit_score"],        # ARS
            item["load_balance_score"],   # ALBS
            item["utilization_score"],    # Util
            item["runtime_score"],        # RAS
            item["rps_score"],            # RPS
            item["eas_score"],            # EAS
            item["aees_score"]            # AEES
        ))


    # --------------------------------------------------------
    # Allocate Job
    # --------------------------------------------------------

    scheduler.allocate_job(

    job,

    selected["node"],

    current_time

    )


    print()

    print("Selected Node :", selected["node"].node_id)

    print("AEES Score    :", round(selected["aees_score"], 3))

    print()

    history.append(job)


# ============================================================
# End
# ============================================================

print()

print("=" * 70)

print("AEES Scheduling Completed")

print("=" * 70)