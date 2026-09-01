from resource_model import Node, Cluster
from resource_monitor import ResourceMonitor


# ============================================================
# Create Test Cluster
# ============================================================

cluster = Cluster()

cluster.add_node(
    Node(
        "CPU1",
        "CPU",
        24,
        0,
        128
    )
)

cluster.add_node(
    Node(
        "GPU1",
        "GPU",
        16,
        1,
        128
    )
)


monitor = ResourceMonitor(cluster)


# ============================================================
# Test Jobs
# ============================================================

cpu_job = {
    "id": 1,
    "cpu": 8,
    "gpu": 0
}


gpu_job = {
    "id": 2,
    "cpu": 8,
    "gpu": 1
}


# ============================================================
# Tests
# ============================================================

print()
print("=" * 60)
print("RESOURCE MONITOR — RESOURCE MODEL INTEGRATION TEST")
print("=" * 60)


print()
print("CPU1 Feasible for CPU Job :",
      monitor.is_feasible(
          "CPU1",
          cpu_job
      ))

print("GPU1 Feasible for GPU Job :",
      monitor.is_feasible(
          "GPU1",
          gpu_job
      ))


# ============================================================
# Before Allocation
# ============================================================

print()
print("Before Allocation")

print(
    monitor.snapshot("GPU1")
)


# ============================================================
# Allocate
# ============================================================

monitor.allocate(
    "GPU1",
    gpu_job
)


print()
print("After GPU Job Allocation")

print(
    monitor.snapshot("GPU1")
)


# ============================================================
# Release
# ============================================================

monitor.release(
    "GPU1",
    gpu_job
)


print()
print("After GPU Job Release")

print(
    monitor.snapshot("GPU1")
)


# ============================================================
# Final
# ============================================================

print()
print("=" * 60)
print("RESOURCE MONITOR INTEGRATION TEST COMPLETED")
print("=" * 60)