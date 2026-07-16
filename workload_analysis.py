"""
============================================================
AEES Version 0.6

File:
workload_analysis.py

Purpose:
Analyze the HPC2N workload characteristics and
generate a workload profile for the Adaptive
Scheduler (AEES).

This module performs:

1. CPU request analysis
2. Runtime analysis
3. CPU request frequency analysis
4. Runtime frequency analysis
5. Statistical analysis
6. Workload profile generation

It does NOT perform scheduling.

============================================================
"""

import statistics
from collections import Counter


# ============================================================
# Workload Analyzer
# ============================================================

class WorkloadAnalyzer:

    """
    Analyze HPC workload characteristics.

    This class studies the workload trace and
    returns a workload profile that will later
    be used by the Adaptive Scheduler.
    """

    # ========================================================

    def __init__(self, jobs):

        self.jobs = jobs

    # ========================================================
    # CPU Distribution
    # ========================================================

    def cpu_distribution(self):

        cpu_values = [

            job["cpu"]

            for job in self.jobs

        ]

        cpu_values.sort()

        return cpu_values

    # ========================================================
    # Runtime Distribution
    # ========================================================

    def runtime_distribution(self):

        runtimes = [

            job["runtime"]

            for job in self.jobs

        ]

        runtimes.sort()

        return runtimes

    # ========================================================
    # CPU Request Frequency
    # ========================================================

    def cpu_request_frequency(self):

        cpu_values = self.cpu_distribution()

        return dict(

            sorted(

                Counter(cpu_values).items()

            )

        )

    # ========================================================
    # Runtime Frequency
    # ========================================================

    def runtime_frequency(self):

        runtimes = self.runtime_distribution()

        return dict(

            sorted(

                Counter(runtimes).items()

            )

        )

    # ========================================================
    # CPU Statistics
    # ========================================================

    def cpu_statistics(self):

        cpu = self.cpu_distribution()

        quartiles = statistics.quantiles(cpu, n=4)

        return {

            "minimum": min(cpu),

            "maximum": max(cpu),

            "mean": statistics.mean(cpu),

            "median": statistics.median(cpu),

            "q1": quartiles[0],

            "q2": quartiles[1],

            "q3": quartiles[2]

        }

    # ========================================================
    # Runtime Statistics
    # ========================================================

    def runtime_statistics(self):

        runtime = self.runtime_distribution()

        quartiles = statistics.quantiles(runtime, n=4)

        return {

            "minimum": min(runtime),

            "maximum": max(runtime),

            "mean": statistics.mean(runtime),

            "median": statistics.median(runtime),

            "q1": quartiles[0],

            "q2": quartiles[1],

            "q3": quartiles[2]

        }

    # ========================================================
    # Build Workload Profile
    # ========================================================

    def build_workload_profile(self):

        """
        Returns one dictionary containing
        everything the Adaptive Scheduler
        needs to understand the workload.
        """

        profile = {

            "cpu_statistics":

                self.cpu_statistics(),

            "runtime_statistics":

                self.runtime_statistics(),

            "cpu_frequency":

                self.cpu_request_frequency(),

            "runtime_frequency":

                self.runtime_frequency()

        }

        return profile


# ============================================================
# Testing
# ============================================================

if __name__ == "__main__":

    from read_hpc2n import jobs

    analyzer = WorkloadAnalyzer(jobs)

    profile = analyzer.build_workload_profile()

    print()

    print("=" * 70)
    print("AEES WORKLOAD ANALYSIS")
    print("=" * 70)

    print()

    print("CPU Statistics")

    print("-" * 40)

    for key, value in profile["cpu_statistics"].items():

        print(f"{key:10s} : {value}")

    print()

    print("Runtime Statistics")

    print("-" * 40)

    for key, value in profile["runtime_statistics"].items():

        print(f"{key:10s} : {value}")

    print()

    print("Most Common CPU Requests")

    print("-" * 40)

    cpu_frequency = profile["cpu_frequency"]

    for cpu in sorted(cpu_frequency.keys()):

        print(

            f"{cpu:>4} CPU : {cpu_frequency[cpu]} jobs"

        )