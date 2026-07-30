
# # Runtime Predictor for AEES Scheduler
# #
# # This program implements five lightweight runtime prediction methods:
# #
# # 1. Historical Average Runtime Prediction
# # 2. Similar Job Average Runtime Prediction
# # 3. Confidence-Aware Runtime Prediction (UARP-Inspired)
# # 4. Similar Job Median Runtime Prediction
# # 5. Similar Job Median+ Runtime Prediction or enhanced median predictor
# # Dataset:
# # HPC2N-2002-2.2-cln.swf


# import random
# from statistics import mean
# from statistics import median


# # Function: Load jobs from HPC2N dataset


# def load_jobs(filename):

#     jobs = []

#     with open(filename, "r") as file:

#         for line in file:

#             # Ignore header/comment lines
#             if line.startswith(";"):
#                 continue

#             data = line.split()

#             job = {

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

#             jobs.append(job)

#     return jobs



# # Historical Average Runtime Predictor


# class HistoricalAveragePredictor:

#     def predict(self, history):

#         runtimes = []

#         for job in history:
#             runtimes.append(job["runtime"])

#         return mean(runtimes)



# # Similar Job Average Runtime Predictor
# #
# # Similarity Rule:
# # Same CPU Requirement


# class SimilarJobAveragePredictor:

#     def predict(self, new_job, history):

#         similar_runtimes = []

#         # Find jobs with the same CPU requirement
#         for job in history:

#             if job["cpu"] == new_job["cpu"]:
#                 similar_runtimes.append(job["runtime"])

#         # If similar jobs exist
#         if len(similar_runtimes) > 0:
#             return mean(similar_runtimes)

#         # Otherwise use Historical Average
#         else:

#             runtimes = []

#             for job in history:
#                 runtimes.append(job["runtime"])

#             return mean(runtimes)


# # Similar Job Median Runtime Predictor
# #
# # Similarity Rule:
# # Same CPU Requirement


# class SimilarJobMedianPredictor:

#     def predict(self, new_job, history):

#         similar_runtimes = []

#         # Find jobs having the same CPU requirement
#         for job in history:

#             if job["cpu"] == new_job["cpu"]:

#                 similar_runtimes.append(job["runtime"])

#         # If similar jobs exist
#         if len(similar_runtimes) > 0:

#             return median(similar_runtimes)

#         # Otherwise use Historical Median
#         else:

#             runtimes = []

#             for job in history:

#                 runtimes.append(job["runtime"])

#             return median(runtimes)

# #
# # Confidence-Aware Runtime Predictor (UARP-Inspired)
# #
# # Similarity Rule:
# # Same CPU Requirement
# #
# # Runtime Prediction:
# # Median Runtime
# #
# # Uncertainty Estimation:
# # Median Absolute Deviation (MAD)
# #
# # Confidence Levels:
# # High
# # Medium
# # Low


# from statistics import median


# class ConfidenceAwarePredictor:

#     def predict(self, new_job, history):

        
#         # Find similar jobs
       
#         similar_runtimes = []

#         for job in history:

#             if job["cpu"] == new_job["cpu"]:

#                 similar_runtimes.append(job["runtime"])

      
#         # Fallback if no similar jobs exist
       
#         if len(similar_runtimes) == 0:

#             similar_runtimes = [
#                 job["runtime"] for job in history
#             ]

        
#         # Runtime Prediction (Median)
       
#         predicted_runtime = median(similar_runtimes)

       
#         # Estimate Prediction Uncertainty
#         # Using Median Absolute Deviation (MAD)
      
#         deviations = []

#         for runtime in similar_runtimes:

#             deviations.append(
#                 abs(runtime - predicted_runtime)
#             )

#         uncertainty = median(deviations)

       
#         # Confidence Score
        
#         if uncertainty <= 100:

#             confidence = "High"

#         elif uncertainty <= 1000:

#             confidence = "Medium"

#         else:

#             confidence = "Low"

        
#         # Return Results
        
#         return (
#             predicted_runtime,
#             uncertainty,
#             confidence
#         )

# # ----------------------------------------------------------
# # Similar Job Median+ Predictor
# #
# # Similarity Rule:
# #   1. Same CPU Requirement
# #   2. Requested Runtime within ±20%
# #
# # Prediction Method:
# #   Median Runtime
# #
# # Author:
# #   AEES Framework
# # ----------------------------------------------------------

# from statistics import median


# class SimilarJobMedianPlusPredictor:

#     def predict(self, new_job, history):

#         similar_runtimes = []

#         # Requested time of current job
#         requested = new_job["requested_time"]

