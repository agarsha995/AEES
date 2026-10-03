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
print("DCGM ENERGY MODEL VALIDATION")
print("=" * 70)

print("Total DCGM Records :", len(df))


# ============================================================
# Find First Valid Record
# ============================================================

valid_record = None

for _, row in df.iterrows():

    power = row["powerusage_watts_avg"]
    execution_time = row["totalexecutiontime_sec"]
    actual_energy = row["energyconsumed_joules"]

    if (
        pd.notna(power)
        and pd.notna(execution_time)
        and pd.notna(actual_energy)
        and power >= 0
        and execution_time >= 0
        and actual_energy >= 0
    ):
        valid_record = row
        break


if valid_record is None:

    print("No valid DCGM energy record found.")

    raise SystemExit


# ============================================================
# Extract DCGM Values
# ============================================================

power = float(valid_record["powerusage_watts_avg"])
execution_time = float(
    valid_record["totalexecutiontime_sec"]
)
actual_energy = float(
    valid_record["energyconsumed_joules"]
)


# ============================================================
# Calculate Energy Using Energy Model
# ============================================================

calculated_energy = model.calculate_energy(
    power_watts=power,
    execution_time_seconds=execution_time
)


# ============================================================
# Convert to kWh
# ============================================================

calculated_kwh = model.joules_to_kwh(
    calculated_energy
)


# ============================================================
# Display Results
# ============================================================

print()
print("FIRST VALID DCGM RECORD")
print("-" * 70)

print("GPU Power           :", power, "W")
print("Execution Time      :", execution_time, "s")
print("DCGM Energy         :", actual_energy, "J")

print()
print("ENERGY MODEL RESULT")
print("-" * 70)

print("Calculated Energy   :", calculated_energy, "J")
print("Calculated Energy   :", calculated_kwh, "kWh")


# ============================================================
# Compare Model Energy With DCGM Energy
# ============================================================

if actual_energy > 0:

    difference = abs(
        calculated_energy - actual_energy
    )

    error_percent = (
        difference / actual_energy
    ) * 100

    print()
    print("ENERGY COMPARISON")
    print("-" * 70)

    print("Absolute Difference :", difference, "J")
    print("Energy Error        :", error_percent, "%")


# ============================================================
# Final
# ============================================================

print()
print("=" * 70)
print("DCGM ENERGY VALIDATION COMPLETED")
print("=" * 70)