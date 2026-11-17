"""
============================================================
AEES Simulation
File: baselines_sim.py

Purpose:
    Simplified versions of the three reference approaches, so
    that AEES can be compared with them in the same simulator,
    on the same workloads and the same cluster. Each one keeps
    the core idea of its paper and leaves out what does not fit
    a batch cluster (workflows, training, GPU-count selection).

    UARP-style  (Choi & Oh 2026)
        Queue: EASY backfilling.  Node: first-fit.
        Estimate: prediction + a per-job safety margin taken from
        that job's own uncertainty, never below 20% of the
        prediction (UARP: "20% baseline protection"), and never
        above the user's limit:
            estimate = min(T + max(0.2 T, 2 u), user limit)

    ASA-style   (Souza et al. 2024)
        Queue: EASY backfilling.  Node: first-fit.
        Estimate: prediction x a factor chosen by ASA's own
        learning rule (Algorithm 1 of the paper): a probability
        vector over fixed candidate factors, sampled per job,
        0/1 loss (0 if the sampled factor was the best candidate
        for that job, 1 otherwise), losses collected per round
        until one action exceeds 1, then
            p_a <- p_a * exp(-gamma_t * loss_a) / N,
            gamma_t = 1 / sqrt(t)   (non-increasing).
        One learner per job source (MIT / HPC2N), like ASA's
        learner per job geometry.

    EcoSched-style (Zheng et al. 2026)
        Queue: EASY backfilling with the users' limits (no
        prediction).  Node: energy-aware: prefer nodes that are
        already busy, then awake, then waking, then asleep; among
        those, the node left fullest after placement (packing,
        so that other nodes become empty and can sleep).

    None of the original files is changed. The policies are used
    through simulator.py:  --policy uarp-style | asa-style |
    ecosched-style
============================================================
"""

import math                                       # exp() and sqrt() for the ASA update
import random                                     # ASA samples a factor per job

from policies_sim import EASY, FreeView, ordered_nodes   # the EASY logic and helpers (unchanged)

POWER_TIER = {"AWAKE": 1, "BOOT": 2, "SLEEP": 3}  # EcoSched-style: busy awake = 0, empty awake = 1, ...


# ============================================================
# Common base: EASY with an exchangeable estimate and node rule
# ============================================================