#         lower = requested * 0.8
#         upper = requested * 1.2

#         # Find similar jobs
#         for job in history:

#             if (
#                 job["cpu"] == new_job["cpu"]
#                 and
#                 lower <= job["requested_time"] <= upper
#             ):

#                 similar_runtimes.append(job["runtime"])

#         # Fallback
#         if len(similar_runtimes) == 0:

#             for job in history:

#                 if job["cpu"] == new_job["cpu"]:

#                     similar_runtimes.append(job["runtime"])

#         # Final fallback
#         if len(similar_runtimes) == 0:

#             similar_runtimes = [
#                 job["runtime"]
#                 for job in history
#             ]

#         return median(similar_runtimes)
    
# # Main Program


# if __name__ == "__main__":

#     # Load HPC2N dataset
#     jobs = load_jobs("HPC2N-2002-2.2-cln.swf")

#     # print(jobs[0])

#     # Create predictor object
#     confidence_predictor = ConfidenceAwarePredictor()

#     # print("=" * 60)
#     print("HPC2N DATASET LOADED")
#     print("=" * 60)

#     print(f"Total Jobs Loaded : {len(jobs)}")

    
# # Runtime Statistics


#     runtimes = [job["runtime"] for job in jobs]

#     print(f"Minimum Runtime : {min(runtimes)}")
#     print(f"Maximum Runtime : {max(runtimes)}")
#     print(f"Average Runtime : {round(mean(runtimes), 2)}")

#     # Shuffle jobs randomly
#     random.shuffle(jobs)

#     # Select first 100 jobs for testing
#     test_jobs = jobs[:1000]

#     # Remaining jobs become historical data
#     history = jobs[1000:]

#     print(f"Testing Jobs      : {len(test_jobs)}")
#     print(f"Historical Jobs   : {len(history)}")

#     print()

#     # Create predictor objects
#     historical = HistoricalAveragePredictor()
#     similar = SimilarJobAveragePredictor()
#     median_predictor = SimilarJobMedianPredictor()
#     median_plus = SimilarJobMedianPlusPredictor()

#     # print("=" * 75)
#     print("SAMPLE RUNTIME PREDICTIONS")
#     print("=" * 50)

#     print(
#         f"{'Job ID':<12}"
#         f"{'CPU':<8}"
#         f"{'Actual':<12}"
#         f"{'Historical':<18}"
#         f"{'Similar':<18}"
#     )

#     print("-" * 75)

#     # Display first 10 predictions
#     for job in test_jobs[:10]:

#         historical_prediction = historical.predict(history)

#         similar_prediction = similar.predict(job, history)

#         print(
#             f"{job['id']:<12}"
#             f"{job['cpu']:<8}"
#             f"{job['runtime']:<12}"
#             f"{historical_prediction:<18.2f}"
#             f"{similar_prediction:<18.2f}"
#         )

#     # print("-" * 75)
#     print("Part 1 Completed Successfully.")

   
# # Prediction Evaluator


# import math


# class PredictionEvaluator:

#     # Mean Absolute Error (MAE)
#     def mae(self, actual, predicted):

#         error = 0

#         for a, p in zip(actual, predicted):
#             error += abs(a - p)

#         return error / len(actual)

#     # Root Mean Square Error (RMSE)
#     def rmse(self, actual, predicted):

#         error = 0

#         for a, p in zip(actual, predicted):
#             error += (a - p) ** 2

#         return math.sqrt(error / len(actual))

#     # Mean Absolute Percentage Error (MAPE)
#     def mape(self, actual, predicted):

#         percentage_error = 0
#         count = 0

#         for a, p in zip(actual, predicted):

#             if a != 0:

#                 percentage_error += abs((a - p) / a)

#                 count += 1

#         return (percentage_error / count) * 100



# # Evaluate Runtime Prediction


# actual_runtime = []

# # Runtime Distribution Counters
# less_10 = 0
# less_30 = 0
# less_60 = 0

# historical_prediction = []

# similar_prediction = []

# median_prediction = []

# confidence_prediction = []

# uncertainty_values = []

# confidence_levels = []

# median_plus_prediction = []


# # print()
# # print("=" * 95)
# print("PREDICTION COMPARISON")
# print("=" * 95)

# # print(
# #     f"{'Job ID':<10}"
# #     f"{'CPU':<8}"
# #     f"{'Actual':<12}"
# #     f"{'Historical':<15}"
# #     f"{'Similar':<15}"
# #     f"{'Hist Error':<15}"
# #     f"{'Sim Error':<15}"
# # )

