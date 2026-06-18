# Create an empty list to store jobs extracted from the HPC2N dataset
jobs = []

# Open the HPC2N dataset file in read mode ("r")
with open("HPC2N-2002-2.2-cln.swf", "r") as file:

    # Read the dataset line by line
    for line in file:

        # Ignore header/comment lines that start with ';'
        if line.startswith(";"):
            continue

        # Split the current line into separate columns
        data = line.split()

        # Create a Python dictionary for one job
        job = {

            # Column 1 = Job ID
            "id": int(data[0]),

            # Column 4 = Runtime (seconds)
            "runtime": int(float(data[3])),

            # Column 8 = Requested CPUs
            "cpu": int(data[7])
        }

        # Add the job dictionary to the jobs list
        jobs.append(job)

        # Stop after reading the first 10 jobs
        # This is only for testing purposes
        if len(jobs) == 10:
            break

# Display all extracted jobs
for job in jobs:
    print(job)