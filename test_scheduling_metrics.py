import random
import io
from contextlib import redirect_stdout

from mit_supercloud_reader import MITSupercloudReader
from mit_runtime_predictor import MITRuntimePredictor
from cluster_config import cluster
from resource_monitor import ResourceMonitor
from adaptive_scheduler import AdaptiveScheduler


# ============================================================
# STEP 4B — AEES SCHEDULING PERFORMANCE METRICS
# ============================================================

# ------------------------------------------------------------
# 1. Load MIT workload
# ------------------------------------------------------------

reader = MITSupercloudReader(
    "scheduler_data.csv",
    "dcgm.csv"
)

mit_jobs = reader.build_jobs()
reader.attach_gpu_metrics()

# ------------------------------------------------------------
# 2. Select jobs suitable for scheduling + energy evaluation
# ------------------------------------------------------------

eligible_jobs = [
    job for job in mit_jobs
    if job.get("runtime") is not None
    and job.get("runtime") > 0
    and job.get("submit_time") is not None
    and job.get("gpu", 0) > 0
    and job.get("gpu_metrics_available") is True
    and job.get("gpu_metrics")
]

print()
print("=" * 70)
print("STEP 4B — AEES SCHEDULING PERFORMANCE METRICS")
print("=" * 70)

print(f"Eligible MIT jobs   : {len(eligible_jobs)}")
if len(eligible_jobs) < 20:
    raise RuntimeError(
        "Fewer than 20 MIT jobs have valid runtime, "
        "GPU request, submission time, and DCGM metrics."
    )

# ---------------------------------------------------------
# 2. Select a controlled 20-job MIT workload
# ---------------------------------------------------------

def has_dcgm_energy(job):
    """Return True if the job has at least one valid DCGM energy record."""
    for record in job.get("gpu_metrics", []):
        energy = record.get("gpu_energy")
        if isinstance(energy, (int, float)) and energy >= 0:
            return True
    return False


# Maximum resources available on the synthetic heterogeneous cluster
max_cpu = max(node.total_cpu for node in cluster.nodes)
max_gpu = max(node.total_gpu for node in cluster.nodes)

eligible_jobs = [
    job for job in mit_jobs
    if job.get("runtime") is not None
    and job.get("runtime") > 0
    and job.get("submit_time") is not None
    and job.get("gpu", 0) >= 2
    and job.get("gpu", 0) <= max_gpu
    and job.get("cpu", 0) >= 20
    and job.get("cpu", 0) <= max_cpu
    and 300 <= job.get("runtime") <= 3600
    and job.get("gpu_metrics")
    and has_dcgm_energy(job)
]

print(f"Eligible MIT jobs   : {len(eligible_jobs)}")


# Sort by real MIT submission time
eligible_jobs.sort(key=lambda job: job["submit_time"])


# ---------------------------------------------------------
# Find a dense submission window
# ---------------------------------------------------------
# We want real MIT jobs whose arrivals are close enough
# together to create resource contention.
WINDOW_SECONDS = 3600  # 30 minutes

best_window = []

right = 0

for left in range(len(eligible_jobs)):

    if right < left:
        right = left

    while (
        right < len(eligible_jobs)
        and eligible_jobs[right]["submit_time"]
        - eligible_jobs[left]["submit_time"]
        <= WINDOW_SECONDS
    ):
        right += 1

    candidate_window = eligible_jobs[left:right]

    if len(candidate_window) > len(best_window):
        best_window = candidate_window


if len(best_window) < 20:
    raise RuntimeError(
        f"Only {len(best_window)} suitable jobs found in "
        f"a {WINDOW_SECONDS}-second submission window. "
        "Relax workload-selection constraints."
    )


# Take exactly 20 jobs from the dense real-MIT workload
workload = [job.copy() for job in best_window[:20]]