# print(
#     f"{'Job ID':<10}"
#     f"{'CPU':<8}"
#     f"{'Actual':<12}"
#     f"{'Historical':<15}"
#     f"{'Similar':<15}"
#     f"{'Median':<15}"
#     f"{'Hist Error':<15}"
#     f"{'Sim Error':<15}"
#     f"{'Median Error':<15}"
#     f"{'Median+ Error':<15}"
# )
# print("-" * 95)


# # for job in test_jobs:

#     # actual = job["runtime"]

#     # historical_pred = historical.predict(history)

#     # similar_pred = similar.predict(job, history)

#     # actual_runtime.append(actual)

#     # historical_prediction.append(historical_pred)

#     # similar_prediction.append(similar_pred)

#     # hist_error = abs(actual - historical_pred)

#     # sim_error = abs(actual - similar_pred)

#     # print(
#     #     f"{job['id']:<10}"
#     #     f"{job['cpu']:<8}"
#     #     f"{actual:<12}"
#     #     f"{historical_pred:<15.2f}"
#     #     f"{similar_pred:<15.2f}"
#     #     f"{hist_error:<15.2f}"
#     #     f"{sim_error:<15.2f}"
#     # )
# for job in test_jobs:

#     actual = job["runtime"]

#     # Count very short jobs
# if actual < 10:
#     less_10 += 1

# if actual < 30:
#     less_30 += 1

# if actual < 60:
#     less_60 += 1

#     print("Actual jobs:", len(actual_runtime))
#     print("Historical predictions:", len(historical_prediction))
#     print("Similar predictions:", len(similar_prediction))
#     print("Median predictions:", len(median_prediction))
#     print("Median+ predictions:", len(median_plus_prediction))

#     historical_pred = historical.predict(history)

#     similar_pred = similar.predict(job, history)

#     median_pred = median_predictor.predict(job, history)

#     actual_runtime.append(actual)

#     historical_prediction.append(historical_pred)

#     similar_prediction.append(similar_pred)

#     median_prediction.append(median_pred)

#     hist_error = abs(actual - historical_pred)

#     sim_error = abs(actual - similar_pred)

#     median_error = abs(actual - median_pred)

#     confidence_pred, uncertainty, confidence = \
#     confidence_predictor.predict(job, history)

#     confidence_prediction.append(confidence_pred)

#     uncertainty_values.append(uncertainty)

#     confidence_levels.append(confidence)

#     confidence_error = abs(actual - confidence_pred)

#     median_plus_pred = median_plus.predict(job, history)

#     median_plus_prediction.append(median_plus_pred)

#     print(
#         f"{job['id']:<10}"
#         f"{job['cpu']:<8}"
#         f"{actual:<12}"
#         f"{historical_pred:<15.2f}"
#         f"{similar_pred:<15.2f}"
#         f"{median_pred:<15.2f}"
#         f"{hist_error:<15.2f}"
#         f"{sim_error:<15.2f}"
#         f"{median_error:<15.2f}"
#         f"{median_plus_pred:<15.2f}"
        
#     )



# # Calculate Metrics


# evaluator = PredictionEvaluator()


# historical_mae = evaluator.mae(
#     actual_runtime,
#     historical_prediction
# )

# historical_rmse = evaluator.rmse(
#     actual_runtime,
#     historical_prediction
# )

# historical_mape = evaluator.mape(
#     actual_runtime,
#     historical_prediction
# )


# similar_mae = evaluator.mae(
#     actual_runtime,
#     similar_prediction
# )

# similar_rmse = evaluator.rmse(
#     actual_runtime,
#     similar_prediction
# )

# similar_mape = evaluator.mape(
#     actual_runtime,
#     similar_prediction
# )

# median_mae = evaluator.mae(
#     actual_runtime,
#     median_prediction
# )

# median_rmse = evaluator.rmse(
#     actual_runtime,
#     median_prediction
# )

# median_mape = evaluator.mape(
#     actual_runtime,
#     median_prediction
# )

# confidence_mae = evaluator.mae(
#     actual_runtime,
#     confidence_prediction
# )

# confidence_rmse = evaluator.rmse(
#     actual_runtime,
#     confidence_prediction
# )

# confidence_mape = evaluator.mape(
#     actual_runtime,
#     confidence_prediction
# )

# median_plus_mae = evaluator.mae(
#     actual_runtime,
#     median_plus_prediction
# )

# median_plus_rmse = evaluator.rmse(
#     actual_runtime,
#     median_plus_prediction
# )

# median_plus_mape = evaluator.mape(
#     actual_runtime,
#     median_plus_prediction
# )

# # Display Summary


# # print()
# # print("=" * 60)
# print("SUMMARY OF RUNTIME PREDICTION")
# print("=" * 60)

