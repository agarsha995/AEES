jobs = [
    {"id": "J1", "type": "CPU"},
    {"id": "J2", "type": "GPU"},
    {"id": "J3", "type": "HYB"}
]

for job in jobs:
    if job["type"] == "CPU":
        node = "CPU1"
    elif job["type"] == "GPU":
        node = "GPU1"
    else:
        node = "HYB1"

    print(f"{job['id']} -> {node}")
9A15-A772
