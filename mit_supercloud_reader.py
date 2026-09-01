"""
MIT Supercloud Dataset Reader
=============================

Version 0.8

Purpose
-------
Read MIT Supercloud scheduler data and DCGM GPU monitoring
data, then create a standardized AEES job representation.

Input
-----
1. scheduler_data.csv
2. dcgm.csv

The two datasets are connected using id_job.

This module does not modify the original datasets.
"""

import pandas as pd


# ============================================================
# Configuration
# ============================================================

SCHEDULER_FILE = "scheduler_data.csv"
DCGM_FILE = "dcgm.csv"


# ============================================================
# MIT Supercloud Reader
# ============================================================

class MITSupercloudReader:

    def __init__(
        self,
        scheduler_file=SCHEDULER_FILE,
        dcgm_file=DCGM_FILE
    ):

        self.scheduler_file = scheduler_file
        self.dcgm_file = dcgm_file

        self.data = None
        self.dcgm_data = None

        self.jobs = []


    # ========================================================
    # Load Scheduler Dataset
    # ========================================================

    def load_data(self):

        print()
        print("=" * 70)
        print("MIT SUPERcloud SCHEDULER DATA")
        print("=" * 70)

        print()
        print("Loading:", self.scheduler_file)

        self.data = pd.read_csv(self.scheduler_file)

        print("Rows loaded :", len(self.data))
        print("Columns     :", len(self.data.columns))

        return self.data


    # ========================================================
    # Load DCGM Dataset
    # ========================================================

    def load_dcgm_data(self):

        print()
        print("=" * 70)
        print("MIT SUPERcloud DCGM DATA")
        print("=" * 70)

        print()
        print("Loading:", self.dcgm_file)

        self.dcgm_data = pd.read_csv(self.dcgm_file)

        print("Rows loaded :", len(self.dcgm_data))
        print("Columns     :", len(self.dcgm_data.columns))

        return self.dcgm_data


    # ========================================================
    # GPU Detection
    # ========================================================

    @staticmethod
    def detect_gpu(gres_req):

        if pd.isna(gres_req):

            return 0

        value = str(gres_req).lower().strip()

        if "gpu" not in value:

            return 0

        parts = value.split(":")

        try:

            number = int(parts[-1])

            return number

        except ValueError:

            return 0


    # ========================================================
    # Resource Classification
    # ========================================================

    @staticmethod
    def classify_resource(cpu, gpu):

        if gpu > 0 and cpu > 0:

            return "CPU+GPU"

        elif gpu > 0:

            return "GPU"

        else:

            return "CPU"


    # ========================================================
    # Runtime Calculation
    # ========================================================

    @staticmethod
    def calculate_runtime(start, end):

        try:

            start = float(start)
            end = float(end)

            # ----------------------------------------------------
            # Invalid / missing timestamps
            # ----------------------------------------------------

            if start < 0 or end < 0:
                return None

            if end < start:
                return None

            runtime = end - start

            if runtime > 0:
                return runtime

        except (ValueError, TypeError):

            pass

        return None


    # ========================================================
    # Build AEES Jobs
    # ========================================================

    def build_jobs(self):

        if self.data is None:

            self.load_data()


        print()
        print("=" * 70)
        print("BUILDING AEES JOB RECORDS")
        print("=" * 70)


        jobs = []


        for _, row in self.data.iterrows():

            # ------------------------------------------------
            # Job ID
            # ------------------------------------------------

            job_id = row.get("id_job")

            if pd.isna(job_id):

                continue


            # ------------------------------------------------
            # CPU requirement
            # ------------------------------------------------

            try:

                cpu = int(float(row.get("cpus_req", 0)))

            except (ValueError, TypeError):

                cpu = 0


            # ------------------------------------------------
            # GPU requirement
            # ------------------------------------------------

            gpu = self.detect_gpu(
                row.get("gres_req")
            )


            # ------------------------------------------------
            # Runtime
            # ------------------------------------------------

            runtime = self.calculate_runtime(
                row.get("time_start"),
                row.get("time_end")
            )


            # ------------------------------------------------
            # Resource type
            # ------------------------------------------------

            resource_type = self.classify_resource(
                cpu,
                gpu
            )


            # ------------------------------------------------
            # AEES Job
            # ------------------------------------------------

            job = {

                "id": int(job_id),

                "cpu": cpu,

                "gpu": gpu,

                "resource_type": resource_type,

                "runtime": runtime,

                # Temporary only for dataset validation.
                # Do NOT use this as the final predictor.
                "predicted_runtime": runtime,

                "submit_time": row.get("time_submit"),

                "start_time": row.get("time_start"),

                "end_time": row.get("time_end"),

                "memory": row.get("mem_req"),

                "partition": row.get("partition"),

                "state": row.get("state"),

                "timelimit": row.get("timelimit"),

                "node_count": row.get("nodes_alloc"),

                "nodelist": row.get("nodelist"),

            }


            jobs.append(job)


        self.jobs = jobs


        print()
        print("AEES jobs created :", len(self.jobs))


        return self.jobs


    # ========================================================
    # Attach DCGM GPU Metrics
    # ========================================================

    def attach_gpu_metrics(self):

        if self.dcgm_data is None:

            self.load_dcgm_data()


        if not self.jobs:

            self.build_jobs()


        print()
        print("=" * 70)
        print("MATCHING SCHEDULER JOBS WITH DCGM DATA")
        print("=" * 70)


        # ----------------------------------------------------
        # Create DCGM lookup by job ID
        # ----------------------------------------------------

        dcgm_lookup = {}


        for job_id, group in self.dcgm_data.groupby("id_job"):

            records = []


            for _, row in group.iterrows():

                record = {

                    "gpu_id": row.get("gpu_id"),

                    "node": row.get("Node"),

                    "gpu_execution_time":
                        row.get("totalexecutiontime_sec"),

                    "gpu_sm_utilization":
                        row.get("smutilization_pct_avg"),

                    "gpu_memory_utilization":
                        row.get("memoryutilization_pct_avg"),

                    "gpu_memory_used":
                        row.get("maxgpumemoryused_bytes"),

                    "gpu_power":
                        row.get("powerusage_watts_avg"),

                    "gpu_power_max":
                        row.get("powerusage_watts_max"),

                    "gpu_power_min":
                        row.get("powerusage_watts_min"),

                    "gpu_energy":
                        row.get("energyconsumed_joules"),

                }

                records.append(record)


            dcgm_lookup[str(job_id)] = records


        # ----------------------------------------------------
        # Attach GPU data to AEES jobs
        # ----------------------------------------------------

        matched_jobs = 0


        for job in self.jobs:

            job_id = str(job["id"])

            gpu_records = dcgm_lookup.get(job_id, [])


            # ------------------------------------------------
            # No GPU monitoring record
            # ------------------------------------------------

            if not gpu_records:

                job["gpu_metrics_available"] = False

                job["gpu_metrics"] = []

                continue


            # ------------------------------------------------
            # GPU monitoring available
            # ------------------------------------------------

            job["gpu_metrics_available"] = True

            job["gpu_metrics"] = gpu_records

            matched_jobs += 1


        print()
        print("Scheduler jobs :", len(self.jobs))

        print(
            "Jobs with DCGM data :",
            matched_jobs
        )

        print(
            "Jobs without DCGM data :",
            len(self.jobs) - matched_jobs
        )


        return self.jobs


    # ========================================================
    # Dataset Summary
    # ========================================================

    def summary(self):

        if not self.jobs:

            print("No jobs available.")

            return


        cpu_jobs = sum(

            job["resource_type"] == "CPU"

            for job in self.jobs

        )


        gpu_jobs = sum(

            job["resource_type"] == "GPU"

            for job in self.jobs

        )


        hybrid_jobs = sum(

            job["resource_type"] == "CPU+GPU"

            for job in self.jobs

        )


        valid_runtime = sum(

            job["runtime"] is not None

            for job in self.jobs

        )


        jobs_with_dcgm = sum(

            job.get(
                "gpu_metrics_available",
                False
            )

            for job in self.jobs

        )


        print()
        print("=" * 70)
        print("AEES JOB SUMMARY")
        print("=" * 70)

        print(
            f"Total jobs          : {len(self.jobs):,}"
        )

        print(
            f"CPU jobs            : {cpu_jobs:,}"
        )

        print(
            f"GPU jobs            : {gpu_jobs:,}"
        )

        print(
            f"CPU + GPU jobs      : {hybrid_jobs:,}"
        )

        print(
            f"Valid runtime       : {valid_runtime:,}"
        )

        print(
            f"Jobs with DCGM      : {jobs_with_dcgm:,}"
        )


    # ========================================================
    # Display Example Matched Job
    # ========================================================

    def show_example_gpu_job(self):

        print()
        print("=" * 70)
        print("EXAMPLE GPU-MONITORED JOB")
        print("=" * 70)


        for job in self.jobs:

            if not job.get(
                "gpu_metrics_available",
                False
            ):

                continue


            print(
                "Job ID                :",
                job["id"]
            )

            print(
                "CPU                   :",
                job["cpu"]
            )

            print(
                "GPU                   :",
                job["gpu"]
            )

            print(
                "Resource Type         :",
                job["resource_type"]
            )

            print(
                "Runtime               :",
                job["runtime"]
            )

            print(
                "Number of GPU records :",
                len(job["gpu_metrics"])
            )


            # --------------------------------------------
            # Show first GPU record
            # --------------------------------------------

            gpu = job["gpu_metrics"][0]


            print()
            print("GPU ID                :", gpu["gpu_id"])

            print(
                "GPU Node              :",
                gpu["node"]
            )

            print(
                "GPU SM Utilization    :",
                gpu["gpu_sm_utilization"]
            )

            print(
                "GPU Memory Util.     :",
                gpu["gpu_memory_utilization"]
            )

            print(
                "GPU Power             :",
                gpu["gpu_power"]
            )

            print(
                "GPU Energy            :",
                gpu["gpu_energy"]
            )

            print(
                "GPU Execution Time    :",
                gpu["gpu_execution_time"]
            )

            print()

            return


        print("No matched GPU job found.")


# ============================================================
# Main Test
# ============================================================

if __name__ == "__main__":

    reader = MITSupercloudReader()

    # --------------------------------------------------------
    # 1. Load scheduler data
    # --------------------------------------------------------

    reader.load_data()

    # --------------------------------------------------------
    # 2. Build AEES jobs
    # --------------------------------------------------------

    reader.build_jobs()

    # --------------------------------------------------------
    # 3. Load GPU monitoring data
    # --------------------------------------------------------

    reader.load_dcgm_data()

    # --------------------------------------------------------
    # 4. Match scheduler jobs with DCGM
    # --------------------------------------------------------

    reader.attach_gpu_metrics()

    # --------------------------------------------------------
    # 5. Print summary
    # --------------------------------------------------------

    reader.summary()

    # --------------------------------------------------------
    # 6. Show one matched GPU job
    # --------------------------------------------------------

    reader.show_example_gpu_job()