# # """
# # ============================================================
# # AEES Version 0.6
# # Adaptive Scheduling Module

# # File:
# # adaptive_scheduler.py

# # Purpose:
# # Implements the Adaptive Scheduler of AEES.

# # This version performs:

# # 1. Resource feasibility checking
# # 2. Candidate node identification

# # Node evaluation will be implemented in Part 3.2.

# # ============================================================
# # """

# # # Import the heterogeneous cluster
# # from cluster_config import cluster


# # class AdaptiveScheduler:

# #     """
# #     Adaptive Scheduler

# #     Responsible for finding nodes that are capable
# #     of executing an incoming job.
# #     """

# #     def __init__(self):

# #         # Reference to the cluster
# #         self.cluster = cluster

# #     # ========================================================
# #     # Find Feasible Nodes
# #     # ========================================================

# #     def find_feasible_nodes(self, job):

# #         """
# #         Find all nodes capable of executing the job.

# #         Input:
# #             job

# #         Output:
# #             list of feasible nodes
# #         """

# #         feasible_nodes = []

# #         for node in self.cluster.nodes:

# #             # Check CPU requirement
# #             if node.available_cpu >= job["cpu"]:

# #                 feasible_nodes.append(node)

# #         return feasible_nodes

# # # ============================================================
# # # Calculate Adaptive Score
# # # ============================================================

# # def calculate_adaptive_score(self, job, node):

# #     """
# #     Calculate the Adaptive Score for a feasible node.

# #     The score combines:

# #     1. Resource Availability
# #     2. CPU Utilization
# #     3. Runtime Suitability

# #     Returns
# #     -------
# #     Dictionary containing every score component.
# #     """

# #     # --------------------------------------------------------
# #     # Resource Availability
# #     # --------------------------------------------------------

# #     cpu_score = node.available_cpu / node.total_cpu

# #     # --------------------------------------------------------
# #     # CPU Utilization
# #     # --------------------------------------------------------

# #     utilization_score = 1.0 - node.cpu_utilization()

# #     # --------------------------------------------------------
# #     # Runtime Suitability
# #     # --------------------------------------------------------

# #     predicted_runtime = job["predicted_runtime"]

# #     runtime_score = 1 / (1 + (predicted_runtime / 100000))

# #     # --------------------------------------------------------
# #     # Adaptive Score
# #     # --------------------------------------------------------

# #     adaptive_score = (

# #         0.40 * cpu_score +

# #         0.30 * utilization_score +

# #         0.30 * runtime_score

# #     )

# #     return {

# #         "cpu_score": cpu_score,

# #         "utilization_score": utilization_score,

# #         "runtime_score": runtime_score,

# #         "adaptive_score": adaptive_score

# #     }

# # # ============================================================
# # # Evaluate Feasible Nodes
# # # ============================================================

# # def evaluate_nodes(self, job, feasible_nodes):

# #     """
# #     Evaluate every feasible node using the
# #     Adaptive Score.

# #     Parameters
# #     ----------
# #     job : dict
# #         Incoming HPC job.

# #     feasible_nodes : list
# #         Nodes that satisfy the job requirements.

# #     Returns
# #     -------
# #     list

# #         List of evaluated nodes sorted by
# #         Adaptive Score.
# #     """

# #     evaluated_nodes = []

# #     for node in feasible_nodes:

# #         # Calculate adaptive score
# #         scores = self.calculate_adaptive_score(job, node)

# #         evaluated_nodes.append({

# #             "node": node,

# #             "cpu_score": scores["cpu_score"],

# #             "utilization_score": scores["utilization_score"],

# #             "runtime_score": scores["runtime_score"],

# #             "adaptive_score": scores["adaptive_score"]

# #         })

# #     # --------------------------------------------------------
# #     # Sort from highest score to lowest
# #     # --------------------------------------------------------

# #     evaluated_nodes.sort(

# #         key=lambda x: x["adaptive_score"],

# #         reverse=True

# #     )

# #     return evaluated_nodes

# # # ============================================================
# # # Testing
# # # ============================================================

# # if __name__ == "__main__":

# #     scheduler = AdaptiveScheduler()

# #     # Example job
# #     job = {

# #         "id": 1,

# #         "cpu": 32,

# #         "predicted_runtime": 5000

# #     }

# #     nodes = scheduler.find_feasible_nodes(job)

# #     print()

# #     # print("=" * 60)
# #     print("FEASIBLE NODE SEARCH")
# #     print("=" * 60)

