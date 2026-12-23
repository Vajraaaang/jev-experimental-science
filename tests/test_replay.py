"""Cross-check the released traces and reject tampering even if the event chain is rebuilt."""

import hashlib
import json
from pathlib import Path

import pytest

from experimentlab.replay import replay
from experimentlab.study import CASES, ROLES, load_tasks

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def study():
    return load_tasks(ROOT)


def test_every_trace(study):
    tasks, config = study
    runs = {
        role: [
            replay(ROOT / "data" / role / f"{case}.jsonl", task, config, role)
            for case, task in zip(CASES, tasks, strict=True)
        ]
        for role in ROLES
    }
    calls = [c for rows in runs.values() for row in rows for c in row["calls"]]
    assert len(calls) == len({c["transport"]["provider_request_id"] for c in calls}) == 53
    assert sum(len(row["forecasts"]) for row in runs["probe"]) == 48
    assert all(not row["calls"] for row in runs["planner"])
    assert all(row["actions"][:3] == [4, 12, 31] for row in runs["probe"])
    # After the third purchase there is too little budget for another assay.
    assert [(c["step"], c["stage"]) for c in runs["decision"][7]["calls"]] == [
        (0, "forecast"),
        (0, "choice"),
        (1, "forecast"),
        (1, "choice"),
        (2, "forecast"),
        (2, "choice"),
        (3, "choice"),
    ]


def _modified(path, role, kind, keys, replacement, *, rebuild=True):
    source = ROOT / "data" / role / "m000.jsonl"
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    target = next(row["event"] for row in rows if row["event"]["kind"] == kind)
    for key in keys[:-1]:
        target = target[key]
    target[keys[-1]] = replacement
    if rebuild:
        previous = "0" * 64
        for row in rows:
            row.pop("sha256")
            row["previous_sha256"] = previous
            body = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
            row["sha256"] = previous = hashlib.sha256(body).hexdigest()
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def test_broken_chain(study, tmp_path):
    tasks, config = study
    path = tmp_path / "mutant.jsonl"
    _modified(path, "decision", "candidate_action", ["action_id"], 4, rebuild=False)
    with pytest.raises(ValueError, match="hash"):
        replay(path, tasks[0], config, "decision")


@pytest.mark.parametrize(
    "role,kind,keys,value,error",
    [
        (
            "decision",
            "api_request",
            ["request", "questions", "a0_x4", "instructions"],
            "changed",
            "request_sha256",
        ),
        (
            "decision",
            "api_response",
            ["response", "answers", "a0_x4", "noul"],
            0.9,
            "response_sha256",
        ),
        ("decision", "api_response", ["latency_seconds"], -1, "timing"),
        ("decision", "api_response", ["estimated_usd"], 0.0, "estimated_usd"),
        ("decision", "candidate_action", ["action_id"], 1, "executed action"),
        ("decision", "candidate_end", ["result", "api", "input_tokens"], 0, "input_tokens"),
        ("decision", "candidate_end", ["result", "final_mse"], 0.0, "final_mse"),
        ("probe", "candidate_plan", ["action_id"], 3, "probe schedule"),
        ("probe", "candidate_forecast", ["table", "a4_x4", "probabilities", "jev"], 0.9, "jev"),
        ("probe", "candidate_scores", ["rows", 0, "brier", "jev"], 0.0, "brier"),
        ("planner", "action", ["action_id"], -1, "illegal action"),
        (
            "planner",
            "observation",
            ["state", "history", 1, "measurements", "X6", 0],
            0.0,
            "public measurements",
        ),
    ],
)
def test_rebuilt_chain_is_insufficient(study, tmp_path, role, kind, keys, value, error):
    tasks, config = study
    path = tmp_path / "mutant.jsonl"
    _modified(path, role, kind, keys, value)
    with pytest.raises(ValueError, match=error):
        replay(path, tasks[0], config, role)
