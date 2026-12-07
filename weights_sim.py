"""
============================================================
AEES Simulation
File: weights_sim.py

Purpose:
    Sensitivity analysis of the AEES weights.

    The user's AdaptiveScheduler (adaptive_scheduler.py) combines
    the six policies with FIXED weights:

        AEES = 0.25 ARS + 0.18 ALBS + 0.12 Util
             + 0.18 RAS + 0.12 RPS  + 0.15 EAS

    WeightedScheduler is a copy of that scheduler for the
    simulation only. It lets the original code compute the six
    policy values, unchanged, and then adds them up again with
    OTHER weights. Nothing else changes: the same policies, the
    same feasibility check, the same tie-breaks
    (EAS, ALBS, Util, node number).

    adaptive_scheduler.py and policies.py are NOT modified.

Weight order everywhere in this file:
    ARS, ALBS, Util, RAS, RPS, EAS
============================================================
"""

from adaptive_scheduler import AdaptiveScheduler  # the user's scheduler (imported, never changed)

NAMES = ("ARS", "ALBS", "Util", "RAS", "RPS", "EAS")   # the six policies, in the order of the weights
KEYS = ("cpu_fit_score", "load_balance_score", "utilization_score",   # the keys under which
        "runtime_score", "rps_score", "eas_score")                     # calculate_aees_score returns them
ORIGINAL = (0.25, 0.18, 0.12, 0.18, 0.12, 0.15)  # the thesis weights (Equation 3.26)


def parse_weights(text):                          # "0.25,0.18,..." -> six floats that add up to 1
    parts = [float(x) for x in text.split(",")]   # split at the commas and read the numbers
    if len(parts) != 6:                           # exactly one weight per policy
        raise ValueError(f"need 6 weights ({', '.join(NAMES)}), got {len(parts)}")
    if any(w < 0 for w in parts):                 # a negative weight would punish a policy
        raise ValueError("weights must not be negative")
    total = sum(parts)                            # their sum
    if total <= 0:                                # all zero makes no score
        raise ValueError("at least one weight must be above 0")
    return tuple(w / total for w in parts)        # rescale so they add up to 1 (does not change the ranking)


def weights_text(w):                              # six weights -> "0.250,0.180,..." (for names and tables)
    return ",".join(f"{x:.3f}" for x in w)        # three decimals each


def shifted(i, delta):                            # the original weights with weight i changed by delta
    w = list(ORIGINAL)                            # start from the thesis weights
    w[i] = max(0.0, w[i] + delta)                 # change one weight (never below 0)
    total = sum(w)                                # new sum
    return tuple(x / total for x in w)            # rescale so the six weights add up to 1 again


class WeightedScheduler(AdaptiveScheduler):       # the user's scheduler with other weights
    """
    Identical to AdaptiveScheduler, except that the AEES score is
    the weighted sum of the six policy values with self.weights.
    With the original weights, the score is the same as before.
    """

    def __init__(self, weights=ORIGINAL):         # create it with six weights
        super().__init__()                        # everything the original scheduler sets up
        self.weights = tuple(weights)             # the weights to use (ARS, ALBS, Util, RAS, RPS, EAS)

    def calculate_aees_score(self, job, node):    # the six policy values and the new AEES score
        scores = super().calculate_aees_score(job, node)   # the ORIGINAL code computes the six values
        total = 0.0                               # the weighted sum, added up ...
        for w, k in zip(self.weights, KEYS):      # ... in the same order as adaptive_scheduler.py,
            total = total + w * scores[k]         # with plain additions (sum() may round differently)
        scores["aees_score"] = total              # the new AEES score
        return scores                            # evaluate_nodes and select_best_node use it unchanged