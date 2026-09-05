import random
import io
from contextlib import redirect_stdout
from statistics import mean

from mit_supercloud_reader import MITSupercloudReader
from mit_runtime_predictor import MITRuntimePredictor


# --------------------------------------------------
# STEP 4A — Prediction Error Metrics
# --------------------------------------------------

# Load MIT workload
reader = MITSupercloudReader(
    "scheduler_data.csv",
    "dcgm.csv"
)

mit_jobs = reader.build_jobs()
reader.attach_gpu_metrics()

# Only jobs with valid runtime
valid_jobs = [
    job for job in mit_jobs
    if job.get("runtime") is not None
    and job.get("runtime") > 0
]

# Same controlled 20-job workload used in Step 3
random.seed(42)
workload = random.sample(valid_jobs, 20)

# Predictor
predictor = MITRuntimePredictor(mit_jobs)

errors = []
relative_errors = []

print("=" * 70)
print("STEP 4A — PREDICTION ERROR METRICS")
print("=" * 70)

for job in workload:

    # Suppress predictor's internal debug output
    with redirect_stdout(io.StringIO()):
        prediction = predictor.predict(job)

    predicted = prediction.get("predicted_runtime")
    actual = job.get("runtime")

    if predicted is None or actual is None or actual <= 0:
        continue

    error = abs(predicted - actual)
    relative_error = (error / actual) * 100

    errors.append(error)
    relative_errors.append(relative_error)

    print(
        f"Job {job['id']} | "
        f"Actual: {actual:.2f}s | "
        f"Predicted: {predicted:.2f}s | "
        f"Error: {error:.2f}s | "
        f"Relative Error: {relative_error:.2f}%"
    )


# --------------------------------------------------
# Summary
# --------------------------------------------------

print("\n" + "-" * 70)
print("PREDICTION METRICS SUMMARY")
print("-" * 70)

print(f"Jobs tested          : {len(workload)}")
print(f"Predictions available: {len(errors)}")
print(f"Predictions missing  : {len(workload) - len(errors)}")

if errors:
    print(f"MAE                  : {mean(errors):.2f} seconds")
    print(f"Mean Relative Error  : {mean(relative_errors):.2f}%")
    print(f"Minimum Error        : {min(errors):.2f} seconds")
    print(f"Maximum Error        : {max(errors):.2f} seconds")

print("\nSTEP 4A COMPLETED")
