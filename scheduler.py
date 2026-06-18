# Nodes in the cluster
nodes = {
    "CPU1": {"cpu": 32, "gpu": 0, "memory": 128},
    "GPU1": {"cpu": 16, "gpu": 1, "memory": 128},
    "HYB1": {"cpu": 32, "gpu": 2, "memory": 256}
}

# Jobs to be scheduled
jobs = [
    {
        "id": "J1",
        "type": "CPU",
        "runtime": 20,
        "cpu": 4,
        "gpu": 0,
        "memory": 8
    },
    {
        "id": "J2",
        "type": "GPU",
        "runtime": 15,
        "cpu": 2,
        "gpu": 1,
        "memory": 16
    },
    {
        "id": "J3",
        "type": "HYB",
        "runtime": 30,
        "cpu": 8,
        "gpu": 5,#testing the scheduler
        "memory": 32
    }
]

# Scheduler - process each job aand assign to appropriate node based on job type and resource requirements
for job in jobs:

    if job["type"] == "CPU":
        node = "CPU1"

    elif job["type"] == "GPU":
        node = "GPU1"

    else:
        node = "HYB1"

    """print("\nJob Information")
    print("----------------")
    print(f"Job ID       : {job['id']}")
    print(f"Job Type     : {job['type']}")
    print(f"Runtime      : {job['runtime']} min")
    print(f"CPU Required : {job['cpu']}")
    print(f"GPU Required : {job['gpu']}")
    print(f"Memory Req   : {job['memory']} GB")
    print(f"\nAssigned Node: {node}")
    print(f"Node Specs   : {nodes[node]}")"""

    print("\n====================")
    print(f"Checking Job {job['id']}")

    # Resource Check 
    #Goal is to check whether the node has enough CPU,GPU, and memory resources
    if (
        job["cpu"] <= nodes[node]["cpu"] and
        job["gpu"] <= nodes[node]["gpu"] and
        job["memory"] <= nodes[node]["memory"]
    ):

        print("Status      : ACCEPTED")
        print(f"Assigned To : {node}")
        print(f"Runtime     : {job['runtime']} min")

    else:

        print("Status      : REJECTED")
        print("Reason      : Insufficient Resources")

print("\nScheduling Complete")