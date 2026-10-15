import pandas as pd
from pathlib import Path

# ============================================================
# AEES — Runtime Mismatch Investigation
# STEP 1: Basic Runtime Statistics
# ============================================================

DCGM_FILE = "dcgm.csv"

print()
print("=" * 65)
print("AEES — RUNTIME MISMATCH INVESTIGATION")
print("=" * 65)

# ------------------------------------------------------------
# STEP 1 — Check whether the dataset exists
# ------------------------------------------------------------

if not Path(DCGM_FILE).exists():
    raise FileNotFoundError(
        "dcgm.csv not found. Place this script in the "
        "directory containing dcgm.csv."
    )

# ------------------------------------------------------------
# STEP 2 — Load the dataset
# ------------------------------------------------------------

print("\n[STEP 1] Loading DCGM dataset...")

df = pd.read_csv(DCGM_FILE, low_memory=False)

print("Dataset loaded successfully.")
print("Total records:", len(df))

# ------------------------------------------------------------
# STEP 3 — Check the required column
# ------------------------------------------------------------

runtime_column = "totalexecutiontime_sec"

if runtime_column not in df.columns:
    raise ValueError(
        f"Required column '{runtime_column}' was not found."
    )

print("Runtime column verified:", runtime_column)

# ------------------------------------------------------------
# STEP 4 — Convert execution time to numeric
# ------------------------------------------------------------

df[runtime_column] = pd.to_numeric(
    df[runtime_column],
    errors="coerce"
)

# ------------------------------------------------------------
# STEP 5 — Count missing and invalid runtime values
# ------------------------------------------------------------

print("\n[STEP 2] Runtime data quality")
print("-" * 65)

missing_count = df[runtime_column].isna().sum()

negative_count = (
    df[runtime_column].notna()
    & (df[runtime_column] < 0)
).sum()

zero_count = (
    df[runtime_column].notna()
    & (df[runtime_column] == 0)
).sum()

print("Missing or non-numeric values:", missing_count)
print("Negative runtime values      :", negative_count)
print("Zero runtime values           :", zero_count)

# ------------------------------------------------------------
# STEP 6 — Calculate basic runtime statistics
# ------------------------------------------------------------

print("\n[STEP 3] Basic runtime statistics")
print("-" * 65)

valid_runtime = df.loc[
    df[runtime_column].notna()
    & (df[runtime_column] > 0),
    runtime_column
]

print("Total DCGM records:", len(df))
print("Valid positive runtimes:", len(valid_runtime))

if len(valid_runtime) > 0:

    print(
        "Minimum runtime:",
        f"{valid_runtime.min():,.2f} seconds"
    )

    print(
        "Maximum runtime:",
        f"{valid_runtime.max():,.2f} seconds"
    )

    print(
        "Mean runtime:",
        f"{valid_runtime.mean():,.2f} seconds"
    )

    print(
        "Median runtime:",
        f"{valid_runtime.median():,.2f} seconds"
    )

    print(
        "90th percentile runtime:",
        f"{valid_runtime.quantile(0.90):,.2f} seconds"
    )

    print(
        "95th percentile runtime:",
        f"{valid_runtime.quantile(0.95):,.2f} seconds"
    )

else:
    print("No valid positive runtime values were found.")

# ------------------------------------------------------------
# STEP 7 — Calculate implied duration
# ------------------------------------------------------------

print("\n[STEP 4] Implied duration analysis")
print("-" * 65)

