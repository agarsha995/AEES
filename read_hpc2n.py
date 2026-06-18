jobs = []

with open("HPC2N-2002-2.2-cln.swf", "r") as file:

    for line in file:

        if line.startswith(";"):
            continue

        data = line.split()

        job = {
            "id": int(data[0]),
            "runtime": int(float(data[3])),
            "cpu": int(data[7])
        }

        jobs.append(job)

        if len(jobs) == 10:
            break

for job in jobs:
    print(job)