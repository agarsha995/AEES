import random
import io
from contextlib import redirect_stdout
from mit_supercloud_reader import MITSupercloudReader
from mit_runtime_predictor import MITRuntimePredictor
from adaptive_scheduler import AdaptiveScheduler


# ============================================================
# STEP 3 — MIT WORKLOAD → RUNTIME PREDICTOR → AEES
# ============================================================

print()
print("=" * 70)
print("STEP 3: MIT WORKLOAD → REAL PREDICTOR → AEES")
print("=" * 70)


# ------------------------------------------------------------
# Load MIT jobs
# ------------------------------------------------------------

reader = MITSupercloudReader(
    "scheduler_data.csv",
    "dcgm.csv"
)

mit_jobs = reader.build_jobs()


# ------------------------------------------------------------
# Keep jobs with valid actual runtime
# ------------------------------------------------------------

valid_jobs = [
    job for job in mit_jobs
    if job.get("runtime") is not None
    and job.get("runtime") > 0
]


print()
print("Total MIT jobs :", len(mit_jobs))
print("Valid jobs     :", len(valid_jobs))


# ------------------------------------------------------------
# Randomly select 20 jobs
# Fixed seed makes experiment reproducible
# ------------------------------------------------------------

random.seed(42)

workload = random.sample(
    valid_jobs,
    20
)


print()
print("Selected workload size:", len(workload))


# ------------------------------------------------------------
# Create predictor and AEES scheduler
# ------------------------------------------------------------

predictor = MITRuntimePredictor(mit_jobs)
scheduler = AdaptiveScheduler()


# ------------------------------------------------------------
# Process workload
# ------------------------------------------------------------

results = []


for job in workload:

    job = job.copy()

    with redirect_stdout(io.StringIO()):
        prediction = scheduler.apply_runtime_prediction(
            job,
            predictor
        )


    print()
    print("-" * 70)
    print("Job ID:", job["id"])
    print("CPU:", job["cpu"])
    print("GPU:", job["gpu"])
    print("Resource Type:", job["resource_type"])
    print("Actual Runtime:", job["runtime"])
    print("Predicted Runtime:", prediction["predicted_runtime"])
    print("Confidence:", prediction["confidence"])


    # --------------------------------------------------------
    # Skip jobs for which predictor has no prediction
    # --------------------------------------------------------

    if prediction["predicted_runtime"] is None:

        print("AEES Decision: Prediction unavailable")

        results.append({
            "job_id": job["id"],
            "actual_runtime": job["runtime"],
            "predicted_runtime": None,
            "confidence": 0.0,
            "selected_node": None,
            "aees_score": None
        })

        continue


    # --------------------------------------------------------
    # AEES analysis
    # --------------------------------------------------------

    analysis = scheduler.analyze_job(
        job,
        {
            "runtime_statistics": {
                "q1": 1.0,
                "q3": 10000.0
            }
        }
    )


    # --------------------------------------------------------
    # Determine resource type
    # --------------------------------------------------------

    resource_type = scheduler.determine_resource_type(
        job
    )


    # --------------------------------------------------------
    # Find feasible heterogeneous nodes
    # --------------------------------------------------------

    feasible_nodes = scheduler.find_feasible_nodes(
        job,
        resource_type
    )


    if not feasible_nodes:

        print("AEES Decision: No feasible node")

        results.append({
            "job_id": job["id"],
            "actual_runtime": job["runtime"],
            "predicted_runtime": prediction["predicted_runtime"],
            "confidence": prediction["confidence"],
            "selected_node": None,
            "aees_score": None
        })

        continue


    # --------------------------------------------------------
    # Evaluate nodes
    # --------------------------------------------------------

    evaluated_nodes = scheduler.evaluate_nodes(
        job,
        feasible_nodes
    )


    selected = scheduler.select_best_node(
        evaluated_nodes
    )


    selected_node = selected["node"].node_id
    aees_score = selected["aees_score"]


    print("Selected Node:", selected_node)
    print("AEES Score:", round(aees_score, 3))


    # --------------------------------------------------------
    # Store result
    # --------------------------------------------------------

    results.append({
        "job_id": job["id"],
        "actual_runtime": job["runtime"],
        "predicted_runtime": prediction["predicted_runtime"],
        "confidence": prediction["confidence"],
        "selected_node": selected_node,
        "aees_score": aees_score
    })


# ============================================================
# Summary
# ============================================================

predicted_jobs = [
    r for r in results
    if r["predicted_runtime"] is not None
]


print()
print("=" * 70)
print("STEP 3 WORKLOAD SUMMARY")
print("=" * 70)

print("Jobs selected        :", len(results))
print("Predictions available:", len(predicted_jobs))
print(
    "Predictions missing  :",
    len(results) - len(predicted_jobs)
)

print()
print("STEP 3 COMPLETED")
print("=" * 70)

