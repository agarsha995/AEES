# ==============================================================
# AEES Runtime Prediction Module
# --------------------------------------------------------------
# Thesis:
# Adaptive Error-aware and Energy-efficient Scheduling Framework
# (AEES) for Heterogeneous HPC Systems
#
# Dataset:
# HPC2N-2002-2.2-cln.swf
#
# Predictors:
# 1. Historical Average Predictor
# 2. Similar Job Average Predictor
# 3. Similar Job Median Predictor
# 4. Enhanced Similar Job Median Predictor (current baseline)
# 5. Confidence-Aware Predictor (UARP-inspired)
#
# Additional controlled experiment:
# 6. Improved Enhanced Similar Job Median Predictor
#
# Evaluation:
# 80% Historical / 20% Temporal Test
#
# IMPORTANT:
# - The original five predictors remain unchanged.
# - The original temporal evaluation remains unchanged.
# - The existing predictor-selection result is NOT changed.
# - The improved Enhanced predictor is evaluated separately.
# ==============================================================

import math
from bisect import bisect_left, bisect_right
from statistics import mean, median


# ==============================================================
# DATASET LOADER
# ==============================================================

def load_jobs(filename):
    """Read the HPC2N workload trace."""

    jobs = []

    with open(filename, "r") as file:
        for line in file:

            if line.startswith(";"):
                continue

            data = line.split()

            if len(data) < 18:
                continue

            job = {
                "id": int(data[0]),
                "submit_time": int(data[1]),
                "wait_time": int(data[2]),
                "runtime": int(float(data[3])),
                "allocated_cpu": int(data[4]),
                "cpu": int(data[7]),
                "requested_time": int(data[8]),
                "queue": int(data[14])
            }

            jobs.append(job)

    return jobs


# ==============================================================
# HISTORICAL AVERAGE PREDICTOR
# ==============================================================

class HistoricalAveragePredictor:

    def predict(self, new_job, history):

        if len(history) == 0:
            return new_job["requested_time"]

        runtimes = [job["runtime"] for job in history]
        return mean(runtimes)


# ==============================================================
# SIMILAR JOB AVERAGE PREDICTOR
# ==============================================================

class SimilarJobAveragePredictor:

    def predict(self, new_job, history):

        similar = []

        for job in history:
            if job["cpu"] == new_job["cpu"]:
                similar.append(job["runtime"])

        if len(similar) == 0:
            similar = [job["runtime"] for job in history]

        if len(similar) == 0:
            return new_job["requested_time"]

        return mean(similar)


# ==============================================================
# SIMILAR JOB MEDIAN PREDICTOR
# ==============================================================

class SimilarJobMedianPredictor:

    def predict(self, new_job, history):

        similar = []

        for job in history:
            if job["cpu"] == new_job["cpu"]:
                similar.append(job["runtime"])

        if len(similar) == 0:
            similar = [job["runtime"] for job in history]

        if len(similar) == 0:
            return new_job["requested_time"]

        return median(similar)


# ==============================================================
# ENHANCED SIMILAR JOB MEDIAN PREDICTOR - VERSION 2
# ==============================================================

