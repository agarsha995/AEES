# ==============================================================
# AEES FINAL ENHANCED PREDICTOR DIAGNOSTIC
# --------------------------------------------------------------
# Purpose:
# Analyse WHY the current Enhanced Similar Job Median
# Predictor beats or loses to the Similar Job Median Predictor.
#
# IMPORTANT:
# This diagnostic does NOT modify any predictor.
#
# Dataset:
# HPC2N-2002-2.2-cln.swf
#
# Split:
# 80% historical / 20% temporal test
# ==============================================================

from statistics import mean, median
from collections import defaultdict


# ==============================================================
# DATASET LOADER
# ==============================================================

def load_jobs(filename):

    jobs = []

    with open(filename, "r") as file:

        for line in file:

            if line.startswith(";"):
                continue

            data = line.split()

            if len(data) < 18:
                continue

            job = {
                "id": int(data[0]),
                "submit_time": int(data[1]),
                "wait_time": int(data[2]),
                "runtime": int(float(data[3])),
                "allocated_cpu": int(data[4]),
                "cpu": int(data[7]),
                "requested_time": int(data[8]),
                "queue": int(data[14])
            }

            jobs.append(job)

    return jobs


# ==============================================================
# CURRENT SIMILAR JOB MEDIAN
# ==============================================================

def similar_job_median(new_job, history):

    similar = []

    for job in history:

        if job["cpu"] == new_job["cpu"]:
            similar.append(job["runtime"])

    if len(similar) == 0:

        similar = [
            job["runtime"]
            for job in history
        ]

    return median(similar)


# ==============================================================
# CURRENT ENHANCED PREDICTOR
# ==============================================================

def enhanced_prediction(new_job, history):

    if len(history) == 0:
        return new_job["requested_time"], [], "NO_HISTORY"

    requested = new_job["requested_time"]
    cpu = new_job["cpu"]

    lower = requested * 0.80
    upper = requested * 1.20

    # ----------------------------------------------------------
    # Level 1:
    # Same CPU + requested runtime ±20%
    # ----------------------------------------------------------

    level1 = []

    for job in history:

        if (
            job["cpu"] == cpu
            and
            lower <= job["requested_time"] <= upper
        ):

            level1.append(job)

    if len(level1) > 0:

        runtimes = [
            job["runtime"]
            for job in level1
        ]

        return (
            median(runtimes),
            level1,
            "LEVEL_1"
        )

    # ----------------------------------------------------------
    # Level 2:
    # Same CPU
    # ----------------------------------------------------------

    level2 = []

    for job in history:

        if job["cpu"] == cpu:
            level2.append(job)

    if len(level2) > 0:

        runtimes = [
            job["runtime"]
            for job in level2
        ]

        return (
            median(runtimes),
            level2,
            "LEVEL_2"
        )

    # ----------------------------------------------------------
    # Level 3:
    # Entire history
    # ----------------------------------------------------------

    runtimes = [
        job["runtime"]
        for job in history
    ]

    return (
        median(runtimes),
        history,
        "LEVEL_3"
    )


# ==============================================================
# LOAD DATASET
# ==============================================================

print()
print("=" * 80)
print("FINAL ENHANCED PREDICTOR DIAGNOSTIC")
print("=" * 80)

jobs = load_jobs(
    "HPC2N-2002-2.2-cln.swf"
)

print()
print("Total Jobs Loaded :", len(jobs))


# ==============================================================
# TEMPORAL SPLIT
# ==============================================================

jobs.sort(
    key=lambda job: job["submit_time"]
)

split_index = int(
    len(jobs) * 0.80
)

history = jobs[:split_index]
test_jobs = jobs[split_index:]

print()
print("=" * 80)
print("TEMPORAL SPLIT")
print("=" * 80)

print(
    "Historical Jobs :", len(history)
)

print(
    "Testing Jobs    :", len(test_jobs)
)


# ==============================================================
# DIAGNOSTIC STORAGE
# ==============================================================

enhanced_wins = []
similar_wins = []
ties = []

all_results = []

level1_results = []

cpu_statistics = defaultdict(
    lambda: {
        "count": 0,
        "enhanced_error": [],
        "similar_error": [],
        "enhanced_wins": 0,
        "similar_wins": 0
    }
)


