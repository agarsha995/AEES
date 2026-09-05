"""
============================================================
AEES Version 0.6

File:
adaptive_scheduler.py

Purpose:
Implements the Adaptive Scheduling Layer of AEES.

Responsibilities

1. Analyze incoming jobs
2. Determine preferred resource type
3. Find feasible nodes
4. Calculate AEES Score
5. Evaluate candidate nodes
6. Select the best node
7. Allocate resources

============================================================
"""

# ============================================================
# Imports
# ============================================================

from cluster_config import cluster
from policies import adaptive_resource_selection
from policies import adaptive_load_balancing
from policies import utilization_score
from policies import runtime_aware_scheduling
from policies import resource_preservation_strategy
from policies import error_aware_scheduling



# ============================================================
# Adaptive Scheduler
# ============================================================

class AdaptiveScheduler:

    """
    Adaptive Error-aware Energy-efficient Scheduler (AEES)

    This scheduler makes scheduling decisions based on

    • Job characteristics
    • Runtime prediction
    • Workload profile
    • Resource availability
    """

# ========================================================
# Constructor
# ========================================================

    def __init__(self):

        # Reference to the HPC cluster
        self.cluster = cluster

        # Running jobs currently executing
        self.running_jobs = []

# ========================================================
# Apply MIT Runtime Prediction
# ========================================================

    def apply_runtime_prediction(self, job, predictor):

        """
        Generate and attach an MIT runtime prediction
        to the job before AEES analysis.
        """

        prediction = predictor.predict(job)

        # ----------------------------------------------------
        # Attach prediction results to the job
        # ----------------------------------------------------

        job["predicted_runtime"] = prediction["predicted_runtime"]

        job["prediction_confidence"] = prediction["confidence"]

        job["prediction_uncertainty"] = prediction["uncertainty"]

        job["prediction_relative_uncertainty"] = (
            prediction["relative_uncertainty"]
        )

        job["similar_jobs"] = prediction["similar_jobs"]

        job["prediction_level"] = prediction["prediction_level"]

        return prediction
    # ========================================================
    # Analyze Job
    # ========================================================

    def analyze_job(self, job, workload_profile):

        """
        Analyze the incoming job.

        Parameters
        ----------
        job : dict

        workload_profile : dict

        Returns
        -------
        analysis : dict
        """

        cpu = job["cpu"]

        # runtime = job["predicted_runtime"]
        runtime = job["predicted_runtime"]

        if runtime <= 600:
            runtime_class = "SHORT"

        elif runtime <= 3600:
            runtime_class = "MEDIUM"

        else:
            runtime_class = "LONG"

        # ----------------------------------------------------
        # Job Size Classification
        # ----------------------------------------------------

        if cpu == 1:

            job_size = "TINY"

        elif cpu <= 8:

            job_size = "SMALL"

        elif cpu <= 32:

            job_size = "MEDIUM"

        elif cpu <= 128:

            job_size = "LARGE"

        else:

            job_size = "EXTREME"

        # ----------------------------------------------------
        # Runtime Classification
        # ----------------------------------------------------

        runtime_stats = workload_profile["runtime_statistics"]

        if runtime <= runtime_stats["q1"]:

            runtime_class = "SHORT"

        elif runtime <= runtime_stats["q3"]:

            runtime_class = "MEDIUM"

        else:

            runtime_class = "LONG"

        # ----------------------------------------------------
        # Resource Type
        # ----------------------------------------------------

        preferred_resource = self.determine_resource_type(job)

        # ----------------------------------------------------
        # Return Analysis
        # ----------------------------------------------------

        analysis = {

            "job_id": job["id"],

            "cpu_required": cpu,

            "predicted_runtime": runtime,

            "job_size": job_size,

            "runtime_class": runtime_class,

            "preferred_resource": preferred_resource

        }

        return analysis

    # ========================================================
    # Determine Preferred Resource Type
    # ========================================================

    def determine_resource_type(self, job):
        """
        Determine the resource type required by the job.

        CPU-only:
            CPU > 0, GPU = 0

        GPU-only:
            CPU = 0, GPU > 0

        CPU + GPU:
            CPU > 0, GPU > 0

        If the job already contains a valid resource_type,
        use it directly.
        """

        # Use the resource type already assigned to the job
        # when available.
        resource_type = job.get("resource_type")

        if resource_type in ("CPU", "GPU", "CPU+GPU"):
            return resource_type

        # Otherwise determine it from CPU/GPU requirements.
        cpu = job.get("cpu", 0)
        gpu = job.get("gpu", 0)

        if cpu > 0 and gpu > 0:
            return "CPU+GPU"

        elif gpu > 0:
            return "GPU"

        elif cpu > 0:
            return "CPU"

        return "CPU"
    
    # ========================================================
    # Find Feasible Nodes
    # ========================================================

    # def find_feasible_nodes(self, job, resource_type):

    #     """
    #     Find all feasible nodes for the incoming job.

    #     Parameters
    #     ----------
    #     job : dict

    #         Incoming HPC job.

    #     resource_type : str

    #         Preferred resource type
    #         (CPU / GPU / HYBRID)

    #     Returns
    #     -------
    #     feasible_nodes : list

    #         List of nodes capable of
    #         executing the job.
    #     """

    #     feasible_nodes = []

    #     # ----------------------------------------------------
    #     # Search Cluster
    #     # ----------------------------------------------------

    #     for node in self.cluster.nodes:

    #         # ----------------------------------------------
    #         # Resource Type Check
    #         # ----------------------------------------------

    #         if resource_type == "CPU":

    #             if node.node_type != "CPU":

    #                 continue

    #         elif resource_type == "GPU":

    #             if node.node_type != "GPU":

    #                 continue

    #         elif resource_type == "HYBRID":

    #             if node.node_type != "HYBRID":

    #                 continue

    #         # ----------------------------------------------
    #         # CPU Availability Check
    #         # ----------------------------------------------

    #         if node.available_cpu < job["cpu"]:

    #             continue

    #         # ----------------------------------------------
    #         # Node is Feasible
    #         # ----------------------------------------------

    #         feasible_nodes.append(node)

    #     return feasible_nodes

    def find_feasible_nodes(self, job, resource_type):
        """
        Find nodes that can satisfy the job's CPU/GPU requirements.

        CPU jobs:
            Can run on any node with sufficient CPU.

        GPU jobs:
            Require a GPU-capable node with sufficient CPU and GPU.

        CPU+GPU jobs:
            Require a GPU-capable node with sufficient CPU and GPU.
        """

        feasible_nodes = []

        required_cpu = job.get("cpu", 0)
        required_gpu = job.get("gpu", 0)

        for node in self.cluster.nodes:

            # ----------------------------------------------------
            # CPU requirement
            # ----------------------------------------------------

            if node.available_cpu < required_cpu:
                continue

            # ----------------------------------------------------
            # GPU requirement
            # ----------------------------------------------------

            if required_gpu > 0:

                # Node must have GPUs
                if node.total_gpu <= 0:
                    continue

                # Node must have enough available GPUs
                if node.available_gpu < required_gpu:
                    continue

            # ----------------------------------------------------
            # Node satisfies all resource requirements
            # ----------------------------------------------------

            feasible_nodes.append(node)

        return feasible_nodes
    
    # ========================================================
    # Calculate AEES Score
    # ========================================================

    def calculate_aees_score(self, job, node):
        """
        Calculate the AEES Score for a feasible node.

        Parameters
        ----------
        job : dict
            Incoming HPC job.

        node : Node
            Candidate compute node.

        Returns
        -------
        dict
            Individual score components and
            final AEES Score.
        """

        cpu_fit_score = adaptive_resource_selection(job, node)

        # load_balance_score = adaptive_load_balancing(
        #     self.cluster,
        #     node
        # )
        load_balance_score = adaptive_load_balancing(
            self.cluster,
            node,
            job
        )

        runtime_score = runtime_aware_scheduling(job, node)

        rps_score = resource_preservation_strategy(
            job,
            node
        )

        eas_score = error_aware_scheduling(
            job,
            node
        )


        # ----------------------------------------------------
        # 2. Utilization Score
        #
        # Prefer nodes with lower utilization.
        # ----------------------------------------------------

        # utilization_score = 1.0 - (node.utilization() / 100.0)

        # utilization_score = max(0.0, min(utilization_score, 1.0))
        # ----------------------------------------------------
        # 2. Utilization Score
        # ----------------------------------------------------

        util_score = utilization_score(
            job,
            node
        )

        aees_score = (

            0.25 * cpu_fit_score +

            0.18 * load_balance_score +

            0.12 * util_score +

            0.18 * runtime_score +

            0.12 * rps_score +

            0.15 * eas_score

        )

        return {

            "cpu_fit_score": cpu_fit_score,

            "load_balance_score": load_balance_score,

            "utilization_score": util_score,

            "runtime_score": runtime_score,

            "rps_score": rps_score,

            "eas_score": eas_score,

            "aees_score": aees_score


        }
    
    # ========================================================
    # Evaluate Feasible Nodes
    # ========================================================

    def evaluate_nodes(self, job, feasible_nodes):

        """
        Evaluate all feasible nodes using the
        AEES Score.

        Parameters
        ----------
        job : dict
            Incoming HPC job.

        feasible_nodes : list
            List of feasible compute nodes.

        Returns
        -------
        evaluated_nodes : list

            Nodes sorted from highest AEES
            Score to lowest AEES Score.
        """

        evaluated_nodes = []

        # ----------------------------------------------------
        # Evaluate Every Node
        # ----------------------------------------------------

        for node in feasible_nodes:

            scores = self.calculate_aees_score(
                job,
                node
            )

            evaluated_nodes.append({

                "node": node,

                "cpu_fit_score":
                    scores["cpu_fit_score"],

                "load_balance_score":
                    scores["load_balance_score"],

                "utilization_score":
                    scores["utilization_score"],

                "runtime_score":
                    scores["runtime_score"],

                "rps_score":
                    scores["rps_score"],

                "eas_score":
                     scores["eas_score"],

                "aees_score":
                    scores["aees_score"]    

            })

        # ----------------------------------------------------
        # Highest AEES Score First
        # ----------------------------------------------------

        evaluated_nodes.sort(

            key=lambda item: item["aees_score"],

            reverse=True

        )

        return evaluated_nodes
    
    # ========================================================
    # Select Best Node
    # ========================================================

    def select_best_node(self, evaluated_nodes):

        """
        Select the best node using the AEES score.

        If multiple nodes have effectively equal AEES scores,
        apply a hierarchical tie-breaking mechanism:

        1. Higher EAS score
        2. Higher ALBS score
        3. Higher utilization score
        4. Lower node ID (deterministic fallback)
        """

        # ----------------------------------------------------
        # No feasible node
        # ----------------------------------------------------

        if not evaluated_nodes:

            return None

        # ----------------------------------------------------
        # Highest AEES score
        # ----------------------------------------------------

        best_score = evaluated_nodes[0]["aees_score"]

        # Floating-point tolerance
        epsilon = 1e-6

        # ----------------------------------------------------
        # Identify nodes tied for the highest AEES score
        # ----------------------------------------------------

        tied_nodes = [

            item for item in evaluated_nodes

            if abs(item["aees_score"] - best_score) <= epsilon

        ]

        # ----------------------------------------------------
        # No tie
        # ----------------------------------------------------

        if len(tied_nodes) == 1:

            return tied_nodes[0]

        # ----------------------------------------------------
        # Tie detected
        # ----------------------------------------------------

        print()
        print("Tie detected between candidate nodes:")

        for item in tied_nodes:

            print(
                f"  {item['node'].node_id} "
                f"(AEES={item['aees_score']:.6f}, "
                f"EAS={item['eas_score']:.6f}, "
                f"ALBS={item['load_balance_score']:.6f}, "
                f"Util={item['utilization_score']:.6f})"
            )

        print("Applying hierarchical tie-breaking...")

        # ----------------------------------------------------
        # Check which criterion resolves the tie
        # ----------------------------------------------------

        # 1. Higher EAS
        max_eas = max(
            item["eas_score"]
            for item in tied_nodes
        )

        eas_candidates = [
            item for item in tied_nodes
            if abs(item["eas_score"] - max_eas) <= epsilon
        ]

        if len(eas_candidates) == 1:

            selected = eas_candidates[0]

            print("Tie-break criterion: EAS")

            print(
                f"Tie-breaker selected: "
                f"{selected['node'].node_id}"
            )

            return selected

        # ----------------------------------------------------
        # 2. Higher ALBS
        # ----------------------------------------------------

        max_albs = max(
            item["load_balance_score"]
            for item in eas_candidates
        )

        albs_candidates = [
            item for item in eas_candidates
            if abs(
                item["load_balance_score"] - max_albs
            ) <= epsilon
        ]

        if len(albs_candidates) == 1:

            selected = albs_candidates[0]

            print("Tie-break criterion: ALBS")

            print(
                f"Tie-breaker selected: "
                f"{selected['node'].node_id}"
            )

            return selected

        # ----------------------------------------------------
        # 3. Higher utilization score
        # ----------------------------------------------------

        max_utilization_score = max(
            item["utilization_score"]
            for item in albs_candidates
        )

        utilization_candidates = [

            item for item in albs_candidates

            if abs(
                item["utilization_score"]
                - max_utilization_score
            ) <= epsilon

        ]

        if len(utilization_candidates) == 1:

            selected = utilization_candidates[0]

            print("Tie-break criterion: Utilization Score")

            print(
                f"Tie-breaker selected: "
                f"{selected['node'].node_id}"
            )

            return selected

        # ----------------------------------------------------
        # 4. Lower Node ID
        # ----------------------------------------------------

        utilization_candidates.sort(

            key=lambda item: int(
                ''.join(
                    filter(
                        str.isdigit,
                        item["node"].node_id
                    )
                ) or 0
            )

        )

        selected = utilization_candidates[0]

        print("Tie-break criterion: Node ID")

        print(
            f"Tie-breaker selected: "
            f"{selected['node'].node_id}"
        )

        return selected
    
    # ========================================================
    # Allocate Job
    # ========================================================

    def allocate_job(self, job, selected_node, current_time):
        """
        Allocate a job and record its finish time.
        """

        if not selected_node.can_allocate(job):
            return False

        # Allocate resources
        selected_node.allocate(job)

        # Calculate finish time
        finish_time = current_time + job["predicted_runtime"]

        # Store running job
        self.running_jobs.append({

            "job": job,

            "node": selected_node,

            "finish_time": finish_time

        })

        return True
    
    def release_finished_jobs(self, current_time):
        """
        Release jobs that have completed.
        """

        finished = []

        for running in self.running_jobs:

            if running["finish_time"] <= current_time:

                running["node"].release(running["job"])

                finished.append(running)

        for job in finished:

            self.running_jobs.remove(job)

        return finished
