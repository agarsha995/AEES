import pandas as pd

df = pd.read_csv("dcgm.csv")


# ============================================================
# Keep valid energy records
# ============================================================

df = df.dropna(
    subset=[
        "id_job",
        "powerusage_watts_avg",
        "totalexecutiontime_sec",
        "energyconsumed_joules"
    ]
).copy()

df = df[
    (df["powerusage_watts_avg"] >= 0)
    & (df["totalexecutiontime_sec"] >= 0)
    & (df["energyconsumed_joules"] > 0)
].copy()


# ============================================================
# Calculate EnergyModel Estimate
# ============================================================

df["calculated_energy"] = (
    df["powerusage_watts_avg"]
    * df["totalexecutiontime_sec"]
)


df["absolute_error"] = (
    df["calculated_energy"]
    - df["energyconsumed_joules"]
).abs()


df["error_percent"] = (
    df["absolute_error"]
    / df["energyconsumed_joules"]
) * 100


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
# Keep ONLY single-record jobs
# ============================================================

single = df[
    df["records_per_job"] == 1
].copy()


# ============================================================
# Top 10 outliers
# ============================================================

worst = single.sort_values(
    "error_percent",
    ascending=False
).head(10)


print()
print("=" * 120)
print("TOP 10 SINGLE-RECORD ENERGY OUTLIERS")
print("=" * 120)

print(
    worst[
        [
            "id_job",
            "Node",
            "gpu_id",
            "powerusage_watts_avg",
            "powerusage_watts_max",
            "powerusage_watts_min",
            "totalexecutiontime_sec",
            "energyconsumed_joules",
            "calculated_energy",
            "error_percent"
        ]
    ].to_string(
        index=False,
        float_format=lambda x: f"{x:.2f}"
    )
)