class EASYVariant(EASY):                          # EASY with hooks for the estimate and the node choice
    """
    The EASY algorithm of policies_sim.EASY, step for step, with
    two exchangeable parts:
        current_estimate(job)  how long the job is planned to run
        choose(job, nodes)     which of the allowed nodes it gets
    The estimate of a job is fixed when it starts.
    """

    def __init__(self, unlimited_estimate):       # create the variant
        super().__init__(unlimited_estimate)      # EASY part (reservation logic, unlimited cap)

    def user_cap(self, job):                      # the user's limit, or the cap for jobs without one
        est = job.get("user_estimate")            # the user's own estimate (may be None)
        return self.unlimited_estimate if est is None else est   # no estimate -> the cap

    def current_estimate(self, job):              # planned runtime of a job that has not started
        return self.user_cap(job)                 # default: like EASY

    def estimate(self, job):                      # used by the EASY reservation logic
        est = job.get("aees_estimate")            # fixed when the job started ...
        return est if est is not None else self.current_estimate(job)   # ... otherwise computed now

    def choose(self, job, nodes, free):           # node rule: first-fit by default
        for node in nodes:                        # nodes in the given order
            if free.can_place(job, node):         # the first one that fits
                return node                       # the first node that fits
        return None                               # none fits

    def select(self, now, queue, cluster, running):   # EASY, with the two hooks
        free = FreeView(cluster)                  # snapshot of the free resources
        decisions = []                            # (job, node) pairs to start
        queue = iter(queue)                       # walk through the queue once, in arrival order

        head = None                               # Step 1: FCFS starts from the head of the queue
        for job in queue:                         # jobs in arrival order
            node = self.choose(job, ordered_nodes(cluster), free)   # node for this job
            if node is None:                      # does not fit anywhere right now:
                head = job                        # this is the blocked head job
                break                             # stop the FCFS part here
            self._take(job, node, free, decisions)   # start it
        if head is None:                          # every waiting job could start
            return decisions                      # then nothing more to do

        res = self.reservation(head, now, cluster, running, decisions, free)   # Step 2: reservation
        if res is None:                           # no reservation possible
            return decisions                      # only start what step 1 decided
        shadow, rnode, extra_cpu, extra_gpu = res # reserved time, node and leftover resources
        self.first_shadow.setdefault(head["id"], shadow)   # first promise (for the metrics)
        self.first_reserved_node.setdefault(head["id"], rnode.node_id)   # node of that promise

        for job in queue:                         # Step 3: backfilling
            if max(free.cpu.values()) == 0:       # no free core anywhere
                break                             # nothing left to fill
            ends_by = now + self.current_estimate(job) <= shadow   # done before the reserved time?
            may_use_rnode = ends_by or (job["cpu"] <= extra_cpu and job["gpu"] <= extra_gpu)   # may it use the reserved node?
            allowed = [n for n in ordered_nodes(cluster) if n is not rnode or may_use_rnode]   # allowed nodes
            node = self.choose(job, allowed, free)   # node rule among them
            if node is None:                      # no allowed node fits
                continue                          # it keeps waiting; next job
            if node is rnode and not ends_by:     # it uses the head job's leftover resources
                extra_cpu -= job["cpu"]           # fewer leftover cores remain
                extra_gpu -= job["gpu"]           # fewer leftover GPUs remain
            job["backfilled"] = True              # mark it (for the metrics)
            self._take(job, node, free, decisions)   # start it
        return decisions                          # hand the decisions to the simulator

    def _take(self, job, node, free, decisions):  # plan one start
        job["aees_estimate"] = self.current_estimate(job)   # fix its estimate (recorded in the results)
        free.take(job, node)                      # keep the snapshot in step
        decisions.append((job, node))             # start this job on this node


# ============================================================
# UARP-style
# ============================================================

class UARPStyle(EASYVariant):                     # per-job safety margin from the job's own uncertainty
    """estimate = min(T + max(0.2 T, 2 u), user limit); first-fit placement."""   # the rule in one line

    FLOOR = 0.20                                  # minimum margin: 20% of the prediction
    K = 2.0                                       # margin in units of the job's uncertainty u

    def __init__(self, unlimited_estimate):       # create the policy
        super().__init__(unlimited_estimate)      # EASY part
        self.name = "UARP-style (EASY + per-job uncertainty margin, first-fit)"   # name in the results

    def current_estimate(self, job):              # prediction + per-job margin, capped by the user
        t = job["predicted_runtime"]              # the prediction (s)
        u = job.get("prediction_uncertainty", 0.0) or 0.0   # spread of the similar jobs (s)
        margin = max(self.FLOOR * t, self.K * u)  # the larger of 20% and 2 u
        return max(1.0, min(t + margin, self.user_cap(job)))   # never above the user's limit


# ============================================================
# ASA-style
# ============================================================

class ASALearner:                                 # ASA's Algorithm 1 for one job source
    """Probability vector over candidate factors, 0/1 loss, rounds, exponential update."""   # ASA's Algorithm 1 in one line

    def __init__(self, n_actions):                # start: all actions equally likely
        self.p = [1.0 / n_actions] * n_actions    # probability of each candidate
        self.loss = [0.0] * n_actions             # losses collected in the current round
        self.t = 1                                # round number

    def update(self, action, lost):               # record the loss of the action used for one job
        self.loss[action] += lost                 # add it to this round
        if max(self.loss) > 1:                    # round finished (Algorithm 1, line 3)
            gamma = 1.0 / math.sqrt(self.t)       # non-increasing learning rate
            w = [p * math.exp(-gamma * l) for p, l in zip(self.p, self.loss)]   # line 7
            total = sum(w)                        # normalising factor N
            self.p = [x / total for x in w]       # new probabilities
            self.loss = [0.0] * len(self.p)       # next round starts empty
            self.t += 1                           # next round


