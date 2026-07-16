# """
# ============================================================
# AEES Version 0.6

# File:
# main_scheduler.py

# Purpose:
# Main controller of the Adaptive Error-aware and
# Energy-efficient Scheduler (AEES).

# Workflow

# 1. Load HPC2N jobs
# 2. Predict runtime
# 3. Schedule jobs
# 4. Allocate resources
# 5. Display scheduling results

# ============================================================
# """

# # ============================================================
# # Import Required Modules
# # ============================================================

# import random

# from read_hpc2n import jobs

# from cluster_config import cluster

# from adaptive_scheduler import AdaptiveScheduler

# # Runtime predictor
# # (Change this if your class name is different)

# # from runtime_predictor import SimilarJobMedianPlusPredictor
# from runtime_predictor import EnhancedSimilarJobMedianPredictor


# # ============================================================
# # Reproducibility
# # ============================================================

# random.seed(42)


# # ============================================================
# # Create Scheduler
# # ============================================================

# scheduler = AdaptiveScheduler()


# # ============================================================
# # Create Runtime Predictor
# # ============================================================

# # predictor = SimilarJobMedianPlusPredictor()
# predictor = EnhancedSimilarJobMedianPredictor()


# # ============================================================
# # Select Experimental Jobs
# # ============================================================

# # NUMBER_OF_JOBS = 100

# # selected_jobs = random.sample(
# #     jobs,
# #     NUMBER_OF_JOBS
# # )
# NUMBER_OF_JOBS = 100

# selected_jobs = random.sample(
#     jobs,
#     NUMBER_OF_JOBS
# )


# # ============================================================
# # Historical Database
# # ============================================================

# # history = []
# # ============================================================
# # Historical Database
# # ============================================================

# # Use all remaining jobs as historical data

# history = []

# for h in jobs:

#     if h not in selected_jobs:

#         history.append(h)

# print("Historical Jobs :", len(history))

# # ============================================================
# # Start AEES
# # ============================================================

# print()

# print("=" * 70)
# print("AEES VERSION 0.6")
# print("Adaptive Scheduling Framework")
# print("=" * 70)

# print()

# print("Total Selected Jobs :", len(selected_jobs))

# print()


# # ============================================================
# # Process Every Job
# # ============================================================

# for job in selected_jobs:

#     # --------------------------------------------------------
#     # Runtime Prediction
#     # --------------------------------------------------------

#     predicted_runtime = predictor.predict(
#         job,
#         history
#     )

#     job["predicted_runtime"] = predicted_runtime

#     # --------------------------------------------------------
#     # Find Candidate Nodes
#     # --------------------------------------------------------

# #     candidate_nodes = scheduler.find_feasible_nodes(job)

# #     evaluated_nodes = scheduler.evaluate_nodes(

# #     job,

# #     candidate_nodes

# # )

# #     print("-" * 60)

# #     print("Job ID :", job["id"])

# #     print("Required CPU :", job["cpu"])

# #     print("Predicted Runtime :", predicted_runtime)

# #     print()

# #     print("Candidate Nodes")

# #     if len(candidate_nodes) == 0:

# #         print("No feasible node found.")

# #     else:

# #         for node in candidate_nodes:

# #             print(
# #                 node.node_id,
# #                 "(",
# #                 node.node_type,
# #                 ")"
# #             )

# #     print()

# #     # --------------------------------------------------------
# #     # Update History
# #     # --------------------------------------------------------

# #     # history.append(job)


# # print()

# # # print("=" * 70)
# # # print("END OF AEES VERSION 0.6")
# # # print("=" * 70)

# candidate_nodes = scheduler.find_feasible_nodes(job)

# # --------------------------------------------------------
# # Evaluate Feasible Nodes
# # --------------------------------------------------------

# evaluated_nodes = scheduler.evaluate_nodes(
#     job,
#     candidate_nodes
# )

# best_node = scheduler.select_best_node(
#     evaluated_nodes,
#     job
# )

# print("-" * 70)

# print("Job ID :", job["id"])

# print("Required CPU :", job["cpu"])

# print("Predicted Runtime :", predicted_runtime)

# print()

# # If no feasible node exists
# if len(candidate_nodes) == 0:

#     print("No feasible node found.")

# else:

#     print("=" * 70)
#     print("AEES NODE EVALUATION")
#     print("=" * 70)

#     print()

#     print("{:<8} {:>10} {:>12} {:>12} {:>12}".format(
#         "Node",
#         "CPU",
#         "Util",
#         "Runtime",
#         "AEES"
#     ))

#     print("-" * 70)

#     for item in evaluated_nodes:

#         print(
#             "{:<8} {:>10.2f} {:>12.2f} {:>12.2f} {:>12.3f}".format(
#                 item["node"].node_id,
#                 item["cpu_score"],
#                 item["utilization_score"],
#                 item["runtime_score"],
#                 item["adaptive_score"]
#             )
#         )

# print()


# print("Selected Node :", best_node["node"].node_id)

# print("Adaptive Score :", round(
#     best_node["adaptive_score"],
#     3
# ))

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

    predicted_runtime = predictor.predict(

        job,

        history

    )

    job["predicted_runtime"] = predicted_runtime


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

    print("Job ID              :", job["id"])

    print("CPU Required        :", job["cpu"])

    print("Predicted Runtime   :", round(predicted_runtime, 2), "sec")

    print("Job Size            :", analysis["job_size"])

    print("Runtime Class       :", analysis["runtime_class"])

    print("Preferred Resource  :", analysis["preferred_resource"])

    print("=" * 70)

    print()

    if selected is None:

        print("No feasible node found.")

        continue


    # --------------------------------------------------------
    # Node Evaluation
    # --------------------------------------------------------

    print("{:<8} {:>10} {:>12} {:>12} {:>12}".format(

        "Node",

        "CPU Fit",

        "Util",

        "Runtime",

        "AEES"

    ))

    print("-" * 70)

    for item in evaluated_nodes:

        print(

            "{:<8} {:>10.2f} {:>12.2f} {:>12.2f} {:>12.3f}".format(

                item["node"].node_id,

                item["cpu_fit_score"],

                item["utilization_score"],

                item["runtime_score"],

                item["aees_score"]

            )

        )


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