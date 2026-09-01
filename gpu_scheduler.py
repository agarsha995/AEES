"""
============================================================
AEES GPU Scheduler
============================================================

Purpose:
    GPU-specific resource handling for the AEES framework.

Responsibilities:
    - Identify GPU-capable nodes
    - Check GPU job feasibility
    - Find feasible GPU candidates
    - Allocate GPU jobs
    - Release GPU jobs
    - Support single-GPU and multi-GPU jobs

This module does NOT:
    - calculate AEES scores
    - perform AEES aggregation
    - calculate energy scores
    - define the cluster

Those responsibilities belong to other AEES modules.

Uses:
    resource_model.py
    resource_monitor.py
============================================================
"""


class GPUScheduler:

    # ========================================================
    # Initialization
    # ========================================================

    def __init__(self, resource_monitor):

        self.resource_monitor = resource_monitor


    # ========================================================
    # Get GPU-Capable Nodes
    # ========================================================

    def get_gpu_nodes(self):

        """
        Return all nodes that contain at least one GPU.
        """

        gpu_nodes = []

        for node in self.resource_monitor.get_nodes():

            if node.total_gpu > 0:

                gpu_nodes.append(node)

        return gpu_nodes


    # ========================================================
    # Check GPU Job
    # ========================================================

    def is_gpu_job(self, job):

        """
        Returns True if the job requires one or more GPUs.
        """

        required_gpu = job.get(
            "gpu",
            0
        )

        return required_gpu > 0


    # ========================================================
    # Check GPU Feasibility
    # ========================================================

    def is_feasible(self, node_id, job):

        """
        Check whether a GPU job can run on a specific node.
        """

        if not self.is_gpu_job(job):

            return False

        return self.resource_monitor.is_feasible(
            node_id,
            job
        )


    # ========================================================
    # Find Feasible GPU Nodes
    # ========================================================

    def get_feasible_nodes(self, job):

        """
        Return GPU-capable nodes that can accommodate
        the requested GPU job.
        """

        feasible_nodes = []

        for node in self.get_gpu_nodes():

            if self.is_feasible(
                node.node_id,
                job
            ):

                feasible_nodes.append(node)

        return feasible_nodes


    # ========================================================
    # GPU Availability
    # ========================================================

    def available_gpus(self, node_id):

        """
        Return the number of GPUs currently available
        on a node.
        """

        return self.resource_monitor.available_gpu(
            node_id
        )


    # ========================================================
    # Allocate GPU Job
    # ========================================================

    def allocate(self, node_id, job):

        """
        Allocate a GPU job to a selected node.

        Returns:
            True  -> allocation successful
            False -> allocation failed
        """

        if not self.is_gpu_job(job):

            return False

        if not self.is_feasible(
            node_id,
            job
        ):

            return False

        return self.resource_monitor.allocate(
            node_id,
            job
        )


    # ========================================================
    # Release GPU Job
    # ========================================================

    def release(self, node_id, job):

        """
        Release GPU resources after job completion.
        """

        if not self.is_gpu_job(job):

            return False

        return self.resource_monitor.release(
            node_id,
            job
        )


    # ========================================================
    # GPU Resource Information
    # ========================================================

    def get_gpu_state(self, node_id):

        """
        Return the current GPU state of a node.
        """

        node = self.resource_monitor.get_node(
            node_id
        )

        if node is None:

            return None

        if node.total_gpu <= 0:

            return None

        return {

            "node_id":
                node.node_id,

            "node_type":
                node.node_type,

            "total_gpu":
                node.total_gpu,

            "available_gpu":
                node.available_gpu,

            "gpu_utilization":
                self.resource_monitor.gpu_utilization(
                    node_id
                ),

            "status":
                node.status
        }


    # ========================================================
    # Display GPU Resources
    # ========================================================

    def display_gpu_resources(self):

        """
        Display the current state of all GPU nodes.
        """

        print()
        print("=" * 60)
        print("AEES GPU RESOURCE STATE")
        print("=" * 60)

        for node in self.get_gpu_nodes():

            state = self.get_gpu_state(
                node.node_id
            )

            print()
            print(
                "GPU Node          :",
                state["node_id"]
            )

            print(
                "Node Type         :",
                state["node_type"]
            )

            print(
                "Total GPU         :",
                state["total_gpu"]
            )

            print(
                "Available GPU     :",
                state["available_gpu"]
            )

            print(
                f"GPU Utilization   : "
                f"{state['gpu_utilization']:.2f}%"
            )

            print(
                "Status             :",
                state["status"]
            )