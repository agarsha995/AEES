# Import the pandas library for reading and manipulating tabular data
import pandas as pd

# Define the standard SWF (Standard Workload Format) column names
columns = [
    "JobID",                  # Unique identifier for each job
    "SubmitTime",             # Time when the job was submitted
    "WaitTime",               # Time spent waiting in the queue
    "RunTime",                # Actual execution time of the job
    "AllocatedProcessors",    # Number of processors allocated
    "AverageCPUTimeUsed",     # Average CPU time used
    "UsedMemory",             # Amount of memory used
    "RequestedProcessors",    # Number of processors requested
    "RequestedTime",          # Requested execution time
    "RequestedMemory",        # Requested memory
    "Status",                # Job completion status
    "UserID",                # User identifier
    "GroupID",               # Group identifier
    "ExecutableID",          # Executable/application identifier
    "QueueID",               # Queue identifier
    "PartitionID",           # Partition identifier
    "PrecedingJobID",        # Previous dependent job ID
    "ThinkTime"              # Time between consecutive jobs
]

# Read the HPC2N workload file
df = pd.read_csv(

    # Name of the HPC2N dataset file
    "HPC2N-2002-2.2-cln.swf",

    # Columns are separated by one or more spaces
    sep=r"\s+",

    # Ignore lines beginning with ';' (metadata/comments)
    comment=";",

    # Dataset does not contain a header row
    header=None,

    # Assign the custom column names defined above
    names=columns
)

# Print the number of rows and columns in the dataset
print("Shape:", df.shape)

# Save the dataframe as an Excel file
df.to_excel(

    # Output Excel filename
    "HPC2N_dataset.xlsx",

    # Do not write the pandas row index into Excel
    index=False
)

# Print a confirmation message
print("Excel file created successfully!")