import pandas as pd
from energy_model import EnergyModel


DCGM_FILE = "dcgm.csv"

df = pd.read_csv(DCGM_FILE)

model = EnergyModel()


# ============================================================
# Select required columns
# ============================================================

columns = [
    "id_job",
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
    "energyconsumed_joules"
]

data = df[columns].copy()

data = data.dropna()


# ============================================================
# Remove invalid records
# ============================================================

data = data[
    (data["powerusage_watts_avg"] >= 0)
    & (data["totalexecutiontime_sec"] >= 0)
    & (data["energyconsumed_joules"] > 0)
].copy()


# ============================================================
# Calculate EnergyModel energy
# ============================================================

data["calculated_energy"] = (
    data["powerusage_watts_avg"]
    * data["totalexecutiontime_sec"]
)


# ============================================================
# Calculate error
# ============================================================

data["absolute_error"] = (
    data["calculated_energy"]
    - data["energyconsumed_joules"]
).abs()


data["error_percent"] = (
    data["absolute_error"]
    / data["energyconsumed_joules"]
) * 100


# ============================================================
# Sort by largest error
# ============================================================

worst = data.sort_values(
    "error_percent",
    ascending=False
)


# ============================================================
# Display top 20
# ============================================================

print()
print("=" * 120)
print("TOP 20 HIGHEST-ERROR DCGM ENERGY RECORDS")
print("=" * 120)

print(
    worst.head(20).to_string(
        index=False,
        float_format=lambda x: f"{x:.2f}"
    )
)


# ============================================================
# Additional statistics
# ============================================================

print()
print("=" * 70)
print("ERROR DISTRIBUTION")
print("=" * 70)

print(
    "Maximum Error       : "
    f"{data['error_percent'].max():.2f}%"
)

print(
    "99th Percentile      : "
    f"{data['error_percent'].quantile(0.99):.2f}%"
)

print(
    "95th Percentile      : "
    f"{data['error_percent'].quantile(0.95):.2f}%"
)

print(
    "90th Percentile      : "
    f"{data['error_percent'].quantile(0.90):.2f}%"
)

print(
    "Median Error         : "
    f"{data['error_percent'].median():.2f}%"
)

print(
    "Mean Error           : "
    f"{data['error_percent'].mean():.2f}%"
)