"""
MIT Supercloud Dataset Analysis
================================

Purpose
-------
Analyze the MIT Supercloud scheduler and DCGM datasets
to determine their suitability for heterogeneous AEES.

Files expected
--------------
1. scheduler_data.csv
2. dcgm.csv

This script does NOT modify either dataset.
"""

import pandas as pd


# ============================================================
# Configuration
# ============================================================

SCHEDULER_FILE = "scheduler_data.csv"
DCGM_FILE = "dcgm.csv"


# ============================================================
# Helper Functions
# ============================================================

def clean_text(value):
    """
    Convert a value to a clean string.
    """
    if pd.isna(value):
        return ""

    return str(value).strip().lower()


def has_gpu(value):
    """
    Check whether a resource field indicates GPU usage/request.
    """
    value = clean_text(value)

    if not value:
        return False

    return "gpu" in value


# ============================================================
# Scheduler Dataset Analysis
# ============================================================

def analyze_scheduler_data():
    print()
    print("=" * 70)
    print("MIT SUPERcloud SCHEDULER DATA ANALYSIS")
    print("=" * 70)

    print()
    print("Loading:", SCHEDULER_FILE)

    df = pd.read_csv(SCHEDULER_FILE)

    print("Rows loaded :", len(df))
    print("Columns     :", len(df.columns))

    # --------------------------------------------------------
    # Required columns
    # --------------------------------------------------------

    required_columns = [
        "id_job",
        "cpus_req",
        "gres_req",
        "gres_alloc",
        "gres_used",
        "tres_req",
        "tres_alloc",
        "time_submit",
        "time_start",
        "time_end",
        "state",
    ]

    print()
    print("Required column check")
    print("-" * 70)

    for column in required_columns:

        if column in df.columns:
            print(f"{column:<20} FOUND")
        else:
            print(f"{column:<20} MISSING")

    # --------------------------------------------------------
    # CPU information
    # --------------------------------------------------------

    cpu_numeric = pd.to_numeric(
        df["cpus_req"],
        errors="coerce"
    )

    cpu_jobs = cpu_numeric.gt(0)

    # --------------------------------------------------------
    # GPU request / allocation
    # --------------------------------------------------------

    gpu_requested = df["gres_req"].apply(has_gpu)

    gpu_allocated = df["gres_alloc"].apply(has_gpu)

    gpu_used = df["gres_used"].apply(has_gpu)

    # --------------------------------------------------------
    # Resource classification
    # --------------------------------------------------------

    cpu_only = cpu_jobs & ~gpu_requested

    gpu_jobs = gpu_requested

    cpu_gpu_jobs = cpu_jobs & gpu_requested

    # --------------------------------------------------------
    # Runtime information
    # --------------------------------------------------------

    start = pd.to_numeric(
        df["time_start"],
        errors="coerce"
    )

    end = pd.to_numeric(
        df["time_end"],
        errors="coerce"
    )

    runtime = end - start

    valid_runtime = runtime.gt(0)

    # --------------------------------------------------------
    # Print summary
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("RESOURCE SUMMARY")
    print("=" * 70)

    print(f"Total scheduler records       : {len(df):,}")
    print(f"CPU-requesting jobs           : {cpu_jobs.sum():,}")
    print(f"GPU-requesting jobs           : {gpu_jobs.sum():,}")
    print(f"CPU + GPU jobs                : {cpu_gpu_jobs.sum():,}")
    print(f"CPU-only jobs                 : {cpu_only.sum():,}")
    print(f"GPU-allocated jobs            : {gpu_allocated.sum():,}")
    print(f"GPU-used jobs                 : {gpu_used.sum():,}")

    print()
    print("=" * 70)
    print("RUNTIME INFORMATION")
    print("=" * 70)

    print(f"Jobs with valid runtime       : {valid_runtime.sum():,}")

    if valid_runtime.sum() > 0:

        print(
            f"Minimum runtime              : "
            f"{runtime[valid_runtime].min():.2f} sec"
        )

        print(
            f"Average runtime              : "
            f"{runtime[valid_runtime].mean():.2f} sec"
        )

        print(
            f"Maximum runtime              : "
            f"{runtime[valid_runtime].max():.2f} sec"
        )

    # --------------------------------------------------------
    # CPU requirement statistics
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("CPU REQUIREMENTS")
    print("=" * 70)

    valid_cpu = cpu_numeric.dropna()

    if len(valid_cpu) > 0:

        print(
            f"Minimum CPUs requested       : "
            f"{int(valid_cpu.min())}"
        )

        print(
            f"Average CPUs requested       : "
            f"{valid_cpu.mean():.2f}"
        )

        print(
            f"Maximum CPUs requested       : "
            f"{int(valid_cpu.max())}"
        )

    # --------------------------------------------------------
    # GPU request patterns
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("GPU REQUEST PATTERNS")
    print("=" * 70)

    gpu_requests = (
        df.loc[gpu_requested, "gres_req"]
        .value_counts()
        .head(20)
    )

    if len(gpu_requests) == 0:

        print("No GPU requests found.")

    else:

        for resource, count in gpu_requests.items():

            print(
                f"{str(resource):<30} {count:,}"
            )

    # --------------------------------------------------------
    # GPU allocation patterns
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("GPU ALLOCATION PATTERNS")
    print("=" * 70)

    gpu_allocations = (
        df.loc[gpu_allocated, "gres_alloc"]
        .value_counts()
        .head(20)
    )

    if len(gpu_allocations) == 0:

        print("No GPU allocations found.")

    else:

        for resource, count in gpu_allocations.items():

            print(
                f"{str(resource):<30} {count:,}"
            )

    return df


