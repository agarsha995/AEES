

"""
==========================================================
AEES Version 0.6
Policies
==========================================================
"""
# ============================================================
# Adaptive Resource Selection (ARS)
# ============================================================

def adaptive_resource_selection(job, node):
    """
    Adaptive Resource Selection (ARS)

    Evaluates how well a candidate node fits the
    resource requirements of the incoming job.

    Job types
    ---------
    CPU-only:
        CPU > 0, GPU = 0

    GPU-only:
        CPU = 0, GPU > 0

    CPU+GPU:
        CPU > 0, GPU > 0

    Higher score = better resource fit.
    """

    required_cpu = job.get("cpu", 0)
    required_gpu = job.get("gpu", 0)

    # ----------------------------------------------------
    # Resource feasibility
    # ----------------------------------------------------

    if node.available_cpu < required_cpu:
        return 0.0

    if node.available_gpu < required_gpu:
        return 0.0

    # ----------------------------------------------------
    # CPU-only job
    # ----------------------------------------------------

    if required_cpu > 0 and required_gpu == 0:

        remaining_cpu = (
            node.available_cpu - required_cpu
        )

        cpu_fit_score = (
            1.0 -
            (remaining_cpu / node.total_cpu)
        )

        return max(
            0.0,
            min(cpu_fit_score, 1.0)
        )

    # ----------------------------------------------------
    # GPU-only job
    # ----------------------------------------------------

    elif required_cpu == 0 and required_gpu > 0:

        if node.total_gpu == 0:
            return 0.0

        remaining_gpu = (
            node.available_gpu - required_gpu
        )

        gpu_fit_score = (
            1.0 -
            (remaining_gpu / node.total_gpu)
        )

        return max(
            0.0,
            min(gpu_fit_score, 1.0)
        )

    # ----------------------------------------------------
    # CPU + GPU job
    # ----------------------------------------------------

    elif required_cpu > 0 and required_gpu > 0:

        if node.total_gpu == 0:
            return 0.0

        remaining_cpu = (
            node.available_cpu - required_cpu
        )

        remaining_gpu = (
            node.available_gpu - required_gpu
        )

        cpu_fit_score = (
            1.0 -
            (remaining_cpu / node.total_cpu)
        )

        gpu_fit_score = (
            1.0 -
            (remaining_gpu / node.total_gpu)
        )

        resource_score = (
            0.50 * cpu_fit_score
            +
            0.50 * gpu_fit_score
        )

        return max(
            0.0,
            min(resource_score, 1.0)
        )

    # ----------------------------------------------------
    # Invalid job
    # ----------------------------------------------------

    return 0.0

# ============================================================
# Adaptive Load Balancing Strategy (ALBS)
# ============================================================

def adaptive_load_balancing(cluster, node, job):
    """
    Adaptive Load Balancing Score (ALBS)

    Measures how close the candidate resource is
    to the average utilization of the corresponding
    resource across the cluster.

    Job types
    ---------
    CPU-only:
        CPU load balancing only.

    GPU-only:
        GPU load balancing only.

    CPU+GPU:
        CPU and GPU load balancing.

    Higher score = better load balance.
    """

    required_cpu = job.get("cpu", 0)
    required_gpu = job.get("gpu", 0)

    # ====================================================
    # CPU utilization
    # ====================================================

    cpu_nodes = [
        n for n in cluster.nodes
        if n.total_cpu > 0
    ]

    if cpu_nodes:

        average_cpu_utilization = (
            sum(
                n.utilization()
                for n in cpu_nodes
            )
            /
            len(cpu_nodes)
        )

        cpu_difference = abs(
            node.utilization()
            -
            average_cpu_utilization
        )

        cpu_score = (
            1.0 /
            (1.0 + cpu_difference)
        )

    else:

        cpu_score = 0.0

    # ====================================================
    # CPU-only job
    # ====================================================

    if required_cpu > 0 and required_gpu == 0:

        return max(
            0.0,
            min(cpu_score, 1.0)
        )

    # ====================================================
    # GPU utilization
    # ====================================================

    gpu_nodes = [
        n for n in cluster.nodes
        if n.total_gpu > 0
    ]

    if not gpu_nodes:
        return 0.0

    average_gpu_utilization = (
        sum(
            n.gpu_utilization()
            for n in gpu_nodes
        )
        /
        len(gpu_nodes)
    )

    gpu_difference = abs(
        node.gpu_utilization()
        -
        average_gpu_utilization
    )

    gpu_score = (
        1.0 /
        (1.0 + gpu_difference)
    )

    # ====================================================
    # GPU-only job
    # ====================================================

    if required_cpu == 0 and required_gpu > 0:

        return max(
            0.0,
            min(gpu_score, 1.0)
        )

    # ====================================================
    # CPU + GPU job
    # ====================================================

    if required_cpu > 0 and required_gpu > 0:

        load_balance_score = (
            0.50 * cpu_score
            +
            0.50 * gpu_score
        )

        return max(
            0.0,
            min(load_balance_score, 1.0)
        )

    # ====================================================
    # Invalid job
    # ====================================================

    return 0.0

