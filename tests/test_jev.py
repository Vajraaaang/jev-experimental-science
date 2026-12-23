"""Rebuild the public prompts, using the saved answers as an offline transport."""

import json
from pathlib import Path

import pytest

from experimentlab.envs import PilotConfig, ScientistEnv
from experimentlab.jev import SCHEDULE, decision_request, forecast_request, run_decisions, run_probe
from experimentlab.study import CASES, MODEL, load_tasks

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def study():
    return load_tasks(ROOT)


def check_request(got, expected):
    """Check all keys in wire order and allow simulator roundoff."""
    assert type(got) is type(expected)
    if isinstance(expected, dict):
        assert list(got) == list(expected)
        for key, value in expected.items():
            check_request(got[key], value)
    elif isinstance(expected, list):
        for a, b in zip(got, expected, strict=True):
            check_request(a, b)
    elif isinstance(expected, float):
        assert got == pytest.approx(expected, abs=1e-12)
    elif isinstance(expected, str) and got != expected and "baseline mean " in expected:
        # The recorded instruction embeds the baseline mean as a decimal.
        def split_threshold(prompt):
            prefix, number = prompt.rsplit("baseline mean ", 1)
            threshold, suffix = number.split("?", 1)
            return [prefix, float(threshold), suffix]

        check_request(split_threshold(got), split_threshold(expected))
    else:
        assert got == expected


@pytest.mark.parametrize(
    ("role", "run", "expected_calls"),
    [
        ("decision", run_decisions, 29),
        ("probe", run_probe, 24),
    ],
)
def test_rebuild_all_requests_and_actions(study, role, run, expected_calls):
    tasks, config = study
    count = 0
    for name, task in zip(CASES, tasks, strict=True):
        path = ROOT / "data" / role / f"{name}.jsonl"
        events = [json.loads(line)["event"] for line in path.read_text().splitlines()]
        calls = iter(e for e in events if e["kind"] in ("api_request", "api_response"))

        def transport(request, calls=calls):
            nonlocal count
            check_request(request, next(calls)["request"])
            count += 1
            return next(calls)["response"]

        env = ScientistEnv(task, config)
        steps = run(env, transport)
        assert next(calls, None) is None
        decisions = [e["action_id"] for e in events if e["kind"] == "candidate_action"]
        if role == "probe":
            # The study's last action was a local decision, outside Jev's role.
            assert tuple(decisions[:-1]) == SCHEDULE
            decisions = decisions[:-1]
        assert [s.action_id for s in steps] == decisions
        assert env.done == (role == "decision")

    assert count == expected_calls


def test_public_state_omits_hidden_values_and_unpaid_measurements(study):
    tasks, config = study
    env = ScientistEnv(tasks[0], config)
    env.reset()
    obs, *_ = env.step(4)
    obs["seed"] = tasks[0].seed
    obs["mechanism"] = tasks[0].mechanism
    req = forecast_request(obs, env.actions, probe_id=12)
    assert set(req["questions"]) == {"a12_x4", "a12_x5"}
    state = req["state"]
    assert not {"seed", "mechanism"} & state.keys()
    assert set(state["history"][-1]["measurements"]) == {"X4", "X5"}
    with pytest.raises(ValueError, match="available assay"):
        forecast_request(obs, env.actions, probe_id=36)
    with pytest.raises(ValueError, match="probability"):
        decision_request(obs, env.actions, {"a12_x4": 0.5})


@pytest.mark.parametrize("bad", [True, None, float("nan"), -0.1, 1.1])
def test_invalid_forecast_stops_before_purchase(study, bad):
    tasks, config = study
    env = ScientistEnv(tasks[0], config)

    def transport(request):
        answers = {key: {"type": "noul", "noul": bad} for key in request["questions"]}
        return {"model": MODEL, "answers": answers}

    with pytest.raises(ValueError, match="probability"):
        run_decisions(env, transport)
    assert env.count == 0


def test_decision_must_be_available_even_if_transport_edits_menu(study):
    tasks, config = study
    env = ScientistEnv(tasks[0], config)

    def transport(request):
        questions = request["questions"]
        if "next_action" in questions:
            questions["next_action"]["criteria"]["action_999"] = "Invalid"
            answers = {"next_action": {"type": "choice", "choice": "action_999"}}
        else:
            answers = {key: {"type": "noul", "noul": 0.5} for key in questions}
        return {"model": MODEL, "answers": answers}

    with pytest.raises(ValueError, match="unavailable action"):
        run_decisions(env, transport)
    assert env.count == 0


def test_configuration_and_identity_match_prompt(study):
    tasks, config = study
    with pytest.raises(ValueError, match="configuration"):
        run_probe(ScientistEnv(tasks[0], PilotConfig(budget=2)), lambda request: None)
    with pytest.raises(ValueError, match="model"):
        run_probe(ScientistEnv(tasks[0], config), lambda request: {"model": "unknown"})
    with pytest.raises(ValueError, match="answers"):
        run_probe(ScientistEnv(tasks[0], config), lambda request: {"model": MODEL, "answers": {}})
