"""Rebuild Jev's public decision and forecast prompts for the synthetic task.

The strings are part of the recorded experiment. The injected callable receives
one plain JSON object per request and returns a decoded response object.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .envs import PilotConfig, ScientistEnv
from .study import MODEL

SCHEDULE = (4, 12, 31)
Transport = Callable[[dict], dict]


@dataclass(frozen=True)
class Step:
    action_id: int
    forecasts: dict[str, float]


def describe(action):
    intervention = next(
        (f"suppress X{i} by dose {dose:g}" for i, dose in enumerate(action.intervention) if dose),
        "leave controls unchanged",
    )
    if action.kind == "commit":
        return f"Stop testing and {intervention} as the final intervention."
    panel = ", ".join(f"X{i}" for i in action.panel)
    return (
        f"Experiment: {intervention}, then measure {panel} after "
        f"{action.duration:g} time units. Cost {action.cost_ticks / 20:g}."
    )


def _family():
    """Return a fresh plain-JSON description of the public continuous prior."""
    return {
        "schema": "experimental-scientist-public-family-v1",
        "scope": (
            "Abstract synthetic eight-variable benchmark; this generator "
            "description is not a claim of biological validity."
        ),
        "variables": {"count": 8, "controls": [0, 1, 2, 3], "proxies": [4, 5], "outcomes": [6, 7]},
        "dynamics": {
            "equation": "dx_i/dt = gamma_i * ((1-u_i) * sigmoid(b_i + sum_j W_ij*x_j) - x_i)",
            "sigmoid": "sigmoid(z) = 1 / (1 + exp(-z))",
            "bias": "b_i = -sum_j W_ij / 2",
            "matched_baseline": [0.5] * 8,
            "dt": 0.05,
            "numerical_update": (
                "Exponential Euler: alpha_i = 1 - exp(-gamma_i*dt); "
                "x_i_next = (1-alpha_i)*x_i + alpha_i*(1-u_i)*"
                "sigmoid(b_i + sum_j W_ij*x_j)."
            ),
        },
        "prior": {
            "signs": {
                "count": 5,
                "values": [-1, 1],
                "probabilities": [0.5, 0.5],
                "independent": True,
            },
            "control_gain": {"distribution": "Uniform", "low": 0.9, "high": 1.05},
            "rate_scale": {"distribution": "Uniform", "low": 0.9, "high": 1.1},
            "independence": "s0, s1, s2, s3, s4, control gain g, and rate scale r are independent.",
            "weight_rules": {
                "W[4,0]": "1.5 * g * s0",
                "W[4,1]": "1.5 * g * s1",
                "W[5,2]": "1.5 * g * s2",
                "W[5,3]": "1.5 * g * s3",
                "W[6,4]": "1.55",
                "W[6,5]": "1.55",
                "W[7,4]": "1.55 * s4",
                "W[7,5]": "-1.55 * s4",
                "all_other_entries": "0",
            },
            "base_rates": [1.0, 1.0, 1.0, 1.0, 1.2, 1.2, 0.7, 0.7],
            "rates": "gamma_i = base_rates_i * r",
            "finite_diagnostic": "The 32 sign combinations with g=1 and r=1 form the finite diagnostic family.",
        },
        "cultures": {
            "fresh_per_assay": True,
            "independent_final_cultures": True,
            "initialization": (
                "Each fresh culture starts at its untreated equilibrium; "
                "the matched baseline is 0.5 when offset_sd is zero. "
                "An assay does not carry its physical state into the next assay."
            ),
            "offsets": (
                "Independent Normal(0, offset_sd^2) production offsets are "
                "added to b and held fixed within each culture."
            ),
            "readouts": (
                "Independent Normal(0, readout_sd^2) noise is added to each "
                "purchased variable in each culture. cohort_size, readout_sd, "
                "and offset_sd are declared in the public state."
            ),
        },
        "task": {
            "targets": (
                "The public state supplies the X6 and X7 targets. Each target "
                "is independently 0.5 plus an equiprobable -0.08 or +0.08; "
                "the continuous prior is unfiltered by target feasibility."
            ),
            "budget": "The public state supplies remaining_budget and experiment_count; only masked legal actions are offered.",
            "assays": (
                "The pilot permits at most four purchased assays. Each chooses "
                "no suppression or one control at dose 0.4 or 0.8, duration "
                "1 or 6, and panel [4,5] or [6,7]."
            ),
            "assay_cost": "1 + 0.2*duration + 0.25*panel_size + 0.25*sum(u); 20 ticks per cost unit.",
            "final_time": 6.0,
            "objective": (
                "Minimize 100 * final latent target MSE + 0.01 * purchased "
                "assay cost + 0.05 * total final intervention dose. "
                "Final MSE uses fresh cultures without readout noise."
            ),
            "forecast_event": (
                "A future noisy measured cohort mean strictly exceeds "
                "its already observed baseline mean. This event is "
                "separate from final target success or policy quality."
            ),
        },
    }


def public_state(obs, actions):
    """Allowlist serializer: no evaluator object, identifiers, or unbought values."""
    history = []
    for packet in obs["history"]:
        action = int(packet["action_id"])
        history.append(
            {
                "action_id": action,
                "action": "baseline" if action == -1 else describe(actions[action]),
                "cost": int(packet["cost_ticks"]) / 20,
                "measurements": {
                    f"X{i}": [float(v) for v in packet["readouts"][:, i]]
                    for i in np.flatnonzero(packet["measured_mask"])
                },
            }
        )
    return {
        "public_family": _family(),
        "task": "Abstract synthetic regulatory system. Choose experiments then a final intervention.",
        "targets": {
            f"X{i}": float(v) for i, v in zip(np.flatnonzero(obs["goal_mask"]), obs["target"])
        },
        "remaining_budget": int(obs["budget_ticks"]) / 20,
        "experiment_count": int(obs["experiment_count"]),
        "cohort_size": int(obs["cohort_size"]),
        "readout_sd": float(obs["readout_sd"]),
        "offset_sd": float(obs["offset_sd"]),
        "history": history,
        "objective": "Minimize 100 * final target MSE + 0.01 * assay cost + 0.05 * total intervention dose. Final scoring uses fresh cultures at time 6.",
        "forecast_event": "Next noisy measured cohort mean strictly exceeds the already observed baseline mean; not final target success.",
    }


def forecast_request(obs, actions, *, probe_id: int | None = None) -> dict:
    """Forecast before observing any candidate assay, or just the fixed probe."""
    eligible = [
        i for i, a in enumerate(actions) if obs["action_mask"][i] and a.kind == "experiment"
    ]
    if probe_id is not None and (type(probe_id) is not int or probe_id not in eligible):
        raise ValueError("Probe must be an available assay")
    ids = eligible if probe_id is None else [probe_id]
    state = public_state(obs, actions)
    state["candidate_experiments"] = {f"action_{i}": describe(actions[i]) for i in ids}
    if probe_id is None:
        state["candidate_role"] = "prospective_counterfactual_forecasts"
        subject = "experiment"
        answer = "Return this event probability, not final target success."
    else:
        state.update(
            candidate_action_ids=ids,
            candidate_order="selected_action_only",
            candidate_order_scope="candidate_action_ids array only",
            candidate_purpose="A fixed probe schedule already selected this assay; forecasts cannot change it.",
            candidate_role="forecast_only",
            choice_wire_order=[],
        )
        subject = "selected experiment"
        answer = "Return the probability of this event, not final target success."

    questions = {}
    for i in ids:
        for node in actions[i].panel:
            threshold = float(obs["history"][0]["readouts"][:, node].mean())
            questions[f"a{i}_x{node}"] = {
                "type": "noul",
                "instructions": (
                    f"{describe(actions[i])} If this {subject} is purchased next on fresh cultures, "
                    f"will the mean of its {obs['cohort_size']} noisy measured X{node} values "
                    f"be strictly greater than the observed baseline mean {threshold!r}? {answer}"
                ),
            }
    return {"model": MODEL, "state": state, "questions": questions}


def _probabilities(values: dict, keys: set[str]) -> dict[str, float]:
    if set(values) != keys or any(
        type(p) not in (int, float) or not 0 <= p <= 1 for p in values.values()
    ):
        raise ValueError("Expected one probability for every legal measurement")
    return {key: float(value) for key, value in values.items()}


def decision_request(obs, actions, forecasts: dict[str, float]) -> dict:
    """Show only the legal menu, public state, and corresponding Jev predictions."""
    ids = np.flatnonzero(obs["action_mask"]).tolist()
    menu = {f"action_{i}": describe(actions[i]) for i in ids}
    keys = {f"a{i}_x{j}" for i in ids for j in actions[i].panel}
    state = public_state(obs, actions)
    state.update(
        candidate_action_ids=ids,
        candidate_order="ascending_action_id",
        candidate_order_scope="candidate_action_ids array only",
        candidate_role="full_arbitration",
        choice_wire_order=sorted(menu),
        forecasts=_probabilities(forecasts, keys),
    )
    question = {
        "type": "choice",
        "instructions": (
            "Choose a legal next action minimizing the stated final loss and costs. "
            "Use supplied forecasts and policy advice if useful; neither is guaranteed correct. "
            "A sign forecast does not give effect magnitude or value of information. "
            "You may commit immediately or stop whenever another assay is not worth its cost."
        ),
        "criteria": menu,
    }
    return {"model": MODEL, "state": state, "questions": {"next_action": question}}


def _answers(request: dict, transport: Transport) -> dict:
    expected = {key: q["type"] for key, q in request["questions"].items()}
    # Preserve the lexicographic key order that Jev saw, including the action menu.
    response = transport(json.loads(json.dumps(request, sort_keys=True, allow_nan=False)))
    if not isinstance(response, dict) or response.get("model") != MODEL:
        raise ValueError("Unexpected Jev model")
    answers = response.get("answers")
    if (
        not isinstance(answers, dict)
        or answers.keys() != expected.keys()
        or any(
            not isinstance(a, dict) or a.get("type") != expected[key] for key, a in answers.items()
        )
    ):
        raise ValueError("Missing or mismatched Jev answers")
    return answers


def _predict(request: dict, transport: Transport) -> dict[str, float]:
    keys = set(request["questions"])
    if not keys:
        return {}
    answers = _answers(request, transport)
    return _probabilities({key: a.get("noul") for key, a in answers.items()}, keys)


def _start(env: ScientistEnv) -> dict:
    # Keep the prompt's numeric assumptions in sync with the simulator.
    if len(env.actions) != 45 or env.config != PilotConfig(final_cultures=128):
        raise ValueError("Jev experiments require the study catalogue and configuration")
    obs, _ = env.reset()
    return obs


def run_decisions(env: ScientistEnv, transport: Transport) -> list[Step]:
    """Run Jev until a final decision. Invalid replies stop the experiment."""
    obs = _start(env)
    steps = []
    while True:
        forecasts = _predict(forecast_request(obs, env.actions), transport)
        request = decision_request(obs, env.actions, forecasts)
        choices = {f"action_{i}": int(i) for i in np.flatnonzero(obs["action_mask"])}
        answer = _answers(request, transport)["next_action"].get("choice")
        if not isinstance(answer, str) or answer not in choices:
            raise ValueError("Jev chose an unavailable action")
        action_id = choices[answer]
        steps.append(Step(action_id, forecasts))
        obs, _, done, _, info = env.step(action_id)
        if info:
            raise ValueError("Simulator rejected Jev action")
        if done:
            return steps


def run_probe(env: ScientistEnv, transport: Transport) -> list[Step]:
    """Run three fixed measurements with prospective forecasts, then stop."""
    obs = _start(env)
    steps = []
    for action_id in SCHEDULE:
        request = forecast_request(obs, env.actions, probe_id=action_id)
        steps.append(Step(action_id, _predict(request, transport)))
        obs, _, _, _, info = env.step(action_id)
        if info:
            raise ValueError("Simulator rejected probe action")
    return steps