# ============================================================
# Utilization Score
# ============================================================

def utilization_score(job, node):
    """
    Utilization Score

    Rewards candidate resources with lower current
    utilization.

    Job types
    ---------
    CPU-only:
        CPU utilization is considered.

    GPU-only:
        GPU utilization is considered.

    CPU+GPU:
        CPU and GPU utilization are considered.

    Higher score = lower resource utilization.
    """

    required_cpu = job.get("cpu", 0)
    required_gpu = job.get("gpu", 0)

    # ========================================================
    # CPU-only job
    # ========================================================

    if required_cpu > 0 and required_gpu == 0:

        cpu_utilization = node.utilization() / 100.0

        score = 1.0 - cpu_utilization

        return max(
            0.0,
            min(score, 1.0)
        )

    # ========================================================
    # GPU-only job
    # ========================================================

    if required_cpu == 0 and required_gpu > 0:

        if node.total_gpu == 0:
            return 0.0

        gpu_utilization = (
            node.gpu_utilization() / 100.0
        )

        score = 1.0 - gpu_utilization

        return max(
            0.0,
            min(score, 1.0)
        )

    # ========================================================
    # CPU + GPU job
    # ========================================================

    if required_cpu > 0 and required_gpu > 0:

        if node.total_gpu == 0:
            return 0.0

        cpu_utilization = (
            node.utilization() / 100.0
        )

        gpu_utilization = (
            node.gpu_utilization() / 100.0
        )

        cpu_score = 1.0 - cpu_utilization
        gpu_score = 1.0 - gpu_utilization

        score = (
            0.50 * cpu_score
            +
            0.50 * gpu_score
        )

        return max(
            0.0,
            min(score, 1.0)
        )

    # ========================================================
    # Invalid job
    # ========================================================

    return 0.0

# ===============================================
# Runtime-Aware Scheduling (RAS)
# ============================================================

# ============================================================
# Runtime-Aware Scheduling (RAS)
# ============================================================