# ==============================================================
# ANALYSE EVERY TEST JOB
# ==============================================================

print()
print("=" * 80)
print("ANALYSING TEST JOBS")
print("=" * 80)

for index, job in enumerate(test_jobs, start=1):

    # ----------------------------------------------------------
    # Similar Job Median
    # ----------------------------------------------------------

    similar_pred = similar_job_median(
        job,
        history
    )

    # ----------------------------------------------------------
    # Enhanced Predictor
    # ----------------------------------------------------------

    enhanced_pred, matches, level = enhanced_prediction(
        job,
        history
    )

    actual = job["runtime"]

    similar_error = abs(
        actual - similar_pred
    )

    enhanced_error = abs(
        actual - enhanced_pred
    )

    # ----------------------------------------------------------
    # Match statistics
    # ----------------------------------------------------------

    match_count = len(matches)

    if match_count > 0:

        match_runtimes = [
            item["runtime"]
            for item in matches
        ]

        runtime_min = min(
            match_runtimes
        )

        runtime_max = max(
            match_runtimes
        )

        runtime_median = median(
            match_runtimes
        )

        runtime_spread = (
            runtime_max -
            runtime_min
        )

        runtime_half_range = (
            runtime_spread / 2
        )

    else:

        runtime_min = 0
        runtime_max = 0
        runtime_median = 0
        runtime_spread = 0
        runtime_half_range = 0

    # ----------------------------------------------------------
    # Requested-time distance
    # ----------------------------------------------------------

    requested = job["requested_time"]

    if match_count > 0:

        distances = [
            abs(
                item["requested_time"] -
                requested
            )
            for item in matches
        ]

        average_requested_distance = mean(
            distances
        )

    else:

        average_requested_distance = 0

    # ----------------------------------------------------------
    # Determine winner for this job
    # ----------------------------------------------------------

    if enhanced_error < similar_error:

        winner = "ENHANCED"

        enhanced_wins.append(
            (
                enhanced_error,
                job,
                similar_pred,
                enhanced_pred,
                match_count,
                runtime_spread,
                level
            )
        )

    elif similar_error < enhanced_error:

        winner = "SIMILAR_MEDIAN"

        similar_wins.append(
            (
                similar_error,
                job,
                similar_pred,
                enhanced_pred,
                match_count,
                runtime_spread,
                level
            )
        )

    else:

        winner = "TIE"

        ties.append(job)

    # ----------------------------------------------------------
    # Store result
    # ----------------------------------------------------------

    result = {
        "job": job,
        "actual": actual,
        "similar_prediction": similar_pred,
        "enhanced_prediction": enhanced_pred,
        "similar_error": similar_error,
        "enhanced_error": enhanced_error,
        "match_count": match_count,
        "runtime_spread": runtime_spread,
        "runtime_half_range": runtime_half_range,
        "average_requested_distance":
            average_requested_distance,
        "level": level,
        "winner": winner
    }

    all_results.append(result)

    # ----------------------------------------------------------
    # Level 1 results
    # ----------------------------------------------------------

    if level == "LEVEL_1":

        level1_results.append(
            result
        )

    # ----------------------------------------------------------
    # CPU statistics
    # ----------------------------------------------------------

    cpu = job["cpu"]

    cpu_statistics[cpu]["count"] += 1

    cpu_statistics[cpu]["enhanced_error"].append(
        enhanced_error
    )

    cpu_statistics[cpu]["similar_error"].append(
        similar_error
    )

    if enhanced_error < similar_error:

        cpu_statistics[cpu]["enhanced_wins"] += 1

    elif similar_error < enhanced_error:

        cpu_statistics[cpu]["similar_wins"] += 1

    # ----------------------------------------------------------
    # Progress
    # ----------------------------------------------------------

    if (
        index % 5000 == 0
        or
        index == len(test_jobs)
    ):

        percentage = (
            index /
            len(test_jobs)
        ) * 100

        print(
            f"Processed {index:,} / "
            f"{len(test_jobs):,} "
            f"({percentage:.1f}%)"
        )


# ==============================================================
# BASIC COMPARISON
# ==============================================================

print()
print("=" * 80)
print("ENHANCED VS SIMILAR MEDIAN")
print("=" * 80)