# print()

# print("Historical Average Predictor")

# print(f"MAE  : {historical_mae:.2f}")

# print(f"RMSE : {historical_rmse:.2f}")

# print(f"MAPE : {historical_mape:.2f}%")

# print()

# print("Similar Job Average Predictor")

# print(f"MAE  : {similar_mae:.2f}")

# print(f"RMSE : {similar_rmse:.2f}")

# print(f"MAPE : {similar_mape:.2f}%")

# print()

# print("Similar Job Median Predictor")

# print(f"MAE  : {median_mae:.2f}")

# print(f"RMSE : {median_rmse:.2f}")

# print(f"MAPE : {median_mape:.2f}%")

# # print("=" * 60)

# print()

# print("Confidence-Aware Predictor (UARP-Inspired)")

# print(f"MAE  : {confidence_mae:.2f}")

# print(f"RMSE : {confidence_rmse:.2f}")

# print(f"MAPE : {confidence_mape:.2f}%")



# print(f"Average Uncertainty : {sum(uncertainty_values)/len(uncertainty_values):.2f}")

# print()

# print("Similar Job Median+ Predictor")

# print(f"MAE  : {median_plus_mae:.2f}")

# print(f"RMSE : {median_plus_rmse:.2f}")

# print(f"MAPE : {median_plus_mape:.2f}%")


# # if similar_mae < historical_mae:

# #     print("Better Predictor : Similar Job Average")

# # elif historical_mae < similar_mae:

# #     print("Better Predictor : Historical Average")

# # else:

# #     print("Both Predictors Perform Equally")

# # print("=" * 60)
# # results = {
# #     "Historical Average": historical_mae,
# #     "Similar Job Average": similar_mae,
# #     "Similar Job Median": median_mae
# # }


# # best_predictor = min(results, key=results.get)

# # print(f"Best Predictor : {best_predictor}")

# scores = {
#     "Historical Average": historical_mae,
#     "Similar Job Average": similar_mae,
#     "Similar Job Median": median_mae,
#     "Similar Job Median+": median_plus_mae
# }

# best = min(scores, key=scores.get)

# print(f"Best Predictor : {best}")

# print()
# print("=" * 60)
# print("RUNTIME DISTRIBUTION")
# print("=" * 60)

# print(f"Jobs with runtime < 10 sec : {less_10}")
# print(f"Jobs with runtime < 30 sec : {less_30}")
# print(f"Jobs with runtime < 60 sec : {less_60}")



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
# This program implements five lightweight runtime predictors:
#
# 1. Historical Average Predictor
# 2. Similar Job Average Predictor
# 3. Similar Job Median Predictor
# 4. Enhanced Similar Job Median Predictor
# 5. Confidence-Aware Predictor (UARP-Inspired)
#
# Author:
# Agarsha
# ==============================================================

# --------------------------------------------------------------
# Import Required Libraries
# --------------------------------------------------------------

import random
import math
from statistics import mean
from statistics import median

# --------------------------------------------------------------
# Fix Random Seed
#
# Using a fixed seed ensures that the same jobs are selected
# every time the program is executed.
# This makes the experiments reproducible.
# --------------------------------------------------------------

random.seed(42)

# ==============================================================
# DATASET LOADER
# ==============================================================

def load_jobs(filename):

    """
    Reads the HPC2N workload trace.

    Returns a list of job dictionaries.
    """

    jobs = []

    with open(filename, "r") as file:

        for line in file:

            # Ignore comment lines
            if line.startswith(";"):
                continue

            data = line.split()

            # Ignore incomplete records
            if len(data) < 18:
                continue

            job = {

                # Job Number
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

                # Queue Number
                "queue": int(data[14])

            }

            jobs.append(job)

    return jobs


# ==============================================================
# HISTORICAL AVERAGE PREDICTOR
# ==============================================================

class HistoricalAveragePredictor:

    """
    Predicts the runtime using the average runtime
    of all historical jobs.
    """

    def predict(self, new_job, history):

        runtimes = []

        for job in history:

            runtimes.append(job["runtime"])

        return mean(runtimes)


# ==============================================================
# SIMILAR JOB AVERAGE PREDICTOR
# ==============================================================

class SimilarJobAveragePredictor:

    """
    Predicts runtime using the average runtime
    of jobs having the same CPU requirement.
    """

    def predict(self, new_job, history):

        similar = []

        for job in history:

            if job["cpu"] == new_job["cpu"]:

                similar.append(job["runtime"])

        # Fallback
        if len(similar) == 0:

            for job in history:

                similar.append(job["runtime"])

        return mean(similar)


