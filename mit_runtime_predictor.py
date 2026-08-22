"""
============================================================
MIT Supercloud Adaptive Runtime Predictor
============================================================

Version 3 — Adaptive Similar Job Median Predictor

Prediction strategy:

Level 1:
    Exact CPU + GPU + Resource Type

Level 2:
    Same GPU + similar CPU + Resource Type

Level 3:
    Same Resource Type + similar CPU

Level 4:
    Same Resource Type

For each level:
    Historical jobs only
    -> select historical runtimes
    -> median runtime
    -> uncertainty
    -> confidence

Special MIT values:
    4294967295 and 4294967294 are treated as
    special/unlimited time-limit values and are
    not used as normal numeric limits.

The predictor does not use future jobs.
============================================================
"""

import statistics


class MITRuntimePredictor:

    # ========================================================
    # Initialization
    # ========================================================

    def __init__(self, jobs):

        self.jobs = sorted(
            jobs,
            key=lambda job: job.get("start_time", 0)
        )


    # ========================================================
    # Historical Jobs
    # ========================================================

    def get_historical_jobs(self, current_job):

        current_start = current_job.get(
            "start_time"
        )

        historical_jobs = []

        for job in self.jobs:

            if job["id"] == current_job["id"]:
                continue

            job_start = job.get(
                "start_time"
            )

            if current_start is None:

                historical_jobs.append(job)

            elif job_start is not None:

                if job_start < current_start:

                    historical_jobs.append(job)

        return historical_jobs


    # ========================================================
    # Valid Runtime
    # ========================================================

    def valid_runtime(self, job):

        runtime = job.get("runtime")

        if runtime is None:
            return False

        if runtime <= 0:
            return False

        return True


    # ========================================================
    # CPU Similarity
    # ========================================================

    def cpu_similar(
        self,
        current_cpu,
        historical_cpu
    ):

        if current_cpu == historical_cpu:

            return True

        if current_cpu <= 0:

            return False

        difference = abs(
            current_cpu - historical_cpu
        )

        tolerance = max(
            1,
            0.20 * current_cpu
        )

        return difference <= tolerance


    # ========================================================
    # Level 1 — Exact Match
    # ========================================================

    def exact_match_jobs(
        self,
        current_job,
        historical_jobs
    ):

        matches = []

        for job in historical_jobs:

            if not self.valid_runtime(job):
                continue

            if job["resource_type"] != current_job["resource_type"]:
                continue

            if job["cpu"] != current_job["cpu"]:
                continue

            if job["gpu"] != current_job["gpu"]:
                continue

            if job["partition"] != current_job["partition"]:
                continue

            matches.append(job)

        return matches


    # ========================================================
    # Level 2 — Same GPU + Similar CPU
    # ========================================================

    def relaxed_gpu_match(
        self,
        current_job,
        historical_jobs
    ):

        matches = []

        for job in historical_jobs:

            if not self.valid_runtime(job):
                continue

            if job["resource_type"] != current_job["resource_type"]:
                continue

            if job["gpu"] != current_job["gpu"]:
                continue

            if not self.cpu_similar(
                current_job["cpu"],
                job["cpu"]
            ):
                continue

            matches.append(job)

        return matches


    # ========================================================
    # Level 3 — Same Resource Type + Similar CPU
    # ========================================================

    def relaxed_cpu_match(
        self,
        current_job,
        historical_jobs
    ):

        matches = []

        for job in historical_jobs:

            if not self.valid_runtime(job):
                continue

            if job["resource_type"] != current_job["resource_type"]:
                continue

            if not self.cpu_similar(
                current_job["cpu"],
                job["cpu"]
            ):
                continue

            matches.append(job)

        return matches


    # ========================================================
    # Level 4 — Same Resource Type
    # ========================================================

    def resource_type_match(
        self,
        current_job,
        historical_jobs
    ):

        matches = []

        for job in historical_jobs:

            if not self.valid_runtime(job):
                continue

            if job["resource_type"] != current_job["resource_type"]:
                continue

            matches.append(job)

        return matches


    # ========================================================
    # Calculate Prediction Statistics
    # ========================================================

    def calculate_prediction(
        self,
        matched_jobs,
        prediction_level
    ):

        print()
        print("SELECTED HISTORICAL JOBS")
        print("-" * 60)

        for job in matched_jobs:
            print(
                "Job:",
                job["id"],
                "| CPU:",
                job["cpu"],
                "| GPU:",
                job["gpu"],
                "| Partition:",
                job["partition"],
                "| Runtime:",
                job["runtime"]
            )

        print("-" * 60)

        runtimes = [
            job["runtime"]
            for job in matched_jobs
        ]

        prediction = statistics.median(
            runtimes
        )

        if len(runtimes) >= 2:
            uncertainty = statistics.pstdev(
                runtimes
            )
        else:
            uncertainty = 0.0

        relative_uncertainty = (
            uncertainty /
            max(prediction, 1.0)
        )

        # ----------------------------------------------------
        # Runtime uncertainty
        # ----------------------------------------------------

        if len(runtimes) >= 2:

            uncertainty = statistics.pstdev(
                runtimes
            )

        else:

            uncertainty = 0.0


        # ----------------------------------------------------
        # Relative uncertainty
        # ----------------------------------------------------

        relative_uncertainty = (

            uncertainty /
            max(prediction, 1.0)

        )


        # ----------------------------------------------------
        # Confidence
        # ----------------------------------------------------

        uncertainty_factor = 1.0 / (

            1.0 +
            relative_uncertainty

        )


        sample_factor = min(

            1.0,
            len(runtimes) / 20.0

        )


        level_factor = {

            1: 1.00,
            2: 0.90,
            3: 0.75,
            4: 0.60

        }.get(
            prediction_level,
            0.50
        )


        confidence = (

            uncertainty_factor
            *
            sample_factor
            *
            level_factor

        )


        return {

            "predicted_runtime":
                prediction,

            "uncertainty":
                uncertainty,

            "relative_uncertainty":
                relative_uncertainty,

            "confidence":
                confidence,

            "similar_jobs":
                len(runtimes),

            "prediction_level":
                prediction_level

        }


    # ========================================================
    # Main Prediction
    # ========================================================

    def predict(self, current_job):

        historical_jobs = self.get_historical_jobs(
            current_job
        )


        # ----------------------------------------------------
        # LEVEL 1
        # Exact CPU + GPU + Resource Type
        # ----------------------------------------------------

        matches = self.exact_match_jobs(
            current_job,
            historical_jobs
        )


        if len(matches) >= 3:

            return self.calculate_prediction(
                matches,
                1
            )


        # ----------------------------------------------------
        # LEVEL 2
        # Same GPU + Similar CPU
        # ----------------------------------------------------

        matches = self.relaxed_gpu_match(
            current_job,
            historical_jobs
        )


        if len(matches) >= 3:

            return self.calculate_prediction(
                matches,
                2
            )


        # ----------------------------------------------------
        # LEVEL 3
        # Same Resource Type + Similar CPU
        # ----------------------------------------------------

        matches = self.relaxed_cpu_match(
            current_job,
            historical_jobs
        )


        if len(matches) >= 3:

            return self.calculate_prediction(
                matches,
                3
            )


        # ----------------------------------------------------
        # LEVEL 4
        # Same Resource Type
        # ----------------------------------------------------

        matches = self.resource_type_match(
            current_job,
            historical_jobs
        )


        if len(matches) >= 3:

            return self.calculate_prediction(
                matches,
                4
            )


        # ----------------------------------------------------
        # No prediction
        # ----------------------------------------------------

        return {

            "predicted_runtime":
                None,

            "uncertainty":
                None,

            "relative_uncertainty":
                None,

            "confidence":
                0.0,

            "similar_jobs":
                0,

            "prediction_level":
                None

        }