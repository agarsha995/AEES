# Nodes in the cluster
nodes = {
    "CPU1": {"cpu": 32, "gpu": 0},
    "GPU1": {"cpu": 16, "gpu": 1},
    "HYB1": {"cpu": 32, "gpu": 2}
}

# Jobs
jobs = [
    {"id": "J1", "type": "CPU", "runtime": 20},
    {"id": "J2", "type": "GPU", "runtime": 15},
    {"id": "J3", "type": "HYB", "runtime": 30}
]

# Scheduler
for job in jobs:

    if job["type"] == "CPU":
        node = "CPU1"

    elif job["type"] == "GPU":
        node = "GPU1"

    else:
        node = "HYB1"

    print(
        f"{job['id']} "
        f"(Runtime={job['runtime']} min) "
        f"-> {node}"
    )