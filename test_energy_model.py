from energy_model import EnergyModel


# ============================================================
# Create Energy Model
# ============================================================

model = EnergyModel()


print()
print("=" * 60)
print("ENERGY MODEL TEST")
print("=" * 60)


# ============================================================
# Test 1 — Register GPU
# ============================================================

model.register_gpu(
    gpu_id=0,
    power_watts=250.0,
    energy_joules=3000.0,
    utilization_percent=75.0
)


print()
print("GPU SUMMARY")
print(model.summary(0))


# ============================================================
# Test 2 — Calculate Energy
# ============================================================

energy = model.calculate_energy(
    power_watts=250.0,
    execution_time_seconds=100.0
)


print()
print("Calculated Energy")
print("Power           :", 250.0, "W")
print("Execution Time  :", 100.0, "s")
print("Energy          :", energy, "J")


# ============================================================
# Test 3 — Convert to kWh
# ============================================================

energy_kwh = model.joules_to_kwh(
    energy
)


print()
print("Energy in kWh   :", energy_kwh)


# ============================================================
# Test 4 — Energy Efficiency
# ============================================================

efficiency = model.energy_efficiency(
    useful_work=1000.0,
    energy_joules=energy
)


print()
print("Energy Efficiency")
print("Useful Work     :", 1000.0)
print("Energy          :", energy)
print("Efficiency      :", efficiency)


# ============================================================
# Test 5 — Energy Score
# ============================================================

score = model.energy_score(
    power_watts=250.0,
    max_power_watts=500.0
)


print()
print("Energy Score")
print("Power           :", 250.0)
print("Maximum Power   :", 500.0)
print("Score           :", score)

# ============================================================
# Test 6 — Invalid Energy Inputs
# ============================================================

print()
print("=" * 60)
print("INVALID INPUT TESTS")
print("=" * 60)

print("\nMissing Power")
print("Expected: None")
print("Actual:", model.calculate_energy(None, 100.0))

print("\nNegative Power")
print("Expected: None")
print("Actual:", model.calculate_energy(-250.0, 100.0))

print("\nMissing Execution Time")
print("Expected: None")
print("Actual:", model.calculate_energy(250.0, None))

print("\nNegative Execution Time")
print("Expected: None")
print("Actual:", model.calculate_energy(250.0, -100.0))

print("\nMissing Energy for Conversion")
print("Expected: None")
print("Actual:", model.joules_to_kwh(None))

print("\nNegative Energy for Conversion")
print("Expected: None")
print("Actual:", model.joules_to_kwh(-1000.0))

# ============================================================
# Final
# ============================================================

print()
print("=" * 60)
print("ENERGY MODEL TEST COMPLETED")
print("=" * 60)