

# Import Python's random module
import random

random.seed(42)

jobs = []

with open("HPC2N-2002-2.2-cln.swf", "r") as file:

    for line in file:

        if line.startswith(";"):
            continue

        data = line.split()

        job = {

            # Job ID
            "id": int(data[0]),

            # Submit Time
            "submit_time": int(data[1]),

            # Waiting Time
            "wait_time": int(data[2]),

            # Actual Runtime
            "runtime": int(float(data[3])),

            # Allocated CPUs
            "allocated_cpu": int(data[4]),

            # Requested CPUs
            "cpu": int(data[7]),

            # Requested Runtime
            "requested_time": int(data[8]),

            # Queue ID
            "queue": int(data[14]),

            # Executable Number
            "executable": int(data[13])

        }

        # Add every job
        jobs.append(job)


print("Total jobs loaded =", len(jobs))

print("Unique executable numbers =",
      len(set(job["executable"] for job in jobs)))

print("\nFirst 20 jobs:")

for job in jobs[:20]:
    print(
        "Job", job["id"],
        "| CPU =", job["cpu"],
        "| Requested =", job["requested_time"],
        "| Executable =", job["executable"],
        "| Runtime =", job["runtime"]
    )

from collections import Counter

queue_counts = Counter(job["queue"] for job in jobs)

print("\nUnique queue IDs =", len(queue_counts))

print("\nQueue distribution:")
for queue, count in sorted(queue_counts.items()):
    print("Queue", queue, "=", count, "jobs")

different_cpu = [
    job for job in jobs
    if job["allocated_cpu"] != job["cpu"]
]

print("Total jobs =", len(jobs))
print("Jobs where allocated CPU != requested CPU =", len(different_cpu))

print("\nFirst 20 differences:")

for job in different_cpu[:20]:
    print(
        "Job", job["id"],
        "| Requested CPU =", job["cpu"],
        "| Allocated CPU =", job["allocated_cpu"],
        "| Requested Time =", job["requested_time"],
        "| Runtime =", job["runtime"]
    )

# Check the quality of the current similarity groups
# Current rule:
#   1. Same requested CPU
#   2. Requested runtime within +/-20%

from collections import defaultdict
import statistics

groups = defaultdict(list)

# Create similarity groups
for job in jobs:
    requested = job["requested_time"]

    lower = requested * 0.80
    upper = requested * 1.20

    key = (job["cpu"], requested)

    groups[key].append(job["runtime"])


# Analyse the groups
group_results = []

for key, runtimes in groups.items():

    if len(runtimes) < 2:
        continue

    cpu, requested_time = key

    minimum = min(runtimes)
    maximum = max(runtimes)
    median_runtime = statistics.median(runtimes)

    spread = maximum - minimum

    group_results.append({
        "cpu": cpu,
        "requested_time": requested_time,
        "jobs": len(runtimes),
        "min_runtime": minimum,
        "max_runtime": maximum,
        "median_runtime": median_runtime,
        "spread": spread
    })


# Sort by largest runtime spread
group_results.sort(
    key=lambda x: x["spread"],
    reverse=True
)


print("\nTotal similarity groups =", len(group_results))

print("\nTop 20 groups with the largest runtime spread:")

for group in group_results[:20]:

    print(
        "CPU =", group["cpu"],
        "| Requested =", group["requested_time"],
        "| Jobs =", group["jobs"],
        "| Min =", group["min_runtime"],
        "| Max =", group["max_runtime"],
        "| Median =", group["median_runtime"],
        "| Spread =", group["spread"]
    )

# ---------------------------------------------------------
# Diagnostic: Mean vs Median within similarity groups
# ---------------------------------------------------------

print("\nMean vs Median for the 20 largest similarity groups:")

# Sort groups by number of jobs
largest_groups = sorted(
    group_results,
    key=lambda x: x["jobs"],
    reverse=True
)

for group in largest_groups[:20]:

    cpu = group["cpu"]
    requested_time = group["requested_time"]

    # Rebuild the group
    runtimes = []

    lower = requested_time * 0.80
    upper = requested_time * 1.20

    for job in jobs:

        if (
            job["cpu"] == cpu
            and lower <= job["requested_time"] <= upper
        ):
            runtimes.append(job["runtime"])

    mean_runtime = statistics.mean(runtimes)
    median_runtime = statistics.median(runtimes)

    print(
        "CPU =", cpu,
        "| Requested =", requested_time,
        "| Jobs =", len(runtimes),
        "| Mean =", round(mean_runtime, 2),
        "| Median =", median_runtime,
        "| Min =", min(runtimes),
        "| Max =", max(runtimes)
    )

# ---------------------------------------------------------
# Diagnostic: Actual Runtime / Requested Runtime Ratio
# ---------------------------------------------------------

ratios = []

for job in jobs:

    if job["requested_time"] > 0 and job["runtime"] >= 0:

        ratio = job["runtime"] / job["requested_time"]

        ratios.append(ratio)


print("\nRuntime / Requested-Time Ratio")

print("Total valid jobs =", len(ratios))
print("Mean ratio =", statistics.mean(ratios))
print("Median ratio =", statistics.median(ratios))
print("Minimum ratio =", min(ratios))
print("Maximum ratio =", max(ratios))

# Count jobs according to how much of their requested
# runtime they actually used.

below_10 = sum(1 for r in ratios if r < 0.10)
between_10_50 = sum(1 for r in ratios if 0.10 <= r < 0.50)
between_50_100 = sum(1 for r in ratios if 0.50 <= r <= 1.00)
above_100 = sum(1 for r in ratios if r > 1.00)

print("\nRatio distribution:")

print("Below 10%      =", below_10)
print("10% - 50%      =", between_10_50)
print("50% - 100%     =", between_50_100)
print("Above 100%     =", above_100)

# ---------------------------------------------------------
# Diagnostic: Runtime distribution by requested CPU
# ---------------------------------------------------------

from collections import defaultdict

cpu_runtimes = defaultdict(list)

for job in jobs:
    if job["runtime"] >= 0:
        cpu_runtimes[job["cpu"]].append(job["runtime"])


print("\nRuntime distribution by requested CPU:")

for cpu in sorted(cpu_runtimes):

    runtimes = cpu_runtimes[cpu]

    if len(runtimes) < 10:
        continue

    runtimes_sorted = sorted(runtimes)

    q1 = statistics.quantiles(
        runtimes_sorted,
        n=4
    )[0]

    median_runtime = statistics.median(runtimes_sorted)

    q3 = statistics.quantiles(
        runtimes_sorted,
        n=4
    )[2]

    print(
        "CPU =", cpu,
        "| Jobs =", len(runtimes),
        "| Q1 =", round(q1, 2),
        "| Median =", round(median_runtime, 2),
        "| Q3 =", round(q3, 2),
        "| Min =", min(runtimes),
        "| Max =", max(runtimes)
    )