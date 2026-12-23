"""Check the menu experiment independently of the hosted service."""

import json
from collections import Counter
from statistics import fmean

import pytest

from experimentlab.study import CASES
from menu.design import IDS, N, build, encode, orders, plan
from menu.replay import HERE, decisions, outputs
from paired.replay import check_request, replay


def test_permutations_keep_meaning_and_balance_every_position():
    rows = plan()
    assert len(rows) == N == 608
    assert len({tuple(row.values()) for row in rows}) == N
    for case in CASES:
        square = orders(case)
        assert len(square) == 9 and IDS not in square
        assert all(sorted(col) == list(IDS) for col in zip(*square, strict=True))
    for row in rows:
        req, mapping = build(row)
        state = req["state"]
        order = list(mapping.values())
        menu = req["questions"]["next_action"]["criteria"]
        assert sorted(order) == list(IDS)
        assert state["choice_wire_order"] == list(mapping) == list(menu)
        assert [int(k.split("_")[1]) for k in menu] == state["candidate_action_ids"]
        assert list(json.loads(encode(req))["questions"]["next_action"]["criteria"]) == list(menu)
        base, _ = build({**row, "mode": "natural", "format": "raw"})
        original = base["questions"]["next_action"]["criteria"]
        assert [original[f"action_{a}"] for a in order] == list(menu.values())
        if row["mode"] == "stable":
            assert menu == original
        if row["mode"] == "slots":
            assert list(menu) == list(original)
        if row["format"] == "means":
            assert state["mean_standard_error"] == pytest.approx(0.02 / 8**0.5, abs=5.1e-7)
            for raw, summary in zip(base["state"]["history"], state["history"], strict=True):
                for node, values in raw.pop("measurements").items():
                    assert summary["sample_means"][node] == round(fmean(values), 6)
                    assert summary["difference_from_0.5"][node] == round(fmean(values) - 0.5, 6)
                summary.pop("sample_means")
                summary.pop("difference_from_0.5")
                assert summary == raw


def test_natural_raw_controls_reproduce_prior_requests():
    _, receipts = replay()
    count = 0
    for sent, _ in receipts:
        if sent["phase"] == "fixed":
            req, _ = build(
                {"case": sent["case"], "prompt": sent["arm"], "mode": "natural", "format": "raw"}
            )
            check_request(req, sent["request"])
            count += 1
    assert count == 16


def test_live_record_is_complete_and_labels_decode_from_descriptions():
    for name, text in outputs().items():
        assert (HERE / name).read_text() == text
    rows, _ = decisions(HERE / "records/calls.jsonl")
    events = iter(map(json.loads, (HERE / "records/calls.jsonl").read_text().splitlines()))
    by_id = {}
    for sent, got in zip(events, events, strict=True):
        if "response" in got:
            labels = sent["request"]["questions"]["next_action"]["criteria"]
            choice = got["response"]["answers"]["next_action"]["choice"]
            by_id[sent["id"]] = labels[choice]
    assert len(by_id) == N
    for r in rows:
        req, _ = build({**r, "mode": "natural"})
        assert (
            by_id[r["id"]] == req["questions"]["next_action"]["criteria"][f"action_{r['action']}"]
        )
    for mode in ("slots", "stable"):
        assert Counter(r["no_change_position"] for r in rows if r["mode"] == mode) == dict.fromkeys(
            range(1, 10), 32
        )


def test_reordering_the_serialized_menu_fails_replay(tmp_path):
    lines = (HERE / "records/calls.jsonl").read_text().splitlines()
    sent = json.loads(lines[0])
    q = sent["request"]["questions"]["next_action"]
    q["criteria"] = dict(reversed(list(q["criteria"].items())))
    path = tmp_path / "tampered.jsonl"
    path.write_text(json.dumps(sent) + "\n" + lines[1] + "\n")
    with pytest.raises(ValueError, match="key order"):
        decisions(path)