# ============================================================
# DCGM Dataset Analysis
# ============================================================

def analyze_dcgm_data():
    print()
    print("=" * 70)
    print("MIT SUPERcloud DCGM DATA ANALYSIS")
    print("=" * 70)

    print()
    print("Loading:", DCGM_FILE)

    df = pd.read_csv(DCGM_FILE)

    print("Rows loaded :", len(df))
    print("Columns     :", len(df.columns))

    # --------------------------------------------------------
    # Required DCGM columns
    # --------------------------------------------------------

    required_columns = [
        "Node",
        "gpu_id",
        "id_job",
        "totalexecutiontime_sec",
        "smutilization_pct_avg",
        "memoryutilization_pct_avg",
        "powerusage_watts_avg",
        "energyconsumed_joules",
    ]

    print()
    print("Required DCGM column check")
    print("-" * 70)

    for column in required_columns:

        if column in df.columns:
            print(f"{column:<30} FOUND")
        else:
            print(f"{column:<30} MISSING")

    # --------------------------------------------------------
    # GPU statistics
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("GPU MONITORING SUMMARY")
    print("=" * 70)

    print(
        f"Unique jobs with DCGM data   : "
        f"{df['id_job'].nunique():,}"
    )

    print(
        f"Unique GPU IDs                : "
        f"{df['gpu_id'].nunique():,}"
    )

    print(
        f"Unique nodes                  : "
        f"{df['Node'].nunique():,}"
    )

    # --------------------------------------------------------
    # Energy information
    # --------------------------------------------------------

    energy = pd.to_numeric(
        df["energyconsumed_joules"],
        errors="coerce"
    )

    valid_energy = energy.gt(0)

    print()
    print("=" * 70)
    print("ENERGY INFORMATION")
    print("=" * 70)

    print(
        f"Records with energy data      : "
        f"{valid_energy.sum():,}"
    )

    if valid_energy.sum() > 0:

        print(
            f"Minimum energy               : "
            f"{energy[valid_energy].min():.2f} J"
        )

        print(
            f"Average energy               : "
            f"{energy[valid_energy].mean():.2f} J"
        )

        print(
            f"Maximum energy               : "
            f"{energy[valid_energy].max():.2f} J"
        )

    # --------------------------------------------------------
    # GPU power information
    # --------------------------------------------------------

    power = pd.to_numeric(
        df["powerusage_watts_avg"],
        errors="coerce"
    )

    valid_power = power.gt(0)

    print()
    print("=" * 70)
    print("GPU POWER INFORMATION")
    print("=" * 70)

    print(
        f"Records with power data       : "
        f"{valid_power.sum():,}"
    )

    if valid_power.sum() > 0:

        print(
            f"Average GPU power            : "
            f"{power[valid_power].mean():.2f} W"
        )

        print(
            f"Maximum GPU power            : "
            f"{power[valid_power].max():.2f} W"
        )

    return df


# ============================================================
# Match Scheduler and DCGM Jobs
# ============================================================

def analyze_job_matching(scheduler_df, dcgm_df):

    print()
    print("=" * 70)
    print("SCHEDULER ↔ DCGM JOB MATCHING")
    print("=" * 70)

    scheduler_jobs = set(
        scheduler_df["id_job"]
        .dropna()
        .astype(str)
    )

    dcgm_jobs = set(
        dcgm_df["id_job"]
        .dropna()
        .astype(str)
    )

    matched_jobs = scheduler_jobs.intersection(
        dcgm_jobs
    )

    print(
        f"Scheduler jobs               : "
        f"{len(scheduler_jobs):,}"
    )

    print(
        f"DCGM jobs                    : "
        f"{len(dcgm_jobs):,}"
    )

    print(
        f"Jobs present in both         : "
        f"{len(matched_jobs):,}"
    )

    if len(scheduler_jobs) > 0:

        percentage = (
            len(matched_jobs)
            / len(scheduler_jobs)
            * 100
        )

        print(
            f"Scheduler jobs matched      : "
            f"{percentage:.2f}%"
        )


# ============================================================
# Main
# ============================================================

def main():

    scheduler_df = analyze_scheduler_data()

    dcgm_df = analyze_dcgm_data()

    analyze_job_matching(
        scheduler_df,
        dcgm_df
    )

    print()
    print("=" * 70)
    print("MIT SUPERcloud ANALYSIS COMPLETED")
    print("=" * 70)
    print()


if __name__ == "__main__":
    main()