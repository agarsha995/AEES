import pandas as pd
import numpy as np
from pathlib import Path

# ============================================================
# AEES — Historical DCGM Energy Data Analysis
# ============================================================

DCGM_FILE = "dcgm.csv"
SCHEDULER_FILE = "scheduler_data.csv"

print()
print("=" * 70)
print("AEES — HISTORICAL ENERGY DATA ANALYSIS")
print("=" * 70)


# ============================================================
# STEP 1 — Check whether input files exist
# ============================================================

if not Path(DCGM_FILE).exists():
    raise FileNotFoundError(
        f"Cannot find {DCGM_FILE}. "
        "Place this script in the directory containing dcgm.csv."
    )

if not Path(SCHEDULER_FILE).exists():
    print(
        f"WARNING: {SCHEDULER_FILE} was not found. "
        "DCGM-only analysis will continue."
    )


# ============================================================
# STEP 2 — Load DCGM data
# ============================================================

print("\n[STEP 1] Loading DCGM data...")

df = pd.read_csv(DCGM_FILE, low_memory=False)

print("DCGM file loaded successfully.")
print("Total DCGM records:", len(df))
print("Total columns      :", len(df.columns))


# ============================================================
# STEP 3 — Verify required columns
# ============================================================

print("\n[STEP 2] Checking required columns...")