class EnhancedSimilarJobMedianPredictor:

    """
    Enhanced Similar Job Median Predictor - Version 2.

    Similarity criteria:
        1. Same CPU requirement
        2. Requested runtime within ±20%

    Reliability mechanism:
        The runtime spread of the selected similar-job group
        is calculated.

        If the spread is <= 225000 seconds:
            use the Enhanced prediction.

        If the spread is > 225000 seconds:
            fall back to the Similar Job Median prediction
            using all historical jobs with the same CPU.

    The threshold was selected through a controlled
    temporal evaluation on the HPC2N workload.
    """

    TOLERANCE = 0.20

    # Final reliability threshold determined experimentally
    MAX_RUNTIME_SPREAD = 225000

    def _get_similar_jobs(self, new_job, history):

        requested = new_job["requested_time"]

        lower = requested * (1 - self.TOLERANCE)
        upper = requested * (1 + self.TOLERANCE)

        similar = []

        # ----------------------------------------------------------
        # Primary similarity:
        # Same CPU + requested runtime within ±20%
        # ----------------------------------------------------------

        for job in history:

            if (
                job["cpu"] == new_job["cpu"]
                and
                lower <= job["requested_time"] <= upper
            ):

                similar.append(job)

        # ----------------------------------------------------------
        # Fallback:
        # Same CPU
        # ----------------------------------------------------------

        if len(similar) == 0:

            for job in history:

                if job["cpu"] == new_job["cpu"]:

                    similar.append(job)

        # ----------------------------------------------------------
        # Final fallback:
        # All historical jobs
        # ----------------------------------------------------------

        if len(similar) == 0:

            similar = history

        return similar

    def _similar_job_median(self, new_job, history):

        same_cpu = []

        for job in history:

            if job["cpu"] == new_job["cpu"]:

                same_cpu.append(
                    job["runtime"]
                )

        # If no same-CPU jobs exist, use all history
        if len(same_cpu) == 0:

            same_cpu = [
                job["runtime"]
                for job in history
            ]

        return median(same_cpu)

    def predict(self, new_job, history):

        # ----------------------------------------------------------
        # No historical information
        # ----------------------------------------------------------

        if len(history) == 0:

            return new_job["requested_time"]

        # ----------------------------------------------------------
        # Identify enhanced similarity group
        # ----------------------------------------------------------

        similar = self._get_similar_jobs(
            new_job,
            history
        )

        runtimes = [
            job["runtime"]
            for job in similar
        ]

        # ----------------------------------------------------------
        # Calculate runtime spread
        # ----------------------------------------------------------

        if len(runtimes) <= 1:

            runtime_spread = 0

        else:

            runtime_spread = (
                max(runtimes)
                -
                min(runtimes)
            )

        # ----------------------------------------------------------
        # Reliability-aware decision
        # ----------------------------------------------------------

        if (
            runtime_spread
            <=
            self.MAX_RUNTIME_SPREAD
        ):

            # Reliable similarity group
            return median(runtimes)

        # ----------------------------------------------------------
        # High variability:
        # Fall back to Similar Job Median
        # ----------------------------------------------------------

        return self._similar_job_median(
            new_job,
            history
        )

    def predict_with_confidence(self, new_job, history):

        prediction = self.predict(
            new_job,
            history
        )

        # ----------------------------------------------------------
        # No history
        # ----------------------------------------------------------

        if len(history) == 0:

            return {
                "predicted_runtime": prediction,
                "uncertainty": 0,
                "confidence": 1.0
            }\

        # ----------------------------------------------------------
        # Obtain similarity group
        # ----------------------------------------------------------

        similar = self._get_similar_jobs(
            new_job,
            history
        )

        runtimes = [
            job["runtime"]
            for job in similar
        ]

        # ----------------------------------------------------------
        # Runtime uncertainty
        # ----------------------------------------------------------

        if len(runtimes) <= 1:

            uncertainty = 0

        else:

            uncertainty = (
                max(runtimes)
                -
                min(runtimes)
            ) / 2

        # ----------------------------------------------------------
        # Confidence calculation
        # ----------------------------------------------------------

        confidence = (
            1 /
            (
                1 +
                (uncertainty / 1000)
            )
        )

        confidence = max(
            0.0,
            min(confidence, 1.0)
        )

        return {
            "predicted_runtime": prediction,
            "uncertainty": uncertainty,
            "confidence": confidence
        }


# ==============================================================
# CONFIDENCE-AWARE PREDICTOR
# ==============================================================

