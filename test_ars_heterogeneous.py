from resource_model import Node
from policies import adaptive_resource_selection


# ============================================================
# TEST 1 — CPU-only job
# ============================================================

cpu_node = Node(
    "CPU1",
    "CPU",
    32,
    0,
    128
)

cpu_job = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0
}

score = adaptive_resource_selection(
    cpu_job,
    cpu_node
)

print("=" * 60)
print("TEST 1 — CPU-ONLY JOB")
print("=" * 60)

print("ARS Score :", round(score, 4))


# ============================================================
# TEST 2 — Single-GPU job
# ============================================================

gpu_node = Node(
    "GPU1",
    "GPU",
    32,
    2,
    128
)

gpu_job = {
    "id": "J2",
    "cpu": 8,
    "gpu": 1
}

score = adaptive_resource_selection(
    gpu_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 2 — SINGLE-GPU JOB")
print("=" * 60)

print("ARS Score :", round(score, 4))


# ============================================================
# TEST 3 — Insufficient GPU
# ============================================================

gpu_node.available_gpu = 0

score = adaptive_resource_selection(
    gpu_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 3 — INSUFFICIENT GPU")
print("=" * 60)

print("ARS Score :", round(score, 4))
print("Expected  :", 0.0)


# ============================================================
# TEST 4 — CPU + GPU job
# ============================================================

hybrid_node = Node(
    "HYB1",
    "HYBRID",
    32,
    4,
    128
)

hybrid_job = {
    "id": "J3",
    "cpu": 16,
    "gpu": 2
}

score = adaptive_resource_selection(
    hybrid_job,
    hybrid_node
)

print()
print("=" * 60)
print("TEST 4 — CPU + GPU JOB")
print("=" * 60)

print("ARS Score :", round(score, 4))


print()
print("=" * 60)
print("ARS HETEROGENEOUS TEST COMPLETED")
print("=" * 60)