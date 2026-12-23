"""Verify complete recorded Jev decisions, fixed probes and local planner runs.

The trace supplies choices and transport timings. The simulator supplies fresh
observations for the same seed. No network access or model inference is needed.
"""

import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

import numpy as np

from .envs import PilotConfig, ScientistEnv
from .jev import SCHEDULE, describe, public_state
from .study import MODEL, PRICE_PER_MILLION
from .tasks import PrivateTask

METHOD = {"decision": "jev_only", "probe": "probe", "planner": "voi"}


def _require(condition, label):
    if not condition:
        raise ValueError(f"Invalid trace: {label}")


def _same(actual, expected):
    """Allow absolute roundoff in numeric output, never in counts or action IDs."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, float):
        return abs(actual - expected) <= 1e-12
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _same(actual[k], v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _same(a, b) for a, b in zip(actual, expected, strict=True)
        )
    return actual == expected


def _match(record, **expected):
    for name, value in expected.items():
        _require(name in record and _same(record[name], value), name)


def _encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(obj):
    return hashlib.sha256(_encode(obj)).hexdigest()


def _journal(path):
    previous = "0" * 64
    with path.open(encoding="utf-8") as stream:
        for seq, line in enumerate(stream):
            record = json.loads(line)
            _match(record, seq=seq, previous_sha256=previous)
            previous = record.pop("sha256")
            _require(previous == _digest(record), f"event {seq} hash")
            yield record["event"]


def _take(events, kind, **fields):
    event = next(events, None)
    _require(event is not None, f"missing {kind}")
    _match(event, kind=kind, **fields)
    return event


def _check_public(state, obs, actions):
    expected = public_state(obs, actions)
    # Only requests include the static prior description.
    expected.pop("public_family")
    _require(_same(state, expected), "public measurements or task state")


def _seconds(value):
    _require(type(value) in (int, float) and math.isfinite(value) and value >= 0, "timing")
    return value


def _call(events, calls, trace, state, step, stage):
    sent = _take(events, "api_request", trace_id=trace)
    receipt = _take(events, "api_response", attempted=True, status="success")
    request, response = sent["request"], receipt["response"]
    size = len(_encode(request))
    _match(request, model=MODEL)
    _require(request.keys() == {"state", "model", "questions"}, "request schema")
    _match(request["state"], **state)
    _match(response, model=MODEL, usage=receipt["usage"])
    _match(
        receipt,
        request_sha256=_digest(request),
        response_sha256=_digest(response),
        proposed_request_bytes=size,
        request_bytes=size,
        reserved_input_tokens=size + 4096,
        reservation_overrun=False,
        question_order=sorted(request["questions"]),
    )
    # Each request field except the raw body and event tag is echoed on its receipt.
    _match(receipt, **{k: v for k, v in sent.items() if k not in ("kind", "request")})
    _match(receipt["transport"], http_status=200, response_body_complete=True)
    start = datetime.fromisoformat(receipt["started_at_utc"])
    finish = datetime.fromisoformat(receipt["finished_at_utc"])
    latency = _seconds(receipt["latency_seconds"])
    _require((finish - start).total_seconds() + 1e-6 >= latency, "transport timing")
    if calls:
        _match(receipt, call_index=calls[-1]["call_index"] + 1)
    usage = receipt["usage"]
    _require(
        usage.keys() == {"input_tokens", "output_tokens"}
        and all(type(n) is int and n >= 0 for n in usage.values()),
        "token usage",
    )
    _match(receipt, estimated_usd=usage["input_tokens"] / 1_000_000 * PRICE_PER_MILLION)
    _require(request["questions"].keys() == response["answers"].keys(), "answer keys")
    calls.append({**receipt, "step": step, "stage": stage})
    return request, response["answers"], receipt["span_id"]


def _forecast(events, calls, trace, state, step, assays, actions):
    request, answers, span = _call(events, calls, trace, state, step, "forecast")
    menu = {f"action_{i}": describe(actions[i]) for i in assays}
    _match(request["state"], candidate_experiments=menu)
    values = {}
    for name, answer in answers.items():
        _match(request["questions"][name], type="noul")
        _match(answer, type="noul")
        p = answer["noul"]
        _require(type(p) in (float, int) and 0 <= p <= 1, "forecast probability")
        values[name] = p
    return values, span


def _choose(events, calls, trace, state, step, legal, actions, forecasts):
    request, answers, span = _call(events, calls, trace, state, step, "choice")
    menu = {f"action_{i}": describe(actions[i]) for i in legal}
    _match(
        request["state"],
        forecasts=forecasts,
        candidate_action_ids=legal,
        choice_wire_order=sorted(menu),
    )
    _require(request["questions"].keys() == {"next_action"}, "choice question")
    _match(request["questions"]["next_action"], type="choice", criteria=menu)
    _match(calls[-1], candidate_order={"next_action": sorted(menu)})
    answer = answers["next_action"]
    _match(answer, type="choice")
    choice, p = answer["choice"], answer["probabilities"]
    _require(choice in menu and p.keys() == menu.keys(), "choice menu")
    _require(
        type(answer["confidence"]) in (float, int)
        and 0 <= answer["confidence"] <= 1
        and all(type(v) in (float, int) and 0 <= v <= 1 for v in p.values())
        and abs(math.fsum(p.values()) - 1) <= 0.001000000001
        and p[choice] >= max(p.values()) - 1e-6,
        "choice probabilities",
    )
    return int(choice.removeprefix("action_")), span


def _check_table(table, assays, actions, obs, forecasts):
    keys = {f"a{i}_x{j}": (i, j) for i in assays for j in actions[i].panel}
    _require(table.keys() == keys.keys(), "forecast menu")
    if forecasts is not None:
        _require(forecasts.keys() == keys.keys(), "forecast coverage")
    for key, (i, j) in keys.items():
        row = table[key]
        _match(
            row, action_id=i, node=j, threshold=float(obs["history"][0]["readouts"][:, j].mean())
        )
        probabilities = row["probabilities"]
        _match(probabilities, chance=0.5)
        # Weighted sums can exceed one by a few units of floating-point precision.
        _require(
            all(-1e-12 <= p <= 1 + 1e-12 for p in probabilities.values()), "reference probability"
        )
        if forecasts is not None:
            _match(probabilities, jev=forecasts[key])


def _score(table, packet, nodes):
    rows = []
    for j in nodes:
        row = table[f"a{packet['action_id']}_x{j}"]
        observed = float(packet["readouts"][:, j].mean())
        outcome = int(observed > row["threshold"])
        brier = {name: (p - outcome) ** 2 for name, p in row["probabilities"].items()}
        rows.append(dict(row, observed_mean=observed, outcome=outcome, brier=brier))
    return rows


def _check_accounting(result, calls):
    api = result["api"]
    cost = sum(call["estimated_usd"] for call in calls)
    elapsed = sum(call["latency_seconds"] for call in calls)
    _match(
        api,
        attempted_calls=len(calls),
        successful_calls=len(calls),
        failures={},
        unknown_usage_calls=0,
        estimated_usd=cost,
        known_estimated_usd=cost,
        latency_seconds=elapsed,
        serialized_request_bytes=sum(c["request_bytes"] for c in calls),
        input_tokens=sum(c["usage"]["input_tokens"] for c in calls),
        output_tokens=sum(c["usage"]["output_tokens"] for c in calls),
    )
    timing = result["timing"]
    _require(
        _seconds(timing["end_to_end_seconds"]) >= elapsed + _seconds(timing["reference_seconds"]),
        "elapsed time",
    )


def replay(path: Path, task: PrivateTask, config: PilotConfig, role: str) -> dict:
    """Reject missing calls, reordered scores, illegal choices and inconsistent totals."""
    _require(role in METHOD, "role")
    hosted = role != "planner"
    events = _journal(path)
    prefix = "candidate_" if hosted else ""
    start = _take(
        events,
        "candidate_start" if hosted else "episode_start",
        model=MODEL if hosted else None,
        policy_metadata=None,
        schedule=list(SCHEDULE) if role == "probe" else [],
    )
    _match(start, **{"role" if hosted else "method": METHOD[role]})
    env = ScientistEnv(task, config)
    obs, _ = env.reset()
    state, trace = start["state"], start["trace_id"]
    _check_public(state, obs, env.actions)
    actions, calls, scores, rewards = [], [], [], []
    count = 0

    while not env.done:
        step = len(actions)
        legal = np.flatnonzero(obs["action_mask"]).tolist()
        assays = [i for i in legal if env.actions[i].kind == "experiment"]
        planned = None
        if role == "probe":
            planned = _take(events, "candidate_plan", step=step)["action_id"]
            assays = list(SCHEDULE[step : step + 1])
            _require(assays == [planned] if assays else planned >= 36, "probe schedule")

        values, span = ({} if hosted else None), None
        if assays and hosted:
            values, span = _forecast(events, calls, trace, state, step, assays, env.actions)
        frozen = _take(
            events,
            "candidate_forecast" if hosted else "forecast_frozen",
            step=step,
            forecast_span_id=span,
        )
        if not hosted:
            _match(frozen, state_hash=_digest(state))
        table = frozen["table"]
        _check_table(table, assays, env.actions, obs, values)
        count += len(table)

        choice_span = None
        if role == "decision":
            planned, choice_span = _choose(
                events, calls, trace, state, step, legal, env.actions, values
            )
        action = _take(events, prefix + "action", step=step, decision_span_id=choice_span)[
            "action_id"
        ]
        _require(type(action) is int and action in legal, "illegal action")
        _require(planned is None or action == planned, "executed action")
        obs, reward, done, truncated, info = env.step(action)
        _require(not truncated and not info, "simulator error")
        actions.append(action)
        rewards.append(float(reward))
        state = _take(
            events, prefix + "observation", step=step, reward=float(reward), done=bool(done)
        )["state"]
        _check_public(state, obs, env.actions)
        if not done:
            rows = _take(
                events,
                "candidate_scores" if hosted else "forecast_scores",
                step=step,
                forecast_span_id=span,
            )["rows"]
            expected = _score(table, obs["history"][-1], env.actions[action].panel)
            for row, target in zip(rows, expected, strict=True):
                _match(row, **target)
            scores.extend(rows)

    result = _take(events, "candidate_end" if hosted else "episode_end")["result"]
    _require(next(events, None) is None, "events after completion")
    outcome = env.private_result
    _match(
        result,
        method=METHOD[role],
        status="completed",
        failure=None,
        actions=actions,
        assays=env.count,
        immediate_stop=env.count == 0,
        forecasts=scores,
        **outcome,
        total_assay_cost=outcome["setup_cost"] + outcome["variable_cost"],
        observed_return=sum(rewards),
        return_=sum(rewards),
    )
    _match(
        result["forecast_coverage"],
        frozen_candidate_events=count,
        purchased_events=len(scores),
        scored_jev_events=len(scores) if hosted else 0,
        scored_reference_events=len(scores),
    )
    _seconds(result["online_seconds"])
    if hosted:
        _match(result, forecast_failures=[])
        _match(result["forecast_coverage"], requested_jev_events=count, validated_jev_events=count)
        _check_accounting(result, calls)
    else:
        _seconds(result["end_to_end_seconds"])
        for key in ("decision_seconds", "reference_forecast_seconds"):
            _require(len(result[key]) == len(actions), key)
            for value in result[key]:
                _seconds(value)
    return {**result, "calls": calls}