# ==============================================================
# SIMILAR JOB MEDIAN PREDICTOR
# ==============================================================

class SimilarJobMedianPredictor:

    """
    Predicts runtime using the median runtime
    of jobs having the same CPU requirement.
    """

    def predict(self, new_job, history):

        similar = []

        for job in history:

            if job["cpu"] == new_job["cpu"]:

                similar.append(job["runtime"])

        # Fallback
        if len(similar) == 0:

            for job in history:

                similar.append(job["runtime"])

        return median(similar)


# ==============================================================
# ENHANCED SIMILAR JOB MEDIAN PREDICTOR
# ==============================================================

class EnhancedSimilarJobMedianPredictor:

    """
    Enhanced version of the Similar Job Median Predictor.

    Similarity Criteria

    1. Same CPU Requirement

    2. Requested Runtime within ±20%

    This creates a more homogeneous group of jobs,
    improving runtime prediction accuracy.
    """

    TOLERANCE = 0.20

    def predict(self, new_job, history):

        # First scheduled job has no history
        if len(history) == 0:
            return new_job["requested_time"]

        similar = []

        requested = new_job["requested_time"]

        lower = requested * (1 - self.TOLERANCE)
        upper = requested * (1 + self.TOLERANCE)

        for job in history:

            if (
                job["cpu"] == new_job["cpu"]
                and
                lower <= job["requested_time"] <= upper
            ):

                similar.append(job["runtime"])

        # --------------------------------------------------
        # First Fallback
        #
        # If no jobs satisfy both CPU and requested runtime,
        # use jobs with the same CPU only.
        # --------------------------------------------------

        if len(similar) == 0:

            for job in history:

                if job["cpu"] == new_job["cpu"]:

                    similar.append(job["runtime"])

        # --------------------------------------------------
        # Final Fallback
        #
        # If still no similar jobs exist,
        # use all historical jobs.
        # --------------------------------------------------

        if len(similar) == 0:

            for job in history:

                similar.append(job["runtime"])

        return median(similar)
    
    def predict_with_confidence(self, new_job, history):

        prediction = self.predict(new_job, history)

        if len(history) == 0:

            return {
                "predicted_runtime": prediction,
                "uncertainty": 0,
                "confidence": 1.0
            }

        similar = []

        requested = new_job["requested_time"]

        lower = requested * (1 - self.TOLERANCE)
        upper = requested * (1 + self.TOLERANCE)

        for job in history:

            if (
                job["cpu"] == new_job["cpu"]
                and
                lower <= job["requested_time"] <= upper
            ):

                similar.append(job["runtime"])

        if len(similar) == 0:

            for job in history:

                if job["cpu"] == new_job["cpu"]:

                    similar.append(job["runtime"])

        if len(similar) == 0:

            for job in history:

                similar.append(job["runtime"])

        if len(similar) <= 1:

            uncertainty = 0

        else:

            uncertainty = (max(similar) - min(similar)) / 2

        confidence = 1 / (1 + (uncertainty / 1000))

        confidence = max(0.0, min(confidence, 1.0))

        return {

            "predicted_runtime": prediction,

            "uncertainty": uncertainty,

            "confidence": confidence

        }

# ==============================================================
# CONFIDENCE-AWARE PREDICTOR (UARP Inspired)
# ==============================================================

class ConfidenceAwarePredictor:

    """
    This predictor is inspired by the idea of UARP.

    It uses the Enhanced Similar Job Median Predictor
    as the runtime predictor.

    Additionally,

    it estimates the prediction uncertainty
    based on the spread of historical runtimes.

    NOTE

    This is NOT the UARP algorithm.

    It is a lightweight confidence estimation
    mechanism developed for AEES.
    """

    def __init__(self):

        self.base_predictor = EnhancedSimilarJobMedianPredictor()

    def predict(self, new_job, history):

        prediction = self.base_predictor.predict(
            new_job,
            history
        )

        similar = []

        requested = new_job["requested_time"]

        lower = requested * 0.8
        upper = requested * 1.2

        for job in history:

            if (
                job["cpu"] == new_job["cpu"]
                and
                lower <= job["requested_time"] <= upper
            ):

                similar.append(job["runtime"])

        # Estimate uncertainty

        if len(similar) <= 1:

            uncertainty = 0

        else:

            uncertainty = (
                max(similar) -
                min(similar)
            ) / 2

        return prediction, uncertainty

# ========================= END OF PART 1 =========================

# ==============================================================
# PREDICTION EVALUATION
# ==============================================================