def runtime_aware_scheduling(job, node):
    """
    Runtime-Aware Scheduling (RAS)

    Selects candidate resources according to the predicted
    runtime of the job and the remaining resources after
    allocation.

    Job types
    ---------
    CPU-only:
        Uses remaining CPU capacity.

    GPU-only:
        Uses remaining GPU capacity.

    CPU+GPU:
        Considers both remaining CPU and GPU capacity.

    Runtime classes
    ---------------
    Short  : <= 600 seconds
    Medium : <= 3600 seconds
    Long   : > 3600 seconds
    """

    runtime = job["predicted_runtime"]

    required_cpu = job.get("cpu", 0)
    required_gpu = job.get("gpu", 0)

    # ========================================================
    # Runtime-dependent target
    # ========================================================

    if runtime <= 600:

        target = 0.20

    elif runtime <= 3600:

        target = 0.40

    else:

        target = 0.70

    # ========================================================
    # CPU remaining ratio
    # ========================================================

    if required_cpu > 0:

        remaining_cpu = (
            node.available_cpu - required_cpu
        )

        if node.total_cpu <= 0:
            return 0.0

        remaining_cpu_ratio = (
            remaining_cpu / node.total_cpu
        )

        remaining_cpu_ratio = max(
            0.0,
            min(remaining_cpu_ratio, 1.0)
        )

        cpu_score = (
            1.0 -
            abs(remaining_cpu_ratio - target)
        )

    else:

        cpu_score = None

    # ========================================================
    # GPU remaining ratio
    # ========================================================

    if required_gpu > 0:

        if node.total_gpu <= 0:
            return 0.0

        remaining_gpu = (
            node.available_gpu - required_gpu
        )

        remaining_gpu_ratio = (
            remaining_gpu / node.total_gpu
        )

        remaining_gpu_ratio = max(
            0.0,
            min(remaining_gpu_ratio, 1.0)
        )

        gpu_score = (
            1.0 -
            abs(remaining_gpu_ratio - target)
        )

    else:

        gpu_score = None

    # ========================================================
    # CPU-only job
    # ========================================================

    if required_cpu > 0 and required_gpu == 0:

        return max(
            0.0,
            min(cpu_score, 1.0)
        )

    # ========================================================
    # GPU-only job
    # ========================================================

    if required_cpu == 0 and required_gpu > 0:

        return max(
            0.0,
            min(gpu_score, 1.0)
        )

    # ========================================================
    # CPU + GPU job
    # ========================================================

    if required_cpu > 0 and required_gpu > 0:

        score = (
            0.50 * cpu_score
            +
            0.50 * gpu_score
        )

        return max(
            0.0,
            min(score, 1.0)
        )

    # ========================================================
    # Invalid job
    # ========================================================

    return 0.0

# ============================================================
# Resource Preservation Strategy (RPS)
# ============================================================

def resource_preservation_strategy(job, node):
    """
    Resource Preservation Strategy (RPS)

    Rewards candidate resources that preserve useful
    capacity after allocating the current job.

    Job types
    ----------
    CPU-only:
        Preserves CPU capacity.

    GPU-only:
        Preserves GPU capacity.

    CPU + GPU:
        Considers both CPU and GPU preservation.

    Higher score = more resource capacity preserved
    after allocation.
    """

    required_cpu = job.get("cpu", 0)
    required_gpu = job.get("gpu", 0)

    # ========================================================
    # CPU-only job
    # ========================================================

    if required_cpu > 0 and required_gpu == 0:

        if node.total_cpu <= 0:
            return 0.0

        remaining_cpu = (
            node.available_cpu - required_cpu
        )

        if remaining_cpu < 0:
            return 0.0

        cpu_ratio = (
            remaining_cpu / node.total_cpu
        )

        return max(
            0.0,
            min(cpu_ratio, 1.0)
        )

    # ========================================================
    # GPU-only job
    # ========================================================

    if required_cpu == 0 and required_gpu > 0:

        if node.total_gpu <= 0:
            return 0.0

        remaining_gpu = (
            node.available_gpu - required_gpu
        )

        if remaining_gpu < 0:
            return 0.0

        gpu_ratio = (
            remaining_gpu / node.total_gpu
        )

        return max(
            0.0,
            min(gpu_ratio, 1.0)
        )

    # ========================================================
    # CPU + GPU job
    # ========================================================

    if required_cpu > 0 and required_gpu > 0:

        if node.total_cpu <= 0 or node.total_gpu <= 0:
            return 0.0

        remaining_cpu = (
            node.available_cpu - required_cpu
        )

        remaining_gpu = (
            node.available_gpu - required_gpu
        )

        if remaining_cpu < 0 or remaining_gpu < 0:
            return 0.0

        cpu_ratio = (
            remaining_cpu / node.total_cpu
        )

        gpu_ratio = (
            remaining_gpu / node.total_gpu
        )

        score = (
            0.50 * cpu_ratio
            +
            0.50 * gpu_ratio
        )

        return max(
            0.0,
            min(score, 1.0)
        )

    # ========================================================
    # Invalid job
    # ========================================================

    return 0.0

