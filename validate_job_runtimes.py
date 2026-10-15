import pandas as pd
from pathlib import Path

# ============================================================
# AEES — Validate Runtime Consistency
# ============================================================

DCGM_FILE = "dcgm.csv"
SCHEDULER_FILE = "scheduler_data.csv"

print()
print("=" * 70)
print("AEES — JOB RUNTIME CONSISTENCY VALIDATION")
print("=" * 70)

# ------------------------------------------------------------
# STEP 1 — Load datasets
# ------------------------------------------------------------

for filename in [DCGM_FILE, SCHEDULER_FILE]:
    if not Path(filename).exists():
        raise FileNotFoundError(
            f"{filename} was not found in the current directory."
        )

dcgm = pd.read_csv(DCGM_FILE, low_memory=False)
scheduler = pd.read_csv(
    SCHEDULER_FILE,
    low_memory=False
)

print("\nDCGM records:", len(dcgm))
print("Scheduler records:", len(scheduler))

# ------------------------------------------------------------
# STEP 2 — Prepare columns
# ------------------------------------------------------------

required_dcgm = [
    "id_job",
    "totalexecutiontime_sec",
]

required_scheduler = [
    "id_job",
    "time_start",
    "time_end",
]

for column in required_dcgm:
    if column not in dcgm.columns:
        raise ValueError(
            f"Missing DCGM column: {column}"
        )

for column in required_scheduler:
    if column not in scheduler.columns:
        raise ValueError(
            f"Missing scheduler column: {column}"
        )

dcgm["id_job"] = dcgm["id_job"].astype("string")
scheduler["id_job"] = scheduler["id_job"].astype("string")

for column in ["totalexecutiontime_sec"]:
    dcgm[column] = pd.to_numeric(
        dcgm[column],
        errors="coerce"
    )

for column in ["time_start", "time_end"]:
    scheduler[column] = pd.to_numeric(
        scheduler[column],
        errors="coerce"
    )

# ------------------------------------------------------------
# STEP 3 — Calculate scheduler timestamp duration
# ------------------------------------------------------------

scheduler["scheduler_duration_seconds"] = (
    scheduler["time_end"] - scheduler["time_start"]
)

valid_scheduler = scheduler.loc[
    scheduler["id_job"].notna()
    & scheduler["time_start"].notna()
    & scheduler["time_end"].notna()
    & (scheduler["scheduler_duration_seconds"] >= 0)
].copy()

# ------------------------------------------------------------
# STEP 4 — Check for duplicate scheduler job IDs
# ------------------------------------------------------------

print("\n[STEP 1] Scheduler job-ID uniqueness")
print("-" * 70)

duplicate_jobs = (
    valid_scheduler["id_job"].duplicated(keep=False)
)

print(
    "Scheduler records with a duplicated job ID:",
    duplicate_jobs.sum()
)

print(
    "Unique scheduler job IDs:",
    valid_scheduler["id_job"].nunique()
)

# We only merge scheduler IDs that have exactly one record.
scheduler_counts = (
    valid_scheduler.groupby("id_job").size()
)

unique_scheduler_ids = scheduler_counts[
    scheduler_counts == 1
].index

scheduler_unique = valid_scheduler.loc[
    valid_scheduler["id_job"].isin(unique_scheduler_ids)
].copy()

# ------------------------------------------------------------
# STEP 5 — Aggregate DCGM runtime by job
# ------------------------------------------------------------

# Multiple DCGM records can belong to the same job.
# Their recorded runtime is not summed.
dcgm_runtime = (
    dcgm.dropna(
        subset=["id_job", "totalexecutiontime_sec"]
    )
    .groupby("id_job", as_index=False)
    .agg(
        dcgm_runtime_seconds=(
            "totalexecutiontime_sec",
            "median"
        ),
        dcgm_record_count=(
            "totalexecutiontime_sec",
            "count"
        ),
        dcgm_runtime_min=(
            "totalexecutiontime_sec",
            "min"
        ),
        dcgm_runtime_max=(
            "totalexecutiontime_sec",
            "max"
        )
    )
)

# ------------------------------------------------------------
# STEP 6 — Match the two datasets
# ------------------------------------------------------------

comparison = dcgm_runtime.merge(
    scheduler_unique[
        [
            "id_job",
            "time_start",
            "time_end",
            "scheduler_duration_seconds",
        ]
    ],
    on="id_job",
    how="inner",
    validate="one_to_one"
)

comparison["runtime_difference_seconds"] = (
    comparison["dcgm_runtime_seconds"]
    - comparison["scheduler_duration_seconds"]
)

comparison["absolute_runtime_difference_seconds"] = (
    comparison["runtime_difference_seconds"].abs()
)

print("\n[STEP 2] Runtime comparison")
print("-" * 70)

print("Matched unique jobs:", len(comparison))

if len(comparison) > 0:

    print(
        "Median absolute difference:",
        f"{comparison['absolute_runtime_difference_seconds'].median():,.2f} seconds"
    )

    print(
        "Mean absolute difference:",
        f"{comparison['absolute_runtime_difference_seconds'].mean():,.2f} seconds"
    )

    # A tolerance of 60 seconds is a diagnostic threshold,
    # not a declaration that the records are correct.
    within_60_seconds = (
        comparison["absolute_runtime_difference_seconds"] <= 60
    )

    print(
        "Jobs within 60 seconds:",
        f"{within_60_seconds.sum()} "
        f"({within_60_seconds.mean() * 100:.2f}%)"
    )

    print("\nLargest runtime discrepancies:")

    print(
        comparison.nlargest(
            20,
            "absolute_runtime_difference_seconds"
        )[
            [
                "id_job",
                "dcgm_runtime_seconds",
                "scheduler_duration_seconds",
                "runtime_difference_seconds",
                "dcgm_record_count",
            ]
        ].to_string(index=False)
    )

    comparison.to_csv(
        "runtime_consistency_results.csv",
        index=False
    )

    print("\nSaved: runtime_consistency_results.csv")

else:
    print("No jobs could be matched for comparison.")

# ------------------------------------------------------------
# FINAL
# ------------------------------------------------------------

print()
print("=" * 70)
print("RUNTIME CONSISTENCY VALIDATION COMPLETED")
print("=" * 70)