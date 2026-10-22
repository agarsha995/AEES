"""
============================================================
AEES Simulation
File: energy_sim.py

Purpose:
    Power model of the simulated cluster, used by simulator.py
    to compute the energy of every scheduling run.

    This file does NOT change energy_model.py (the user's
    existing utility module). It holds the power parameters of
    the simulation, each with its source.

Node power by state
-------------------
    AWAKE (busy or idle): base power
                          + busy cores x extra power per busy core
                          + busy GPUs  x extra power per busy GPU
    BOOT  (waking up)   : base power (nothing runs yet)
    SLEEP (powered down): sleep power (standby, e.g. the BMC)

    base power of a node = cores x base power per core
                         + GPUs  x GPU idle power

Parameters (main values; sensitivity values in brackets)
----------------------------------------------------------
    gpu_active_extra  181.0 W  A5000 measured: 199 W busy - 17.8 W idle
    gpu_idle           17.8 W  A5000 measured idle power
    core_active_extra   7.5 W  [15.6] Xeon Gold 6248: 150 W TDP / 20 cores
                               (MIT TX-GAIA CPU) [Xeon W-1390P: 125 W / 8]
    core_base           2.5 W  [1.65] TU Dresden Barnard nodes, idle
                               262.1 W (before tuning) [172.2 W after] for
                               104 cores, Ilsche et al. 2024
    sleep_power         9.0 W  [20] per node, SPARS simulator
                               (Amrizal et al.)
    suspend_time      600 s    [1800] idle time before a node sleeps,
                               Slurm power-saving guide example
    boot_time         600 s    [1800] wake-up time, 10-15 min typical
                               (Ohmura et al. 2022, cited in SPARS)

All values are given in watts (W) and seconds (s); energy is in
joules (J), reported in kWh (1 kWh = 3.6e6 J).
============================================================
"""

from dataclasses import dataclass, asdict         # a simple, printable container for the parameters


@dataclass                                        # the power parameters of one simulation run
class PowerParams:
    gpu_active_extra: float = 181.0               # W per busy GPU, above GPU idle power
    gpu_idle: float = 17.8                        # W per GPU (part of the node base power)
    core_active_extra: float = 7.5                # W per busy CPU core, above base power
    core_base: float = 2.5                        # W per core of the node base power
    sleep_power: float = 9.0                      # W per sleeping node
    suspend_time: float = 600.0                   # s a node must stay idle before it sleeps
    boot_time: float = 600.0                      # s a sleeping node needs to wake up

    def base_power(self, node):                   # W of an awake node with nothing running
        return node.total_cpu * self.core_base + node.total_gpu * self.gpu_idle

    def active_power(self, busy_cores, busy_gpus):   # W added by running jobs on a node
        return busy_cores * self.core_active_extra + busy_gpus * self.gpu_active_extra

    def as_dict(self):                            # the parameters as a dictionary (saved with the results)
        return asdict(self)


J_PER_KWH = 3.6e6                                 # joules in one kilowatt-hour