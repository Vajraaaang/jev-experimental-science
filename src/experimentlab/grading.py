"""Independent decision and forecast checks on a fixed set of public histories."""

import numpy as np
from scipy.special import ndtr

from .baselines import DecisionPlanner
from .envs import ScientistEnv
from .inference import Belief


def final_choices(task, config):
    """Score each possible final action with identical evaluation randomness."""
    options = []
    for i in range(36, 45):
        env = ScientistEnv(task, config)
        env.reset()
        env.step(i)
        result = env.private_result
        mse = result["final_mse"]
        dose = result["effort"]
        options.append(
            {"action": i, "mse": mse, "dose": dose, "loss": 100 * mse + config.effort_weight * dose}
        )
    best = min(row["loss"] for row in options)
    for row in options:
        row["best"] = row["loss"] <= best + 1e-12
    return options


def reference_check(task, bank, result, role, index):
    """Recompute scored prior/posterior forecasts and terminal choices from visible data."""
    env = ScientistEnv(task, bank.config)
    obs, _ = env.reset()
    rng = np.random.default_rng(991333000 + index)
    planner = DecisionPlanner(bank, draws=12)
    for step, action in enumerate(result["actions"]):
        belief = Belief(bank, obs["target"])
        for packet in obs["history"]:
            belief.update(packet)

        if role == "planner":
            # Tied actions can swap rank with small numerical changes across platforms.
            choice, details = planner.choose(obs, belief, rng, diagnostics=True)
            if choice != action:
                value = (
                    details["candidate_values"][str(action)]
                    if action < 36
                    else -float(belief.weights @ belief.losses[:, action - 36])
                )
                if abs(value - details["best_expected_value"]) > 1e-10:
                    raise ValueError("Planner action differs from the public evidence")

        if action >= 36:
            selected = belief.commitment()
            if (
                role == "probe"
                and belief.weights @ belief.losses[:, action - 36] > belief.risk() + 1e-10
            ):
                raise ValueError("Fixed-schedule final choice mismatch")
            return selected

        panel = list(env.actions[action].panel)
        means, cov = bank.observation_model(action, panel)
        se = np.sqrt(np.diagonal(cov, axis1=1, axis2=2) / obs["cohort_size"])
        threshold = obs["history"][0]["readouts"].mean(axis=0)[panel]
        probs = ndtr((means - threshold) / se)
        for j, node in enumerate(panel):
            row = result["forecasts"][2 * step + j]
            if (row["action_id"], row["node"]) != (action, node):
                raise ValueError("Forecast and assay do not match")
            expected = (probs[:, j].mean(), belief.weights @ probs[:, j])
            recorded = [row["probabilities"][name] for name in ("prior", "posterior")]
            if not np.allclose(expected, recorded, atol=1e-12, rtol=0):
                raise ValueError("Reference probability differs from recomputation")
        obs, *_ = env.step(action)
    raise ValueError("Missing terminal action")


def has_path(weights, action, node):
    """Follow nonzero edges from the perturbed inputs, using W[effect, cause]."""
    reached = set(np.flatnonzero(action.intervention))
    frontier = list(reached)
    while frontier:
        source = frontier.pop()
        for dest in np.flatnonzero(weights[:, source]):
            if dest not in reached:
                reached.add(dest)
                frontier.append(dest)
    return node in reached


def probe_event(case, row, bank):
    """A control for readouts that cannot change in response to the selected input."""
    cfg = bank.config
    action, node = row["action_id"], row["node"]
    # Only the public graph structure is available to the control.
    reachable = any(has_path(m.W, bank.actions[action], node) for m in bank.mechanisms)
    if cfg.offset_sd != 0 or cfg.readout_sd <= 0 or not np.allclose(bank.baseline_mean, 0.5):
        raise ValueError("Noise control requires a common baseline and readout noise only")
    noise = ndtr((0.5 - row["threshold"]) * np.sqrt(cfg.cultures) / cfg.readout_sd)
    probabilities = {k: row["probabilities"][k] for k in ("jev", "posterior", "prior", "chance")}
    probabilities["noise_control"] = 0.5 if reachable else float(noise)
    if not reachable and abs(noise - probabilities["posterior"]) > 1e-12:
        raise ValueError("Noise-only probability differs from the posterior")
    return dict(
        case=case,
        action=action,
        node=node,
        reachable=reachable,
        threshold=row["threshold"],
        observed_mean=row["observed_mean"],
        outcome=row["outcome"],
        **probabilities,
    )
