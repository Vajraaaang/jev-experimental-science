"""Recompute decision, task-bias and operating metrics without contacting a service."""

from statistics import fmean

import numpy as np

from .envs import catalogue
from .grading import final_choices, probe_event, reference_check
from .inference import PredictionBank
from .replay import replay
from .study import CASES, MODEL, PRICE_PER_MILLION, ROLES, load_tasks
from .tasks import quadrature_family


def brier(rows, method):
    return fmean((r[method] - r["outcome"]) ** 2 for r in rows)


def forecast_metrics(rows):
    groups = [[r for r in rows if r["case"] == name] for name in CASES]
    events = {(4, 4), (4, 5), (12, 4), (12, 5), (31, 6), (31, 7)}
    if len(rows) != 48 or any(
        len(group) != 6 or {(r["action"], r["node"]) for r in group} != events for group in groups
    ):
        raise ValueError("Incomplete or duplicated fixed probe")
    by_case = np.array([brier(g, "jev") - brier(g, "posterior") for g in groups])
    # Paired bootstrap over systems. Keep the six questions in each system together.
    rng = np.random.default_rng(991499)
    draws = rng.choice(by_case, size=(10_000, len(groups)), replace=True).mean(axis=1)
    slices = {}
    for name, sample in (
        ("all", rows),
        ("no_path", [r for r in rows if not r["reachable"]]),
        ("path", [r for r in rows if r["reachable"]]),
    ):
        scores = {
            k: brier(sample, k) for k in ("jev", "chance", "prior", "posterior", "noise_control")
        }
        slices[name] = {
            "n": len(sample),
            "brier": scores,
            "gap": scores["jev"] - scores["posterior"],
        }
    gap = slices["all"]["gap"] * len(rows)
    share = slices["no_path"]["gap"] * slices["no_path"]["n"] / gap if gap else None
    return dict(
        **slices,
        gap_ci95=np.quantile(draws, [0.025, 0.975]).tolist(),
        gap_ci_adjusted=np.quantile(draws, [0.05 / 6, 1 - 0.05 / 6]).tolist(),
        gap_by_case=dict(zip(CASES, by_case.tolist(), strict=True)),
        gap_without_fixture=float(by_case[1:].mean()),
        no_path_gap_share=share,
        positives=sum(r["outcome"] for r in rows),
        mean_probability=fmean(r["jev"] for r in rows),
        probability_range=[min(r["jev"] for r in rows), max(r["jev"] for r in rows)],
        ties=sum(r["jev"] == 0.5 for r in rows),
        correct_at_or_above_half=sum((r["jev"] >= 0.5) == r["outcome"] for r in rows),
        correct_above_half=sum((r["jev"] > 0.5) == r["outcome"] for r in rows),
    )


def usage_metrics(calls, cases, role):
    entries = [row for row in calls if row["role"] == role]
    elapsed = [row[f"{role}_seconds"] for row in cases]
    per_call = [row["latency_ms"] for row in entries]
    tokens = sum(row["input_tokens"] for row in entries)
    return {
        "calls": len(entries),
        "input_tokens": tokens,
        "output_tokens": sum(row["output_tokens"] for row in entries),
        "forecast_inputs": sum(
            row["input_tokens"] for row in entries if row["stage"] == "forecast"
        ),
        "estimated_usd": tokens * PRICE_PER_MILLION / 1_000_000,
        "median_call_ms": float(np.median(per_call)),
        "p95_call_ms": float(np.quantile(per_call, 0.95)),
        "median_case_s": float(np.median(elapsed)),
        "case_range_s": [min(elapsed), max(elapsed)],
    }


def call_rows(name, role, result):
    for call in result["calls"]:
        yield {
            "case": name,
            "role": role,
            "step": call["step"],
            "stage": call["stage"],
            "call_index": call["call_index"],
            "latency_ms": 1000 * call["latency_seconds"],
            "input_tokens": call["usage"]["input_tokens"],
            "output_tokens": call["usage"]["output_tokens"],
            "estimated_usd": call["estimated_usd"],
            "questions": len(call["question_order"]),
        }


