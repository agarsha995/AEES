import pandas as pd


# ============================================================
# Load DCGM Data
# ============================================================

DCGM_FILE = "dcgm.csv"

df = pd.read_csv(DCGM_FILE)


# ============================================================
# Select Problematic Job
# ============================================================

job_id = 16887643626

records = df[df["id_job"] == job_id]


# ============================================================
# Display Results
# ============================================================

print()
print("=" * 120)
print(f"ALL DCGM RECORDS FOR JOB {job_id}")
print("=" * 120)

print(f"Number of DCGM records: {len(records)}")

print()

print(records.to_string(index=False))


# ============================================================
# Display Column Names
# ============================================================

print()
print("=" * 120)
print("DCGM COLUMN NAMES")
print("=" * 120)

for column in df.columns:
    print(column)