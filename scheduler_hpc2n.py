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


nodes = {
    "CPU1": {"cpu": 32},
    "CPU2": {"cpu": 64}
}


for job in jobs:

    if job["cpu"] <= nodes["CPU1"]["cpu"]:
        node = "CPU1"

    elif job["cpu"] <= nodes["CPU2"]["cpu"]:
        node = "CPU2"

    else:
        node = "REJECTED"

    print(
        f"Job {job['id']} "
        f"(CPU={job['cpu']}, Runtime={job['runtime']}) "
        f"-> {node}"
    )