total = len(test_jobs)

print(
    f"Enhanced wins       : "
    f"{len(enhanced_wins):,} "
    f"({len(enhanced_wins) / total * 100:.2f}%)"
)

print(
    f"Similar Median wins : "
    f"{len(similar_wins):,} "
    f"({len(similar_wins) / total * 100:.2f}%)"
)

print(
    f"Ties                : "
    f"{len(ties):,} "
    f"({len(ties) / total * 100:.2f}%)"
)


# ==============================================================
# ERROR COMPARISON
# ==============================================================

print()
print("=" * 80)
print("ERROR COMPARISON")
print("=" * 80)

enhanced_win_errors = [
    item[0]
    for item in enhanced_wins
]

similar_win_errors = [
    item[0]
    for item in similar_wins
]

if enhanced_win_errors:

    print()
    print("When Enhanced Wins:")
    print(
        f"Average Enhanced Error : "
        f"{mean(enhanced_win_errors):.2f}"
    )

if similar_win_errors:

    print()
    print("When Similar Median Wins:")
    print(
        f"Average Similar Error : "
        f"{mean(similar_win_errors):.2f}"
    )


# ==============================================================
# MATCH COUNT ANALYSIS
# ==============================================================

print()
print("=" * 80)
print("MATCH COUNT ANALYSIS")
print("=" * 80)

match_groups = [
    (0, 5),
    (6, 10),
    (11, 20),
    (21, 50),
    (51, 100),
    (101, 500),
    (501, 100000000)
]

for lower, upper in match_groups:

    group = [
        r for r in level1_results
        if lower <= r["match_count"] <= upper
    ]

    if len(group) == 0:
        continue

    enhanced_error = mean(
        r["enhanced_error"]
        for r in group
    )

    similar_error = mean(
        r["similar_error"]
        for r in group
    )

    enhanced_better = sum(
        r["enhanced_error"] <
        r["similar_error"]
        for r in group
    )

    print()
    print(
        f"Matches {lower:>4} - {upper:<8}"
    )

    print(
        f"Jobs                 : {len(group):,}"
    )

    print(
        f"Enhanced MAE         : "
        f"{enhanced_error:.2f}"
    )

    print(
        f"Similar Median MAE   : "
        f"{similar_error:.2f}"
    )

    print(
        f"Enhanced wins        : "
        f"{enhanced_better:,} "
        f"({enhanced_better / len(group) * 100:.2f}%)"
    )


# ==============================================================
# RUNTIME VARIABILITY ANALYSIS
# ==============================================================

print()
print("=" * 80)
print("MATCHING-GROUP RUNTIME VARIABILITY")
print("=" * 80)

variability_groups = [
    (0, 1000),
    (1001, 5000),
    (5001, 10000),
    (10001, 50000),
    (50001, 100000),
    (100001, 1000000000)
]

for lower, upper in variability_groups:

    group = [
        r for r in level1_results
        if lower <= r["runtime_spread"] <= upper
    ]

    if len(group) == 0:
        continue

    enhanced_error = mean(
        r["enhanced_error"]
        for r in group
    )

    similar_error = mean(
        r["similar_error"]
        for r in group
    )

    enhanced_better = sum(
        r["enhanced_error"] <
        r["similar_error"]
        for r in group
    )

    print()
    print(
        f"Runtime Spread {lower:,} - {upper:,}"
    )

    print(
        f"Jobs                 : {len(group):,}"
    )

    print(
        f"Enhanced MAE         : "
        f"{enhanced_error:.2f}"
    )

    print(
        f"Similar Median MAE   : "
        f"{similar_error:.2f}"
    )

    print(
        f"Enhanced wins        : "
        f"{enhanced_better:,} "
        f"({enhanced_better / len(group) * 100:.2f}%)"
    )


# ==============================================================
# CPU GROUP ANALYSIS
# ==============================================================

print()
print("=" * 80)
print("CPU GROUP ANALYSIS")
print("=" * 80)

print(
    f"{'CPU':>6} "
    f"{'Jobs':>8} "
    f"{'Enh MAE':>15} "
    f"{'Sim MAE':>15} "
    f"{'Enh Wins':>10} "
    f"{'Sim Wins':>10}"
)

