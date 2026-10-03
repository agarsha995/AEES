import pandas as pd

df = pd.read_csv("dcgm.csv")

records_per_job = df.groupby("id_job").size()

print()
print("=" * 70)
print("DCGM RECORDS PER JOB")
print("=" * 70)

print("Total unique jobs :", len(records_per_job))
print("Total DCGM records:", len(df))

print()
print("Distribution:")
print(records_per_job.value_counts().sort_index())

print()
print("=" * 70)
print("SUMMARY")
print("=" * 70)

print("Jobs with 1 record :", (records_per_job == 1).sum())
print("Jobs with 2 records:", (records_per_job == 2).sum())
print("Jobs with 3 records:", (records_per_job == 3).sum())
print("Jobs with 4 records:", (records_per_job == 4).sum())
print("Jobs with >4 records:", (records_per_job > 4).sum())