def compare_decisions(cases, options):
    # Use identical final scoring for every method, including the immediate default.
    lookup = {(r["case"], r["action"]): r for r in options}
    metrics = {}
    for method, cost in (
        ("unchanged", None),
        ("jev", "jev"),
        ("same_data", "jev"),
        ("fixed", "fixed"),
        ("planner", "planner"),
    ):
        selected = [lookup[c["case"], c[method]] for c in cases]
        units = fmean(c[f"{cost}_units"] for c in cases) if cost else 0.0
        metrics[method] = {
            "best": sum(r["best"] for r in selected),
            "mean_mse": fmean(r["mse"] for r in selected),
            "mean_units": units,
            "mean_total_loss": fmean(r["loss"] for r in selected) + 0.01 * units,
        }
    return metrics


def analyze(root):
    tasks, config = load_tasks(root)
    bank = PredictionBank(quadrature_family(), config)
    cases, options, events, calls, measured = [], [], [], [], []
    for i, (name, task) in enumerate(zip(CASES, tasks, strict=True)):
        records = {}
        for role in ROLES:
            result = replay(root / "data" / role / f"{name}.jsonl", task, config, role)
            selected = reference_check(task, bank, result, role, i)
            if role == "decision":
                same_data = selected
            calls.extend(call_rows(name, role, result))
            records[role] = result

        decision, probe, planner = (records[r] for r in ROLES)
        events.extend(probe_event(name, row, bank) for row in probe["forecasts"])
        for step, row in enumerate(decision["forecasts"]):
            measured.append(
                {
                    "case": name,
                    "step": step // 2,
                    "action": row["action_id"],
                    "node": row["node"],
                    "jev": row["probabilities"]["jev"],
                    "threshold": row["threshold"],
                    "observed_mean": row["observed_mean"],
                    "outcome": row["outcome"],
                }
            )
        choices = final_choices(task, config)
        options.extend(dict(case=name, **row) for row in choices)
        cases.append(
            {
                "case": name,
                "target_x6": task.target[0],
                "target_x7": task.target[1],
                "measurements": " ".join(map(str, decision["actions"][:-1])),
                "unchanged": 36,
                "jev": decision["action_id"],
                "same_data": same_data,
                "fixed": probe["action_id"],
                "planner": planner["action_id"],
                "best": " ".join(str(r["action"]) for r in choices if r["best"]),
                "jev_units": decision["variable_cost"],
                "fixed_units": probe["variable_cost"],
                "planner_units": planner["variable_cost"],
                "decision_seconds": decision["timing"]["end_to_end_seconds"],
                "probe_seconds": probe["timing"]["end_to_end_seconds"],
                "decision_calls": len(decision["calls"]),
                "decision_usd": decision["api"]["estimated_usd"],
            }
        )
    if len({r["call_index"] for r in calls}) != len(calls):
        raise ValueError("Duplicate hosted call")
    menu = catalogue()
    purchased = [menu[int(a)] for r in cases for a in r["measurements"].split()]
    controls = [a for a in purchased if not any(a.intervention)]
    summary = {
        "model": MODEL,
        "systems": len(tasks),
        "historical_usd_per_million_inputs": PRICE_PER_MILLION,
        "decisions": compare_decisions(cases, options),
        "assays": {
            "purchases": len(purchased),
            "controls": len(controls),
            "control_units": sum(a.cost_ticks for a in controls) / 20,
            "total_units": sum(a.cost_ticks for a in purchased) / 20,
            "immediate_stops": sum(not r["measurements"] for r in cases),
            "forecast_questions": sum(
                r["questions"]
                for r in calls
                if r["stage"] == "forecast" and r["role"] == "decision"
            ),
            "observed_forecasts": len(measured),
        },
        "forecasts": forecast_metrics(events),
        "usage": {role: usage_metrics(calls, cases, role) for role in ("decision", "probe")},
    }
    return summary, {
        "cases": cases,
        "final_choices": options,
        "probe": events,
        "calls": calls,
        "purchased": measured,
    }