class PredictionEvaluator:

    """
    This class evaluates the prediction accuracy
    using different error metrics.
    """

    # ----------------------------------------------------------
    # Mean Absolute Error (MAE)
    # ----------------------------------------------------------

    def mae(self, actual, predicted):

        error = 0

        for a, p in zip(actual, predicted):

            error += abs(a - p)

        return error / len(actual)

    # ----------------------------------------------------------
    # Root Mean Squared Error (RMSE)
    # ----------------------------------------------------------

    def rmse(self, actual, predicted):

        error = 0

        for a, p in zip(actual, predicted):

            error += (a - p) ** 2

        return math.sqrt(error / len(actual))

    # ----------------------------------------------------------
    # Mean Absolute Percentage Error (MAPE)
    # ----------------------------------------------------------

    def mape(self, actual, predicted):

        error = 0
        count = 0

        for a, p in zip(actual, predicted):

            # Ignore zero runtimes
            if a == 0:
                continue

            error += abs((a - p) / a)

            count += 1

        return (error / count) * 100

    # ----------------------------------------------------------
    # Median Absolute Error (MedAE)
    # ----------------------------------------------------------

    def medae(self, actual, predicted):

        errors = []

        for a, p in zip(actual, predicted):

            errors.append(abs(a - p))

        return median(errors)


# ==============================================================
# LOAD DATASET
# ==============================================================

print()

print("HPC2N DATASET LOADED")
print("=" * 60)

jobs = load_jobs("HPC2N-2002-2.2-cln.swf")

print("Total Jobs Loaded :", len(jobs))

# --------------------------------------------------------------
# Dataset Statistics
# --------------------------------------------------------------

runtimes = [job["runtime"] for job in jobs]

print("Minimum Runtime :", min(runtimes))
print("Maximum Runtime :", max(runtimes))
print("Average Runtime : {:.2f}".format(mean(runtimes)))

# --------------------------------------------------------------
# Shuffle Dataset
# --------------------------------------------------------------

random.shuffle(jobs)

# --------------------------------------------------------------
# Number of Test Jobs
# --------------------------------------------------------------

TEST_SIZE = 20

test_jobs = jobs[:TEST_SIZE]

history = jobs[TEST_SIZE:]

print("Testing Jobs     :", len(test_jobs))
print("Historical Jobs  :", len(history))

# ==============================================================
# INITIALIZE ALL RUNTIME PREDICTORS
# ==============================================================

historical_predictor = HistoricalAveragePredictor()

similar_average_predictor = SimilarJobAveragePredictor()

similar_median_predictor = SimilarJobMedianPredictor()

enhanced_predictor = EnhancedSimilarJobMedianPredictor()

confidence_predictor = ConfidenceAwarePredictor()

# ==============================================================
# INITIALIZE EVALUATOR
# ==============================================================

evaluator = PredictionEvaluator()

# ==============================================================
# STORE PREDICTIONS
# ==============================================================

actual_runtime = []

historical_prediction = []

similar_prediction = []

median_prediction = []

enhanced_prediction = []

confidence_prediction = []

uncertainty_values = []

# ==============================================================
# RUNTIME DISTRIBUTION COUNTERS
# ==============================================================

less_10 = 0

less_30 = 0

less_60 = 0

less_300 = 0

greater_1hr = 0

greater_6hr = 0

# ==============================================================
# PRINT COMPARISON TABLE HEADER
# ==============================================================

print()

print("=" * 150)

print("PREDICTION COMPARISON")

print("=" * 150)

print(
    f"{'Job ID':<10}"
    f"{'CPU':<8}"
    f"{'Actual':<12}"
    f"{'Historical':<15}"
    f"{'Similar Avg':<15}"
    f"{'Median':<15}"
    f"{'Enhanced':<15}"
    f"{'Hist Err':<15}"
    f"{'Sim Err':<15}"
    f"{'Med Err':<15}"
    f"{'Enh Err':<15}"
)

print("-" * 150)

# ======================== END OF PART 2 =======================

# ==============================================================
# PART 3A
# RUNTIME PREDICTION LOOP
# ==============================================================

