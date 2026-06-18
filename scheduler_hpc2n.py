# Create an empty list to store jobs read from the HPC2N dataset
jobs = []

# Open the HPC2N workload file
with open("HPC2N-2002-2.2-cln.swf", "r") as file:

    # Read the file line by line
    for line in file:

        # Skip header/comment lines starting with ';'
        if line.startswith(";"):
            continue

        # Split the line into columns
        data = line.split()

        # Create a job dictionary using selected columns
        job = {
            "id": int(data[0]),          # Job ID
            "runtime": int(float(data[3])),  # Runtime in seconds
            "cpu": int(data[7])          # Requested CPUs
        }

        # Add job to the jobs list
        jobs.append(job)

        # Read only first 10 jobs for testing
        if len(jobs) == 10:
            break


# Define available computing nodes
nodes = {

    # CPU1 node has 32 CPU cores
    "CPU1": {"cpu": 32},

    # CPU2 node has 64 CPU cores
    "CPU2": {"cpu": 64}
}


# Process each job one by one
for job in jobs:

    # If job fits into CPU1
    if job["cpu"] <= nodes["CPU1"]["cpu"]:

        # Assign job to CPU1
        node = "CPU1"

    # Otherwise check CPU2
    elif job["cpu"] <= nodes["CPU2"]["cpu"]:

        # Assign job to CPU2
        node = "CPU2"

    # If job does not fit anywhere
    else:

        # Reject the job
        node = "REJECTED"

    # Display scheduling result
    print(
        f"Job {job['id']} "
        f"(CPU={job['cpu']}, Runtime={job['runtime']}) "
        f"-> {node}"
    )