required_columns = [
    "energyconsumed_joules",
    "powerusage_watts_avg",
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

# Convert energy and power to numeric values.
for column in required_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

# Keep records with positive energy, positive power,
# and positive recorded execution time.
valid_mask = (
    df["energyconsumed_joules"].notna()
    & (df["energyconsumed_joules"] > 0)
    & df["powerusage_watts_avg"].notna()
    & (df["powerusage_watts_avg"] > 0)
    & df[runtime_column].notna()
    & (df[runtime_column] > 0)
)

duration_df = df.loc[valid_mask].copy()

# Implied duration = recorded energy / average power.
duration_df["implied_duration_seconds"] = (
    duration_df["energyconsumed_joules"]
    / duration_df["powerusage_watts_avg"]
)

# Compare implied duration with recorded execution time.
duration_df["duration_ratio"] = (
    duration_df["implied_duration_seconds"]
    / duration_df[runtime_column]
)

duration_df["duration_difference_seconds"] = (
    duration_df["implied_duration_seconds"]
    - duration_df[runtime_column]
)

print(
    "Records with valid energy, power and runtime:",
    len(duration_df)
)

print(
    "Median recorded runtime:",
    f"{duration_df[runtime_column].median():,.2f} seconds"
)

print(
    "Median implied duration:",
    f"{duration_df['implied_duration_seconds'].median():,.2f} seconds"
)

print(
    "Median duration ratio:",
    f"{duration_df['duration_ratio'].median():.6f}"
)

print(
    "Mean duration ratio:",
    f"{duration_df['duration_ratio'].mean():.6f}"
)

# Count records where implied duration is shorter or longer.
shorter_count = (
    duration_df["implied_duration_seconds"]
    < duration_df[runtime_column]
).sum()

longer_count = (
    duration_df["implied_duration_seconds"]
    > duration_df[runtime_column]
).sum()

equal_count = (
    duration_df["implied_duration_seconds"]
    == duration_df[runtime_column]
).sum()

print(
    "Implied duration shorter than recorded runtime:",
    f"{shorter_count} ({shorter_count / len(duration_df) * 100:.2f}%)"
)

print(
    "Implied duration longer than recorded runtime:",
    f"{longer_count} ({longer_count / len(duration_df) * 100:.2f}%)"
)

print(
    "Equal durations:",
    f"{equal_count} ({equal_count / len(duration_df) * 100:.2f}%)"
)

# Save the diagnostic records.
duration_df.to_csv(
    "runtime_mismatch_results.csv",
    index=False
)

print("\nSaved: runtime_mismatch_results.csv")

# ------------------------------------------------------------
# STEP 8 — Investigate the 20 longest recorded runtimes
# ------------------------------------------------------------

print("\n[STEP 5] Top 20 longest recorded runtimes")
print("-" * 65)

# Select the relevant columns.
columns_to_display = [
    "id_job",
    "gpu_id",
    "Node",
    "totalexecutiontime_sec",
    "energyconsumed_joules",
    "powerusage_watts_avg",
]

available_columns = [
    column
    for column in columns_to_display
    if column in df.columns
]

# Sort records by recorded execution time.
top_runtime_df = (
    df.nlargest(20, "totalexecutiontime_sec")
    .copy()
)

print(
    top_runtime_df[available_columns].to_string(
        index=False
    )
)

# Save the results for detailed inspection.
top_runtime_df.to_csv(
    "top_20_longest_runtimes.csv",
    index=False
)

print("\nSaved: top_20_longest_runtimes.csv")

# ------------------------------------------------------------
# STEP 9 — Investigate clustered long runtimes
# ------------------------------------------------------------

print("\n[STEP 6] Investigating clustered long runtimes")
print("-" * 65)

# Examine records with runtimes between 2,680,000
# and 2,710,000 seconds.
lower_bound = 2_680_000
upper_bound = 2_710_000

cluster_df = df.loc[
    df["totalexecutiontime_sec"].between(
        lower_bound,
        upper_bound,
        inclusive="both"
    )
].copy()

print("Runtime range:")
print(f"{lower_bound:,} to {upper_bound:,} seconds")

print("\nRecords in this range:", len(cluster_df))

print(
    "Unique jobs in this range:",
    cluster_df["id_job"].nunique()
)

print(
    "Unique GPU IDs in this range:",
    cluster_df["gpu_id"].nunique()
)

print(
    "Unique nodes in this range:",
    cluster_df["Node"].nunique()
)

if len(cluster_df) > 0:

    print("\nRuntime distribution within this range:")

    print(
        cluster_df["totalexecutiontime_sec"]
        .describe()
        .to_string()
    )

    print("\nMost frequent exact runtime values:")

    print(
        cluster_df["totalexecutiontime_sec"]
        .value_counts()
        .head(15)
        .to_string()
    )

    # Save all matching records for inspection.
    cluster_df.to_csv(
        "clustered_long_runtime_records.csv",
        index=False
    )

    print(
        "\nSaved: clustered_long_runtime_records.csv"
    )

else:
    print("No records found in the selected range.")

# ------------------------------------------------------------
# STEP 7 — Compare long runtimes with scheduler dataset
# ------------------------------------------------------------

print("\n[STEP 7] Comparing long runtimes with scheduler data")
print("-" * 65)

SCHEDULER_FILE = "scheduler_data.csv"

if not Path(SCHEDULER_FILE).exists():
    print("scheduler_data.csv not found. Comparison skipped.")

else:
    scheduler_df = pd.read_csv(
        SCHEDULER_FILE,
        low_memory=False
    )

    # Job IDs from the clustered runtime records.
    long_job_ids = cluster_df["id_job"].dropna().unique()

    print("Long-runtime job IDs:", len(long_job_ids))

    print("\nChecking scheduler columns...")

    print(scheduler_df.columns.tolist())

    # Match jobs using their IDs.
    scheduler_df["id_job"] = (
        scheduler_df["id_job"].astype(str)
    )

    cluster_job_ids = [
        str(job_id) for job_id in long_job_ids
    ]

    matching_jobs = scheduler_df[
        scheduler_df["id_job"].isin(cluster_job_ids)
    ].copy()

    print("\nMatching scheduler records:", len(matching_jobs))

    print(
        "Unique matching scheduler jobs:",
        matching_jobs["id_job"].nunique()
    )

    # Display likely runtime-related columns.
    runtime_related_columns = [
        column for column in scheduler_df.columns
        if any(
            term in column.lower()
            for term in [
                "runtime",
                "execution",
                "duration",
                "walltime",
                "time"
            ]
        )
    ]

    columns_to_display = ["id_job"] + [
        column for column in runtime_related_columns
        if column != "id_job"
    ]

    if len(matching_jobs) > 0:
        print("\nMatching scheduler job details:")

        print(
            matching_jobs[columns_to_display]
            .drop_duplicates()
            .to_string(index=False)
        )

        matching_jobs.to_csv(
            "long_runtime_scheduler_comparison.csv",
            index=False
        )

        print(
            "\nSaved: long_runtime_scheduler_comparison.csv"
        )

    else:
        print(
            "No matching scheduler records were found "
            "for the clustered jobs."
        )

# ------------------------------------------------------------
# FINAL
# ------------------------------------------------------------

print()
print("=" * 65)
print("STEP 1 COMPLETED — BASIC RUNTIME STATISTICS")
print("=" * 65)