class ConfidenceAwarePredictor:
    """
    Lightweight UARP-inspired predictor.

    Runtime prediction remains based on the current Enhanced
    Similar Job Median Predictor. Uncertainty is estimated from
    the spread of the Level-1 matching group.

    This class is intentionally unchanged for the controlled
    Enhanced-predictor improvement experiment.
    """

    def __init__(self):
        self.base_predictor = EnhancedSimilarJobMedianPredictor()

    def predict(self, new_job, history):

        prediction = self.base_predictor.predict(new_job, history)

        similar = []

        requested = new_job["requested_time"]
        lower = requested * 0.8
        upper = requested * 1.2

        for job in history:
            if (
                job["cpu"] == new_job["cpu"]
                and lower <= job["requested_time"] <= upper
            ):
                similar.append(job["runtime"])

        if len(similar) <= 1:
            uncertainty = 0
        else:
            uncertainty = (max(similar) - min(similar)) / 2

        return prediction, uncertainty


# # ==============================================================
# # IMPROVED ENHANCED SIMILAR JOB MEDIAN PREDICTOR
# # ==============================================================

# class ImprovedEnhancedSimilarJobMedianPredictor:
#     """
#     Controlled improvement of the Enhanced Similar Job Median
#     Predictor.

#     Improvement:
#     Instead of using a fixed +/-20% requested-runtime window,
#     historical jobs with the same CPU requirement are ranked by
#     requested-runtime distance from the new job.

#     The median actual runtime of the closest K historical jobs
#     is used as the prediction.

#     This is a separate experiment and does not modify the current
#     Enhanced predictor or the existing predictor-selection logic.
#     """

#     NEIGHBOR_COUNT = 21

#     def predict(self, new_job, history):

#         if len(history) == 0:
#             return new_job["requested_time"]

#         cpu = new_job["cpu"]
#         requested = new_job["requested_time"]

#         candidates = []

#         # ----------------------------------------------------------
#         # Same CPU candidates
#         # ----------------------------------------------------------

#         for job in history:
#             if job["cpu"] == cpu:

#                 distance = abs(
#                     job["requested_time"] - requested
#                 )

#                 candidates.append(
#                     (distance, job["runtime"])
#                 )

#         # ----------------------------------------------------------
#         # Fallback: all historical jobs
#         # ----------------------------------------------------------

#         if len(candidates) == 0:

#             for job in history:

#                 distance = abs(
#                     job["requested_time"] - requested
#                 )

#                 candidates.append(
#                     (distance, job["runtime"])
#                 )

#         # ----------------------------------------------------------
#         # Sort by requested-runtime similarity
#         # ----------------------------------------------------------

#         candidates.sort(key=lambda item: item[0])

#         # ----------------------------------------------------------
#         # Select nearest K jobs
#         # ----------------------------------------------------------

#         nearest = candidates[:self.NEIGHBOR_COUNT]

#         runtimes = [
#             item[1]
#             for item in nearest
#         ]

#         return median(runtimes)


# ==============================================================
# EFFICIENT HISTORY INDEX
# ==============================================================

class HistoryIndex:
    """
    Efficient lookup structures for the historical HPC2N jobs.
    """

    def __init__(self, history):

        self.history = history

        self.all_runtimes = [
            job["runtime"]
            for job in history
        ]

        self.runtime_by_cpu = {}
        self.requested_index_by_cpu = {}

        for job in history:

            cpu = job["cpu"]
            runtime = job["runtime"]
            requested = job["requested_time"]

            if cpu not in self.runtime_by_cpu:
                self.runtime_by_cpu[cpu] = []

            self.runtime_by_cpu[cpu].append(runtime)

            if cpu not in self.requested_index_by_cpu:
                self.requested_index_by_cpu[cpu] = []

            self.requested_index_by_cpu[cpu].append(
                (requested, runtime)
            )

        for cpu in self.requested_index_by_cpu:
            self.requested_index_by_cpu[cpu].sort(
                key=lambda x: x[0]
            )

    def same_cpu_runtimes(self, cpu):
        return self.runtime_by_cpu.get(cpu, [])

    def enhanced_matches(
        self,
        cpu,
        requested_time,
        tolerance=0.20
    ):
        """
        Return Level-1 matches for the current Enhanced predictor.
        """

        if cpu not in self.requested_index_by_cpu:
            return []

        lower = requested_time * (1 - tolerance)
        upper = requested_time * (1 + tolerance)

        records = self.requested_index_by_cpu[cpu]

        requested_values = [
            record[0]
            for record in records
        ]

        left = bisect_left(
            requested_values,
            lower
        )

        right = bisect_right(
            requested_values,
            upper
        )

        return [
            records[i][1]
            for i in range(left, right)
        ]


