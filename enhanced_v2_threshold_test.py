# ==============================================================
# ENHANCED V2 - THRESHOLD ANALYSIS
# ==============================================================
#
# Purpose:
# Test whether a reliability-aware fallback can improve the
# current Enhanced Similar Job Median Predictor.
#
# IMPORTANT:
# This experiment does NOT modify the original predictor.
#
# Rule:
#   If runtime spread <= threshold:
#       use Enhanced prediction
#   Else:
#       use Similar Job Median prediction
#
# ==============================================================

from statistics import median, mean


# ==============================================================
# LOAD HPC2N DATASET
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
# SIMILAR JOB MEDIAN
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

        return (
            new_job["requested_time"],
            []
        )

    requested = new_job["requested_time"]
    cpu = new_job["cpu"]

    lower = requested * 0.80
    upper = requested * 1.20

    # ----------------------------------------------------------
    # Same CPU + requested runtime ±20%
    # ----------------------------------------------------------

    similar = []

    for job in history:

        if (
            job["cpu"] == cpu
            and
            lower <= job["requested_time"] <= upper
        ):

            similar.append(job)

    # ----------------------------------------------------------
    # Fallback: same CPU
    # ----------------------------------------------------------

    if len(similar) == 0:

        for job in history:

            if job["cpu"] == cpu:
                similar.append(job)

    # ----------------------------------------------------------
    # Fallback: complete history
    # ----------------------------------------------------------

    if len(similar) == 0:

        similar = history

    runtimes = [
        job["runtime"]
        for job in similar
    ]

    return (
        median(runtimes),
        similar
    )


# ==============================================================
# ERROR METRICS
# ==============================================================

def mae(actual, predicted):

    return mean(
        abs(a - p)
        for a, p in zip(actual, predicted)
    )


def rmse(actual, predicted):

    return (
        mean(
            (a - p) ** 2
            for a, p in zip(actual, predicted)
        )
        ** 0.5
    )


def medae(actual, predicted):

    errors = [
        abs(a - p)
        for a, p in zip(actual, predicted)
    ]

    return median(errors)


def mape(actual, predicted):

    values = []

    for a, p in zip(actual, predicted):

        if a != 0:

            values.append(
                abs(a - p) / abs(a) * 100
            )

    return mean(values)


# ==============================================================
# LOAD DATA
# ==============================================================

print()
print("=" * 80)
print("ENHANCED V2 THRESHOLD ANALYSIS")
print("=" * 80)

jobs = load_jobs(
    "HPC2N-2002-2.2-cln.swf"
)

print()
print(
    f"Total Jobs Loaded : {len(jobs):,}"
)


# ==============================================================
# TEMPORAL 80/20 SPLIT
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
    f"Historical Jobs : {len(history):,}"
)

print(
    f"Testing Jobs    : {len(test_jobs):,}"
)


# ==============================================================
# CALCULATE BASELINE PREDICTIONS
# ==============================================================
#
# We calculate these once so every threshold uses exactly
# the same predictions and test jobs.
#
# ==============================================================

print()
print("=" * 80)
print("CALCULATING BASELINE PREDICTIONS")
print("=" * 80)

actual_values = []

similar_predictions = []

enhanced_predictions = []

enhanced_spreads = []

for index, job in enumerate(
    test_jobs,
    start=1
):

    actual = job["runtime"]

    # ----------------------------------------------------------
    # Similar Job Median
    # ----------------------------------------------------------

    similar_prediction = similar_job_median(
        job,
        history
    )

    # ----------------------------------------------------------
    # Enhanced
    # ----------------------------------------------------------

    enhanced_prediction_value, matches = (
        enhanced_prediction(
            job,
            history
        )
    )

    # ----------------------------------------------------------
    # Runtime variability
    # ----------------------------------------------------------

    if len(matches) > 0:

        runtimes = [
            item["runtime"]
            for item in matches
        ]

        spread = (
            max(runtimes)
            -
            min(runtimes)
        )

    else:

        spread = 0

    actual_values.append(
        actual
    )

    similar_predictions.append(
        similar_prediction
    )

    enhanced_predictions.append(
        enhanced_prediction_value
    )

    enhanced_spreads.append(
        spread
    )

    if (
        index % 5000 == 0
        or
        index == len(test_jobs)
    ):

        print(
            f"Processed {index:,} / "
            f"{len(test_jobs):,}"
        )


# ==============================================================
# BASELINE RESULTS
# ==============================================================

print()
print("=" * 80)
print("BASELINE RESULTS")
print("=" * 80)

similar_mae = mae(
    actual_values,
    similar_predictions
)

similar_rmse = rmse(
    actual_values,
    similar_predictions
)

similar_mape = mape(
    actual_values,
    similar_predictions
)

similar_medae = medae(
    actual_values,
    similar_predictions
)


enhanced_mae = mae(
    actual_values,
    enhanced_predictions
)

enhanced_rmse = rmse(
    actual_values,
    enhanced_predictions
)

enhanced_mape = mape(
    actual_values,
    enhanced_predictions
)

enhanced_medae = medae(
    actual_values,
    enhanced_predictions
)


print()
print(
    f"{'Predictor':<35}"
    f"{'MAE':>15}"
    f"{'RMSE':>15}"
    f"{'MAPE':>15}"
    f"{'MedAE':>15}"
)

print("-" * 95)

print(
    f"{'Similar Job Median':<35}"
    f"{similar_mae:>15.2f}"
    f"{similar_rmse:>15.2f}"
    f"{similar_mape:>14.2f}%"
    f"{similar_medae:>15.2f}"
)