class ASAStyle(EASYVariant):                      # ASA's adaptive rule applied to the runtime margin
    """estimate = min(T x f, user limit), f sampled from ASA's learned distribution; first-fit."""   # the rule in one line

    FACTORS = [1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0]   # candidate margin factors (the "actions")

    def __init__(self, unlimited_estimate, seed=1):   # create the policy
        super().__init__(unlimited_estimate)      # EASY part
        self.rng = random.Random(seed)            # fixed seed: every run is reproducible
        self.learners = {}                        # one learner per job source (MIT, HPC2N)
        self.name = "ASA-style (EASY + ASA-learned margin, first-fit)"   # name in the results

    def learner(self, source):                    # the learner of one source
        if source not in self.learners:           # first job of this source?
            self.learners[source] = ASALearner(len(self.FACTORS))   # create its learner
        return self.learners[source]              # the learner of this source

    def action(self, job):                        # the factor index of a job, sampled once
        if "asa_action" not in job:               # not chosen yet
            p = self.learner(job["source"]).p     # current probabilities of the job's source
            job["asa_action"] = self.rng.choices(range(len(p)), weights=p)[0]   # sample (exploration)
        return job["asa_action"]                  # the chosen factor (index)

    def current_estimate(self, job):              # prediction x sampled factor, capped by the user
        f = self.FACTORS[self.action(job)]        # the factor of this job
        return max(1.0, min(job["predicted_runtime"] * f, self.user_cap(job)))   # never above the user's limit

    def on_complete(self, job, now):              # called by the simulator when a job finishes
        if "asa_action" not in job:               # (should not happen; nothing to learn)
            return                                # nothing to learn
        ratio = job["runtime"] / max(job["predicted_runtime"], 1.0)   # how much longer than predicted
        best = next((i for i, f in enumerate(self.FACTORS) if f >= ratio), len(self.FACTORS) - 1)   # best action
        a = job["asa_action"]                     # the action that was used
        self.learner(job["source"]).update(a, 0.0 if a == best else 1.0)   # 0/1 loss (ASA eq. 3)


# ============================================================
# EcoSched-style
# ============================================================

class EcoSchedStyle(EASYVariant):                 # energy-aware placement without prediction
    """Users' limits; node: busy awake > empty awake > waking > asleep, then fullest after placement."""   # the rule in one line

    def __init__(self, unlimited_estimate):       # create the policy
        super().__init__(unlimited_estimate)      # EASY part (users' limits)
        self.name = "EcoSched-style (EASY + energy-aware packing)"   # name in the results

    @staticmethod                                 # does not need the policy object
    def tier(node):                               # power preference of a node
        state = getattr(node, "power_state", "AWAKE")   # without power saving: always awake
        if state == "AWAKE" and node.running_jobs:      # already running something
            return 0                              # best: adds only the job's own power
        return POWER_TIER[state]                  # empty awake, waking, asleep

    def choose(self, job, nodes, free):           # the energy-aware node rule
        fit = [n for n in nodes if free.can_place(job, n)]   # nodes the job fits on
        if not fit:                               # the job fits nowhere
            return None                           # no node
        def left(n):                              # share of the node left free after placement
            c = (free.cpu[n.node_id] - job["cpu"]) / n.total_cpu   # free share of cores after placement
            g = (free.gpu[n.node_id] - job["gpu"]) / n.total_gpu if n.total_gpu else 0.0   # free share of GPUs after placement
            return c + g                          # smaller = fuller
        order = {n.node_id: i for i, n in enumerate(nodes)}   # stable tie-break: given order
        return min(fit, key=lambda n: (self.tier(n), left(n), order[n.node_id]))   # best node


BASELINES = {                                     # the policies, by name for --policy
    "uarp-style": UARPStyle,                      # --policy uarp-style
    "asa-style": ASAStyle,                        # --policy asa-style
    "ecosched-style": EcoSchedStyle,              # --policy ecosched-style
}                                                 # end of the list