# ==============================================================
# EFFICIENT PREDICTOR RUNNER
# ==============================================================

class EfficientPredictorRunner:
    """
    Efficient implementation of the original five-predictor
    evaluation.

    The original predictor logic is preserved.
    """

    def __init__(self, history):

        self.history = history
        self.index = HistoryIndex(history)

        # Historical average
        self.historical_average_value = mean(
            self.index.all_runtimes
        ) if self.index.all_runtimes else 0

        # CPU-based statistics
        self.similar_average_by_cpu = {}
        self.similar_median_by_cpu = {}

        for cpu, runtimes in self.index.runtime_by_cpu.items():

            self.similar_average_by_cpu[cpu] = mean(runtimes)
            self.similar_median_by_cpu[cpu] = median(runtimes)

        # Caches
        self.enhanced_cache = {}
        self.confidence_cache = {}

    # ----------------------------------------------------------
    # Historical Average
    # ----------------------------------------------------------

    def historical_average(self):
        return self.historical_average_value

    # ----------------------------------------------------------
    # Similar Job Average
    # ----------------------------------------------------------

    def similar_average(self, cpu):

        if cpu in self.similar_average_by_cpu:
            return self.similar_average_by_cpu[cpu]

        return self.historical_average_value

    # ----------------------------------------------------------
    # Similar Job Median
    # ----------------------------------------------------------

    def similar_median(self, cpu):

        if cpu in self.similar_median_by_cpu:
            return self.similar_median_by_cpu[cpu]

        if self.index.all_runtimes:
            return median(self.index.all_runtimes)

        return 0

    # ----------------------------------------------------------
    # Current Enhanced Prediction
    # ----------------------------------------------------------

        # ----------------------------------------------------------
    # Current Enhanced Prediction
    # ----------------------------------------------------------

        # ----------------------------------------------------------
    # Enhanced Prediction - Version 2
    # ----------------------------------------------------------

    def enhanced_prediction(self, cpu, requested_time):

        cache_key = (
            cpu,
            requested_time
        )

        if cache_key in self.enhanced_cache:
            return self.enhanced_cache[cache_key]

        # ------------------------------------------------------
        # Level 1:
        # Same CPU + requested runtime within +/-20%
        # ------------------------------------------------------

        similar = self.index.enhanced_matches(
            cpu,
            requested_time,
            EnhancedSimilarJobMedianPredictor.TOLERANCE
        )

        # ------------------------------------------------------
        # Fallback:
        # Same CPU
        # ------------------------------------------------------

        if len(similar) == 0:

            similar = self.index.same_cpu_runtimes(cpu)

        # ------------------------------------------------------
        # Final fallback:
        # Entire history
        # ------------------------------------------------------

        if len(similar) == 0:

            similar = self.index.all_runtimes

        # ------------------------------------------------------
        # Calculate runtime spread
        # ------------------------------------------------------

        if len(similar) <= 1:

            runtime_spread = 0

        else:

            runtime_spread = (
                max(similar)
                -
                min(similar)
            )

        # ------------------------------------------------------
        # Reliability-aware decision
        # ------------------------------------------------------

        if (
            runtime_spread
            <=
            EnhancedSimilarJobMedianPredictor.MAX_RUNTIME_SPREAD
        ):

            prediction = median(similar)

        else:

            # High variability:
            # fall back to Similar Job Median
            prediction = self.similar_median(cpu)

        self.enhanced_cache[cache_key] = prediction

        return prediction

    # ----------------------------------------------------------
    # Confidence-Aware Prediction
    # ----------------------------------------------------------

    def confidence_prediction(self, cpu, requested_time):

        cache_key = (
            cpu,
            requested_time
        )

        if cache_key in self.confidence_cache:
            return self.confidence_cache[cache_key]

        # Same Level-1 group used by current Enhanced predictor
        similar = self.index.enhanced_matches(
            cpu,
            requested_time,
            EnhancedSimilarJobMedianPredictor.TOLERANCE
        )

        # Runtime prediction remains the current Enhanced predictor
        prediction = self.enhanced_prediction(
            cpu,
            requested_time
        )

        if len(similar) <= 1:
            uncertainty = 0
        else:
            uncertainty = (
                max(similar) - min(similar)
            ) / 2

        result = (
            prediction,
            uncertainty
        )

        self.confidence_cache[cache_key] = result

        return result