print(f"Selected workload   : {len(workload)} jobs")
print(
    f"Submission span     : "
    f"{workload[-1]['submit_time'] - workload[0]['submit_time']:.0f} seconds"
)
print(
    f"GPU range           : "
    f"{min(job['gpu'] for job in workload)}-"
    f"{max(job['gpu'] for job in workload)}"
)
print(
    f"CPU range           : "
    f"{min(job['cpu'] for job in workload)}-"
    f"{max(job['cpu'] for job in workload)}"
)
print(
    f"Runtime range       : "
    f"{min(job['runtime'] for job in workload):.0f}-"
    f"{max(job['runtime'] for job in workload):.0f} seconds"
)


# ---------------------------------------------------------
# Normalize MIT submission times
# ---------------------------------------------------------
# Preserve the real relative arrival times while avoiding
# huge absolute MIT timestamps in the simulation.
first_submit_time = workload[0]["submit_time"]

for job in workload:
    job["_relative_submit_time"] = (
        job["submit_time"] - first_submit_time
    )   
    


# ------------------------------------------------------------
# 5. Create AEES environment
# ------------------------------------------------------------

resource_monitor = ResourceMonitor(cluster)
scheduler = AdaptiveScheduler()

predictor = MITRuntimePredictor(mit_jobs)


# ------------------------------------------------------------
# 6. Apply runtime prediction
# ------------------------------------------------------------

for job in workload:

    with redirect_stdout(io.StringIO()):

        prediction = scheduler.apply_runtime_prediction(
            job,
            predictor
        )

    job["_actual_runtime"] = job["runtime"]

    job["_predicted_runtime"] = (
        prediction["predicted_runtime"]
    )

    # Keep the simulation executable if prediction is missing.
    if job["_predicted_runtime"] is None:

        job["_predicted_runtime"] = (
            job["_actual_runtime"]
        )


# ------------------------------------------------------------
# 7. Simulation state
# ------------------------------------------------------------

current_time = 0.0

waiting_jobs = list(workload)
running_jobs = []
completed_jobs = []


# ------------------------------------------------------------
# 8. Scheduling simulation
# ------------------------------------------------------------

while waiting_jobs or running_jobs:

    # --------------------------------------------------------
    # Release completed jobs
    # --------------------------------------------------------

    finished_jobs = [
        item
        for item in running_jobs
        if item["finish_time"] <= current_time
    ]

    for item in finished_jobs:

        job = item["job"]
        node = item["node"]

        resource_monitor.release(
            node.node_id,
            job
        )

        completed_jobs.append(item)

        running_jobs.remove(item)


    # --------------------------------------------------------
    # Jobs that have already been submitted
    # --------------------------------------------------------

    available_jobs = [
        job
        for job in waiting_jobs
        if job["_relative_submit_time"] <= current_time
    ]


    # --------------------------------------------------------
    # Schedule jobs using AEES
    # --------------------------------------------------------

    for job in available_jobs:

        resource_type = scheduler.determine_resource_type(
            job
        )

        feasible_nodes = scheduler.find_feasible_nodes(
            job,
            resource_type
        )

        if not feasible_nodes:
            continue

        evaluated_nodes = scheduler.evaluate_nodes(
            job,
            feasible_nodes
        )

        selected = scheduler.select_best_node(
            evaluated_nodes
        )

        if selected is None:
            continue

        node = selected["node"]

        allocated = resource_monitor.allocate(
            node.node_id,
            job
        )

        if not allocated:
            continue

        start_time = current_time

        actual_runtime = job["_actual_runtime"]
        predicted_runtime = job["_predicted_runtime"]

        finish_time = (
            start_time + actual_runtime
        )

        waiting_time = (
            start_time
            - job["_relative_submit_time"]
        )

        running_jobs.append({
            "job": job,
            "node": node,
            "submit_time": job["_relative_submit_time"],
            "start_time": start_time,
            "finish_time": finish_time,
            "waiting_time": waiting_time,
            "predicted_runtime": predicted_runtime,
            "actual_runtime": actual_runtime,
            "aees_score": selected["aees_score"]
        })

        waiting_jobs.remove(job)


    # --------------------------------------------------------
    # Advance simulation to next event
    # --------------------------------------------------------

    future_events = []

    future_submissions = [
        job["_relative_submit_time"]
        for job in waiting_jobs
        if job["_relative_submit_time"] > current_time
    ]

    future_events.extend(future_submissions)

    future_completions = [
        item["finish_time"]
        for item in running_jobs
        if item["finish_time"] > current_time
    ]

    future_events.extend(future_completions)

    if future_events:

        current_time = min(future_events)

    elif waiting_jobs:

        current_time += 1.0


