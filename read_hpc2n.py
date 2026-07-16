# # Import Python's random module
# # Used to randomly select jobs from the dataset
# import random

# # Fix the random seed
# # This ensures the same random jobs are selected every time
# # Useful for thesis experiments and reproducibility
# random.seed(42)

# # Create an empty list to store all jobs
# jobs = []

# # Open the HPC2N dataset file in read mode
# with open("HPC2N-2002-2.2-cln.swf", "r") as file:

#     # Read the dataset one line at a time
#     for line in file:

#         # Ignore comment/header lines
#         # All metadata lines start with ';'
#         if line.startswith(";"):
#             continue

#         # Split the current row into separate columns
#         data = line.split()

#         # Create a job dictionary using selected columns
        

#     job = {

#     # Job ID
#     "id": int(data[0]),

#     # Submit Time
#     "submit_time": int(data[1]),

#     # Waiting Time
#     "wait_time": int(data[2]),

#     # Actual Runtime
#     "runtime": int(float(data[3])),

#     # Allocated CPUs
#     "allocated_cpu": int(data[4]),

#     # Requested CPUs
#     "cpu": int(data[7]),

#     # Requested Runtime
#     "requested_time": int(data[8]),

#     # Queue ID
#     "queue": int(data[14])

# }

#         # Add the job to the jobs list
# jobs.append(job)
# # Display the total number of jobs loaded
# print("Total jobs loaded =", len(jobs))

# # Randomly select 100 jobs from the dataset
# # Since we use random.seed(42),
# # the same 100 jobs will be selected every run
# # jobs = random.sample(jobs, 100)

# # # Display the number of selected jobs
# # print("Selected jobs =", len(jobs))

# # # Print all selected jobs
# # for job in jobs:
# #     print(job)

# print("Total jobs loaded =", len(jobs))

# # No random sampling here.
# # The scheduler will decide how many jobs to use.

# Import Python's random module
import random

random.seed(42)

jobs = []

with open("HPC2N-2002-2.2-cln.swf", "r") as file:

    for line in file:

        if line.startswith(";"):
            continue

        data = line.split()

        job = {

            # Job ID
            "id": int(data[0]),

            # Submit Time
            "submit_time": int(data[1]),

            # Waiting Time
            "wait_time": int(data[2]),

            # Actual Runtime
            "runtime": int(float(data[3])),

            # Allocated CPUs
            "allocated_cpu": int(data[4]),

            # Requested CPUs
            "cpu": int(data[7]),

            # Requested Runtime
            "requested_time": int(data[8]),

            # Queue ID
            "queue": int(data[14])

        }

        # Add every job
        jobs.append(job)


print("Total jobs loaded =", len(jobs))