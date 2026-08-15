from resource_model import Node
from policies import runtime_aware_scheduling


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


# ============================================================
# TEST 1 — SHORT CPU JOB
# ============================================================

short_cpu_job = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0,
    "predicted_runtime": 300
}

score = runtime_aware_scheduling(
    short_cpu_job,
    cpu_node
)

print("=" * 60)
print("TEST 1 — SHORT CPU JOB")
print("=" * 60)

print("Predicted Runtime :", 300)
print("RAS Score         :", round(score, 6))


# ============================================================
# TEST 2 — MEDIUM CPU JOB
# ============================================================

medium_cpu_job = {
    "id": "J2",
    "cpu": 8,
    "gpu": 0,
    "predicted_runtime": 1800
}

score = runtime_aware_scheduling(
    medium_cpu_job,
    cpu_node
)

print()
print("=" * 60)
print("TEST 2 — MEDIUM CPU JOB")
print("=" * 60)

print("Predicted Runtime :", 1800)
print("RAS Score         :", round(score, 6))


# ============================================================
# TEST 3 — LONG CPU JOB
# ============================================================

long_cpu_job = {
    "id": "J3",
    "cpu": 8,
    "gpu": 0,
    "predicted_runtime": 7200
}

score = runtime_aware_scheduling(
    long_cpu_job,
    cpu_node
)

print()
print("=" * 60)
print("TEST 3 — LONG CPU JOB")
print("=" * 60)

print("Predicted Runtime :", 7200)
print("RAS Score         :", round(score, 6))


# ============================================================
# TEST 4 — GPU-ONLY JOB
# ============================================================

gpu_job = {
    "id": "J4",
    "cpu": 0,
    "gpu": 1,
    "predicted_runtime": 1800
}

score = runtime_aware_scheduling(
    gpu_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 4 — GPU-ONLY JOB")
print("=" * 60)

print("Predicted Runtime :", 1800)
print("RAS Score         :", round(score, 6))


# ============================================================
# TEST 5 — CPU + GPU JOB
# ============================================================

hybrid_job = {
    "id": "J5",
    "cpu": 8,
    "gpu": 1,
    "predicted_runtime": 1800
}

score = runtime_aware_scheduling(
    hybrid_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 5 — CPU + GPU JOB")
print("=" * 60)

print("Predicted Runtime :", 1800)
print("RAS Score         :", round(score, 6))


# ============================================================
# TEST 6 — SCORE RANGE
# ============================================================

scores = [
    runtime_aware_scheduling(short_cpu_job, cpu_node),
    runtime_aware_scheduling(medium_cpu_job, cpu_node),
    runtime_aware_scheduling(long_cpu_job, cpu_node),
    runtime_aware_scheduling(gpu_job, gpu_node),
    runtime_aware_scheduling(hybrid_job, gpu_node)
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
print("RAS HETEROGENEOUS TEST COMPLETED")
print("=" * 60)