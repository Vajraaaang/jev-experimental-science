"""Regression and falsification tests for the scientific claims."""

import shutil
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest

from experimentlab.analysis import analyze, forecast_metrics
from experimentlab.figures import figures
from experimentlab.study import load_tasks
from experimentlab.tasks import continuous_family

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def study():
    return analyze(ROOT)


def test_grade_all_actions_accepting_both_best_choices(study):
    summary, tables = study
    assert len(tables["final_choices"]) == 72
    assert [c["best"] for c in tables["cases"]] == [
        "36",
        "40",
        "38",
        "36",
        "42",
        "42",
        "38",
        "38 40",
    ]
    metrics = summary["decisions"]
    assert {name: row["best"] for name, row in metrics.items()} == {
        "jev": 2,
        "unchanged": 2,
        "same_data": 3,
        "fixed": 6,
        "planner": 8,
    }
    assert metrics["jev"]["mean_mse"] == metrics["unchanged"]["mean_mse"]
    assert metrics["jev"]["mean_total_loss"] == pytest.approx(0.6625)
    assert metrics["jev"]["mean_units"] == metrics["same_data"]["mean_units"] == 2.25
    assert [c["case"] for c in tables["cases"] if c["jev"] != c["same_data"]] == ["m007"]


def test_mechanisms_match_generation_seed():
    tasks, _ = load_tasks(ROOT)
    for task, rebuilt in zip(tasks, continuous_family(991331, 8), strict=True):
        for attr in ("W", "b", "gamma"):
            np.testing.assert_allclose(
                getattr(task.mechanism, attr), getattr(rebuilt, attr), atol=1e-12, rtol=0
            )


def test_fixed_and_adaptive_events_stay_separate(study):
    summary, tables = study
    assert summary["assays"] == {
        "purchases": 7,
        "controls": 6,
        "control_units": 15.2,
        "total_units": 18.0,
        "immediate_stops": 3,
        "forecast_questions": 972,
        "observed_forecasts": 14,
    }
    for bad in (
        tables["purchased"],
        tables["probe"][:-1],
        tables["probe"][1:] + tables["probe"][1:2],
    ):
        with pytest.raises(ValueError, match="Incomplete"):
            forecast_metrics(bad)


def test_forecast_scores_and_cluster_intervals(study):
    scores = study[0]["forecasts"]
    assert scores["all"]["brier"]["jev"] == pytest.approx(0.2651083333)
    assert scores["all"]["brier"]["posterior"] == pytest.approx(0.2248048535)
    assert scores["gap_ci95"] == pytest.approx([0.0100203418, 0.0705055493])
    assert scores["gap_ci_adjusted"] == pytest.approx([0.0044366934, 0.0765234377])
    assert scores["gap_without_fixture"] == pytest.approx(0.0339507402)
    assert (scores["correct_at_or_above_half"], scores["correct_above_half"]) == (18, 16)


def test_noise_control_uses_only_unaffected_readouts(study):
    summary, tables = study
    for row in tables["probe"]:
        assert row["reachable"] == (row["node"] != 5)
        expected = 0.5 if row["reachable"] else row["posterior"]
        assert row["noise_control"] == pytest.approx(expected, abs=1e-12)
    assert summary["forecasts"]["no_path"]["n"] == 16
    assert summary["forecasts"]["no_path_gap_share"] == pytest.approx(0.68011059)


def test_separate_cost_and_latency_denominators(study):
    usage = study[0]["usage"]
    assert usage["decision"]["calls"] == 29
    assert usage["probe"]["calls"] == 24
    assert usage["decision"]["estimated_usd"] == pytest.approx(0.010513356)
    assert usage["probe"]["estimated_usd"] == pytest.approx(0.003616242)
    assert usage["decision"]["median_case_s"] == pytest.approx(1.20301144)
    assert usage["decision"]["median_call_ms"] == pytest.approx(227.167333)


def test_modified_evidence_fails_before_loading(tmp_path):
    shutil.copytree(ROOT / "data", tmp_path / "data")
    path = tmp_path / "data" / "tasks.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="checksum"):
        load_tasks(tmp_path)


def test_all_figures_are_accessible_and_used(study):
    readme = (ROOT / "README.md").read_text()
    assets = figures(*study)
    assert set(assets) == {
        path.name
        for path in (ROOT / "figures").iterdir()
        if path.is_file() and not path.name.startswith(".")
    }
    for name, svg in assets.items():
        doc = ElementTree.fromstring(svg)
        assert doc.findtext("{*}title") and doc.findtext("{*}desc")
        assert f"](figures/{name})" in readme


def test_readme_numbers_match_replay(study):
    summary, tables = study
    lines = [line.replace("**", "") for line in (ROOT / "README.md").read_text().splitlines()]
    methods = {
        "Stop immediately → no change": "unchanged",
        "Jev → Jev": "jev",
        "Jev → Bayesian model": "same_data",
        "Fixed schedule → Bayesian model": "fixed",
        "Bayesian planner → Bayesian model": "planner",
    }
    for label, method in methods.items():
        row = summary["decisions"][method]
        assert (
            f"| {label} | {row['best']}/{len(tables['cases'])} | {row['mean_mse']:.6f} | "
            f"{row['mean_units']:.2f} | {row['mean_total_loss']:.5f} |"
        ) in lines
    for label, role in (
        ("Jev chooses experiments", "decision"),
        ("Jev forecasts fixed experiments", "probe"),
    ):
        usage = summary["usage"][role]
        assert (
            f"| {label} | {usage['calls']} | ${usage['estimated_usd']:.5f} | "
            f"{usage['median_call_ms']:.0f} ms | {usage['median_case_s']:.3f} s |"
        ) in lines