print("-" * 80)

for cpu in sorted(cpu_statistics):

    data = cpu_statistics[cpu]

    enhanced_mae = mean(
        data["enhanced_error"]
    )

    similar_mae = mean(
        data["similar_error"]
    )

    print(
        f"{cpu:>6} "
        f"{data['count']:>8} "
        f"{enhanced_mae:>15.2f} "
        f"{similar_mae:>15.2f} "
        f"{data['enhanced_wins']:>10} "
        f"{data['similar_wins']:>10}"
    )


# ==============================================================
# WORST CASES WHERE ENHANCED LOSES
# ==============================================================

print()
print("=" * 80)
print("20 WORST CASES WHERE ENHANCED LOSES")
print("=" * 80)

enhanced_losses = sorted(
    similar_wins,
    key=lambda x: (
        x[0] -
        x[3] if False else
        abs(
            x[2] -
            x[1]["runtime"]
        ) -
        abs(
            x[3] -
            x[1]["runtime"]
        )
    ),
    reverse=True
)

print(
    f"{'Job ID':>10} "
    f"{'CPU':>5} "
    f"{'Requested':>12} "
    f"{'Actual':>12} "
    f"{'Similar':>12} "
    f"{'Enhanced':>12} "
    f"{'Matches':>8} "
    f"{'Spread':>12}"
)

print("-" * 100)

for item in enhanced_losses[:20]:

    _, job, similar_pred, enhanced_pred, match_count, spread, level = item

    actual = job["runtime"]

    print(
        f"{job['id']:>10} "
        f"{job['cpu']:>5} "
        f"{job['requested_time']:>12} "
        f"{actual:>12} "
        f"{similar_pred:>12.2f} "
        f"{enhanced_pred:>12.2f} "
        f"{match_count:>8} "
        f"{spread:>12.2f}"
    )


# ==============================================================
# BEST CASES WHERE ENHANCED WINS
# ==============================================================

print()
print("=" * 80)
print("20 BEST CASES WHERE ENHANCED WINS")
print("=" * 80)

enhanced_best = sorted(
    enhanced_wins,
    key=lambda x: (
        abs(
            x[3] -
            x[1]["runtime"]
        ) -
        abs(
            x[2] -
            x[1]["runtime"]
        )
    )
)

print(
    f"{'Job ID':>10} "
    f"{'CPU':>5} "
    f"{'Requested':>12} "
    f"{'Actual':>12} "
    f"{'Similar':>12} "
    f"{'Enhanced':>12} "
    f"{'Matches':>8} "
    f"{'Spread':>12}"
)

print("-" * 100)

for item in enhanced_best[:20]:

    _, job, similar_pred, enhanced_pred, match_count, spread, level = item

    actual = job["runtime"]

    print(
        f"{job['id']:>10} "
        f"{job['cpu']:>5} "
        f"{job['requested_time']:>12} "
        f"{actual:>12} "
        f"{similar_pred:>12.2f} "
        f"{enhanced_pred:>12.2f} "
        f"{match_count:>8} "
        f"{spread:>12.2f}"
    )


# ==============================================================
# FINAL INTERPRETATION DATA
# ==============================================================

print()
print("=" * 80)
print("FINAL DIAGNOSTIC SUMMARY")
print("=" * 80)

print()
print(
    "Level-1 jobs using Same CPU + ±20% :",
    len(level1_results)
)

if level1_results:

    average_matches = mean(
        r["match_count"]
        for r in level1_results
    )

    median_matches = median(
        r["match_count"]
        for r in level1_results
    )

    average_spread = mean(
        r["runtime_spread"]
        for r in level1_results
    )

    median_spread = median(
        r["runtime_spread"]
        for r in level1_results
    )

    print(
        f"Average matching jobs : "
        f"{average_matches:.2f}"
    )

    print(
        f"Median matching jobs  : "
        f"{median_matches:.2f}"
    )

    print(
        f"Average runtime spread: "
        f"{average_spread:.2f} seconds"
    )

    print(
        f"Median runtime spread : "
        f"{median_spread:.2f} seconds"
    )


print()
print("=" * 80)
print("DIAGNOSTIC COMPLETE")
print("=" * 80)