required_columns = [
    "id_job",
    "gpu_id",
    "Node",
    "energyconsumed_joules",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    print("\nERROR: Required columns are missing:")
    for column in missing_columns:
        print(" -", column)

    print("\nAvailable columns:")
    for column in df.columns:
        print(" -", column)

    raise ValueError(
        "Please verify the DCGM column names before continuing."
    )

print("All required columns are available.")


# ============================================================
# STEP 4 — Convert measurement columns to numeric values
# ============================================================

print("\n[STEP 3] Preparing measurement columns...")

measurement_columns = [
    "energyconsumed_joules",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
]

for column in measurement_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

# Treat positive and negative infinity as invalid measurements.
df[measurement_columns] = df[measurement_columns].replace(
    [np.inf, -np.inf],
    np.nan
)

print("Measurement columns converted to numeric values.")


# ============================================================
# STEP 5 — Basic dataset statistics
# ============================================================

print("\n[STEP 4] Basic dataset statistics")
print("-" * 70)

print("Total DCGM records :", len(df))
print("Unique job IDs     :", df["id_job"].nunique())
print("Unique GPU IDs     :", df["gpu_id"].nunique())
print("Unique node values :", df["Node"].nunique())


# ============================================================
# STEP 6 — Missing and invalid measurements
# ============================================================

print("\n[STEP 5] Missing and invalid measurement analysis")
print("-" * 70)

for column in measurement_columns:
    missing_count = df[column].isna().sum()

    negative_count = (
        df[column].notna() & (df[column] < 0)
    ).sum()

    zero_count = (
        df[column].notna() & (df[column] == 0)
    ).sum()

    print(f"\nColumn: {column}")
    print("Missing or non-numeric:", missing_count)
    print("Negative values       :", negative_count)
    print("Zero values            :", zero_count)


# ============================================================
# STEP 7 — Identify valid measured energy records
# ============================================================

print("\n[STEP 6] Valid DCGM energy records")
print("-" * 70)

valid_energy_mask = (
    df["energyconsumed_joules"].notna()
    & (df["energyconsumed_joules"] > 0)
)

valid_energy_df = df.loc[valid_energy_mask].copy()

print("Total DCGM records        :", len(df))
print("Records with valid energy :", len(valid_energy_df))
print(
    "Records excluded from energy analysis:",
    len(df) - len(valid_energy_df)
)

print(
    "Unique jobs with valid energy:",
    valid_energy_df["id_job"].nunique()
)


# ============================================================
# STEP 8 — Summary of measured energy
# ============================================================

print("\n[STEP 7] Measured energy summary")
print("-" * 70)

if len(valid_energy_df) > 0:

    total_energy_joules = (
        valid_energy_df["energyconsumed_joules"].sum()
    )

    total_energy_kwh = total_energy_joules / 3_600_000

    print(
        f"Total measured energy: "
        f"{total_energy_joules:,.2f} J"
    )

    print(
        f"Total measured energy: "
        f"{total_energy_kwh:,.6f} kWh"
    )

    print(
        "Mean energy per record:",
        f"{valid_energy_df['energyconsumed_joules'].mean():,.2f} J"
    )

    print(
        "Median energy per record:",
        f"{valid_energy_df['energyconsumed_joules'].median():,.2f} J"
    )

    print(
        "Minimum energy per record:",
        f"{valid_energy_df['energyconsumed_joules'].min():,.2f} J"
    )

    print(
        "Maximum energy per record:",
        f"{valid_energy_df['energyconsumed_joules'].max():,.2f} J"
    )

else:
    print("No valid positive energy records were found.")


# ============================================================
# STEP 9 — Validate energy using average power and duration
# ============================================================

print("\n[STEP 8] Power-based energy validation")
print("-" * 70)

# Only use records where all three measurements are valid.
valid_comparison_mask = (
    df["energyconsumed_joules"].notna()
    & (df["energyconsumed_joules"] > 0)
    & df["powerusage_watts_avg"].notna()
    & (df["powerusage_watts_avg"] >= 0)
    & df["totalexecutiontime_sec"].notna()
    & (df["totalexecutiontime_sec"] >= 0)
)

comparison_df = df.loc[valid_comparison_mask].copy()

print(
    "Records eligible for comparison:",
    len(comparison_df)
)

if len(comparison_df) > 0:

    # Estimated energy = average power × execution time.
    comparison_df["estimated_energy_joules"] = (
        comparison_df["powerusage_watts_avg"]
        * comparison_df["totalexecutiontime_sec"]
    )

    # Relative error compared with the recorded DCGM energy.
    comparison_df["relative_error_percent"] = (
        (
            comparison_df["estimated_energy_joules"]
            - comparison_df["energyconsumed_joules"]
        ).abs()
        / comparison_df["energyconsumed_joules"]
    ) * 100

    comparison_df["relative_error_percent"] = (
        comparison_df["relative_error_percent"].replace(
            [np.inf, -np.inf],
            np.nan
        )
    )

    comparison_df = comparison_df.dropna(
        subset=["relative_error_percent"]
    )

    if len(comparison_df) > 0:

        print(
            "Records compared:",
            len(comparison_df)
        )

        print(
            "Mean relative error:",
            f"{comparison_df['relative_error_percent'].mean():,.2f}%"
        )

        print(
            "Median relative error:",
            f"{comparison_df['relative_error_percent'].median():,.2f}%"
        )

        print(
            "90th percentile error:",
            f"{comparison_df['relative_error_percent'].quantile(0.90):,.2f}%"
        )

        print(
            "95th percentile error:",
            f"{comparison_df['relative_error_percent'].quantile(0.95):,.2f}%"
        )

        print(
            "99th percentile error:",
            f"{comparison_df['relative_error_percent'].quantile(0.99):,.2f}%"
        )

        for threshold in [5, 10, 20]:

            percentage_within_threshold = (
                comparison_df["relative_error_percent"] <= threshold
            ).mean() * 100

            print(
                f"Records with error <= {threshold}%:",
                f"{percentage_within_threshold:.2f}%"
            )

        # Save record-level validation results.
        comparison_df.to_csv(
            "energy_validation_results.csv",
            index=False
        )

        print(
            "\nSaved detailed validation results to "
            "'energy_validation_results.csv'."
        )

    else:
        print("No records were available for error calculation.")

else:
    print(
        "No records contain valid energy, power, "
        "and execution-time measurements together."
    )


# ============================================================
# STEP 10 — Analyze records per job
# ============================================================

print("\n[STEP 9] DCGM records per job")
print("-" * 70)

records_per_job = df.groupby("id_job", dropna=True).size()

print("Unique jobs with DCGM records:", len(records_per_job))
print("Jobs with 1 record           :", (records_per_job == 1).sum())
print("Jobs with 2 records          :", (records_per_job == 2).sum())
print("Jobs with 3 records          :", (records_per_job == 3).sum())
print("Jobs with 4 records          :", (records_per_job == 4).sum())
print("Jobs with more than 4 records:", (records_per_job > 4).sum())

multi_record_job_ids = records_per_job[
    records_per_job > 1
].index

print(
    "Jobs with multiple records:",
    len(multi_record_job_ids)
)


# ============================================================
# STEP 11 — Investigate multiple GPUs and nodes per job
# ============================================================

print("\n[STEP 10] Multiple GPU and node analysis")
print("-" * 70)

valid_job_rows = df.loc[
    df["id_job"].notna()
].copy()

gpu_counts = (
    valid_job_rows.groupby("id_job")["gpu_id"]
    .nunique(dropna=True)
)

node_counts = (
    valid_job_rows.groupby("id_job")["Node"]
    .nunique(dropna=True)
)

print(
    "Jobs associated with multiple GPUs:",
    (gpu_counts > 1).sum()
)

print(
    "Jobs associated with multiple nodes:",
    (node_counts > 1).sum()
)

# Check whether any (job, GPU, node) combination is repeated.
duplicate_mask = df.duplicated(
    subset=["id_job", "gpu_id", "Node"],
    keep=False
)

print(
    "Records belonging to repeated "
    "(job, GPU, node) combinations:",
    duplicate_mask.sum()
)


# ============================================================
# STEP 12 — Calculate job-level measured energy
# ============================================================

print("\n[STEP 11] Job-level energy aggregation")
print("-" * 70)

# Aggregate only valid positive energy records.
# This sums the available DCGM energy records for each job.
job_energy = (
    valid_energy_df
    .dropna(subset=["id_job"])
    .groupby("id_job", as_index=False)
    .agg(
        total_measured_energy_joules=(
            "energyconsumed_joules",
            "sum"
        ),
        dcgm_record_count=(
            "energyconsumed_joules",
            "count"
        ),
        distinct_gpu_count=(
            "gpu_id",
            "nunique"
        ),
        distinct_node_count=(
            "Node",
            "nunique"
        )
    )
)

job_energy["total_measured_energy_kwh"] = (
    job_energy["total_measured_energy_joules"]
    / 3_600_000
)

print("Jobs with valid measured energy:", len(job_energy))

print(
    "Total job-level measured energy:",
    f"{job_energy['total_measured_energy_joules'].sum():,.2f} J"
)

print(
    "Total job-level energy:",
    f"{job_energy['total_measured_energy_kwh'].sum():,.6f} kWh"
)

job_energy.to_csv(
    "job_level_energy.csv",
    index=False
)

print("Saved job-level energy to 'job_level_energy.csv'.")


# ============================================================
# STEP 13 — Optional scheduler dataset check
# ============================================================

if Path(SCHEDULER_FILE).exists():

    print("\n[STEP 12] Checking scheduler dataset")
    print("-" * 70)

    scheduler_df = pd.read_csv(
        SCHEDULER_FILE,
        low_memory=False
    )

    print("Scheduler records:", len(scheduler_df))
    print("Scheduler columns:", len(scheduler_df.columns))

    if "id_job" in scheduler_df.columns:

        scheduler_job_ids = scheduler_df["id_job"].dropna()
        dcgm_job_ids = df["id_job"].dropna()

        scheduler_unique_jobs = set(scheduler_job_ids)
        dcgm_unique_jobs = set(dcgm_job_ids)

        common_jobs = scheduler_unique_jobs.intersection(
            dcgm_unique_jobs
        )

        print(
            "Unique scheduler jobs:",
            len(scheduler_unique_jobs)
        )

        print(
            "Unique DCGM jobs:",
            len(dcgm_unique_jobs)
        )

        print(
            "Common job IDs:",
            len(common_jobs)
        )

        print(
            "Scheduler jobs without a DCGM record:",
            len(scheduler_unique_jobs - dcgm_unique_jobs)
        )

        print(
            "DCGM jobs without a scheduler record:",
            len(dcgm_unique_jobs - scheduler_unique_jobs)
        )

    else:
        print(
            "WARNING: scheduler_data.csv has no id_job column. "
            "Job matching was skipped."
        )


# ============================================================
# FINAL SUMMARY
# ============================================================

print()
print("=" * 70)
print("HISTORICAL ENERGY ANALYSIS COMPLETED")
print("=" * 70)

print("\nGenerated files, if their corresponding data were available:")
print("1. energy_validation_results.csv")
print("2. job_level_energy.csv")

print("\nImportant interpretation:")
print("- DCGM energy is treated as the recorded measurement.")
print("- Power × execution time is used for validation.")
print("- Job-level energy is the sum of valid DCGM energy records.")
print("- Aggregated energy does not by itself prove complete job coverage.")
print("- This analysis does not modify the AEES scheduling algorithm.")

print("=" * 70)