for job in test_jobs:

    # ----------------------------------------------------------
    # Actual Runtime
    # ----------------------------------------------------------

    actual = job["runtime"]

    actual_runtime.append(actual)

    # ----------------------------------------------------------
    # Historical Average Predictor
    # ----------------------------------------------------------

    historical_pred = historical_predictor.predict(
        job,
        history
    )

    historical_prediction.append(historical_pred)

    # ----------------------------------------------------------
    # Similar Job Average Predictor
    # ----------------------------------------------------------

    similar_pred = similar_average_predictor.predict(
        job,
        history
    )

    similar_prediction.append(similar_pred)

    # ----------------------------------------------------------
    # Similar Job Median Predictor
    # ----------------------------------------------------------

    median_pred = similar_median_predictor.predict(
        job,
        history
    )

    median_prediction.append(median_pred)

    # ----------------------------------------------------------
    # Enhanced Similar Job Median Predictor
    # ----------------------------------------------------------

    enhanced_pred = enhanced_predictor.predict(
        job,
        history
    )

    enhanced_prediction.append(enhanced_pred)

    # ----------------------------------------------------------
    # Confidence-Aware Predictor
    # ----------------------------------------------------------

    confidence_pred, uncertainty = confidence_predictor.predict(
        job,
        history
    )

    confidence_prediction.append(confidence_pred)

    uncertainty_values.append(uncertainty)

    # ----------------------------------------------------------
    # Runtime Distribution Counters
    # ----------------------------------------------------------

    if actual < 10:
        less_10 += 1

    if actual < 30:
        less_30 += 1

    if actual < 60:
        less_60 += 1

    if actual < 300:
        less_300 += 1

    if actual > 3600:
        greater_1hr += 1

    if actual > 21600:
        greater_6hr += 1

    # ----------------------------------------------------------
    # Calculate Absolute Errors
    # ----------------------------------------------------------

    historical_error = abs(actual - historical_pred)

    similar_error = abs(actual - similar_pred)

    median_error = abs(actual - median_pred)

    enhanced_error = abs(actual - enhanced_pred)

    # ----------------------------------------------------------
    # Print Comparison Row
    # ----------------------------------------------------------

    print(

        f"{job['id']:<10}"

        f"{job['cpu']:<8}"

        f"{actual:<12}"

        f"{historical_pred:<15.2f}"

        f"{similar_pred:<15.2f}"

        f"{median_pred:<15.2f}"

        f"{enhanced_pred:<15.2f}"

        f"{historical_error:<15.2f}"

        f"{similar_error:<15.2f}"

        f"{median_error:<15.2f}"

        f"{enhanced_error:<15.2f}"

    )

# ======================== END OF PART 3A =======================









# ==============================================================
# PART 3.1
# EVALUATION OF RUNTIME PREDICTORS
# ==============================================================

print()

print("=" * 60)
print("SUMMARY OF RUNTIME PREDICTION")
print("=" * 60)
print()

# --------------------------------------------------------------
# Historical Average Predictor
# --------------------------------------------------------------

historical_mae = evaluator.mae(
    actual_runtime,
    historical_prediction
)

print("=" * 50)
print("DEBUG")
print("=" * 50)

print("Actual Runtime:", len(actual_runtime))
print("Historical:", len(historical_prediction))
print("Similar:", len(similar_prediction))
print("Median:", len(median_prediction))
print("Enhanced:", len(enhanced_prediction))
print("Confidence:", len(confidence_prediction))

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

print("Historical Average Predictor")

print(f"MAE   : {historical_mae:.2f}")
print(f"RMSE  : {historical_rmse:.2f}")
print(f"MAPE  : {historical_mape:.2f}%")
print(f"MedAE : {historical_medae:.2f}")

print()


# --------------------------------------------------------------
# Similar Job Average Predictor
# --------------------------------------------------------------

similar_mae = evaluator.mae(
    actual_runtime,
    similar_prediction
)

similar_rmse = evaluator.rmse(
    actual_runtime,
    similar_prediction
)

similar_mape = evaluator.mape(
    actual_runtime,
    similar_prediction
)

similar_medae = evaluator.medae(
    actual_runtime,
    similar_prediction
)

print("Similar Job Average Predictor")

print(f"MAE   : {similar_mae:.2f}")
print(f"RMSE  : {similar_rmse:.2f}")
print(f"MAPE  : {similar_mape:.2f}%")
print(f"MedAE : {similar_medae:.2f}")

print()


# --------------------------------------------------------------
# Similar Job Median Predictor
# --------------------------------------------------------------

median_mae = evaluator.mae(
    actual_runtime,
    median_prediction
)

median_rmse = evaluator.rmse(
    actual_runtime,
    median_prediction
)

median_mape = evaluator.mape(
    actual_runtime,
    median_prediction
)

median_medae = evaluator.medae(
    actual_runtime,
    median_prediction
)

print("Similar Job Median Predictor")

print(f"MAE   : {median_mae:.2f}")
print(f"RMSE  : {median_rmse:.2f}")
print(f"MAPE  : {median_mape:.2f}%")
print(f"MedAE : {median_medae:.2f}")

print()


