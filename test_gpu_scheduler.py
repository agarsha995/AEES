from resource_model import Node, Cluster
from resource_monitor import ResourceMonitor
from gpu_scheduler import GPUScheduler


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


cluster.add_node(
    Node(
        "GPU2",
        "GPU",
        32,
        2,
        256
    )
)


# ============================================================
# Create Resource Monitor
# ============================================================

monitor = ResourceMonitor(
    cluster
)


# ============================================================
# Create GPU Scheduler
# ============================================================

scheduler = GPUScheduler(
    monitor
)


# ============================================================
# Test Jobs
# ============================================================

single_gpu_job = {

    "id": 101,

    "cpu": 8,

    "gpu": 1
}


multi_gpu_job = {

    "id": 102,

    "cpu": 16,

    "gpu": 2
}


cpu_job = {

    "id": 103,

    "cpu": 8,

    "gpu": 0
}


# ============================================================
# Test
# ============================================================

print()
print("=" * 60)
print("GPU SCHEDULER TEST")
print("=" * 60)


# ============================================================
# GPU Nodes
# ============================================================

print()
print("GPU-CAPABLE NODES")

for node in scheduler.get_gpu_nodes():

    print(
        node.node_id,
        "->",
        node.total_gpu,
        "GPU(s)"
    )


# ============================================================
# Single GPU Job
# ============================================================

print()
print("------------------------------------------------------------")
print("TEST 1 — SINGLE-GPU JOB")
print("------------------------------------------------------------")

feasible = scheduler.get_feasible_nodes(
    single_gpu_job
)

print(
    "Feasible Nodes   :",
    [node.node_id for node in feasible]
)


# ============================================================
# Multi GPU Job
# ============================================================

print()
print("------------------------------------------------------------")
print("TEST 2 — MULTI-GPU JOB")
print("------------------------------------------------------------")

feasible = scheduler.get_feasible_nodes(
    multi_gpu_job
)

print(
    "Feasible Nodes   :",
    [node.node_id for node in feasible]
)


# ============================================================
# CPU-only Job
# ============================================================

print()
print("------------------------------------------------------------")
print("TEST 3 — CPU-ONLY JOB")
print("------------------------------------------------------------")

feasible = scheduler.get_feasible_nodes(
    cpu_job
)

print(
    "Feasible Nodes   :",
    [node.node_id for node in feasible]
)


# ============================================================
# Allocation
# ============================================================

print()
print("------------------------------------------------------------")
print("TEST 4 — GPU ALLOCATION")
print("------------------------------------------------------------")

print(
    "Before Allocation:",
    scheduler.get_gpu_state("GPU2")
)


allocation = scheduler.allocate(
    "GPU2",
    multi_gpu_job
)


print(
    "Allocation Result :",
    allocation
)


print(
    "After Allocation :",
    scheduler.get_gpu_state("GPU2")
)


# ============================================================
# Release
# ============================================================

print()
print("------------------------------------------------------------")
print("TEST 5 — GPU RELEASE")
print("------------------------------------------------------------")

release = scheduler.release(
    "GPU2",
    multi_gpu_job
)


print(
    "Release Result    :",
    release
)


print(
    "After Release     :",
    scheduler.get_gpu_state("GPU2")
)


# ============================================================
# Final
# ============================================================

print()
print("=" * 60)
print("GPU SCHEDULER TEST COMPLETED")
print("=" * 60)