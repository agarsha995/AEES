"""
============================================================
AEES Simulation
File: cluster_scaled.py

Purpose:
    Larger versions of the user's 8-node cluster for the
    scaling experiment (16 and 32 nodes), as asked by
    Prof. Li in the meeting on 11 November 2026.

    The 8-node cluster of cluster_config.py is copied 2 or 4
    times. Every copy keeps the same node sizes and types, so
    the mix of CPU, GPU and hybrid nodes stays the same:

      8 nodes :   848 cores, 12 GPUs  (cluster_config.py)
      16 nodes: 1,696 cores, 24 GPUs  (2 copies)
      32 nodes: 3,392 cores, 48 GPUs  (4 copies)

    Nodes are numbered per type (CPU1..CPU8, GPU1..GPU4, ...),
    so the tie-break "lowest node number" of the original
    adaptive_scheduler.py works unchanged.

    cluster_config.py itself is NOT modified.

Usage:
    from cluster_scaled import scaled_cluster
    cluster = scaled_cluster(16)
============================================================
"""

from cluster_config import cluster as base_cluster   # the user's 8-node cluster (never modified)
from resource_model import Node, Cluster             # the user's node and cluster classes


def scaled_cluster(n_nodes):                      # builds a cluster with 8, 16 or 32 nodes
    base = list(base_cluster.nodes)               # the 8 original nodes, in their original order
    if n_nodes % len(base) != 0:                  # only whole copies keep the node mix the same
        raise ValueError(f"n_nodes must be a multiple of {len(base)} (got {n_nodes})")
    copies = n_nodes // len(base)                 # how many copies of the 8-node cluster
    if copies == 1:                               # 8 nodes: use the original cluster as it is
        return base_cluster
    counter = {}                                  # node type -> how many nodes of this type so far
    prefix = {"CPU": "CPU", "GPU": "GPU", "HYBRID": "HYB"}   # name prefix per node type
    by_type = {}                                  # node type -> list of new nodes (keeps type order)
    for c in range(copies):                       # every copy of the base cluster
        for n in base:                            # every original node
            counter[n.node_type] = counter.get(n.node_type, 0) + 1   # next number for this type
            new = Node(node_id=f"{prefix[n.node_type]}{counter[n.node_type]}",   # e.g. CPU5, GPU3, HYB4
                       node_type=n.node_type, total_cpu=n.total_cpu,
                       total_gpu=n.total_gpu, total_memory=n.total_memory)   # same size as the original
            by_type.setdefault(n.node_type, []).append(new)   # remember it under its type
    cluster = Cluster()                           # the new, larger cluster
    order = []                                    # node types in the order they first appear in the base
    for n in base:                                # walk through the original nodes
        if n.node_type not in order:              # a type not seen yet
            order.append(n.node_type)             # remember its position (CPU, GPU, HYBRID)
    for t in order:                               # all CPU nodes, then all GPU nodes, then all hybrid nodes
        for node in by_type[t]:                   # every node of this type
            cluster.add_node(node)                # add the node to the cluster
    return cluster                                # the larger cluster


def capacity(n_nodes):                            # capacity figures used by workload_builder.py
    nodes = scaled_cluster(n_nodes).nodes         # the nodes of the cluster
    return {
        "total_gpu": sum(n.total_gpu for n in nodes),                              # all GPUs
        "cpu_node_cores": sum(n.total_cpu for n in nodes if n.node_type == "CPU"), # cores of the CPU nodes
        "max_node_cpu": max(n.total_cpu for n in nodes),                           # largest node, cores
        "max_node_gpu": max(n.total_gpu for n in nodes),                           # largest node, GPUs
        "source": f"cluster_scaled.py ({n_nodes} nodes)",                         # where the figures came from
    }


if __name__ == "__main__":                        # quick check when started directly
    for k in (8, 16, 32):                         # every size used in the experiment
        c = scaled_cluster(k)                     # build it
        print(f"{k:3} nodes: {sum(n.total_cpu for n in c.nodes):5,} cores, "
              f"{sum(n.total_gpu for n in c.nodes):3} GPUs, "
              f"nodes {', '.join(n.node_id for n in c.nodes)}")   # summary line