# ============================================================
# Error-Aware Scheduling (EAS)
# ============================================================

def error_aware_scheduling(job, node):
    """
    Error-Aware Scheduling (EAS)

    Evaluates how confidently the predicted runtime can be
    used for scheduling.

    EAS considers:

    1. Runtime prediction confidence
    2. Remaining resource capacity after allocation

    Higher score = higher scheduling confidence and
    better resource stability.

    Job types
    ----------
    CPU-only:
        CPU resource stability is considered.

    GPU-only:
        GPU resource stability is considered.

    CPU + GPU:
        Both CPU and GPU stability are considered.
    """

    confidence = job.get("prediction_confidence", 0.0)

    # Keep confidence within [0, 1]
    confidence = max(
        0.0,
        min(float(confidence), 1.0)
    )

    required_cpu = job.get("cpu", 0)
    required_gpu = job.get("gpu", 0)

    # ========================================================
    # CPU resource stability
    # ========================================================

    if required_cpu > 0:

        if node.total_cpu <= 0:
            return 0.0

        remaining_cpu = (
            node.available_cpu - required_cpu
        )

        if remaining_cpu < 0:
            return 0.0

        cpu_stability = (
            remaining_cpu / node.total_cpu
        )

        cpu_stability = max(
            0.0,
            min(cpu_stability, 1.0)
        )

    else:

        cpu_stability = None

    # ========================================================
    # GPU resource stability
    # ========================================================

    if required_gpu > 0:

        if node.total_gpu <= 0:
            return 0.0

        remaining_gpu = (
            node.available_gpu - required_gpu
        )

        if remaining_gpu < 0:
            return 0.0

        gpu_stability = (
            remaining_gpu / node.total_gpu
        )

        gpu_stability = max(
            0.0,
            min(gpu_stability, 1.0)
        )

    else:

        gpu_stability = None

    # ========================================================
    # CPU-only job
    # ========================================================

    if required_cpu > 0 and required_gpu == 0:

        stability = cpu_stability

    # ========================================================
    # GPU-only job
    # ========================================================

    elif required_cpu == 0 and required_gpu > 0:

        stability = gpu_stability

    # ========================================================
    # CPU + GPU job
    # ========================================================

    elif required_cpu > 0 and required_gpu > 0:

        stability = (
            0.50 * cpu_stability
            +
            0.50 * gpu_stability
        )

    else:

        return 0.0

    # ========================================================
    # Final EAS score
    # ========================================================

    score = (
        0.70 * confidence
        +
        0.30 * stability
    )

    return max(
        0.0,
        min(score, 1.0)
    )
# ============================================================
# AEES Aggregation
# ============================================================

def aees_score(job, node, cluster):
    """
    Compute the final AEES scheduling score.

    AEES combines six scheduling criteria:

        ARS  = Adaptive Resource Selection
        ALBS = Adaptive Load Balancing Strategy
        Util = Resource Utilization
        RAS  = Runtime-Aware Scheduling
        RPS  = Resource Preservation Strategy
        EAS  = Error-Aware Scheduling

    Higher score = better candidate resource.
    """

    # --------------------------------------------------------
    # Individual policy scores
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Weighted AEES aggregation
    # --------------------------------------------------------

    score = (
        0.25 * ars
        +
        0.18 * albs
        +
        0.12 * util
        +
        0.18 * ras
        +
        0.12 * rps
        +
        0.15 * eas
    )

    return max(
        0.0,
        min(score, 1.0)
    )