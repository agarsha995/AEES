from resource_model import Node
from policies import error_aware_scheduling


# ============================================================
# TEST RESOURCES
# ============================================================

cpu_node = Node(
    "CPU1",
    "CPU",
    32,
    0,
    128
)

gpu_node = Node(
    "GPU1",
    "GPU",
    32,
    2,
    128
)


# Create different available resources

cpu_node.available_cpu = 24

gpu_node.available_cpu = 16
gpu_node.available_gpu = 1


# ============================================================
# TEST 1 — HIGH CONFIDENCE CPU JOB
# ============================================================

high_conf_cpu = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0,
    "prediction_confidence": 0.95
}

score = error_aware_scheduling(
    high_conf_cpu,
    cpu_node
)

print("=" * 60)
print("TEST 1 — HIGH CONFIDENCE CPU JOB")
print("=" * 60)

print("Prediction Confidence :", high_conf_cpu["prediction_confidence"])
print("EAS Score             :", round(score, 6))


# ============================================================
# TEST 2 — LOW CONFIDENCE CPU JOB
# ============================================================

low_conf_cpu = {
    "id": "J2",
    "cpu": 8,
    "gpu": 0,
    "prediction_confidence": 0.40
}

score = error_aware_scheduling(
    low_conf_cpu,
    cpu_node
)

print()
print("=" * 60)
print("TEST 2 — LOW CONFIDENCE CPU JOB")
print("=" * 60)

print("Prediction Confidence :", low_conf_cpu["prediction_confidence"])
print("EAS Score             :", round(score, 6))


# ============================================================
# TEST 3 — GPU JOB
# ============================================================

gpu_job = {
    "id": "J3",
    "cpu": 0,
    "gpu": 1,
    "prediction_confidence": 0.80
}

score = error_aware_scheduling(
    gpu_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 3 — GPU JOB")
print("=" * 60)

print("Prediction Confidence :", gpu_job["prediction_confidence"])
print("EAS Score             :", round(score, 6))


# ============================================================
# TEST 4 — CPU + GPU JOB
# ============================================================

hybrid_job = {
    "id": "J4",
    "cpu": 8,
    "gpu": 1,
    "prediction_confidence": 0.80
}

score = error_aware_scheduling(
    hybrid_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 4 — CPU + GPU JOB")
print("=" * 60)

print("Prediction Confidence :", hybrid_job["prediction_confidence"])
print("EAS Score             :", round(score, 6))


# ============================================================
# TEST 5 — INSUFFICIENT GPU
# ============================================================

insufficient_gpu = {
    "id": "J5",
    "cpu": 0,
    "gpu": 3,
    "prediction_confidence": 0.95
}

score = error_aware_scheduling(
    insufficient_gpu,
    gpu_node
)

print()
print("=" * 60)
print("TEST 5 — INSUFFICIENT GPU")
print("=" * 60)

print("EAS Score             :", round(score, 6))
print("Expected              : 0.0")


# ============================================================
# TEST 6 — SCORE RANGE
# ============================================================

scores = [
    error_aware_scheduling(high_conf_cpu, cpu_node),
    error_aware_scheduling(low_conf_cpu, cpu_node),
    error_aware_scheduling(gpu_job, gpu_node),
    error_aware_scheduling(hybrid_job, gpu_node),
    error_aware_scheduling(insufficient_gpu, gpu_node)
]

print()
print("=" * 60)
print("TEST 6 — SCORE RANGE")
print("=" * 60)

for score in scores:

    result = (
        "PASS"
        if 0.0 <= score <= 1.0
        else "FAIL"
    )

    print(f"{score:.6f} → {result}")


print()
print("=" * 60)
print("EAS HETEROGENEOUS TEST COMPLETED")
print("=" * 60)