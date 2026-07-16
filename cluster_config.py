"""
============================================================
AEES Version 0.6
Adaptive Scheduling Module

File:
cluster_config.py

Purpose:
Creates the heterogeneous HPC cluster used by AEES.

This file contains only the cluster configuration.

The scheduler is completely independent of this file.
============================================================
"""

# Import the resource model
from resource_model import Node, Cluster


# ============================================================
# Create HPC Cluster
# ============================================================

cluster = Cluster()


# ============================================================
# CPU Nodes
# ============================================================

# cluster.add_node(

#     Node(

#         node_id="CPU1",

#         node_type="CPU",

#         total_cpu=32,

#         total_gpu=0,

#         total_memory=128

#     )

# )

# cluster.add_node(

#     Node(

#         node_id="CPU2",

#         node_type="CPU",

#         total_cpu=64,

#         total_gpu=0,

#         total_memory=256

#     )

# )


# # ============================================================
# # GPU Nodes
# # ============================================================

# cluster.add_node(

#     Node(

#         node_id="GPU1",

#         node_type="GPU",

#         total_cpu=32,

#         total_gpu=2,

#         total_memory=256

#     )

# )

# cluster.add_node(

#     Node(

#         node_id="GPU2",

#         node_type="GPU",

#         total_cpu=64,

#         total_gpu=4,

#         total_memory=512

#     )

# )


# # ============================================================
# # Hybrid Nodes
# # ============================================================

# cluster.add_node(

#     Node(

#         node_id="HYB1",

#         node_type="HYBRID",

#         total_cpu=64,

#         total_gpu=2,

#         total_memory=512

#     )

# )

# ============================================================
# CPU Nodes
# ============================================================

cluster.add_node(Node(
    node_id="CPU1",
    node_type="CPU",
    total_cpu=32,
    total_gpu=0,
    total_memory=128
))

cluster.add_node(Node(
    node_id="CPU2",
    node_type="CPU",
    total_cpu=64,
    total_gpu=0,
    total_memory=256
))

cluster.add_node(Node(
    node_id="CPU3",
    node_type="CPU",
    total_cpu=96,
    total_gpu=0,
    total_memory=512
))

cluster.add_node(Node(
    node_id="CPU4",
    node_type="CPU",
    total_cpu=128,
    total_gpu=0,
    total_memory=512
))


# ============================================================
# GPU Nodes
# ============================================================

cluster.add_node(Node(
    node_id="GPU1",
    node_type="GPU",
    total_cpu=64,
    total_gpu=2,
    total_memory=512
))

cluster.add_node(Node(
    node_id="GPU2",
    node_type="GPU",
    total_cpu=96,
    total_gpu=4,
    total_memory=512
))


# ============================================================
# Hybrid Nodes
# ============================================================

cluster.add_node(Node(
    node_id="HYB1",
    node_type="HYBRID",
    total_cpu=128,
    total_gpu=2,
    total_memory=1024
))

cluster.add_node(Node(
    node_id="HYB2",
    node_type="HYBRID",
    total_cpu=240,
    total_gpu=4,
    total_memory=1024
))

# ============================================================
# Test Cluster Configuration
# ============================================================

if __name__ == "__main__":

    cluster.display()