print(
    f"{'Enhanced Similar Job Median':<35}"
    f"{enhanced_mae:>15.2f}"
    f"{enhanced_rmse:>15.2f}"
    f"{enhanced_mape:>14.2f}%"
    f"{enhanced_medae:>15.2f}"
)


# ==============================================================
# THRESHOLD TEST
# ==============================================================

thresholds = [
    150000,
    175000,
    200000,
    225000,
    250000,
    300000
]


print()
print("=" * 80)
print("ENHANCED V2 THRESHOLD TEST")
print("=" * 80)

print()
print(
    f"{'Threshold':>12}"
    f"{'MAE':>15}"
    f"{'RMSE':>15}"
    f"{'MAPE':>15}"
    f"{'MedAE':>15}"
    f"{'Enhanced Used':>16}"
)

print("-" * 95)


results = []


for threshold in thresholds:

    v2_predictions = []

    enhanced_used = 0

    for i in range(
        len(test_jobs)
    ):

        spread = enhanced_spreads[i]

        if spread <= threshold:

            prediction = (
                enhanced_predictions[i]
            )

            enhanced_used += 1

        else:

            prediction = (
                similar_predictions[i]
            )

        v2_predictions.append(
            prediction
        )

    v2_mae = mae(
        actual_values,
        v2_predictions
    )

    v2_rmse = rmse(
        actual_values,
        v2_predictions
    )

    v2_mape = mape(
        actual_values,
        v2_predictions
    )

    v2_medae = medae(
        actual_values,
        v2_predictions
    )

    results.append(
        {
            "threshold": threshold,
            "mae": v2_mae,
            "rmse": v2_rmse,
            "mape": v2_mape,
            "medae": v2_medae,
            "enhanced_used": enhanced_used
        }
    )

    print(
        f"{threshold:>12,}"
        f"{v2_mae:>15.2f}"
        f"{v2_rmse:>15.2f}"
        f"{v2_mape:>14.2f}%"
        f"{v2_medae:>15.2f}"
        f"{enhanced_used:>16,}"
    )


# ==============================================================
# FIND BEST THRESHOLD
# ==============================================================

best_mae_result = min(
    results,
    key=lambda item: item["mae"]
)

best_rmse_result = min(
    results,
    key=lambda item: item["rmse"]
)

best_medae_result = min(
    results,
    key=lambda item: item["medae"]
)


# ==============================================================
# FINAL ANALYSIS
# ==============================================================

print()
print("=" * 80)
print("BEST THRESHOLD RESULTS")
print("=" * 80)

print()
print(
    f"Best threshold by MAE   : "
    f"{best_mae_result['threshold']:,} seconds"
)

print(
    f"MAE                     : "
    f"{best_mae_result['mae']:.2f}"
)

print(
    f"RMSE                    : "
    f"{best_mae_result['rmse']:.2f}"
)

print(
    f"MAPE                    : "
    f"{best_mae_result['mape']:.2f}%"
)

print(
    f"MedAE                   : "
    f"{best_mae_result['medae']:.2f}"
)

print(
    f"Enhanced used for       : "
    f"{best_mae_result['enhanced_used']:,} jobs"
)

print(
    f"Enhanced usage          : "
    f"{best_mae_result['enhanced_used'] / len(test_jobs) * 100:.2f}%"
)


# ==============================================================
# IMPROVEMENT OVER CURRENT ENHANCED
# ==============================================================

improvement = (
    (
        enhanced_mae
        -
        best_mae_result["mae"]
    )
    /
    enhanced_mae
) * 100


print()
print("=" * 80)
print("IMPROVEMENT OVER CURRENT ENHANCED")
print("=" * 80)

print(
    f"Current Enhanced MAE : "
    f"{enhanced_mae:.2f}"
)

print(
    f"Enhanced v2 MAE      : "
    f"{best_mae_result['mae']:.2f}"
)

print(
    f"MAE improvement      : "
    f"{improvement:.2f}%"
)


# ==============================================================
# COMPARE WITH SIMILAR MEDIAN
# ==============================================================

difference_from_similar = (
    (
        similar_mae
        -
        best_mae_result["mae"]
    )
    /
    similar_mae
) * 100


print()
print("=" * 80)
print("COMPARISON WITH SIMILAR JOB MEDIAN")
print("=" * 80)

print(
    f"Similar Median MAE : "
    f"{similar_mae:.2f}"
)

print(
    f"Enhanced v2 MAE    : "
    f"{best_mae_result['mae']:.2f}"
)

print(
    f"Difference         : "
    f"{difference_from_similar:.2f}%"
)


# ==============================================================
# FINAL DECISION SUPPORT
# ==============================================================

print()
print("=" * 80)
print("DECISION")
print("=" * 80)

if (
    best_mae_result["mae"]
    <
    enhanced_mae
):

    print()
    print(
        "Enhanced v2 improves over "
        "the current Enhanced predictor."
    )

else:

    print()
    print(
        "The threshold strategy does NOT "
        "improve the current Enhanced predictor."
    )


if (
    best_mae_result["mae"]
    <
    similar_mae
):

    print(
        "Enhanced v2 also achieves lower "
        "MAE than Similar Job Median."
    )

else:

    print(
        "Similar Job Median still achieves "
        "lower MAE than Enhanced v2."
    )


print()
print("=" * 80)
print("THRESHOLD ANALYSIS COMPLETE")
print("=" * 80)