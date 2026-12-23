"""Public-history experiment selection; one common posterior final selector."""

import numpy as np

from .inference import hypothetical_posteriors


def fixed_identification(controls=(0, 1, 2, 3)):
    # dose .8, duration 6, outcome panel, stable catalogue v1
    return tuple((2 + 2 * c) * 4 + 3 for c in controls)


class DecisionPlanner:
    """One-step value of information with a fixed set of model hypotheses."""

    def __init__(self, bank, draws=12):
        self.bank, self.draws = bank, draws

    def choose(self, obs, belief, rng, diagnostics=False):
        commit = belief.commitment()
        current = -float(belief.risk())
        best_action, best = commit, current
        scores = {}
        # Identical random variates per candidate reduce comparison variance.
        seed = int(rng.integers(2**31))
        for a in range(36):
            if not obs["action_mask"][a]:
                continue
            weights, mass = hypothetical_posteriors(
                self.bank, belief, a, self.draws, np.random.default_rng(seed)
            )
            cost = self.bank.config.cost_weight * self.bank.actions[a].cost_ticks / 20
            score = -float(np.sum(mass * belief.risk(weights))) - cost
            scores[str(a)] = score
            if score > best + 1e-10:
                best_action, best = a, score
        diag = {"current_value": current, "best_expected_value": best, "candidate_values": scores}
        return (best_action, diag) if diagnostics else best_action
