"""
============================================================
AEES Resource Monitor
============================================================

Works with the existing resource_model.py.

Responsibilities:
    - Monitor Cluster / Node state
    - Check resource feasibility
    - Report CPU/GPU availability
    - Report CPU/GPU utilization
    - Allocate jobs through Node
    - Release jobs through Node

This module does NOT create nodes.
Nodes are defined by resource_model.py.
============================================================
"""


class ResourceMonitor:

    # ========================================================
    # Initialization
    # ========================================================

    def __init__(self, cluster):

        self.cluster = cluster


    # ========================================================
    # Get All Nodes
    # ========================================================

    def get_nodes(self):

        return self.cluster.nodes


    # ========================================================
    # Find Node
    # ========================================================

    def get_node(self, node_id):

        for node in self.cluster.nodes:

            if node.node_id == node_id:

                return node

        return None


    # ========================================================
    # Feasibility Check
    # ========================================================

    def is_feasible(self, node_id, job):

        node = self.get_node(node_id)

        if node is None:

            return False

        return node.can_allocate(job)


    # ========================================================
    # Get CPU Availability
    # ========================================================

    def available_cpu(self, node_id):

        node = self.get_node(node_id)

        if node is None:

            return 0

        return node.available_cpu


    # ========================================================
    # Get GPU Availability
    # ========================================================

    def available_gpu(self, node_id):

        node = self.get_node(node_id)

        if node is None:

            return 0

        return node.available_gpu


    # ========================================================
    # CPU Utilization
    # ========================================================

    def cpu_utilization(self, node_id):

        node = self.get_node(node_id)

        if node is None:

            return 0.0

        return node.utilization()


    # ========================================================
    # GPU Utilization
    # ========================================================

    def gpu_utilization(self, node_id):

        node = self.get_node(node_id)

        if node is None:

            return 0.0

        return node.gpu_utilization()


    # ========================================================
    # Allocate Job
    # ========================================================

    def allocate(self, node_id, job):

        node = self.get_node(node_id)

        if node is None:

            return False

        return node.allocate(job)


    # ========================================================
    # Release Job
    # ========================================================

    def release(self, node_id, job):

        node = self.get_node(node_id)

        if node is None:

            return False

        node.release(job)

        return True


    # ========================================================
    # Resource Snapshot
    # ========================================================

    def snapshot(self, node_id):

        node = self.get_node(node_id)

        if node is None:

            return None

        return {

            "node_id":
                node.node_id,

            "node_type":
                node.node_type,

            "total_cpu":
                node.total_cpu,

            "available_cpu":
                node.available_cpu,

            "total_gpu":
                node.total_gpu,

            "available_gpu":
                node.available_gpu,

            "cpu_utilization":
                node.utilization(),

            "gpu_utilization":
                node.gpu_utilization(),

            "status":
                node.status,

            "running_jobs":
                list(node.running_jobs)

        }


    # ========================================================
    # Display All Resources
    # ========================================================

    def display(self):

        print()
        print("=" * 60)
        print("AEES CURRENT RESOURCE STATE")
        print("=" * 60)

        for node in self.cluster.nodes:

            print()
            print(
                "Node:",
                node.node_id
            )

            print(
                "Type:",
                node.node_type
            )

            print(
                "CPU:",
                node.available_cpu,
                "/",
                node.total_cpu
            )

            print(
                "GPU:",
                node.available_gpu,
                "/",
                node.total_gpu
            )

            print(
                f"CPU Utilization: "
                f"{node.utilization():.2f}%"
            )

            print(
                f"GPU Utilization: "
                f"{node.gpu_utilization():.2f}%"
            )

            print(
                "Status:",
                node.status
            )