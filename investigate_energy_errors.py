import pandas as pd
import numpy as np
from pathlib import Path

# ============================================================
# AEES — Investigation of Large Energy Estimation Errors
# ============================================================

DCGM_FILE = "dcgm.csv"

print()
print("=" * 75)
print("AEES — INVESTIGATION OF LARGE ENERGY ESTIMATION ERRORS")
print("=" * 75)


# ============================================================
# STEP 1 — Load dataset
# ============================================================

if not Path(DCGM_FILE).exists():
    raise FileNotFoundError(
        "dcgm.csv was not found. Place this script in the "
        "directory containing dcgm.csv."
    )

print("\n[STEP 1] Loading DCGM dataset...")

df = pd.read_csv(DCGM_FILE, low_memory=False)

print("Total records:", len(df))


# ============================================================
# STEP 2 — Check required columns
# ============================================================

required_columns = [
    "id_job",
    "gpu_id",
    "Node",
    "energyconsumed_joules",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

# Discover available utilization columns without assuming
# that a particular utilization field exists.
utilization_columns = [
    column for column in df.columns
    if "util" in column.lower()
    and any(
        term in column.lower()
        for term in ["gpu", "sm", "memory", "mem"]
    )
]

print("Required columns verified.")
print("Potential GPU utilization columns:", utilization_columns)


# ============================================================
# STEP 3 — Convert relevant columns to numeric values
# ============================================================

numeric_columns = [
    "energyconsumed_joules",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
]

numeric_columns.extend(utilization_columns)

for column in numeric_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

df[numeric_columns] = df[numeric_columns].replace(
    [np.inf, -np.inf],
    np.nan
)


# ============================================================
# STEP 4 — Keep records with valid energy, power and duration
# ============================================================

print("\n[STEP 2] Filtering records for comparison...")
print("-" * 75)

valid_mask = (
    df["energyconsumed_joules"].notna()
    & (df["energyconsumed_joules"] > 0)
    & df["powerusage_watts_avg"].notna()
    & (df["powerusage_watts_avg"] > 0)
    & df["totalexecutiontime_sec"].notna()
    & (df["totalexecutiontime_sec"] > 0)
)

analysis_df = df.loc[valid_mask].copy()

print("Original records:", len(df))
print("Valid comparison records:", len(analysis_df))
print("Excluded records:", len(df) - len(analysis_df))


# ============================================================
# STEP 5 — Calculate estimated energy and relative error
# ============================================================

print("\n[STEP 3] Calculating energy estimation errors...")
print("-" * 75)

# Estimated energy = average power × recorded execution time.
analysis_df["estimated_energy_joules"] = (
    analysis_df["powerusage_watts_avg"]
    * analysis_df["totalexecutiontime_sec"]
)

# Absolute difference between estimated and recorded energy.
analysis_df["absolute_error_joules"] = (
    analysis_df["estimated_energy_joules"]
    - analysis_df["energyconsumed_joules"]
).abs()

# Relative error expressed as a percentage.
analysis_df["relative_error_percent"] = (
    analysis_df["absolute_error_joules"]
    / analysis_df["energyconsumed_joules"]
) * 100

# Diagnostic duration implied by energy / average power.
analysis_df["implied_duration_seconds"] = (
    analysis_df["energyconsumed_joules"]
    / analysis_df["powerusage_watts_avg"]
)

# Compare implied duration with recorded execution time.
analysis_df["duration_ratio"] = (
    analysis_df["implied_duration_seconds"]
    / analysis_df["totalexecutiontime_sec"]
)

analysis_df["duration_difference_seconds"] = (
    analysis_df["implied_duration_seconds"]
    - analysis_df["totalexecutiontime_sec"]
)

print("Energy estimates and diagnostic duration calculated.")


# ============================================================
# STEP 6 — Summarize error distribution
# ============================================================

print("\n[STEP 4] Error distribution")
print("-" * 75)

error = analysis_df["relative_error_percent"]

print("Mean relative error:", f"{error.mean():,.2f}%")
print("Median relative error:", f"{error.median():,.2f}%")
print("90th percentile:", f"{error.quantile(0.90):,.2f}%")
print("95th percentile:", f"{error.quantile(0.95):,.2f}%")
print("99th percentile:", f"{error.quantile(0.99):,.2f}%")
print("Maximum relative error:", f"{error.max():,.2f}%")


# ============================================================
# STEP 7 — Count errors above selected thresholds
# ============================================================

print("\n[STEP 5] Records exceeding error thresholds")
print("-" * 75)

for threshold in [20, 50, 100, 500, 1000, 10000]:

    count = (
        analysis_df["relative_error_percent"] > threshold
    ).sum()

    percentage = (
        count / len(analysis_df) * 100
        if len(analysis_df) > 0
        else 0
    )

    print(
        f"Error > {threshold:>5}%: "
        f"{count:>7} records ({percentage:.2f}%)"
    )


# ============================================================
# STEP 8 — Inspect the 20 largest errors
# ============================================================

print("\n[STEP 6] Top 20 records with the largest errors")
print("-" * 75)

display_columns = [
    "id_job",
    "gpu_id",
    "Node",
    "energyconsumed_joules",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
    "estimated_energy_joules",
    "relative_error_percent",
    "implied_duration_seconds",
    "duration_ratio",
]

top_20 = (
    analysis_df
    .nlargest(20, "relative_error_percent")
    .copy()
)

# Include available utilization columns in the output.
for column in utilization_columns:
    if column not in display_columns:
        display_columns.append(column)

print(top_20[display_columns].to_string(index=False))

top_20.to_csv(
    "top_20_energy_errors.csv",
    index=False
)

print("\nSaved: top_20_energy_errors.csv")


# ============================================================
# STEP 9 — Investigate records with errors greater than 100%
# ============================================================

print("\n[STEP 7] Investigating errors greater than 100%")
print("-" * 75)

high_error_df = analysis_df.loc[
    analysis_df["relative_error_percent"] > 100
].copy()

print("Records with error > 100%:", len(high_error_df))

if len(high_error_df) > 0:

    print(
        "Median recorded energy:",
        f"{high_error_df['energyconsumed_joules'].median():,.2f} J"
    )

    print(
        "Median estimated energy:",
        f"{high_error_df['estimated_energy_joules'].median():,.2f} J"
    )

    print(
        "Median average power:",
        f"{high_error_df['powerusage_watts_avg'].median():,.2f} W"
    )

    print(
        "Median recorded execution time:",
        f"{high_error_df['totalexecutiontime_sec'].median():,.2f} s"
    )

    print(
        "Median implied duration:",
        f"{high_error_df['implied_duration_seconds'].median():,.2f} s"
    )

    print(
        "Median duration ratio:",
        f"{high_error_df['duration_ratio'].median():.6f}"
    )

    high_error_df.to_csv(
        "high_energy_error_records.csv",
        index=False
    )

    print("Saved: high_energy_error_records.csv")

else:
    print("No records exceeded 100% relative error.")


# ============================================================
# STEP 10 — Check whether low recorded energy is associated
#           with large relative errors
# ============================================================

print("\n[STEP 8] Recorded energy and relative error")
print("-" * 75)

energy_groups = pd.qcut(
    analysis_df["energyconsumed_joules"],
    q=5,
    duplicates="drop"
)

energy_error_summary = (
    analysis_df
    .groupby(energy_groups, observed=True)
    .agg(
        record_count=("id_job", "size"),
        minimum_energy_joules=(
            "energyconsumed_joules",
            "min"
        ),
        maximum_energy_joules=(
            "energyconsumed_joules",
            "max"
        ),
        median_energy_joules=(
            "energyconsumed_joules",
            "median"
        ),
        median_relative_error_percent=(
            "relative_error_percent",
            "median"
        ),
        mean_relative_error_percent=(
            "relative_error_percent",
            "mean"
        )
    )
    .reset_index(drop=True)
)

print(energy_error_summary.to_string(index=False))

energy_error_summary.to_csv(
    "energy_error_by_energy_range.csv",
    index=False
)

print("Saved: energy_error_by_energy_range.csv")


# ============================================================
# STEP 11 — Compare errors by utilization
# ============================================================

print("\n[STEP 9] Error analysis by GPU utilization")
print("-" * 75)

# Identify common utilization fields if present.
sm_columns = [
    column for column in utilization_columns
    if "sm" in column.lower()
]

memory_util_columns = [
    column for column in utilization_columns
    if "mem" in column.lower()
    or "memory" in column.lower()
]

if sm_columns:

    sm_column = sm_columns[0]

    print(f"\nUsing SM utilization column: {sm_column}")

    sm_df = analysis_df.dropna(
        subset=[sm_column]
    ).copy()

    if len(sm_df) > 0:

        sm_df["sm_utilization_group"] = np.select(
            [
                sm_df[sm_column] == 0,
                (sm_df[sm_column] > 0)
                & (sm_df[sm_column] <= 25),
                (sm_df[sm_column] > 25)
                & (sm_df[sm_column] <= 50),
                (sm_df[sm_column] > 50)
                & (sm_df[sm_column] <= 75),
                sm_df[sm_column] > 75,
            ],
            [
                "Zero",
                ">0-25",
                ">25-50",
                ">50-75",
                ">75",
            ],
            default="Other"
        )

        sm_summary = (
            sm_df
            .groupby(
                "sm_utilization_group",
                observed=True
            )
            .agg(
                record_count=("id_job", "size"),
                median_energy_joules=(
                    "energyconsumed_joules",
                    "median"
                ),
                median_relative_error_percent=(
                    "relative_error_percent",
                    "median"
                ),
                mean_relative_error_percent=(
                    "relative_error_percent",
                    "mean"
                )
            )
            .reset_index()
        )

        print(sm_summary.to_string(index=False))

        sm_summary.to_csv(
            "energy_error_by_sm_utilization.csv",
            index=False
        )

        print("Saved: energy_error_by_sm_utilization.csv")

else:
    print(
        "No recognizable SM utilization column was found. "
        "SM utilization analysis was skipped."
    )


if memory_util_columns:

    memory_column = memory_util_columns[0]

    print(
        f"\nMemory utilization column detected: "
        f"{memory_column}"
    )

    memory_summary = (
        analysis_df
        .groupby(
            pd.cut(
                analysis_df[memory_column],
                bins=[-np.inf, 0, 25, 50, 75, 100, np.inf],
                labels=[
                    "Zero",
                    ">0-25",
                    ">25-50",
                    ">50-75",
                    ">75-100",
                    ">100",
                ],
                include_lowest=True
            ),
            observed=True
        )
        .agg(
            record_count=("id_job", "size"),
            median_relative_error_percent=(
                "relative_error_percent",
                "median"
            ),
            mean_relative_error_percent=(
                "relative_error_percent",
                "mean"
            )
        )
        .reset_index()
    )

    print(memory_summary.to_string(index=False))

    memory_summary.to_csv(
        "energy_error_by_memory_utilization.csv",
        index=False
    )

    print("Saved: energy_error_by_memory_utilization.csv")


# ============================================================
# STEP 12 — Save complete diagnostic results
# ============================================================

print("\n[STEP 10] Saving complete diagnostic dataset")
print("-" * 75)

analysis_df.to_csv(
    "energy_error_diagnostics.csv",
    index=False
)

print("Saved: energy_error_diagnostics.csv")


# ============================================================
# FINAL SUMMARY
# ============================================================

print()
print("=" * 75)
print("ENERGY ERROR INVESTIGATION COMPLETED")
print("=" * 75)

print("\nGenerated files:")
print("1. top_20_energy_errors.csv")
print("2. high_energy_error_records.csv")
print("3. energy_error_by_energy_range.csv")
print("4. energy_error_diagnostics.csv")

if sm_columns:
    print("5. energy_error_by_sm_utilization.csv")

if memory_util_columns:
    print("6. energy_error_by_memory_utilization.csv")

print("\nInterpretation reminders:")
print("- Relative error is measured against recorded positive DCGM energy.")
print("- Implied duration is energy divided by average power.")
print("- Implied duration is a diagnostic, not an independent measurement.")
print("- Associations do not establish the cause of large errors.")
print("- No AEES scheduling policy or score has been changed.")

print("=" * 75)