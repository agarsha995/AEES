from resource_model import Node
from policies import resource_preservation_strategy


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
# TEST 1 — CPU-ONLY JOB
# ============================================================

cpu_job = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0
}

score = resource_preservation_strategy(
    cpu_job,
    cpu_node
)

print("=" * 60)
print("TEST 1 — CPU-ONLY JOB")
print("=" * 60)

print("Available CPU     :", cpu_node.available_cpu)
print("Required CPU      :", cpu_job["cpu"])
print("RPS Score         :", round(score, 6))


# ============================================================
# TEST 2 — GPU-ONLY JOB
# ============================================================

gpu_job = {
    "id": "J2",
    "cpu": 0,
    "gpu": 1
}

score = resource_preservation_strategy(
    gpu_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 2 — GPU-ONLY JOB")
print("=" * 60)

print("Available GPU     :", gpu_node.available_gpu)
print("Required GPU      :", gpu_job["gpu"])
print("RPS Score         :", round(score, 6))


# ============================================================
# TEST 3 — CPU + GPU JOB
# ============================================================

hybrid_job = {
    "id": "J3",
    "cpu": 8,
    "gpu": 1
}

score = resource_preservation_strategy(
    hybrid_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 3 — CPU + GPU JOB")
print("=" * 60)

print("Available CPU     :", gpu_node.available_cpu)
print("Available GPU     :", gpu_node.available_gpu)
print("Required CPU      :", hybrid_job["cpu"])
print("Required GPU      :", hybrid_job["gpu"])
print("RPS Score         :", round(score, 6))


# ============================================================
# TEST 4 — INSUFFICIENT GPU
# ============================================================

insufficient_gpu_job = {
    "id": "J4",
    "cpu": 0,
    "gpu": 3
}

score = resource_preservation_strategy(
    insufficient_gpu_job,
    gpu_node
)

print()
print("=" * 60)
print("TEST 4 — INSUFFICIENT GPU")
print("=" * 60)

print("RPS Score         :", round(score, 6))
print("Expected          : 0.0")


# ============================================================
# TEST 5 — SCORE RANGE
# ============================================================

scores = [
    resource_preservation_strategy(cpu_job, cpu_node),
    resource_preservation_strategy(gpu_job, gpu_node),
    resource_preservation_strategy(hybrid_job, gpu_node),
    resource_preservation_strategy(insufficient_gpu_job, gpu_node)
]

print()
print("=" * 60)
print("TEST 5 — SCORE RANGE")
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
print("RPS HETEROGENEOUS TEST COMPLETED")
print("=" * 60)
