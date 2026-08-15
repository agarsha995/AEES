from resource_model import Node
from policies import utilization_score


# ============================================================
# Create test resources
# ============================================================

cpu1 = Node("CPU1", "CPU", 32, 0, 128)

gpu1 = Node("GPU1", "GPU", 32, 2, 128)


# Create different utilization levels

cpu1.available_cpu = 24

gpu1.available_cpu = 16
gpu1.available_gpu = 1


# ============================================================
# TEST 1 — CPU-ONLY
# ============================================================

cpu_job = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0
}

score = utilization_score(cpu_job, cpu1)

print("=" * 60)
print("TEST 1 — CPU-ONLY JOB")
print("=" * 60)

print("CPU Utilization :", cpu1.utilization())
print("Util Score      :", round(score, 6))


# ============================================================
# TEST 2 — GPU-ONLY
# ============================================================

gpu_job = {
    "id": "J2",
    "cpu": 0,
    "gpu": 1
}

score = utilization_score(gpu_job, gpu1)

print()
print("=" * 60)
print("TEST 2 — GPU-ONLY JOB")
print("=" * 60)

print("GPU Utilization :", gpu1.gpu_utilization())
print("Util Score      :", round(score, 6))


# ============================================================
# TEST 3 — CPU + GPU
# ============================================================

hybrid_job = {
    "id": "J3",
    "cpu": 8,
    "gpu": 1
}

score = utilization_score(hybrid_job, gpu1)

print()
print("=" * 60)
print("TEST 3 — CPU + GPU JOB")
print("=" * 60)

print("CPU Utilization :", gpu1.utilization())
print("GPU Utilization :", gpu1.gpu_utilization())
print("Util Score      :", round(score, 6))


# ============================================================
# TEST 4 — RANGE VALIDATION
# ============================================================

scores = [
    utilization_score(cpu_job, cpu1),
    utilization_score(gpu_job, gpu1),
    utilization_score(hybrid_job, gpu1)
]

print()
print("=" * 60)
print("TEST 4 — SCORE RANGE")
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
print("UTILIZATION HETEROGENEOUS TEST COMPLETED")
print("=" * 60)