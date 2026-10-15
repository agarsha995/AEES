"""
============================================================
AEES Energy Model
============================================================

Purpose:
    Provides energy and power calculations for AEES.

Responsibilities:
    - Store GPU power information
    - Store GPU energy information
    - Calculate energy from power and execution time
    - Calculate energy efficiency
    - Produce a normalized energy score

This module does NOT make scheduling decisions.

Real MIT/DCGM measurements will be connected during
end-to-end AEES integration.
============================================================
"""
import math

class EnergyModel:

    # ========================================================
    # Initialization
    # ========================================================

    def __init__(self):

        self.gpu_data = {}


    # ========================================================
    # Register GPU Metrics
    # ========================================================

    def register_gpu(
        self,
        gpu_id,
        power_watts=None,
        energy_joules=None,
        utilization_percent=None
    ):

        """
        Store GPU power, energy and utilization information.
        """

        self.gpu_data[gpu_id] = {

            "power_watts":
                power_watts,

            "energy_joules":
                energy_joules,

            "utilization_percent":
                utilization_percent
        }


    # ========================================================
    # Get GPU Metrics
    # ========================================================

    def get_gpu_metrics(self, gpu_id):

        return self.gpu_data.get(gpu_id)


    # ========================================================
    # Calculate Energy
    # ========================================================

    # def calculate_energy(
    #     self,
    #     power_watts,
    #     execution_time_seconds
    # ):

    #     """
    #     Calculate energy consumption.

    #     Energy = Power × Time

    #     Returns:
    #         Joules
    #     """

    #     if power_watts is None:
    #         return None

    #     if execution_time_seconds is None:
    #         return None

    #     if power_watts < 0:
    #         return None

    #     if execution_time_seconds < 0:
    #         return None

    #     return (
    #         power_watts
    #         * execution_time_seconds
    #     )
    def calculate_energy(self, power_watts, execution_time_seconds):

        if power_watts is None or execution_time_seconds is None:
            return None

        try:
            power_watts = float(power_watts)
            execution_time_seconds = float(execution_time_seconds)
        except (ValueError, TypeError):
            return None

        if not math.isfinite(power_watts):
            return None

        if not math.isfinite(execution_time_seconds):
            return None

        if power_watts < 0 or execution_time_seconds < 0:
            return None

        return power_watts * execution_time_seconds


    # ========================================================
    # Joules to kWh
    # ========================================================

    # def joules_to_kwh(self, energy_joules):

    #     """
    #     Convert Joules to kilowatt-hours.
    #     """

    #     if energy_joules is None:
    #         return None

    #     return energy_joules / 3_600_000
    def joules_to_kwh(self, energy_joules):

        if energy_joules is None:
            return None

        try:
            energy_joules = float(energy_joules)
        except (ValueError, TypeError):
            return None

        if not math.isfinite(energy_joules):
            return None

        if energy_joules < 0:
            return None

        return energy_joules / 3_600_000


    # ========================================================
    # Energy Efficiency
    # ========================================================

    def energy_efficiency(
        self,
        useful_work,
        energy_joules
    ):

        """
        Calculate useful work per Joule.

        Higher value means better energy efficiency.
        """

        if useful_work is None:
            return None

        if energy_joules is None:
            return None

        if energy_joules <= 0:
            return None

        if useful_work < 0:
            return None

        return (
            useful_work
            / energy_joules
        )


    # ========================================================
    # Energy Score
    # ========================================================

    def energy_score(
        self,
        power_watts,
        max_power_watts
    ):

        """
        Produce a normalized energy score.

        Lower power consumption gives a higher score.

        Score range:
            0.0 - 1.0
        """

        if power_watts is None:
            return 0.0

        if max_power_watts is None:
            return 0.0

        if max_power_watts <= 0:
            return 0.0

        if power_watts < 0:
            return 0.0

        if power_watts > max_power_watts:
            power_watts = max_power_watts

        score = (

            1.0
            - (
                power_watts
                / max_power_watts
            )

        )

        return max(
            0.0,
            min(1.0, score)
        )


    # ========================================================
    # GPU Energy Summary
    # ========================================================

    def summary(self, gpu_id):

        metrics = self.get_gpu_metrics(
            gpu_id
        )

        if metrics is None:
            return None

        return {

            "gpu_id":
                gpu_id,

            "power_watts":
                metrics["power_watts"],

            "energy_joules":
                metrics["energy_joules"],

            "utilization_percent":
                metrics[
                    "utilization_percent"
                ]
        }