# ============================================================
# Testing
# ============================================================

# if __name__ == "__main__":

#     from read_hpc2n import jobs
#     from workload_profiler import WorkloadProfiler

#     scheduler = AdaptiveScheduler()

#     # --------------------------------------------------------
#     # Build Workload Profile
#     # --------------------------------------------------------

#     profiler = WorkloadProfiler(jobs)

#     workload_profile = profiler.build_workload_profile()

#     # --------------------------------------------------------
#     # Example Job
#     # --------------------------------------------------------

#     job = jobs[0].copy()

#     # Temporary runtime prediction
#     job["predicted_runtime"] = job["runtime"]

#     # --------------------------------------------------------
#     # Adaptive Analysis
#     # --------------------------------------------------------

#     analysis = scheduler.analyze_job(
#         job,
#         workload_profile
#     )

#     feasible_nodes = scheduler.find_feasible_nodes(
#         job,
#         analysis["preferred_resource"]
#     )

#     evaluated_nodes = scheduler.evaluate_nodes(
#         job,
#         feasible_nodes
#     )

#     selected = scheduler.select_best_node(
#         evaluated_nodes
#     )

#     print()
#     print("=" * 70)
#     print("AEES ADAPTIVE SCHEDULER TEST")
#     print("=" * 70)

#     print()
#     print("Job ID             :", job["id"])
#     print("CPU Required       :", job["cpu"])
#     print("Predicted Runtime  :", job["predicted_runtime"])
#     print("Job Size           :", analysis["job_size"])
#     print("Runtime Class      :", analysis["runtime_class"])
#     print("Preferred Resource :", analysis["preferred_resource"])

