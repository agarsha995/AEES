import pandas as pd
from energy_model import EnergyModel


# ============================================================
# Load DCGM Data
# ============================================================

DCGM_FILE = "dcgm.csv"

df = pd.read_csv(DCGM_FILE)

model = EnergyModel()


print()
print("=" * 70)
print("FULL DCGM ENERGY VALIDATION")
print("=" * 70)

print(f"Total DCGM Records : {len(df)}")


# ============================================================
# Select Required Columns
# ============================================================

required_columns = [
    "powerusage_watts_avg",
    "totalexecutiontime_sec",
    "energyconsumed_joules"
]

data = df[required_columns].copy()

data = data.dropna()


# ============================================================
# Remove Invalid Values
# ============================================================

data = data[
    (data["powerusage_watts_avg"] >= 0)
    & (data["totalexecutiontime_sec"] >= 0)
    & (data["energyconsumed_joules"] > 0)
]


print(f"Valid Energy Records : {len(data)}")


# ============================================================
# Calculate Energy Using EnergyModel
# ============================================================

data["calculated_energy"] = data.apply(
    lambda row: model.calculate_energy(
        power_watts=row["powerusage_watts_avg"],
        execution_time_seconds=row["totalexecutiontime_sec"]
    ),
    axis=1
)


# ============================================================
# Calculate Absolute Error
# ============================================================

data["absolute_error"] = (
    data["calculated_energy"]
    - data["energyconsumed_joules"]
).abs()


# ============================================================
# Calculate Relative Error
# ============================================================

data["error_percent"] = (
    data["absolute_error"]
    / data["energyconsumed_joules"]
) * 100


# ============================================================
# Statistical Results
# ============================================================

total_measured_energy = data[
    "energyconsumed_joules"
].sum()

total_calculated_energy = data[
    "calculated_energy"
].sum()

mean_error = data["error_percent"].mean()

median_error = data["error_percent"].median()

within_5 = (
    data["error_percent"] <= 5
).mean() * 100

within_10 = (
    data["error_percent"] <= 10
).mean() * 100

within_20 = (
    data["error_percent"] <= 20
).mean() * 100


# ============================================================
# Display Results
# ============================================================

print()
print("=" * 70)
print("ENERGY VALIDATION RESULTS")
print("=" * 70)

print(
    f"Valid Records              : {len(data)}"
)

print(
    f"Total DCGM Energy          : "
    f"{total_measured_energy:.2f} J"
)

print(
    f"Total Calculated Energy    : "
    f"{total_calculated_energy:.2f} J"
)

print(
    f"Mean Energy Error          : "
    f"{mean_error:.2f}%"
)

print(
    f"Median Energy Error        : "
    f"{median_error:.2f}%"
)

print(
    f"Records within 5%          : "
    f"{within_5:.2f}%"
)

print(
    f"Records within 10%         : "
    f"{within_10:.2f}%"
)

print(
    f"Records within 20%         : "
    f"{within_20:.2f}%"
)


# ============================================================
# Energy Difference
# ============================================================

difference = (
    total_calculated_energy
    - total_measured_energy
)

difference_percent = (
    abs(difference)
    / total_measured_energy
) * 100


print()
print("=" * 70)
print("TOTAL ENERGY COMPARISON")
print("=" * 70)

print(
    f"Energy Difference          : "
    f"{difference:.2f} J"
)

print(
    f"Total Relative Difference  : "
    f"{difference_percent:.2f}%"
)


# ============================================================
# Final
# ============================================================

print()
print("=" * 70)
print("FULL DCGM ENERGY VALIDATION COMPLETED")
print("=" * 70)