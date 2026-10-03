import pandas as pd


# ============================================================
# Load DCGM Data
# ============================================================

df = pd.read_csv("dcgm.csv")


# ============================================================
# Required columns
# ============================================================

columns = [
    "id_job",
    "Node",
    "gpu_id",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
    "energyconsumed_joules"
]

data = df[columns].copy()


# ============================================================
# Remove invalid records
# ============================================================

data = data.dropna(
    subset=[
        "powerusage_watts_avg",
        "totalexecutiontime_sec",
        "energyconsumed_joules"
    ]
).copy()

data = data[
    (data["powerusage_watts_avg"] > 0)
    & (data["totalexecutiontime_sec"] > 0)
    & (data["energyconsumed_joules"] > 0)
].copy()


# ============================================================
# Calculate implied energy duration
# ============================================================

data["implied_energy_duration_sec"] = (
    data["energyconsumed_joules"]
    / data["powerusage_watts_avg"]
)


# ============================================================
# Compare implied duration with reported execution time
# ============================================================

data["duration_ratio"] = (
    data["implied_energy_duration_sec"]
    / data["totalexecutiontime_sec"]
)


data["duration_difference_sec"] = (
    data["implied_energy_duration_sec"]
    - data["totalexecutiontime_sec"]
).abs()


# ============================================================
# Count records per job
# ============================================================

record_counts = (
    data.groupby("id_job")
    .size()
    .rename("records_per_job")
)

data = data.merge(
    record_counts,
    on="id_job",
    how="left"
)


# ============================================================
# Split single and multi-record jobs
# ============================================================

single = data[
    data["records_per_job"] == 1
].copy()

multi = data[
    data["records_per_job"] > 1
].copy()


# ============================================================
# Function for summary
# ============================================================

def print_summary(name, subset):

    print()
    print("=" * 80)
    print(name)
    print("=" * 80)

    print("Records :", len(subset))

    print()
    print(
        "Median reported execution time : "
        f"{subset['totalexecutiontime_sec'].median():.2f} s"
    )

    print(
        "Median implied energy duration  : "
        f"{subset['implied_energy_duration_sec'].median():.2f} s"
    )

    print(
        "Median duration ratio           : "
        f"{subset['duration_ratio'].median():.6f}"
    )

    print(
        "Mean duration ratio             : "
        f"{subset['duration_ratio'].mean():.6f}"
    )

    print(
        "Records with implied duration "
        "< reported duration            : "
        f"{(subset['duration_ratio'] < 1).mean() * 100:.2f}%"
    )


# ============================================================
# Print overall summary
# ============================================================

print()
print("=" * 80)
print("DCGM ENERGY DURATION INVESTIGATION")
print("=" * 80)

print("Valid records :", len(data))
print("Unique jobs   :", data["id_job"].nunique())


print_summary(
    "SINGLE-RECORD JOBS",
    single
)

print_summary(
    "MULTI-RECORD JOBS",
    multi
)


# ============================================================
# Overall
# ============================================================

print_summary(
    "ALL RECORDS",
    data
)


# ============================================================
# Inspect the original extreme single-record outliers
# ============================================================

single_outliers = single.sort_values(
    "duration_ratio"
).head(10)


print()
print("=" * 120)
print("10 RECORDS WITH SMALLEST IMPLIED-DURATION / EXECUTION-TIME RATIO")
print("=" * 120)

print(
    single_outliers[
        [
            "id_job",
            "Node",
            "gpu_id",
            "powerusage_watts_avg",
            "totalexecutiontime_sec",
            "energyconsumed_joules",
            "implied_energy_duration_sec",
            "duration_ratio"
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)


# ============================================================
# Inspect multi-record examples
# ============================================================

multi_outliers = multi.sort_values(
    "duration_ratio"
).head(10)


print()
print("=" * 120)
print("10 MULTI-RECORD DCGM RECORDS WITH SMALLEST RATIO")
print("=" * 120)

print(
    multi_outliers[
        [
            "id_job",
            "Node",
            "gpu_id",
            "records_per_job",
            "powerusage_watts_avg",
            "totalexecutiontime_sec",
            "energyconsumed_joules",
            "implied_energy_duration_sec",
            "duration_ratio"
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.4f}"
    )
)


print()
print("=" * 80)
print("INVESTIGATION COMPLETED")
print("=" * 80)