"""
============================================================
AEES Version 0.6
Adaptive Scheduling Module

File:
resource_model.py

Purpose:
Defines the resource model used by the AEES framework.

This module DOES NOT define any HPC cluster.

It only defines:

1. Compute Node
2. HPC Cluster

The actual cluster configuration is created separately.
============================================================
"""


# ============================================================
# Compute Node
# ============================================================

class Node:

    """
    Generic computing node.

    A node may represent

    - CPU node
    - GPU node
    - Hybrid node

    depending on its configuration.
    """

    def __init__(
        self,
        node_id,
        node_type,
        total_cpu,
        total_gpu,
        total_memory
    ):

        # ----------------------------------------------------
        # Basic Information
        # ----------------------------------------------------

        self.node_id = node_id

        self.node_type = node_type

        # ----------------------------------------------------
        # Hardware Capacity
        # ----------------------------------------------------

        self.total_cpu = total_cpu

        self.total_gpu = total_gpu

        self.total_memory = total_memory

        # ----------------------------------------------------
        # Available Resources
        # ----------------------------------------------------

        self.available_cpu = total_cpu

        self.available_gpu = total_gpu

        self.available_memory = total_memory

        # ----------------------------------------------------
        # Runtime Information
        # ----------------------------------------------------

        self.running_jobs = []

        self.status = "IDLE"

    # ========================================================
    # Check Resource Availability
    # ========================================================

    def can_allocate(self, job):

        """
        Returns True if the node has sufficient
        CPU and GPU resources for the job.
        """

        required_cpu = job.get("cpu", 0)
        required_gpu = job.get("gpu", 0)

        # CPU feasibility
        if self.available_cpu < required_cpu:
            return False

        # GPU feasibility
        if self.available_gpu < required_gpu:
            return False

        return True


    # ========================================================
    # Allocate Job
    # ========================================================

    def allocate(self, job):

        """
        Allocate CPU and GPU resources to a job.
        """

        required_cpu = job.get("cpu", 0)
        required_gpu = job.get("gpu", 0)

        if not self.can_allocate(job):
            return False

        self.available_cpu -= required_cpu
        self.available_gpu -= required_gpu

        self.running_jobs.append(job["id"])

        self.status = "BUSY"

        return True


    # ========================================================
    # Release Job
    # ========================================================

    def release(self, job):

        """
        Release CPU and GPU resources after
        job completion.
        """

        required_cpu = job.get("cpu", 0)
        required_gpu = job.get("gpu", 0)

        self.available_cpu += required_cpu
        self.available_gpu += required_gpu

        if job["id"] in self.running_jobs:

            self.running_jobs.remove(job["id"])

        if len(self.running_jobs) == 0:

            self.status = "IDLE"


    # ========================================================
    # CPU Utilization
    # ========================================================

    def utilization(self):

        """
        Returns current CPU utilization (%)
        """

        used = self.total_cpu - self.available_cpu

        return (used / self.total_cpu) * 100

    def gpu_utilization(self):

        """
        Returns current GPU utilization (%).
        """

        if self.total_gpu == 0:
            return 0.0

        used = self.total_gpu - self.available_gpu

        return (used / self.total_gpu) * 100


    # ========================================================
    # Display Information
    # ========================================================

    def display(self):

        # print("--------------------------------------")

        print("Node ID           :", self.node_id)

        print("Node Type         :", self.node_type)

        print("Total CPU         :", self.total_cpu)

        print("Available CPU     :", self.available_cpu)

        print("Total GPU         :", self.total_gpu)

        print("Available GPU     :", self.available_gpu)

        print("Memory (GB)       :", self.total_memory)

        print("Status            :", self.status)

        print("Running Jobs      :", self.running_jobs)

        print(f"CPU Utilization   : {self.utilization():.2f}%")

        print("--------------------------------------")


# ============================================================
# HPC Cluster
# ============================================================

class Cluster:

    """
    Represents a heterogeneous HPC cluster.

    The cluster may contain

    - CPU Nodes
    - GPU Nodes
    - Hybrid Nodes

    in any quantity.
    """

    def __init__(self):

        self.nodes = []


    # ========================================================
    # Add Node
    # ========================================================

    def add_node(self, node):

        self.nodes.append(node)


    # ========================================================
    # Number of Nodes
    # ========================================================

    def total_nodes(self):

        return len(self.nodes)


    # ========================================================
    # Display Cluster
    # ========================================================

    def display(self):

        print()

        

        print("AEES HETEROGENEOUS HPC CLUSTER")

        print("=" * 60)

        print()

        for node in self.nodes:

            node.display()