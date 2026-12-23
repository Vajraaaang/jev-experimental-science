"""Paired-study behavior and tamper checks without any network access."""

import json

import pytest

from diagnostics.prompts import REVISED
from experimentlab.study import MODEL
from paired.collect import collect
from paired.experiment import LIMIT, MAX_CALLS, RATE, RESERVE
from paired.replay import replay, score, summarize


def fixture_reply(body):
    req = json.loads(body)
    answers = {}
    for key, question in req["questions"].items():
        if question["type"] == "noul":
            answers[key] = {"type": "noul", "noul": 0.5}
        else:
            tests = req["state"]["experiment_count"]
            revised = question["instructions"] == REVISED
            action = 7 if revised and tests == 0 else (38 if revised else 36)
            chosen = f"action_{action}"
            answers[key] = {
                "type": "choice",
                "choice": chosen,
                "confidence": 0.9,
                "probabilities": {k: int(k == chosen) for k in question["criteria"]},
            }
    return {
        "model": MODEL,
        "answers": answers,
        "usage": {"input_tokens": 100, "output_tokens": 10},
        "unrecognized_provider_field": "do not store",
    }


def test_complete_pairing_with_divergent_choices(tmp_path):
    folder = tmp_path / "fixture"
    collect(folder, fixture_reply)
    assert "do not store" not in (folder / "calls.jsonl").read_text()
    traces, calls = replay(folder)
    assert len(traces) == 32 and len(calls) == 56
    assert MAX_CALLS * RESERVE * RATE / 1e6 < LIMIT
    for i in range(0, 32, 2):
        a, b = traces[i : i + 2]
        assert a["case"] == b["case"]
        assert {a["arm"], b["arm"]} == {"original", "revised"}
        fixed = a["phase"] == "fixed"
        if not fixed:
            assert a["calls"][0] == b["calls"][0]
        else:
            assert a["actions"][:-1] == b["actions"][:-1] == [7, 12, 20]
        first, second = [
            json.loads(json.dumps(calls[r["calls"][int(not fixed)] - 1][0]["request"]))
            for r in (a, b)
        ]
        assert first["questions"]["next_action"].pop("instructions") != second["questions"][
            "next_action"
        ].pop("instructions")
        assert first == second
    summary = summarize(score(traces), calls)
    assert summary["usage"]["shared_forecasts"] == 8
    assert summary["adaptive"]["original"]["hits"] == 2
    assert summary["adaptive"]["revised"]["hits"] == 3
    assert summary["adaptive"]["accuracy_difference"]["mean"] == 0.125
    assert summary["fixed"]["original"]["mean_units"] == 6.4
    assert summary["fixed"]["revised"]["bayes_hits"] == 8


def test_no_repeat_or_silent_substitution(tmp_path):
    folder = tmp_path / "fixture"
    collect(folder, fixture_reply)
    with pytest.raises(FileExistsError):
        collect(folder, fixture_reply)
    path = folder / "calls.jsonl"
    lines = path.read_text().splitlines()
    path.write_text("\n".join(lines[:-1]))
    with pytest.raises(ValueError, match="Incomplete"):
        replay(folder)
    row = json.loads(lines[2])
    row["request"]["questions"]["next_action"]["instructions"] += " altered"
    lines[2] = json.dumps(row, sort_keys=True)
    path.write_text("\n".join(lines))
    with pytest.raises(ValueError, match="Request mismatch"):
        replay(folder)


def test_stop_on_model_drift(tmp_path):
    def drift(body):
        return {**fixture_reply(body), "model": "unexpected"}

    folder = tmp_path / "fixture"
    with pytest.raises(RuntimeError, match="Collection stopped"):
        collect(folder, drift)
    assert len((folder / "calls.jsonl").read_text().splitlines()) == 2
    assert not (folder / "traces.json").exists()


def test_original_requests_match_archived_jev_on_saved_trajectory():
    """Use old replies only to check reconstruction of the original arm."""
    from experimentlab.study import CASES
    from paired.experiment import ROOT, run, wire
    from paired.replay import check_request

    archives = {}
    for name in CASES:
        lines = (ROOT / "data" / "decision" / f"{name}.jsonl").read_text().splitlines()
        events = [json.loads(s)["event"] for s in lines]
        archives[name] = iter(e for e in events if e["kind"] in {"api_request", "api_response"})

    count = 0

    def dispatch(meta, req):
        nonlocal count
        body = wire(req)
        if meta["phase"] == "adaptive" and (
            meta["arm"] == "original" or meta["stage"] == "forecast" and meta["step"] == 0
        ):
            it = archives[meta["case"]]
            check_request(json.loads(body), next(it)["request"])
            count += 1
            return count, next(it)["response"]
        if meta["phase"] == "adaptive" and meta["arm"] == "revised" and meta["stage"] == "choice":
            req = json.loads(body)
            req["questions"]["next_action"]["instructions"] = "fixture: force immediate stop"
            body = wire(req)
        return -1, fixture_reply(body)

    traces = run(dispatch)
    assert count == 29 and all(next(it, None) is None for it in archives.values())
    assert (
        sum(
            t["actions"][-1] == 36
            for t in traces
            if t["phase"] == "adaptive" and t["arm"] == "original"
        )
        == 8
    )


def test_published_paired_evidence_and_results():
    from paired.replay import HERE, outputs

    generated = outputs()
    for name, text in generated.items():
        assert (HERE / name).read_text() == text
    summary = json.loads(generated["summary.json"])
    assert summary["usage"]["calls"] == 57
    assert summary["usage"]["estimated_usd"] == pytest.approx(0.01732479)
    for phase in ("adaptive", "fixed"):
        for arm in ("original", "revised"):
            assert summary[phase][arm]["hits"] == 2
            assert summary[phase][arm]["unchanged_commits"] == 8
            assert summary["fixed"][arm]["bayes_hits"] == 8
    assert summary["adaptive"]["original"]["purchases"] == 8
    assert summary["adaptive"]["revised"]["purchases"] == 1
    assert summary["adaptive"]["total_loss_difference"]["mean"] == pytest.approx(-0.02125)