# ==============================================================
# PREDICTION EVALUATION
# ==============================================================

class PredictionEvaluator:

    def mae(self, actual, predicted):

        errors = [
            abs(a - p)
            for a, p in zip(actual, predicted)
        ]

        return mean(errors)

    def rmse(self, actual, predicted):

        squared_errors = [
            (a - p) ** 2
            for a, p in zip(actual, predicted)
        ]

        return math.sqrt(mean(squared_errors))

    def mape(self, actual, predicted):

        percentage_errors = []

        for a, p in zip(actual, predicted):

            if a == 0:
                continue

            percentage_errors.append(
                abs((a - p) / a) * 100
            )

        if len(percentage_errors) == 0:
            return 0

        return mean(percentage_errors)

    def medae(self, actual, predicted):

        errors = [
            abs(a - p)
            for a, p in zip(actual, predicted)
        ]

        return median(errors)


# ==============================================================
# MAIN EXPERIMENT
# ==============================================================

print()
print("HPC2N DATASET LOADED")
print("=" * 70)

jobs = load_jobs(
    "HPC2N-2002-2.2-cln.swf"
)

print("Total Jobs Loaded :", len(jobs))

# Dataset statistics
runtimes = [
    job["runtime"]
    for job in jobs
]

print(
    "Minimum Runtime   :",
    min(runtimes)
)

print(
    "Maximum Runtime   :",
    max(runtimes)
)

print(
    "Average Runtime   : {:.2f}".format(
        mean(runtimes)
    )
)


# ==============================================================
# TEMPORAL TRAIN / TEST SPLIT
# ==============================================================

print()
print("=" * 70)
print("TEMPORAL TRAIN / TEST SPLIT")
print("=" * 70)

jobs.sort(
    key=lambda job: job["submit_time"]
)

split_index = int(
    len(jobs) * 0.80
)

history = jobs[:split_index]
test_jobs = jobs[split_index:]

print(
    "Historical Jobs   :",
    len(history)
)

print(
    "Testing Jobs      :",
    len(test_jobs)
)

print("Training Ratio    : 80%")
print("Testing Ratio     : 20%")

print()
print(
    "Historical End Submit Time :",
    history[-1]["submit_time"]
)

print(
    "Test Start Submit Time     :",
    test_jobs[0]["submit_time"]
)


# ==============================================================
# BUILD HISTORY INDEX
# ==============================================================

print()
print("=" * 70)
print("BUILDING HISTORY INDEX")
print("=" * 70)

runner = EfficientPredictorRunner(history)

# improved_enhanced_predictor = (
#     ImprovedEnhancedSimilarJobMedianPredictor()
# )

print("History index created successfully.")


# ==============================================================
# INITIALIZE STORAGE
# ==============================================================

actual_runtime = []
historical_prediction = []
similar_average_prediction = []
similar_median_prediction = []
enhanced_prediction = []
confidence_prediction = []
uncertainty_values = []