#     print()

#     # print("{:<8} {:>10} {:>12} {:>12} {:>12}".format(
#     #     "Node",
#     #     "CPU Fit",
#     #     "Util",
#     #     "Runtime",
#     #     "AEES"
#     # ))

#     # print("{:<8} {:>10} {:>10} {:>10} {:>10} {:>10}".format(
#     #         "Node",
#     #         "CPU Fit",
#     #         "ALBS",
#     #         "RAS",
#     #         "Util",
#     #         "Runtime",
#     #         "AEES"
#     #     ))

#     print("{:<8} {:>10} {:>10} {:>10} {:>10} {:>10}".format(
#         "Node",
#         "ARS",
#         "ALBS",
#         "Util",
#         "RAS",
#         "AEES"
#     ))

#     print("-" * 70)

#     for item in evaluated_nodes:

#         # print("{:<8} {:>10.2f} {:>12.2f} {:>12.2f} {:>12.3f}".format(
#         #     item["node"].node_id,
#         #     item["cpu_fit_score"],
#         #     item["utilization_score"],
#         #     item["runtime_score"],
#         #     item["aees_score"]
#         # ))print("{:<8} {:>10.2f} {:>10.2f} {:>10.2f} {:>10.2f} {:>10.3f}".format(

#         print("{:<8} {:>8.2f} {:>8.2f} {:>8.2f} {:>8.2f} {:>8.3f}".format(
#             item["node"].node_id,
#             item["cpu_fit_score"],
#             item["load_balance_score"],
#             item["runtime_score"],
#             item["utilization_score"],
#             item["aees_score"]
#         ))