# ------------------------------------------------------------
# 9. Makespan
# ------------------------------------------------------------

if completed_jobs:

    makespan = max(
        item["finish_time"]
        for item in completed_jobs
    )

else:

    makespan = 0.0


# ------------------------------------------------------------
# 10. Waiting time
# ------------------------------------------------------------

if completed_jobs:

    average_waiting_time = (
        sum(
            item["waiting_time"]
            for item in completed_jobs
        )
        / len(completed_jobs)
    )

else:

    average_waiting_time = 0.0


# ------------------------------------------------------------
# 11. Throughput
# ------------------------------------------------------------

if makespan > 0:

    throughput = (
        len(completed_jobs)
        / makespan
    )

else:

    throughput = 0.0


# ------------------------------------------------------------
# 12. CPU / GPU utilization
# ------------------------------------------------------------

total_cpu_seconds = 0.0
total_gpu_seconds = 0.0

for item in completed_jobs:

    job = item["job"]
    runtime = item["actual_runtime"]

    total_cpu_seconds += (
        job.get("cpu", 0) * runtime
    )

    total_gpu_seconds += (
        job.get("gpu", 0) * runtime
    )


total_cpu_capacity_seconds = (
    sum(node.total_cpu for node in cluster.nodes)
    * makespan
)

total_gpu_capacity_seconds = (
    sum(node.total_gpu for node in cluster.nodes)
    * makespan
)


if total_cpu_capacity_seconds > 0:

    cpu_utilization = (
        total_cpu_seconds
        / total_cpu_capacity_seconds
    ) * 100

else:

    cpu_utilization = 0.0


if total_gpu_capacity_seconds > 0:

    gpu_utilization = (
        total_gpu_seconds
        / total_gpu_capacity_seconds
    ) * 100

else:

    gpu_utilization = 0.0


# ------------------------------------------------------------
# 13. DCGM energy
# ------------------------------------------------------------

energy_values = []

for item in completed_jobs:

    gpu_metrics = item["job"].get(
        "gpu_metrics",
        []
    )

    job_energy = 0.0

    for gpu_record in gpu_metrics:

        energy = gpu_record.get("gpu_energy")

        if energy is not None and energy >= 0:
            job_energy += energy

    if job_energy > 0:
        energy_values.append(job_energy)


if energy_values:

    total_energy = sum(energy_values)

else:

    total_energy = None


# ------------------------------------------------------------
# 14. Results
# ------------------------------------------------------------

print()
print("-" * 70)
print("SCHEDULING METRICS SUMMARY")
print("-" * 70)

print(f"Jobs tested          : {len(workload)}")
print(f"Jobs completed       : {len(completed_jobs)}")
print(f"Makespan             : {makespan:.2f} seconds")
print(f"Average waiting time : {average_waiting_time:.2f} seconds")
print(f"Throughput           : {throughput:.6f} jobs/second")
print(f"CPU utilization      : {cpu_utilization:.2f}%")
print(f"GPU utilization      : {gpu_utilization:.2f}%")

if total_energy is not None:

    print(
        f"DCGM energy          : "
        f"{total_energy:.2f}"
    )

    print(
        f"Jobs with DCGM energy: "
        f"{len(energy_values)}"
    )

else:

    print(
        "DCGM energy          : "
        "No matching energy data"
    )

print()
print("=" * 70)
print("STEP 4B COMPLETED")
print("=" * 70)