# ==============================================================
# EVALUATE ALL TEST JOBS
# ==============================================================

print()
print("=" * 70)
print("RUNNING FIVE-PREDICTOR EVALUATION")
print("WITH RELIABILITY-AWARE ENHANCED PREDICTOR")
print("=" * 70)

total_test_jobs = len(test_jobs)

for index, job in enumerate(test_jobs, start=1):

    cpu = job["cpu"]
    requested_time = job["requested_time"]
    actual = job["runtime"]

    actual_runtime.append(actual)

    # ----------------------------------------------------------
    # Historical Average
    # ----------------------------------------------------------

    historical_pred = runner.historical_average()
    historical_prediction.append(historical_pred)

    # ----------------------------------------------------------
    # Similar Job Average
    # ----------------------------------------------------------

    similar_average_pred = runner.similar_average(cpu)
    similar_average_prediction.append(similar_average_pred)

    # ----------------------------------------------------------
    # Similar Job Median
    # ----------------------------------------------------------

    similar_median_pred = runner.similar_median(cpu)
    similar_median_prediction.append(similar_median_pred)

    # ----------------------------------------------------------
    # Current Enhanced Similar Job Median
    # ----------------------------------------------------------

    enhanced_pred = runner.enhanced_prediction(
        cpu,
        requested_time
    )

    enhanced_prediction.append(enhanced_pred)

    # ----------------------------------------------------------
    # Improved Enhanced Similar Job Median
    # ----------------------------------------------------------

    # improved_pred = improved_enhanced_predictor.predict(
    #     job,
    #     history
    # )

    # improved_enhanced_prediction.append(improved_pred)

    # ----------------------------------------------------------
    # Confidence-Aware
    # ----------------------------------------------------------

        # ----------------------------------------------------------
    # Confidence-Aware
    # ----------------------------------------------------------

    confidence_pred, uncertainty = (
        runner.confidence_prediction(
            cpu,
            requested_time
        )
    )

    confidence_prediction.append(confidence_pred)
    uncertainty_values.append(uncertainty)

    # ----------------------------------------------------------
    # Progress
    # ----------------------------------------------------------

    if (
        index % 5000 == 0
        or index == total_test_jobs
    ):

        percentage = (
            index / total_test_jobs
        ) * 100

        print(
            f"Processed {index:,} / "
            f"{total_test_jobs:,} "
            f"({percentage:.1f}%)"
        )


# ==============================================================
# EVALUATION
# ==============================================================

evaluator = PredictionEvaluator()

# Historical Average
historical_mae = evaluator.mae(
    actual_runtime,
    historical_prediction
)

historical_rmse = evaluator.rmse(
    actual_runtime,
    historical_prediction
)

historical_mape = evaluator.mape(
    actual_runtime,
    historical_prediction
)

historical_medae = evaluator.medae(
    actual_runtime,
    historical_prediction
)

# Similar Job Average
similar_average_mae = evaluator.mae(
    actual_runtime,
    similar_average_prediction
)

similar_average_rmse = evaluator.rmse(
    actual_runtime,
    similar_average_prediction
)

similar_average_mape = evaluator.mape(
    actual_runtime,
    similar_average_prediction
)

similar_average_medae = evaluator.medae(
    actual_runtime,
    similar_average_prediction
)

# Similar Job Median
similar_median_mae = evaluator.mae(
    actual_runtime,
    similar_median_prediction
)

similar_median_rmse = evaluator.rmse(
    actual_runtime,
    similar_median_prediction
)

similar_median_mape = evaluator.mape(
    actual_runtime,
    similar_median_prediction
)

similar_median_medae = evaluator.medae(
    actual_runtime,
    similar_median_prediction
)

# Current Enhanced
enhanced_mae = evaluator.mae(
    actual_runtime,
    enhanced_prediction
)

enhanced_rmse = evaluator.rmse(
    actual_runtime,
    enhanced_prediction
)

enhanced_mape = evaluator.mape(
    actual_runtime,
    enhanced_prediction
)

