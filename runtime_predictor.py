
# Runtime Predictor for AEES Scheduler
#
# This program implements four lightweight runtime prediction methods:
#
# 1. Historical Average Runtime Prediction
# 2. Similar Job Average Runtime Prediction
# 3. Confidence-Aware Runtime Prediction (UARP-Inspired)
# 4. Similar Job Median Runtime Prediction
# Dataset:
# HPC2N-2002-2.2-cln.swf


import random
from statistics import mean
from statistics import median


# Function: Load jobs from HPC2N dataset


def load_jobs(filename):

    jobs = []

    with open(filename, "r") as file:

        for line in file:

            # Ignore header/comment lines
            if line.startswith(";"):
                continue

            data = line.split()

            job = {
                "id": int(data[0]),
                "runtime": int(float(data[3])),
                "cpu": int(data[7])
            }

            jobs.append(job)

    return jobs



# Historical Average Runtime Predictor


class HistoricalAveragePredictor:

    def predict(self, history):

        runtimes = []

        for job in history:
            runtimes.append(job["runtime"])

        return mean(runtimes)



# Similar Job Average Runtime Predictor
#
# Similarity Rule:
# Same CPU Requirement


class SimilarJobAveragePredictor:

    def predict(self, new_job, history):

        similar_runtimes = []

        # Find jobs with the same CPU requirement
        for job in history:

            if job["cpu"] == new_job["cpu"]:
                similar_runtimes.append(job["runtime"])

        # If similar jobs exist
        if len(similar_runtimes) > 0:
            return mean(similar_runtimes)

        # Otherwise use Historical Average
        else:

            runtimes = []

            for job in history:
                runtimes.append(job["runtime"])

            return mean(runtimes)


# Similar Job Median Runtime Predictor
#
# Similarity Rule:
# Same CPU Requirement


class SimilarJobMedianPredictor:

    def predict(self, new_job, history):

        similar_runtimes = []

        # Find jobs having the same CPU requirement
        for job in history:

            if job["cpu"] == new_job["cpu"]:

                similar_runtimes.append(job["runtime"])

        # If similar jobs exist
        if len(similar_runtimes) > 0:

            return median(similar_runtimes)

        # Otherwise use Historical Median
        else:

            runtimes = []

            for job in history:

                runtimes.append(job["runtime"])

            return median(runtimes)

#
# Confidence-Aware Runtime Predictor (UARP-Inspired)
#
# Similarity Rule:
# Same CPU Requirement
#
# Runtime Prediction:
# Median Runtime
#
# Uncertainty Estimation:
# Median Absolute Deviation (MAD)
#
# Confidence Levels:
# High
# Medium
# Low


from statistics import median


class ConfidenceAwarePredictor:

    def predict(self, new_job, history):

        
        # Find similar jobs
       
        similar_runtimes = []

        for job in history:

            if job["cpu"] == new_job["cpu"]:

                similar_runtimes.append(job["runtime"])

      
        # Fallback if no similar jobs exist
       
        if len(similar_runtimes) == 0:

            similar_runtimes = [
                job["runtime"] for job in history
            ]

        
        # Runtime Prediction (Median)
       
        predicted_runtime = median(similar_runtimes)

       
        # Estimate Prediction Uncertainty
        # Using Median Absolute Deviation (MAD)
      
        deviations = []

        for runtime in similar_runtimes:

            deviations.append(
                abs(runtime - predicted_runtime)
            )

        uncertainty = median(deviations)

       
        # Confidence Score
        
        if uncertainty <= 100:

            confidence = "High"

        elif uncertainty <= 1000:

            confidence = "Medium"

        else:

            confidence = "Low"

        
        # Return Results
        
        return (
            predicted_runtime,
            uncertainty,
            confidence
        )


# Main Program


if __name__ == "__main__":

    # Load HPC2N dataset
    jobs = load_jobs("HPC2N-2002-2.2-cln.swf")

    # Create predictor object
    confidence_predictor = ConfidenceAwarePredictor()

    # print("=" * 60)
    print("HPC2N DATASET LOADED")
    print("=" * 60)

    print(f"Total Jobs Loaded : {len(jobs)}")

    
# Runtime Statistics


    runtimes = [job["runtime"] for job in jobs]

    print(f"Minimum Runtime : {min(runtimes)}")
    print(f"Maximum Runtime : {max(runtimes)}")
    print(f"Average Runtime : {round(mean(runtimes), 2)}")

    # Shuffle jobs randomly
    random.shuffle(jobs)

    # Select first 100 jobs for testing
    test_jobs = jobs[:100]

    # Remaining jobs become historical data
    history = jobs[100:]

    print(f"Testing Jobs      : {len(test_jobs)}")
    print(f"Historical Jobs   : {len(history)}")

    print()

    # Create predictor objects
    historical = HistoricalAveragePredictor()
    similar = SimilarJobAveragePredictor()
    median_predictor = SimilarJobMedianPredictor()

    # print("=" * 75)
    print("SAMPLE RUNTIME PREDICTIONS")
    print("=" * 50)

    print(
        f"{'Job ID':<12}"
        f"{'CPU':<8}"
        f"{'Actual':<12}"
        f"{'Historical':<18}"
        f"{'Similar':<18}"
    )

    print("-" * 75)

    # Display first 10 predictions
    for job in test_jobs[:10]:

        historical_prediction = historical.predict(history)

        similar_prediction = similar.predict(job, history)

        print(
            f"{job['id']:<12}"
            f"{job['cpu']:<8}"
            f"{job['runtime']:<12}"
            f"{historical_prediction:<18.2f}"
            f"{similar_prediction:<18.2f}"
        )

    # print("-" * 75)
    print("Part 1 Completed Successfully.")

   
