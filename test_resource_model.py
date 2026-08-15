from resource_model import Node


# ============================================================
# TEST 1 — CPU-only job
# ============================================================

cpu_node = Node(
    node_id="CPU1",
    node_type="CPU",
    total_cpu=32,
    total_gpu=0,
    total_memory=128
)

cpu_job = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0
}

print("=" * 60)
print("TEST 1 — CPU-ONLY JOB")
print("=" * 60)

print("Can allocate:", cpu_node.can_allocate(cpu_job))

cpu_node.allocate(cpu_job)

print("Available CPU:", cpu_node.available_cpu)
print("Available GPU:", cpu_node.available_gpu)


# ============================================================
# TEST 2 — GPU job
# ============================================================

gpu_node = Node(
    node_id="GPU1",
    node_type="GPU",
    total_cpu=32,
    total_gpu=2,
    total_memory=128
)

gpu_job = {
    "id": "J2",
    "cpu": 4,
    "gpu": 1
}

print()
print("=" * 60)
print("TEST 2 — SINGLE-GPU JOB")
print("=" * 60)

print("Can allocate:", gpu_node.can_allocate(gpu_job))

gpu_node.allocate(gpu_job)

print("Available CPU:", gpu_node.available_cpu)
print("Available GPU:", gpu_node.available_gpu)
print("GPU Utilization:", gpu_node.gpu_utilization())


# ============================================================
# TEST 3 — CPU + GPU job
# ============================================================

hybrid_job = {
    "id": "J3",
    "cpu": 8,
    "gpu": 1
}

print()
print("=" * 60)
print("TEST 3 — CPU + GPU JOB")
print("=" * 60)

print("Can allocate:", gpu_node.can_allocate(hybrid_job))

gpu_node.allocate(hybrid_job)

print("Available CPU:", gpu_node.available_cpu)
print("Available GPU:", gpu_node.available_gpu)
print("GPU Utilization:", gpu_node.gpu_utilization())


# ============================================================
# TEST 4 — Release
# ============================================================

print()
print("=" * 60)
print("TEST 4 — RESOURCE RELEASE")
print("=" * 60)

gpu_node.release(gpu_job)

print("Available CPU:", gpu_node.available_cpu)
print("Available GPU:", gpu_node.available_gpu)
print("GPU Utilization:", gpu_node.gpu_utilization())

print()
print("=" * 60)
print("ALL RESOURCE MODEL TESTS COMPLETED")
print("=" * 60)