enhanced_medae = evaluator.medae(
    actual_runtime,
    enhanced_prediction
)

# # Improved Enhanced
# improved_enhanced_mae = evaluator.mae(
#     actual_runtime,
#     improved_enhanced_prediction
# )

# improved_enhanced_rmse = evaluator.rmse(
#     actual_runtime,
#     improved_enhanced_prediction
# )

# improved_enhanced_mape = evaluator.mape(
#     actual_runtime,
#     improved_enhanced_prediction
# )

# improved_enhanced_medae = evaluator.medae(
#     actual_runtime,
#     improved_enhanced_prediction
# )

# Confidence-Aware
confidence_mae = evaluator.mae(
    actual_runtime,
    confidence_prediction
)

confidence_rmse = evaluator.rmse(
    actual_runtime,
    confidence_prediction
)

confidence_mape = evaluator.mape(
    actual_runtime,
    confidence_prediction
)

confidence_medae = evaluator.medae(
    actual_runtime,
    confidence_prediction
)

average_uncertainty = mean(
    uncertainty_values
)


# ==============================================================
# RESULTS
# ==============================================================

print()
print("=" * 90)
print("FULL HPC2N RUNTIME PREDICTION RESULTS")
print("=" * 90)

print()
print(f"Total HPC2N Jobs : {len(jobs):,}")
print(f"Historical Jobs  : {len(history):,}")
print(f"Testing Jobs     : {len(test_jobs):,}")

print()
print(
    f"{'Predictor':<42}"
    f"{'MAE':>15}"
    f"{'RMSE':>15}"
    f"{'MAPE':>15}"
    f"{'MedAE':>15}"
)

print("-" * 102)

print(
    f"{'Historical Average':<42}"
    f"{historical_mae:>15.2f}"
    f"{historical_rmse:>15.2f}"
    f"{historical_mape:>14.2f}%"
    f"{historical_medae:>15.2f}"
)

print(
    f"{'Similar Job Average':<42}"
    f"{similar_average_mae:>15.2f}"
    f"{similar_average_rmse:>15.2f}"
    f"{similar_average_mape:>14.2f}%"
    f"{similar_average_medae:>15.2f}"
)

print(
    f"{'Similar Job Median':<42}"
    f"{similar_median_mae:>15.2f}"
    f"{similar_median_rmse:>15.2f}"
    f"{similar_median_mape:>14.2f}%"
    f"{similar_median_medae:>15.2f}"
)

print(
    f"{'Enhanced Similar Job Median':<42}"
    f"{enhanced_mae:>15.2f}"
    f"{enhanced_rmse:>15.2f}"
    f"{enhanced_mape:>14.2f}%"
    f"{enhanced_medae:>15.2f}"
)

# print(
#     f"{'Improved Enhanced Median':<42}"
#     f"{improved_enhanced_mae:>15.2f}"
#     f"{improved_enhanced_rmse:>15.2f}"
#     f"{improved_enhanced_mape:>14.2f}%"
#     f"{improved_enhanced_medae:>15.2f}"
# )

print(
    f"{'Confidence-Aware':<42}"
    f"{confidence_mae:>15.2f}"
    f"{confidence_rmse:>15.2f}"
    f"{confidence_mape:>14.2f}%"
    f"{confidence_medae:>15.2f}"
)


# # ==============================================================
# # IMPROVEMENT COMPARISON
# # ==============================================================

# improvement_mae = (
#     enhanced_mae - improved_enhanced_mae
# )

# if enhanced_mae != 0:
#     improvement_percentage = (
#         improvement_mae / enhanced_mae
#     ) * 100
# else:
#     improvement_percentage = 0

# print()
# print("=" * 90)
# print("ENHANCED PREDICTOR IMPROVEMENT COMPARISON")
# print("=" * 90)

# print()
# print(
#     f"Current Enhanced MAE   : "
#     f"{enhanced_mae:.2f} seconds"
# )