# Prediction Evaluator


import math


class PredictionEvaluator:

    # Mean Absolute Error (MAE)
    def mae(self, actual, predicted):

        error = 0

        for a, p in zip(actual, predicted):
            error += abs(a - p)

        return error / len(actual)

    # Root Mean Square Error (RMSE)
    def rmse(self, actual, predicted):

        error = 0

        for a, p in zip(actual, predicted):
            error += (a - p) ** 2

        return math.sqrt(error / len(actual))

    # Mean Absolute Percentage Error (MAPE)
    def mape(self, actual, predicted):

        percentage_error = 0
        count = 0

        for a, p in zip(actual, predicted):

            if a != 0:

                percentage_error += abs((a - p) / a)

                count += 1

        return (percentage_error / count) * 100



# Evaluate Runtime Prediction


actual_runtime = []

historical_prediction = []

similar_prediction = []

median_prediction = []

confidence_prediction = []

uncertainty_values = []

confidence_levels = []


# print()
# print("=" * 95)
print("PREDICTION COMPARISON")
print("=" * 95)

# print(
#     f"{'Job ID':<10}"
#     f"{'CPU':<8}"
#     f"{'Actual':<12}"
#     f"{'Historical':<15}"
#     f"{'Similar':<15}"
#     f"{'Hist Error':<15}"
#     f"{'Sim Error':<15}"
# )

print(
    f"{'Job ID':<10}"
    f"{'CPU':<8}"
    f"{'Actual':<12}"
    f"{'Historical':<15}"
    f"{'Similar':<15}"
    f"{'Median':<15}"
    f"{'Hist Error':<15}"
    f"{'Sim Error':<15}"
    f"{'Median Error':<15}"
)
print("-" * 95)


# for job in test_jobs:

    # actual = job["runtime"]

    # historical_pred = historical.predict(history)

    # similar_pred = similar.predict(job, history)

    # actual_runtime.append(actual)

    # historical_prediction.append(historical_pred)

    # similar_prediction.append(similar_pred)

    # hist_error = abs(actual - historical_pred)

    # sim_error = abs(actual - similar_pred)

    # print(
    #     f"{job['id']:<10}"
    #     f"{job['cpu']:<8}"
    #     f"{actual:<12}"
    #     f"{historical_pred:<15.2f}"
    #     f"{similar_pred:<15.2f}"
    #     f"{hist_error:<15.2f}"
    #     f"{sim_error:<15.2f}"
    # )
for job in test_jobs:

    actual = job["runtime"]

    historical_pred = historical.predict(history)

    similar_pred = similar.predict(job, history)

    median_pred = median_predictor.predict(job, history)

    actual_runtime.append(actual)

    historical_prediction.append(historical_pred)

    similar_prediction.append(similar_pred)

    median_prediction.append(median_pred)

    hist_error = abs(actual - historical_pred)

    sim_error = abs(actual - similar_pred)

    median_error = abs(actual - median_pred)

    confidence_pred, uncertainty, confidence = \
    confidence_predictor.predict(job, history)

    confidence_prediction.append(confidence_pred)

    uncertainty_values.append(uncertainty)

    confidence_levels.append(confidence)

    confidence_error = abs(actual - confidence_pred)

    print(
        f"{job['id']:<10}"
        f"{job['cpu']:<8}"
        f"{actual:<12}"
        f"{historical_pred:<15.2f}"
        f"{similar_pred:<15.2f}"
        f"{median_pred:<15.2f}"
        f"{hist_error:<15.2f}"
        f"{sim_error:<15.2f}"
        f"{median_error:<15.2f}"
    )



# Calculate Metrics


evaluator = PredictionEvaluator()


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



# Display Summary


# print()
# print("=" * 60)
print("SUMMARY OF RUNTIME PREDICTION")
print("=" * 60)

print()

print("Historical Average Predictor")

print(f"MAE  : {historical_mae:.2f}")

print(f"RMSE : {historical_rmse:.2f}")

print(f"MAPE : {historical_mape:.2f}%")

print()

print("Similar Job Average Predictor")

print(f"MAE  : {similar_mae:.2f}")

print(f"RMSE : {similar_rmse:.2f}")

print(f"MAPE : {similar_mape:.2f}%")

print()

print("Similar Job Median Predictor")

print(f"MAE  : {median_mae:.2f}")

print(f"RMSE : {median_rmse:.2f}")

print(f"MAPE : {median_mape:.2f}%")

# print("=" * 60)

print()

print("Confidence-Aware Predictor (UARP-Inspired)")

print(f"MAE  : {confidence_mae:.2f}")

print(f"RMSE : {confidence_rmse:.2f}")

print(f"MAPE : {confidence_mape:.2f}%")

print(f"Average Uncertainty : {sum(uncertainty_values)/len(uncertainty_values):.2f}")

# if similar_mae < historical_mae:

#     print("Better Predictor : Similar Job Average")

# elif historical_mae < similar_mae:

#     print("Better Predictor : Historical Average")

# else:

#     print("Both Predictors Perform Equally")

# print("=" * 60)
results = {
    "Historical Average": historical_mae,
    "Similar Job Average": similar_mae,
    "Similar Job Median": median_mae
}


best_predictor = min(results, key=results.get)

print(f"Best Predictor : {best_predictor}")