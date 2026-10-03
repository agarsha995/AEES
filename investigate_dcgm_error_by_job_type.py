import pandas as pd
from energy_model import EnergyModel


# ============================================================
# Load DCGM Data
# ============================================================

df = pd.read_csv("dcgm.csv")

model = EnergyModel()


# ============================================================
# Calculate Energy Error
# ============================================================

df = df.dropna(
    subset=[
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
# Count DCGM Records Per Job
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
# Single-record vs Multi-record Jobs
# ============================================================

single = df[df["records_per_job"] == 1]

multi = df[df["records_per_job"] > 1]


# ============================================================
# Display Results
# ============================================================

print()
print("=" * 80)
print("ENERGY ERROR BY DCGM RECORD TYPE")
print("=" * 80)

print()
print("SINGLE-RECORD JOBS")
print("-" * 80)

print("Records :", len(single))
print(
    "Mean Error   : "
    f"{single['error_percent'].mean():.2f}%"
)
print(
    "Median Error : "
    f"{single['error_percent'].median():.2f}%"
)
print(
    "Within 5%    : "
    f"{(single['error_percent'] <= 5).mean() * 100:.2f}%"
)
print(
    "Within 10%   : "
    f"{(single['error_percent'] <= 10).mean() * 100:.2f}%"
)
print(
    "Within 20%   : "
    f"{(single['error_percent'] <= 20).mean() * 100:.2f}%"
)


print()
print("MULTI-RECORD JOBS")
print("-" * 80)

print("Records :", len(multi))
print(
    "Mean Error   : "
    f"{multi['error_percent'].mean():.2f}%"
)
print(
    "Median Error : "
    f"{multi['error_percent'].median():.2f}%"
)
print(
    "Within 5%    : "
    f"{(multi['error_percent'] <= 5).mean() * 100:.2f}%"
)
print(
    "Within 10%   : "
    f"{(multi['error_percent'] <= 10).mean() * 100:.2f}%"
)
print(
    "Within 20%   : "
    f"{(multi['error_percent'] <= 20).mean() * 100:.2f}%"
)


# ============================================================
# Maximum Errors
# ============================================================

print()
print("=" * 80)
print("MAXIMUM ERROR")
print("=" * 80)

print(
    "Single-record maximum : "
    f"{single['error_percent'].max():.2f}%"
)

print(
    "Multi-record maximum  : "
    f"{multi['error_percent'].max():.2f}%"
)