#     print()

#     if selected is not None:

#         scheduler.allocate_job(
#             job,
#             selected["node"]
#         )

#         print("Selected Node :", selected["node"].node_id)
#         print("AEES Score    :", round(selected["aees_score"], 3))

#     else:

#         print("No feasible node found.")

# Testing Job Allocation and Release

if __name__ == "__main__":

    from mit_supercloud_reader import MITSupercloudReader
    from mit_runtime_predictor import MITRuntimePredictor

    # --------------------------------------------------------
    # Load MIT jobs
    # --------------------------------------------------------

    reader = MITSupercloudReader(
        "scheduler_data.csv",
        "dcgm.csv"
    )

    mit_jobs = reader.build_jobs()

    scheduler = AdaptiveScheduler()

    predictor = MITRuntimePredictor(mit_jobs)

    # --------------------------------------------------------
    # Select ONE real MIT job manually
    # --------------------------------------------------------

    job = next(
        job.copy()
        for job in mit_jobs
        if job["id"] == 30582671978
    )

    # --------------------------------------------------------
    # Apply REAL runtime prediction
    # --------------------------------------------------------

    prediction = scheduler.apply_runtime_prediction(
        job,
        predictor
    )


    # --------------------------------------------------------
    # Manually provide prediction information
    # --------------------------------------------------------

    # job["predicted_runtime"] = 3.0
    # job["prediction_confidence"] = 0.80
    # job["prediction_uncertainty"] = 0.6
    # job["prediction_relative_uncertainty"] = 0.20
    # job["similar_jobs"] = 10
    # job["prediction_level"] = 1

    # --------------------------------------------------------
    # Display MIT job
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("REAL MIT RUNTIME PREDICTOR → AEES TEST")
    print("=" * 70)

    print()
    print("MIT Job:")
    print("ID:", job["id"])
    print("CPU:", job["cpu"])
    print("GPU:", job["gpu"])
    print("Resource Type:", job["resource_type"])
    print("Actual Runtime:", job["runtime"])

    print()
    print("Real Predictor Output:")
    print("Predicted Runtime:", job["predicted_runtime"])
    print("Confidence:", job["prediction_confidence"])
    print("Uncertainty:", job["prediction_uncertainty"])

    # --------------------------------------------------------
    # Analyze job with AEES
    # --------------------------------------------------------

    # analysis = scheduler.analyze_job(
    #     job,
    #     {
    #         "runtime_statistics": {
    #             "mean": job["predicted_runtime"],
    #             "std": job["prediction_uncertainty"]
    #         }
    #     }
    # )
    analysis = scheduler.analyze_job(
        job,
        {
            "runtime_statistics": {
                "q1": 1.0,
                "q3": 5.0
            }
        }
    )

    print()
    print("Job Analysis:")
    print(analysis)

    # --------------------------------------------------------
    # Determine resource type
    # --------------------------------------------------------

    resource_type = scheduler.determine_resource_type(job)

    print()
    print("Resource Type:", resource_type)

    # --------------------------------------------------------
    # Find feasible heterogeneous nodes
    # --------------------------------------------------------

    feasible_nodes = scheduler.find_feasible_nodes(
        job,
        resource_type
    )

    print()
    print("Feasible Nodes:")

    for node in feasible_nodes:
        print(
            node.node_id,
            "CPU:", node.available_cpu,
            "GPU:", node.available_gpu
        )

    # --------------------------------------------------------
    # Evaluate and select best node
    # --------------------------------------------------------

    # selected_node = scheduler.select_best_node(
    #     job,
    #     feasible_nodes
    # )
    evaluated_nodes = scheduler.evaluate_nodes(
        job,
        feasible_nodes
    )

    selected = scheduler.select_best_node(
        evaluated_nodes
    )

    print()
    print("Selected Node:", selected["node"].node_id)
    print("AEES Score:", round(selected["aees_score"], 3))

    print()
    print("=" * 70)
    print("MANUAL MIT JOB → AEES TEST COMPLETED")
    print("=" * 70)