# #     print()

# #     print("Job ID :", job["id"])
# #     print("CPU Required :", job["cpu"])
# #     print()

# #     print("Feasible Nodes")

# #     print("---------------------------")

# #     for node in nodes:

# #         print(node.node_id)

# #     print("---------------------------")

   
# """
# ============================================================
# AEES Version 0.6
# Adaptive Scheduling Module

# File:
# adaptive_scheduler.py

# Purpose:
# Implements the Adaptive Scheduler of AEES.

# Current Features
# ----------------
# 1. Find feasible nodes
# 2. Calculate Adaptive Score
# 3. Evaluate feasible nodes

# Later Versions
# --------------
# 4. Select Best Node
# 5. Allocate Job
# 6. Update Resources

# ============================================================
# """

# # ============================================================
# # Import Cluster
# # ============================================================

# from cluster_config import cluster


# # ============================================================
# # Adaptive Scheduler
# # ============================================================

# class AdaptiveScheduler:

#     """
#     Adaptive Scheduler

#     Responsible for

#     1. Finding feasible nodes
#     2. Evaluating candidate nodes
#     3. Selecting the best node (later)
#     """

#     # ========================================================
#     # Constructor
#     # ========================================================

#     def __init__(self):

#         self.cluster = cluster


#     # ========================================================
#     # Find Feasible Nodes
#     # ========================================================

#     def find_feasible_nodes(self, job):

#         """
#         Find every node capable of executing
#         the incoming job.
#         """

#         feasible_nodes = []

#         for node in self.cluster.nodes:

#             if node.available_cpu >= job["cpu"]:

#                 feasible_nodes.append(node)

#         return feasible_nodes


#     # ========================================================
#     # Calculate Adaptive Score
#     # ========================================================

#     def calculate_adaptive_score(self, job, node):

#         """
#         Calculate the Adaptive Score
#         for one feasible node.
#         """

#         # ----------------------------------------------------
#         # CPU Availability Score
#         # ----------------------------------------------------

#         # cpu_score = node.available_cpu / node.total_cpu
#         cpu_score = job["cpu"] / node.total_cpu


#         # ----------------------------------------------------
#         # CPU Utilization Score
#         # ----------------------------------------------------

#         # utilization_score = 1.0 - node.cpu_utilization()
#         # utilization_score = 1.0 - node.utilization
#         # utilization_score = 1.0 - node.utilization()
#         utilization_score = 1.0 - (node.utilization() / 100.0)

#         # ----------------------------------------------------
#         # Runtime Score
#         # ----------------------------------------------------

#         predicted_runtime = job["predicted_runtime"]

#         runtime_score = 1 / (1 + (predicted_runtime / 100000))


#         # ----------------------------------------------------
#         # Final Adaptive Score
#         # ----------------------------------------------------

#         adaptive_score = (

#             0.40 * cpu_score +

#             0.30 * utilization_score +

#             0.30 * runtime_score

#         )


#         return {

#             "cpu_score": cpu_score,

#             "utilization_score": utilization_score,

#             "runtime_score": runtime_score,

#             "adaptive_score": adaptive_score

#         }


#     # ========================================================
#     # Evaluate Feasible Nodes
#     # ========================================================

#     def evaluate_nodes(self, job, feasible_nodes):

#         """
#         Evaluate every feasible node.

#         Returns
#         -------
#         List containing score information
#         for every node.
#         """

#         evaluated_nodes = []

#         for node in feasible_nodes:

#             scores = self.calculate_adaptive_score(job, node)

#             evaluated_nodes.append({

#                 "node": node,

#                 "cpu_score": scores["cpu_score"],

#                 "utilization_score": scores["utilization_score"],

#                 "runtime_score": scores["runtime_score"],

#                 "adaptive_score": scores["adaptive_score"]

#             })


#         # Sort by Adaptive Score

#         evaluated_nodes.sort(

#             key=lambda x: x["adaptive_score"],

#             reverse=True

#         )

#         return evaluated_nodes
    
# #     # ========================================================
# # # Select Best Node
# # # ========================================================

# # def select_best_node(self, evaluated_nodes, job):

# #     """
# #     Select the best node.

# #     If multiple nodes have the same Adaptive Score,
# #     apply the Resource Preservation Policy.
# #     """

# #     # Highest Adaptive Score
# #     highest_score = evaluated_nodes[0]["adaptive_score"]

# #     # Nodes having the highest score
# #     best_nodes = []