# print(
#     f"Improved Enhanced MAE  : "
#     f"{improved_enhanced_mae:.2f} seconds"
# )

# print(
#     f"MAE Change             : "
#     f"{improvement_mae:.2f} seconds"
# )

# print(
#     f"MAE Improvement       : "
#     f"{improvement_percentage:.2f}%"
# )

# if improved_enhanced_mae < enhanced_mae:
#     print()
#     print("Result: IMPROVED Enhanced predictor reduced MAE.")
# else:
#     print()
#     print("Result: Improved Enhanced predictor did NOT reduce MAE.")


# ==============================================================
# UNCERTAINTY
# ==============================================================

print()
print("-" * 90)
print(
    f"Average Prediction Uncertainty : "
    f"{average_uncertainty:.2f} seconds"
)


# ==============================================================
# CONFIDENCE ANALYSIS
# ==============================================================

high = 0
medium = 0
low = 0

for value in uncertainty_values:

    if value <= 1000:
        high += 1

    elif value <= 5000:
        medium += 1

    else:
        low += 1

print()
print("=" * 90)
print("CONFIDENCE ANALYSIS")
print("=" * 90)

print(
    f"High Confidence Jobs   : {high:,}"
)

print(
    f"Medium Confidence Jobs : {medium:,}"
)

print(
    f"Low Confidence Jobs    : {low:,}"
)

if average_uncertainty <= 1000:
    confidence_level = "HIGH"
elif average_uncertainty <= 5000:
    confidence_level = "MEDIUM"
else:
    confidence_level = "LOW"

print()
print(
    f"Overall Confidence Level : {confidence_level}"
)


# ==============================================================
# ORIGINAL FIVE-PREDICTOR SELECTION
# ==============================================================
# IMPORTANT:
# The improved Enhanced predictor is NOT included here.
# Therefore the original predictor-selection result remains
# unchanged and can still be compared against the improvement.
# ==============================================================

predictors = {
    "Historical Average Predictor": historical_mae,
    "Similar Job Average Predictor": similar_average_mae,
    "Similar Job Median Predictor": similar_median_mae,
    "Enhanced Similar Job Median Predictor": enhanced_mae,
    "Confidence-Aware Predictor": confidence_mae
}

best_predictor = min(
    predictors,
    key=predictors.get
)

print()
print("=" * 90)
print("BEST RUNTIME PREDICTOR - ORIGINAL FIVE")
print("=" * 90)

print(
    f"Selected Predictor : {best_predictor}"
)

print(
    f"Best MAE           : "
    f"{predictors[best_predictor]:.2f} seconds"
)


# ==============================================================
# FINAL SUMMARY
# ==============================================================

print()
print("=" * 90)
print("FINAL SUMMARY")
print("=" * 90)

print(
    f"Dataset                  : "
    f"HPC2N-2002-2.2-cln.swf"
)

print(
    f"Total Jobs               : "
    f"{len(jobs):,}"
)

print(
    f"Historical Jobs          : "
    f"{len(history):,}"
)

print(
    f"Testing Jobs             : "
    f"{len(test_jobs):,}"
)

print()
print(
    f"Historical Average MAE   : {historical_mae:.2f}"
)
print(
    f"Similar Average MAE      : {similar_average_mae:.2f}"
)
print(
    f"Similar Median MAE       : {similar_median_mae:.2f}"
)
print(
    f"Current Enhanced MAE     : {enhanced_mae:.2f}"
)
# print(
#     f"Improved Enhanced MAE    : {improved_enhanced_mae:.2f}"
# )
print(
    f"Confidence-Aware MAE     : {confidence_mae:.2f}"
)

print()
print(
    f"Average Uncertainty      : "
    f"{average_uncertainty:.2f}"
)

print()
print("Runtime Predictor Selected for AEES")
print(f"--> {best_predictor}")

print()
print("=" * 90)
print("EXPERIMENT COMPLETED")
print("=" * 90)
