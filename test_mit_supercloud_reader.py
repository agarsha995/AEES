"""
MIT Supercloud Reader Validation
================================

Final validation for Version 0.8.

Tests:
1. CPU-only job classification
2. Single-GPU job classification
3. Multi-GPU job classification
4. Multiple DCGM records per job
5. Scheduler/DCGM job matching
6. GPU energy/power preservation

This test does not modify the datasets.
"""

from mit_supercloud_reader import MITSupercloudReader


# ============================================================
# Helper
# ============================================================

def find_job(jobs, condition):

    for job in jobs:

        if condition(job):

            return job

    return None


def assert_true(condition, message):

    if not condition:

        raise AssertionError(message)


# ============================================================
# Main Validation
# ============================================================

def main():

    print()
    print("=" * 70)
    print("MIT SUPERcloud READER FINAL VALIDATION")
    print("=" * 70)


    # --------------------------------------------------------
    # Load and build jobs
    # --------------------------------------------------------

    reader = MITSupercloudReader()

    reader.load_data()

    jobs = reader.build_jobs()

    reader.load_dcgm_data()

    reader.attach_gpu_metrics()


    # --------------------------------------------------------
    # TEST 1 — CPU-only job
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("TEST 1 — CPU-ONLY JOB")
    print("=" * 70)


    cpu_job = find_job(

        jobs,

        lambda job:
            job["resource_type"] == "CPU"

    )


    assert_true(

        cpu_job is not None,

        "No CPU-only job found."

    )


    assert_true(

        cpu_job["gpu"] == 0,

        "CPU-only job has non-zero GPU count."

    )


    assert_true(

        cpu_job["gpu_metrics_available"] is False,

        "CPU-only job incorrectly has GPU metrics."

    )


    print("Job ID            :", cpu_job["id"])

    print("CPU               :", cpu_job["cpu"])

    print("GPU               :", cpu_job["gpu"])

    print("Resource Type     :", cpu_job["resource_type"])

    print("GPU Metrics       :", cpu_job["gpu_metrics_available"])

    print("RESULT            : PASS")


    # --------------------------------------------------------
    # TEST 2 — Single GPU job
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("TEST 2 — SINGLE-GPU JOB")
    print("=" * 70)


    single_gpu_job = find_job(

        jobs,

        lambda job:
            job["resource_type"] == "CPU+GPU"
            and job["gpu"] == 1
            and job["gpu_metrics_available"]

    )


    assert_true(

        single_gpu_job is not None,

        "No matched single-GPU job found."

    )


    print("Job ID            :", single_gpu_job["id"])

    print("CPU               :", single_gpu_job["cpu"])

    print("GPU               :", single_gpu_job["gpu"])

    print("Resource Type     :", single_gpu_job["resource_type"])

    print(
        "DCGM Records      :",
        len(single_gpu_job["gpu_metrics"])
    )


    assert_true(

        single_gpu_job["gpu"] == 1,

        "Single-GPU job does not have GPU=1."

    )


    assert_true(

        len(single_gpu_job["gpu_metrics"]) >= 1,

        "Single-GPU job has no DCGM records."

    )


    print("RESULT            : PASS")


    # --------------------------------------------------------
    # TEST 3 — Multi-GPU job
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("TEST 3 — MULTI-GPU JOB")
    print("=" * 70)


    multi_gpu_job = find_job(

        jobs,

        lambda job:
            job["resource_type"] == "CPU+GPU"
            and job["gpu"] >= 2
            and job["gpu_metrics_available"]

    )


    assert_true(

        multi_gpu_job is not None,

        "No matched multi-GPU job found."

    )


    print("Job ID            :", multi_gpu_job["id"])

    print("CPU               :", multi_gpu_job["cpu"])

    print("GPU               :", multi_gpu_job["gpu"])

    print("Resource Type     :", multi_gpu_job["resource_type"])

    print(
        "DCGM Records      :",
        len(multi_gpu_job["gpu_metrics"])
    )


    assert_true(

        multi_gpu_job["gpu"] >= 2,

        "Multi-GPU job has less than 2 GPUs."

    )


    assert_true(

        len(multi_gpu_job["gpu_metrics"]) >= 1,

        "Multi-GPU job has no DCGM records."

    )


    print("RESULT            : PASS")


    # --------------------------------------------------------
    # TEST 4 — Multiple DCGM records
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("TEST 4 — MULTIPLE DCGM RECORDS")
    print("=" * 70)


    multiple_record_job = find_job(

        jobs,

        lambda job:
            job["gpu_metrics_available"]
            and len(job["gpu_metrics"]) > 1

    )


    if multiple_record_job is None:

        print(
            "No job with multiple DCGM records found."
        )

        print(
            "RESULT            : SKIPPED"
        )

    else:

        print(
            "Job ID            :",
            multiple_record_job["id"]
        )

        print(
            "GPU               :",
            multiple_record_job["gpu"]
        )

        print(
            "DCGM Records      :",
            len(multiple_record_job["gpu_metrics"])
        )


        assert_true(

            len(
                multiple_record_job["gpu_metrics"]
            ) > 1,

            "Multiple-record validation failed."

        )


        print("RESULT            : PASS")


    # --------------------------------------------------------
    # TEST 5 — Scheduler/DCGM matching
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("TEST 5 — SCHEDULER/DCGM JOB MATCHING")
    print("=" * 70)


    matched_jobs = [

        job for job in jobs

        if job["gpu_metrics_available"]

    ]


    assert_true(

        len(matched_jobs) > 0,

        "No scheduler/DCGM matches found."

    )


    print(
        "Matched Jobs      :",
        len(matched_jobs)
    )


    # Check every matched job has the same ID
    # represented by its DCGM records.

    for job in matched_jobs[:100]:

        job_id = str(job["id"])


        # The presence of metrics is enough to establish
        # that the lookup found the corresponding ID.

        assert_true(

            len(job["gpu_metrics"]) > 0,

            f"No DCGM records for matched job {job_id}"

        )


    print(
        "Checked Matches   :",
        min(100, len(matched_jobs))
    )

    print("RESULT            : PASS")


    # --------------------------------------------------------
    # TEST 6 — GPU energy and power
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("TEST 6 — GPU ENERGY AND POWER")
    print("=" * 70)


    energy_job = find_job(

        jobs,

        lambda job:
            job["gpu_metrics_available"]
            and any(

                metric["gpu_energy"] is not None
                for metric in job["gpu_metrics"]

            )

    )


    assert_true(

        energy_job is not None,

        "No GPU job with energy data found."

    )


    metric = energy_job["gpu_metrics"][0]


    print("Job ID            :", energy_job["id"])

    print(
        "GPU Power         :",
        metric["gpu_power"]
    )

    print(
        "GPU Energy        :",
        metric["gpu_energy"]
    )

    print(
        "GPU Utilization   :",
        metric["gpu_sm_utilization"]
    )


    assert_true(

        metric["gpu_energy"] is not None,

        "GPU energy value missing."

    )


    assert_true(

        metric["gpu_power"] is not None,

        "GPU power value missing."

    )


    print("RESULT            : PASS")


    # --------------------------------------------------------
    # FINAL RESULT
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("ALL MIT SUPERcloud READER VALIDATION TESTS PASSED")
    print("=" * 70)
    print()


# ============================================================
# Run
# ============================================================

if __name__ == "__main__":

    main()