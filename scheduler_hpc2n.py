# Import Python's random module
import random

# Fix the random seed
# Ensures reproducible experiments
random.seed(42)

# Create an empty list to store jobs
jobs = []

# Open the HPC2N dataset file
with open("HPC2N-2002-2.2-cln.swf", "r") as file:

    # Read the file line by line
    for line in file:

        # Skip comment/header lines
        if line.startswith(";"):
            continue

        # Split row into columns
        data = line.split()

        # Create a job dictionary
        job = {

            # Column 1 = Job ID
            "id": int(data[0]),

            # Column 4 = Runtime (seconds)
            "runtime": int(float(data[3])),

            # Column 8 = Requested CPUs
            "cpu": int(data[7])
        }

        # Store job in jobs list
        jobs.append(job)

# Randomly select 100 jobs
# Same jobs are selected every run because of seed(42)
jobs = random.sample(jobs, 100)

# Define available computing resources
nodes = {

    # CPU1 node contains 32 CPU cores
    "CPU1": {
        "cpu": 32
    },

    # CPU2 node contains 128 CPU cores
    "CPU2": {
        "cpu": 128
    }
}

# Process each job one by one
for job in jobs:

    # Check whether CPU1 can execute the job
    if job["cpu"] <= nodes["CPU1"]["cpu"]:

        # Assign job to CPU1
        node = "CPU1"

    # If CPU1 cannot execute the job,
    # check CPU2
    elif job["cpu"] <= nodes["CPU2"]["cpu"]:

        # Assign job to CPU2
        node = "CPU2"

    # If neither node can execute the job
    else:

        # Reject the job
        node = "REJECTED"

    # Display scheduling decision
    print(
        f"Jobid {job['id']} "
        f"(CPU={job['cpu']}, Runtime={job['runtime']}) "
        f"-> {node}"
    )