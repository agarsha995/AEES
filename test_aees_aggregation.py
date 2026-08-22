from resource_model import Node, Cluster
from policies import (
    adaptive_resource_selection,
    adaptive_load_balancing,
    utilization_score,
    runtime_aware_scheduling,
    resource_preservation_strategy,
    error_aware_scheduling,
    aees_score
)


# ============================================================
# CREATE HETEROGENEOUS TEST CLUSTER
# ============================================================

cluster = Cluster()

cpu1 = Node("CPU1", "CPU", 32, 0, 128)
cpu2 = Node("CPU2", "CPU", 32, 0, 128)

gpu1 = Node("GPU1", "GPU", 32, 2, 128)
gpu2 = Node("GPU2", "GPU", 32, 2, 128)

# ------------------------------------------------------------
# Simulate different current resource states
# ------------------------------------------------------------

cpu1.available_cpu = 24
cpu2.available_cpu = 16

gpu1.available_cpu = 24
gpu1.available_gpu = 2

gpu2.available_cpu = 16
gpu2.available_gpu = 1


cluster.add_node(cpu1)
cluster.add_node(cpu2)
cluster.add_node(gpu1)
cluster.add_node(gpu2)


# ============================================================
# FUNCTION TO EVALUATE CANDIDATES
# ============================================================

def evaluate_job(job, candidate_nodes, test_name):

    print()
    print("=" * 60)
    print(test_name)
    print("=" * 60)

    best_node = None
    best_score = -1.0

    for node in candidate_nodes:

        if not node.can_allocate(job):

            print()
            print(node.node_id, "→ INFEASIBLE")
            continue

        ars = adaptive_resource_selection(
            job,
            node
        )

        albs = adaptive_load_balancing(
            cluster,
            node,
            job
        )

        util = utilization_score(
            job,
            node
        )

        ras = runtime_aware_scheduling(
            job,
            node
        )

        rps = resource_preservation_strategy(
            job,
            node
        )

        eas = error_aware_scheduling(
            job,
            node
        )

        final_score = aees_score(
            job,
            node,
            cluster
        )

        print()
        print("-" * 60)
        print("NODE :", node.node_id)
        print("-" * 60)

        print(f"ARS  : {ars:.6f}")
        print(f"ALBS : {albs:.6f}")
        print(f"Util : {util:.6f}")
        print(f"RAS  : {ras:.6f}")
        print(f"RPS  : {rps:.6f}")
        print(f"EAS  : {eas:.6f}")

        print("-" * 60)
        print(f"AEES : {final_score:.6f}")

        # ----------------------------------------------------
        # Select highest AEES score
        # ----------------------------------------------------

        if final_score > best_score:

            best_score = final_score
            best_node = node

    print()
    print("-" * 60)

    if best_node is not None:

        print("SELECTED NODE :", best_node.node_id)
        print("BEST AEES      :", f"{best_score:.6f}")

    else:

        print("NO FEASIBLE NODE")

    print("-" * 60)


# ============================================================
# TEST 1 — CPU-ONLY JOB
# ============================================================

cpu_job = {
    "id": "CPU-JOB",
    "cpu": 8,
    "gpu": 0,
    "predicted_runtime": 1800,
    "prediction_confidence": 0.80
}

evaluate_job(
    cpu_job,
    [cpu1, cpu2],
    "TEST 1 — CPU-ONLY JOB"
)


# ============================================================
# TEST 2 — GPU-ONLY JOB
# ============================================================

gpu_job = {
    "id": "GPU-JOB",
    "cpu": 0,
    "gpu": 1,
    "predicted_runtime": 1800,
    "prediction_confidence": 0.80
}

evaluate_job(
    gpu_job,
    [gpu1, gpu2],
    "TEST 2 — GPU-ONLY JOB"
)


# ============================================================
# TEST 3 — CPU + GPU JOB
# ============================================================

hybrid_job = {
    "id": "HYBRID-JOB",
    "cpu": 8,
    "gpu": 1,
    "predicted_runtime": 1800,
    "prediction_confidence": 0.80
}

evaluate_job(
    hybrid_job,
    [gpu1, gpu2],
    "TEST 3 — CPU + GPU JOB"
)


# ============================================================
# TEST 4 — INFEASIBLE JOB
# ============================================================

infeasible_job = {
    "id": "INFEASIBLE-JOB",
    "cpu": 8,
    "gpu": 3,
    "predicted_runtime": 1800,
    "prediction_confidence": 0.80
}

evaluate_job(
    infeasible_job,
    [gpu1, gpu2],
    "TEST 4 — INFEASIBLE GPU JOB"
)


# ============================================================
# COMPLETION
# ============================================================

print()
print("=" * 60)
print("AEES FOUR-CASE AGGREGATION TEST COMPLETED")
print("=" * 60)