# #     for item in evaluated_nodes:

# #         if item["adaptive_score"] == highest_score:

# #             best_nodes.append(item)

# #     # ----------------------------------------------------
# #     # Only one best node
# #     # ----------------------------------------------------

# #     if len(best_nodes) == 1:

# #         return best_nodes[0]

# #     # ----------------------------------------------------
# #     # Resource Preservation Policy
# #     # ----------------------------------------------------

# #     print()
# #     print("Tie detected...")
# #     print("Applying Resource Preservation Policy")

# #     # CPU-only job
# #     for item in best_nodes:

# #         node = item["node"]

# #         if node.node_type == "CPU":

# #             print("Selected CPU node to preserve GPU resources.")

# #             return item

# #     # GPU job (later)
# #     # Hybrid job (later)

# #     # Fallback
# #     return best_nodes[0]


#     # ========================================================
#     # Select Best Node
#     # ========================================================

#     def select_best_node(self, evaluated_nodes, job):

#         """
#         Select the best node.

#         If multiple nodes have the same Adaptive Score,
#         apply the Resource Preservation Policy.
#         """

#         # Highest Adaptive Score
#         highest_score = evaluated_nodes[0]["adaptive_score"]

#         # Nodes having the highest score
#         best_nodes = []

#         for item in evaluated_nodes:

#             if item["adaptive_score"] == highest_score:

#                 best_nodes.append(item)

#         # ----------------------------------------------------
#         # Only one best node
#         # ----------------------------------------------------

#         if len(best_nodes) == 1:

#             return best_nodes[0]

#         # ----------------------------------------------------
#         # Resource Preservation Policy
#         # ----------------------------------------------------

#         print()
#         print("Tie detected...")
#         print("Applying Resource Preservation Policy")

#         # CPU-only job
#         for item in best_nodes:

#             node = item["node"]

#             if node.node_type == "CPU":

#                 print("Selected CPU node to preserve GPU resources.")

#                 return item

#         # Fallback
#         return best_nodes[0]
    
# # ============================================================
# # Testing
# # ============================================================

# if __name__ == "__main__":

#     scheduler = AdaptiveScheduler()

#     job = {

#         "id": 1,

#         "cpu": 32,

#         "predicted_runtime": 5000

#     }

#     feasible_nodes = scheduler.find_feasible_nodes(job)

#     evaluated_nodes = scheduler.evaluate_nodes(

#         job,

#         feasible_nodes

#     )

#     print()

#     print("=" * 70)
#     print("AEES ADAPTIVE SCHEDULER TEST")
#     print("=" * 70)

#     print()

#     print("{:<8} {:>10} {:>12} {:>12} {:>12}".format(

#         "Node",

#         "CPU",

#         "Util",

#         "Runtime",

#         "AEES"

#     ))

#     print("-" * 70)

#     for item in evaluated_nodes:

#         print(

#             "{:<8} {:>10.2f} {:>12.2f} {:>12.2f} {:>12.3f}".format(

#                 item["node"].node_id,

#                 item["cpu_score"],

#                 item["utilization_score"],

#                 item["runtime_score"],

#                 item["adaptive_score"]

#             )

