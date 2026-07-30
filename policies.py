

"""
==========================================================
AEES Version 0.6
Policies
==========================================================
"""

def adaptive_resource_selection(job, node):

    # print("ARS CALLED")   # Temporary

    required_cpu = job["cpu"]

    if node.available_cpu < required_cpu:

        return 0.0

    remaining_cpu = node.available_cpu - required_cpu

    resource_score = 1.0 / (1.0 + remaining_cpu)

    return resource_score

# ============================================================
# Adaptive Load Balancing Strategy (ALBS)
# ============================================================

def adaptive_load_balancing(cluster, node):
    """
    Adaptive Load Balancing Strategy (ALBS)

    Computes a score based on how close the node's utilization
    is to the average utilization of the cluster.

    Higher score = better load balance.
    """
    
    # Calculate average cluster utilization
    total_utilization = 0.0

    for n in cluster.nodes:
        total_utilization += n.utilization()

    average_utilization = total_utilization / len(cluster.nodes)

    # Difference from average
    difference = abs(node.utilization() - average_utilization)

    # Convert to score (0–1)
    load_balance_score = 1.0 / (1.0 + difference)

    return load_balance_score

# ============================================================
# Runtime-Aware Scheduling (RAS)
# ============================================================

def runtime_aware_scheduling(job, node):
    """
    Runtime-Aware Scheduling (RAS)

    Select nodes according to the predicted runtime
    and the remaining resources after allocation.
    """

    runtime = job["predicted_runtime"]

    # Remaining CPUs after placing this job
    remaining_cpu = node.available_cpu - job["cpu"]
    remaining_ratio = remaining_cpu / node.total_cpu

    # Prevent negative values
    remaining_ratio = max(0.0, min(remaining_ratio, 1.0))

    # -------------------------------------------------
    # SHORT jobs
    # Pack jobs more tightly
    # -------------------------------------------------
    if runtime <= 600:

        target = 0.20

    # -------------------------------------------------
    # MEDIUM jobs
    # Balanced placement
    # -------------------------------------------------
    elif runtime <= 3600:

        target = 0.40

    # -------------------------------------------------
    # LONG jobs
    # Leave more free CPUs
    # -------------------------------------------------
    else:

        target = 0.70

    # Score based on closeness to the target
    score = 1.0 - abs(remaining_ratio - target)

    return max(0.0, min(score, 1.0))

def resource_preservation_strategy(job, node):
    """
    Resource Preservation Strategy (RPS)

    Preserve useful remaining resources
    after allocating a job.
    """

    remaining_cpu = node.available_cpu - job["cpu"]

    if remaining_cpu < 0:
        return 0.0

    remaining_ratio = remaining_cpu / node.total_cpu

    return max(0.0, min(remaining_ratio, 1.0))

def error_aware_scheduling(job, node):
    """
    Error-Aware Scheduling (EAS)

    Estimate scheduling confidence based on
    runtime prediction confidence and node stability.
    """

    runtime = job["predicted_runtime"]

    # -------------------------
    # Prediction confidence
    # -------------------------

    if runtime <= 600:

        confidence = 1.00

    elif runtime <= 3600:

        confidence = 0.80

    else:

        confidence = 0.60

    confidence = job["prediction_confidence"]

    # -------------------------
    # Node stability
    # -------------------------

    remaining_cpu = node.available_cpu - job["cpu"]

    remaining_ratio = max(
        0.0,
        remaining_cpu / node.total_cpu
    )

    # -------------------------
    # Final confidence
    # -------------------------

    score = (
        0.70 * confidence
        +
        0.30 * remaining_ratio
    )

    return max(0.0, min(score, 1.0))