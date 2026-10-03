import pandas as pd


# ============================================================
# Load DCGM Data
# ============================================================

df = pd.read_csv("dcgm.csv")


# ============================================================
# Count records per job
# ============================================================

record_counts = (
    df.groupby("id_job")
    .size()
    .rename("records_per_job")
)

df = df.merge(
    record_counts,
    on="id_job",
    how="left"
)


# ============================================================
# Keep only multi-record jobs
# ============================================================

multi = df[
    df["records_per_job"] > 1
].copy()


# ============================================================
# Energy aggregation per job
# ============================================================

job_summary = (
    multi.groupby("id_job")
    .agg(
        records=("id_job", "size"),
        unique_gpus=("gpu_id", "nunique"),
        unique_nodes=("Node", "nunique"),
        total_dcgm_energy=(
            "energyconsumed_joules",
            "sum"
        ),
        max_dcgm_energy=(
            "energyconsumed_joules",
            "max"
        ),
        min_dcgm_energy=(
            "energyconsumed_joules",
            "min"
        ),
        total_execution_time=(
            "totalexecutiontime_sec",
            "max"
        )
    )
    .reset_index()
)


# ============================================================
# Energy range
# ============================================================

job_summary["energy_range"] = (
    job_summary["max_dcgm_energy"]
    - job_summary["min_dcgm_energy"]
)


# ============================================================
# Display overall information
# ============================================================

print()
print("=" * 90)
print("MULTI-RECORD DCGM JOB AGGREGATION INVESTIGATION")
print("=" * 90)

print(
    "Multi-record jobs :",
    len(job_summary)
)

print(
    "Total DCGM records:",
    len(multi)
)


# ============================================================
# GPU and Node distribution
# ============================================================

print()
print("=" * 90)
print("GPU / NODE DISTRIBUTION")
print("=" * 90)

print(
    "Jobs with multiple GPUs :",
    (job_summary["unique_gpus"] > 1).sum()
)

print(
    "Jobs with multiple nodes:",
    (job_summary["unique_nodes"] > 1).sum()
)

print(
    "Jobs with one GPU       :",
    (job_summary["unique_gpus"] == 1).sum()
)

print(
    "Jobs with one node      :",
    (job_summary["unique_nodes"] == 1).sum()
)


# ============================================================
# Show most common record counts
# ============================================================

print()
print("=" * 90)
print("RECORD COUNT DISTRIBUTION")
print("=" * 90)

print(
    job_summary["records"]
    .value_counts()
    .sort_index()
)


# ============================================================
# Example: previously investigated job
# ============================================================

example_job = 16887643626

example = df[
    df["id_job"] == example_job
].copy()

print()
print("=" * 120)
print(
    f"EXAMPLE MULTI-RECORD JOB: {example_job}"
)
print("=" * 120)

print(
    example[
        [
            "id_job",
            "Node",
            "gpu_id",
            "powerusage_watts_avg",
            "totalexecutiontime_sec",
            "energyconsumed_joules"
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.2f}"
    )
)

example_summary = job_summary[
    job_summary["id_job"] == example_job
]

print()
print("JOB-LEVEL SUMMARY")
print("-" * 90)

print(
    example_summary.to_string(
        index=False,
        float_format=lambda x: f"{x:.2f}"
    )
)


# ============================================================
# Jobs with multiple GPUs
# ============================================================

multiple_gpu_jobs = job_summary[
    job_summary["unique_gpus"] > 1
].sort_values(
    ["records", "unique_gpus"],
    ascending=False
)


print()
print("=" * 120)
print("EXAMPLES OF JOBS WITH MULTIPLE GPUs")
print("=" * 120)

print(
    multiple_gpu_jobs.head(20).to_string(
        index=False,
        float_format=lambda x: f"{x:.2f}"
    )
)


# ============================================================
# Jobs with multiple nodes
# ============================================================

multiple_node_jobs = job_summary[
    job_summary["unique_nodes"] > 1
].sort_values(
    ["records", "unique_nodes"],
    ascending=False
)


print()
print("=" * 120)
print("EXAMPLES OF JOBS WITH MULTIPLE NODES")
print("=" * 120)

print(
    multiple_node_jobs.head(20).to_string(
        index=False,
        float_format=lambda x: f"{x:.2f}"
    )
)


print()
print("=" * 90)
print("INVESTIGATION COMPLETED")
print("=" * 90)