#         )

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

        runtime = job["predicted_runtime"]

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
        Determine the preferred resource type.

        Version 0.6

        HPC2N contains CPU jobs only.

        Future versions will support

        • GPU jobs
        • Hybrid jobs
        """

        return "CPU"
    
    # ========================================================
    # Find Feasible Nodes
    # ========================================================

    def find_feasible_nodes(self, job, resource_type):

        """
        Find all feasible nodes for the incoming job.

        Parameters
        ----------
        job : dict

            Incoming HPC job.

        resource_type : str

            Preferred resource type
            (CPU / GPU / HYBRID)

        Returns
        -------
        feasible_nodes : list

            List of nodes capable of
            executing the job.
        """

        feasible_nodes = []

        # ----------------------------------------------------
        # Search Cluster
        # ----------------------------------------------------

        for node in self.cluster.nodes:

            # ----------------------------------------------
            # Resource Type Check
            # ----------------------------------------------

            if resource_type == "CPU":

                if node.node_type != "CPU":

                    continue

            elif resource_type == "GPU":

                if node.node_type != "GPU":

                    continue

            elif resource_type == "HYBRID":

                if node.node_type != "HYBRID":

                    continue

            # ----------------------------------------------
            # CPU Availability Check
            # ----------------------------------------------

            if node.available_cpu < job["cpu"]:

                continue

            # ----------------------------------------------
            # Node is Feasible
            # ----------------------------------------------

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

        # ----------------------------------------------------
        # 1. CPU Fitness
        #
        # Measures how well the job fits the node.
        # Smaller leftover CPUs give a higher score.
        # ----------------------------------------------------

        remaining_cpu = node.available_cpu - job["cpu"]

        cpu_fit_score = 1.0 - (remaining_cpu / node.total_cpu)

        cpu_fit_score = max(0.0, min(cpu_fit_score, 1.0))


        # ----------------------------------------------------
        # 2. Utilization Score
        #
        # Prefer nodes with lower utilization.
        # ----------------------------------------------------

        utilization_score = 1.0 - (node.utilization() / 100.0)

        utilization_score = max(0.0, min(utilization_score, 1.0))


        # ----------------------------------------------------
        # 3. Runtime Score
        #
        # Shorter predicted jobs receive slightly
        # higher priority.
        # ----------------------------------------------------

        runtime = job["predicted_runtime"]

        runtime_score = 1 / (1 + runtime / 100000)

        runtime_score = max(0.0, min(runtime_score, 1.0))


        # ----------------------------------------------------
        # AEES Score
        #
        # Version 0.6
        # ----------------------------------------------------

        aees_score = (

            0.50 * cpu_fit_score +

            0.20 * utilization_score +

            0.30 * runtime_score

        )


        return {

            "cpu_fit_score": cpu_fit_score,

            "utilization_score": utilization_score,

            "runtime_score": runtime_score,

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

                "utilization_score":
                    scores["utilization_score"],

                "runtime_score":
                    scores["runtime_score"],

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
        Select the node with the highest
        AEES Score.

        Parameters
        ----------
        evaluated_nodes : list

            Ranked list of evaluated nodes.

        Returns
        -------
        dict

            Best node and its score.
        """

        # ----------------------------------------------------
        # No feasible node
        # ----------------------------------------------------

        if len(evaluated_nodes) == 0:

            return None

        # ----------------------------------------------------
        # Highest AEES Score
        # ----------------------------------------------------

        best_node = evaluated_nodes[0]

        return best_node
    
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

if __name__ == "__main__":

    from read_hpc2n import jobs
    from workload_profiler import WorkloadProfiler

    scheduler = AdaptiveScheduler()

    # --------------------------------------------------------
    # Build Workload Profile
    # --------------------------------------------------------

    profiler = WorkloadProfiler(jobs)

    workload_profile = profiler.build_workload_profile()

    # --------------------------------------------------------
    # Example Job
    # --------------------------------------------------------

    job = jobs[0].copy()

    # Temporary runtime prediction
    job["predicted_runtime"] = job["runtime"]

    # --------------------------------------------------------
    # Adaptive Analysis
    # --------------------------------------------------------

    analysis = scheduler.analyze_job(
        job,
        workload_profile
    )

    feasible_nodes = scheduler.find_feasible_nodes(
        job,
        analysis["preferred_resource"]
    )

    evaluated_nodes = scheduler.evaluate_nodes(
        job,
        feasible_nodes
    )

    selected = scheduler.select_best_node(
        evaluated_nodes
    )

    print()
    print("=" * 70)
    print("AEES ADAPTIVE SCHEDULER TEST")
    print("=" * 70)

    print()
    print("Job ID             :", job["id"])
    print("CPU Required       :", job["cpu"])
    print("Predicted Runtime  :", job["predicted_runtime"])
    print("Job Size           :", analysis["job_size"])
    print("Runtime Class      :", analysis["runtime_class"])
    print("Preferred Resource :", analysis["preferred_resource"])

    print()

    print("{:<8} {:>10} {:>12} {:>12} {:>12}".format(
        "Node",
        "CPU Fit",
        "Util",
        "Runtime",
        "AEES"
    ))

    print("-" * 70)

    for item in evaluated_nodes:

        print("{:<8} {:>10.2f} {:>12.2f} {:>12.2f} {:>12.3f}".format(
            item["node"].node_id,
            item["cpu_fit_score"],
            item["utilization_score"],
            item["runtime_score"],
            item["aees_score"]
        ))

    print()

    if selected is not None:

        scheduler.allocate_job(
            job,
            selected["node"]
        )

        print("Selected Node :", selected["node"].node_id)
        print("AEES Score    :", round(selected["aees_score"], 3))

    else:

        print("No feasible node found.")