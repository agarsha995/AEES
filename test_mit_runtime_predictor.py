"""
============================================================
MIT Runtime Predictor Validation
============================================================

Tests the first MIT Enhanced Similar Job Median Predictor
using real jobs from scheduler_data.csv.
============================================================
"""

from mit_supercloud_reader import MITSupercloudReader
from mit_runtime_predictor import MITRuntimePredictor


# ============================================================
# Load MIT Jobs
# ============================================================

print()
print("=" * 60)
print("MIT RUNTIME PREDICTOR TEST")
print("=" * 60)

reader = MITSupercloudReader()

reader.load_data()

jobs = reader.build_jobs()

print()
print("Total MIT jobs :", len(jobs))


# ============================================================
# Keep jobs with valid runtime
# ============================================================

valid_jobs = [

    job for job in jobs

    if job.get("runtime") is not None
    and job["runtime"] > 0

]

print("Valid jobs     :", len(valid_jobs))


# ============================================================
# Create historical predictor
# ============================================================

predictor = MITRuntimePredictor(
    valid_jobs
)


# ============================================================
# Test first 10 real MIT jobs
# ============================================================

print()
print("=" * 60)
print("TESTING REAL MIT JOBS")
print("=" * 60)


test_jobs = valid_jobs[:10]


for job in test_jobs:

    result = predictor.predict(job)

    prediction = result["predicted_runtime"]

    print()
    print("-" * 60)

    # print("Job ID              :", job["id"])

    # print("Resource Type       :", job["resource_type"])

    # print("CPU                 :", job["cpu"])

    # print("GPU                 :", job["gpu"])

    # print("Actual Runtime      :", job["runtime"])

    # print("Predicted Runtime   :", prediction)
    print("Current Job ID      :", job["id"])
    print("CPU                 :", job["cpu"])
    print("GPU                 :", job["gpu"])
    print("Resource Type       :", job["resource_type"])
    print("Predicted Runtime   :", result["predicted_runtime"])
    print("Uncertainty         :", result["uncertainty"])
    print("Relative Uncertainty:", result["relative_uncertainty"])
    print("Confidence          :", result["confidence"])
    print("Similar Jobs        :", result["similar_jobs"])
    print("Prediction Level    :", result["prediction_level"])


    if prediction is not None:

        error = abs(
            prediction - job["runtime"]
        )

        print(
            "Absolute Error      :",
            round(error, 2)
        )

    else:

        print(
            "Absolute Error      : Prediction unavailable"
        )


# ============================================================
# Completion
# ============================================================

print()
print("=" * 60)
print("MIT RUNTIME PREDICTOR TEST COMPLETED")
print("=" * 60)
