from resource_model import Node, Cluster
from policies import adaptive_load_balancing


cluster = Cluster()

cpu1 = Node("CPU1", "CPU", 32, 0, 128)
cpu2 = Node("CPU2", "CPU", 32, 0, 128)

gpu1 = Node("GPU1", "GPU", 32, 2, 128)
gpu2 = Node("GPU2", "GPU", 32, 2, 128)

cluster.add_node(cpu1)
cluster.add_node(cpu2)
cluster.add_node(gpu1)
cluster.add_node(gpu2)


# ============================================================
# CREATE DIFFERENT RESOURCE LOADS
# ============================================================

# CPU1: 25% CPU utilization
cpu1.available_cpu = 24

# CPU2: 50% CPU utilization
cpu2.available_cpu = 16

# GPU1: 50% CPU utilization, 50% GPU utilization
gpu1.available_cpu = 16
gpu1.available_gpu = 1

# GPU2: 75% CPU utilization, 100% GPU utilization
gpu2.available_cpu = 8
gpu2.available_gpu = 0


# ============================================================
# DISPLAY RESOURCE LOAD
# ============================================================

print("=" * 60)
print("RESOURCE UTILIZATION")
print("=" * 60)

for node in cluster.nodes:

    print(
        f"{node.node_id:5} | "
        f"CPU Util = {node.utilization():6.2f}% | "
        f"GPU Util = {node.gpu_utilization():6.2f}%"
    )


# ============================================================
# TEST 1 — CPU-ONLY JOB
# ============================================================

cpu_job = {
    "id": "J1",
    "cpu": 8,
    "gpu": 0
}

print()
print("=" * 60)
print("TEST 1 — CPU-ONLY JOB")
print("=" * 60)

for node in [cpu1, cpu2]:

    score = adaptive_load_balancing(
        cluster,
        node,
        cpu_job
    )

    print(
        f"{node.node_id} ALBS : {score:.6f}"
    )


# ============================================================
# TEST 2 — GPU JOB
# ============================================================

gpu_job = {
    "id": "J2",
    "cpu": 0,
    "gpu": 1
}

print()
print("=" * 60)
print("TEST 2 — GPU JOB")
print("=" * 60)

for node in [gpu1, gpu2]:

    score = adaptive_load_balancing(
        cluster,
        node,
        gpu_job
    )

    print(
        f"{node.node_id} ALBS : {score:.6f}"
    )


# ============================================================
# TEST 3 — CPU + GPU JOB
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

for node in [gpu1, gpu2]:

    score = adaptive_load_balancing(
        cluster,
        node,
        hybrid_job
    )

    print(
        f"{node.node_id} ALBS : {score:.6f}"
    )


# ============================================================
# TEST 4 — SCORE RANGE
# ============================================================

print()
print("=" * 60)
print("TEST 4 — SCORE RANGE")
print("=" * 60)

all_scores = []

for node in cluster.nodes:

    all_scores.append(
        adaptive_load_balancing(
            cluster,
            node,
            cpu_job
        )
    )

    if node.total_gpu > 0:

        all_scores.append(
            adaptive_load_balancing(
                cluster,
                node,
                gpu_job
            )
        )

for score in all_scores:

    result = (
        "PASS"
        if 0.0 <= score <= 1.0
        else "FAIL"
    )

    print(
        f"{score:.6f} → {result}"
    )


print()
print("=" * 60)
print("ALBS NON-ZERO UTILIZATION TEST COMPLETED")
print("=" * 60)