# --------------------------------------------------------------
# Enhanced Similar Job Median Predictor
# --------------------------------------------------------------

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

print("Enhanced Similar Job Median Predictor")

print(f"MAE   : {enhanced_mae:.2f}")
print(f"RMSE  : {enhanced_rmse:.2f}")
print(f"MAPE  : {enhanced_mape:.2f}%")
print(f"MedAE : {enhanced_medae:.2f}")

print()


# --------------------------------------------------------------
# Confidence-Aware Predictor
# --------------------------------------------------------------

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

print("Confidence-Aware Predictor (UARP-Inspired)")

print(f"MAE   : {confidence_mae:.2f}")
print(f"RMSE  : {confidence_rmse:.2f}")
print(f"MAPE  : {confidence_mape:.2f}%")
print(f"MedAE : {confidence_medae:.2f}")

print(f"Average Uncertainty : {average_uncertainty:.2f}")

print()
print("=" * 60)

# ==============================================================
# PART 3.2
# RUNTIME DISTRIBUTION ANALYSIS
# ==============================================================

print()
print("=" * 60)
print("RUNTIME DISTRIBUTION")
print("=" * 60)

print(f"Jobs with runtime < 10 sec    : {less_10}")
print(f"Jobs with runtime < 30 sec    : {less_30}")
print(f"Jobs with runtime < 60 sec    : {less_60}")
print(f"Jobs with runtime < 300 sec   : {less_300}")
print(f"Jobs with runtime > 1 hour    : {greater_1hr}")
print(f"Jobs with runtime > 6 hours   : {greater_6hr}")

print()


# ==============================================================
# CONFIDENCE LEVEL ANALYSIS
# ==============================================================

print("=" * 60)
print("CONFIDENCE ANALYSIS")
print("=" * 60)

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


print(f"High Confidence Jobs   : {high}")
print(f"Medium Confidence Jobs : {medium}")
print(f"Low Confidence Jobs    : {low}")

print()
print(f"Average Prediction Uncertainty : {average_uncertainty:.2f} seconds")

print()

# --------------------------------------------------------------
# Confidence Interpretation
# --------------------------------------------------------------

if average_uncertainty <= 1000:

    print("Overall Confidence Level : HIGH")

elif average_uncertainty <= 5000:

    print("Overall Confidence Level : MEDIUM")

else:

    print("Overall Confidence Level : LOW")


# ==============================================================
# BEST RUNTIME PREDICTOR
# ==============================================================

print()
print("=" * 60)
print("BEST RUNTIME PREDICTOR")
print("=" * 60)

predictors = {

    "Historical Average Predictor": historical_mae,

    "Similar Job Average Predictor": similar_mae,

    "Similar Job Median Predictor": median_mae,

    "Enhanced Similar Job Median Predictor": enhanced_mae,

    "Confidence-Aware Predictor": confidence_mae

}

best_predictor = min(
    predictors,
    key=predictors.get
)

print(f"Selected Predictor : {best_predictor}")

print()
# print("Reason")

# if best_predictor == "Enhanced Similar Job Median Predictor":

#     print("- Lowest Mean Absolute Error (MAE)")
#     print("- Better similarity matching")
#     print("- Uses CPU and Requested Runtime")
#     print("- Lightweight implementation")
#     print("- Suitable for AEES runtime prediction")

# elif best_predictor == "Similar Job Median Predictor":

#     print("- Median provides robust prediction")
#     print("- Resistant to outliers")
#     print("- Suitable for heterogeneous workloads")

# elif best_predictor == "Similar Job Average Predictor":

#     print("- Simple implementation")
#     print("- Fast runtime estimation")

# else:

#     print("- Provides a simple baseline predictor")


# ==============================================================
# FINAL SUMMARY
# ==============================================================

print()
print("=" * 60)
print("FINAL SUMMARY")
print("=" * 60)

print(f"Dataset                 : HPC2N-2002-2.2-cln.swf")
print(f"Historical Jobs         : {len(history)}")
print(f"Testing Jobs            : {len(test_jobs)}")

print()

print(f"Historical Average MAE  : {historical_mae:.2f}")
print(f"Similar Average MAE     : {similar_mae:.2f}")
print(f"Similar Median MAE      : {median_mae:.2f}")
print(f"Enhanced Median MAE     : {enhanced_mae:.2f}")
print(f"Confidence-Aware MAE    : {confidence_mae:.2f}")

print()

print(f"Average Uncertainty     : {average_uncertainty:.2f}")

print()

print("Runtime Predictor Selected for AEES")

print(f"--> {best_predictor}")

print()

# print("Runtime prediction experiment completed successfully.")

# print("=" * 60)