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

valid_jobs = [
    job for job in mit_jobs
    if job.get("runtime") is not None
    and job.get("runtime") > 0
    and job.get("submit_time") is not None
]

# Same controlled 20-job workload used in Step 3 / Step 4A
random.seed(42)
workload = random.sample(valid_jobs, 20)

# Sort by original MIT submission time
workload.sort(key=lambda job: job["submit_time"])

# ------------------------------------------------------------
# 2. Normalize MIT submission times
# ------------------------------------------------------------

earliest_submit_time = workload[0]["submit_time"]

for job in workload:
    job["_relative_submit_time"] = (
        job["submit_time"] - earliest_submit_time
    )


# ------------------------------------------------------------
# 3. Create AEES scheduling environment
# ------------------------------------------------------------

resource_monitor = ResourceMonitor(cluster)
scheduler = AdaptiveScheduler()

predictor = MITRuntimePredictor(mit_jobs)


# ------------------------------------------------------------
# 4. Add runtime predictions
# ------------------------------------------------------------

for job in workload:

    with redirect_stdout(io.StringIO()):
        prediction = scheduler.apply_runtime_prediction(
            job,
            predictor
        )

    job["_actual_runtime"] = job["runtime"]
    job["_predicted_runtime"] = prediction["predicted_runtime"]

    # Only used if predictor has no prediction.
    # This keeps the controlled simulation executable.
    if job["_predicted_runtime"] is None:
        job["_predicted_runtime"] = job["_actual_runtime"]


# ------------------------------------------------------------
# 5. Simulation state
# ------------------------------------------------------------

current_time = 0.0

waiting_jobs = list(workload)
running_jobs = []
completed_jobs = []


# ------------------------------------------------------------
# 6. Scheduling simulation
# ------------------------------------------------------------

while waiting_jobs or running_jobs:

    # --------------------------------------------------------
    # Release jobs that have finished
    # --------------------------------------------------------

    finished_jobs = [
        item for item in running_jobs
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
    # Jobs whose MIT submission time has arrived
    # --------------------------------------------------------

    available_jobs = [
        job for job in waiting_jobs
        if job["_relative_submit_time"] <= current_time
    ]

    # --------------------------------------------------------
    # Schedule available jobs using AEES
    # --------------------------------------------------------

    scheduled_something = False

    for job in available_jobs:

        resource_type = scheduler.determine_resource_type(job)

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

        finish_time = start_time + actual_runtime

        waiting_time = (
            start_time - job["_relative_submit_time"]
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

        scheduled_something = True

    # --------------------------------------------------------
    # Advance simulation clock
    # --------------------------------------------------------

    future_events = []

    # Next job submission
    future_submissions = [
        job["_relative_submit_time"]
        for job in waiting_jobs
        if job["_relative_submit_time"] > current_time
    ]

    future_events.extend(future_submissions)

    # Next job completion
    future_completions = [
        item["finish_time"]
        for item in running_jobs
        if item["finish_time"] > current_time
    ]

    future_events.extend(future_completions)

    if future_events:
        current_time = min(future_events)

    elif waiting_jobs:
        # Safety condition; should normally never be needed.
        current_time += 1.0


# ------------------------------------------------------------
# 7. Makespan
# ------------------------------------------------------------

if completed_jobs:

    makespan = max(
        item["finish_time"]
        for item in completed_jobs
    )

else:
    makespan = 0.0


# ------------------------------------------------------------
# 8. Waiting time
# ------------------------------------------------------------

if completed_jobs:

    total_waiting_time = sum(
        item["waiting_time"]
        for item in completed_jobs
    )

    average_waiting_time = (
        total_waiting_time / len(completed_jobs)
    )

else:
    average_waiting_time = 0.0


# ------------------------------------------------------------
# 9. Throughput
# ------------------------------------------------------------

if makespan > 0:

    throughput = (
        len(completed_jobs) / makespan
    )

else:
    throughput = 0.0


# ------------------------------------------------------------
# 10. CPU and GPU utilization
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
        total_cpu_seconds /
        total_cpu_capacity_seconds
    ) * 100

else:
    cpu_utilization = 0.0


if total_gpu_capacity_seconds > 0:

    gpu_utilization = (
        total_gpu_seconds /
        total_gpu_capacity_seconds
    ) * 100

else:
    gpu_utilization = 0.0


# ------------------------------------------------------------
# 11. DCGM energy
# ------------------------------------------------------------

dcgm_energy = []

for item in completed_jobs:

    energy = item["job"].get("gpu_energy")

    if energy is not None and energy >= 0:
        dcgm_energy.append(energy)


if dcgm_energy:

    total_energy = sum(dcgm_energy)

else:

    total_energy = None


# ------------------------------------------------------------
# 12. Results
# ------------------------------------------------------------

print("\n")
print("=" * 70)
print("STEP 4B — AEES SCHEDULING PERFORMANCE METRICS")
print("=" * 70)

print(f"Jobs tested          : {len(workload)}")
print(f"Jobs completed       : {len(completed_jobs)}")
print(f"Makespan             : {makespan:.2f} seconds")
print(f"Average waiting time : {average_waiting_time:.2f} seconds")
print(f"Throughput           : {throughput:.6f} jobs/second")
print(f"CPU utilization      : {cpu_utilization:.2f}%")
print(f"GPU utilization      : {gpu_utilization:.2f}%")

if total_energy is not None:

    print(f"DCGM energy          : {total_energy:.2f}")
    print(
        f"Jobs with DCGM energy: "
        f"{len(dcgm_energy)}"
    )

else:

    print("DCGM energy          : No matching energy data")


print("=" * 70)
print("STEP 4B COMPLETED")
print("=" * 70)