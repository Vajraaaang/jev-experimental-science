"""Rebuild the paired study using saved replies only, including shared forecasts."""

import argparse
import csv
import hashlib
import io
import json
import re
from datetime import datetime
from statistics import fmean

import numpy as np

from experimentlab.envs import ScientistEnv
from experimentlab.grading import final_choices
from experimentlab.inference import Belief, PredictionBank
from experimentlab.study import CASES, load_tasks
from experimentlab.tasks import quadrature_family

from .experiment import LIMIT, MAX_CALLS, RATE, ROOT, run, wire
from .tables import tables

HERE = ROOT / "paired"
RECORDS = HERE / "records"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_request(actual, expected):
    """Allow only cross-platform numerical roundoff in simulator values."""
    check(type(actual) is type(expected), "Request type mismatch")
    if isinstance(actual, dict):
        check(list(actual) == list(expected), "Request key order mismatch")
        for k in actual:
            check_request(actual[k], expected[k])
    elif isinstance(actual, list):
        for a, e in zip(actual, expected, strict=True):
            check_request(a, e)
    elif isinstance(actual, float):
        check(abs(actual - expected) <= 1e-12, "Measurement mismatch")
    elif isinstance(actual, str) and actual != expected and "baseline mean " in expected:

        def split(text):
            m = re.fullmatch(r"(.*baseline mean )([0-9.eE+-]+)(\?.*)", text)
            check(m is not None, "Invalid forecast question")
            return m[1], float(m[2]), m[3]

        a, b, c = split(actual)
        d, e, f = split(expected)
        check(a == d and c == f and abs(b - e) <= 1e-12, "Changed forecast question")
    else:
        check(actual == expected, "Request mismatch")


def replay(folder=RECORDS):
    rows = iter(json.loads(s) for s in (folder / "calls.jsonl").read_text().splitlines())
    receipts = []

    def dispatch(meta, req):
        i = len(receipts) + 1
        sent = next(rows, None)
        got = next(rows, None)
        check(i <= MAX_CALLS and sent and got, "Incomplete run")
        check(
            {k: v for k, v in sent.items() if k not in ("start", "request")} == {"id": i, **meta},
            "Dispatch order or role mismatch",
        )
        check(
            got["id"] == i and set(got) == {"id", "end", "response", "seconds"}, "Receipt mismatch"
        )
        check(
            datetime.fromisoformat(sent["start"]) <= datetime.fromisoformat(got["end"])
            and got["seconds"] >= 0,
            "Invalid timestamp",
        )
        check_request(json.loads(wire(req)), sent["request"])
        receipts.append((sent, got))
        return i, got["response"]

    traces = run(dispatch)
    check(next(rows, None) is None, "Unexpected trailing call")
    check(json.loads((folder / "traces.json").read_text()) == traces, "Action path mismatch")
    return traces, receipts


def score(traces):
    tasks, cfg = load_tasks(ROOT)
    bank = PredictionBank(quadrature_family(), cfg)
    menus = [{r["action"]: r for r in final_choices(t, cfg)} for t in tasks]
    results = []
    for trace in sorted(traces, key=lambda t: (t["phase"], t["case"], t["arm"])):
        i = CASES.index(trace["case"])
        tests, final = trace["actions"][:-1], trace["actions"][-1]
        env = ScientistEnv(tasks[i], cfg)
        obs, _ = env.reset()
        for action in tests:
            obs, _, done, _, info = env.step(action)
            check(not done and not info, "Invalid test")
        belief = Belief(bank, obs["target"])
        for packet in obs["history"]:
            belief.update(packet)
        bayes = belief.commitment()
        units = sum(env.actions[a].cost_ticks for a in tests) / 20
        menu = menus[i]
        r = menu[final]
        results.append(
            {
                "phase": trace["phase"],
                "case": trace["case"],
                "arm": trace["arm"],
                "tests": " ".join(map(str, tests)),
                "active": sum(a >= 4 for a in tests),
                "units": units,
                "final": final,
                "best": " ".join(str(a) for a in menu if menu[a]["best"]),
                "hit": int(r["best"]),
                "mse": r["mse"],
                "total_loss": r["loss"] + cfg.cost_weight * units,
                "bayes": bayes,
                "bayes_hit": int(menu[bayes]["best"]),
                "call_ids": " ".join(map(str, trace["calls"])),
            }
        )
    return results


def summarize(results, receipts):
    out = {}
    for phase in ("adaptive", "fixed"):
        pairs = {}
        summary = {}
        for arm in ("original", "revised"):
            rows = [r for r in results if r["arm"] == arm and r["phase"] == phase]
            check([r["case"] for r in rows] == list(CASES), "Incomplete pairing")
            pairs[arm] = np.array([[r["hit"], r["total_loss"]] for r in rows])
            summary[arm] = {
                "hits": sum(r["hit"] for r in rows),
                "active_cases": sum(r["active"] > 0 for r in rows),
                "active_tests": sum(r["active"] for r in rows),
                "purchases": sum(len(r["tests"].split()) for r in rows),
                "unchanged_commits": sum(r["final"] == 36 for r in rows),
                "mean_units": fmean(r["units"] for r in rows),
                "mean_total_loss": fmean(r["total_loss"] for r in rows),
                "bayes_hits": sum(r["bayes_hit"] for r in rows),
            }
        delta = pairs["revised"] - pairs["original"]
        idx = np.random.default_rng(632110).integers(0, len(delta), (10000, len(delta)))
        boot = delta[idx].mean(1)
        for j, metric in enumerate(("accuracy", "total_loss")):
            summary[metric + "_difference"] = {
                "mean": float(delta[:, j].mean()),
                "ci95": np.quantile(boot[:, j], [0.025, 0.975]).tolist(),
            }
        out[phase] = summary
    inputs = sum(r["response"]["usage"]["input_tokens"] for _, r in receipts)
    check(inputs * RATE / 1e6 <= LIMIT, "Budget exceeded")
    out["usage"] = {
        "calls": len(receipts),
        "forecasts": sum(s["stage"] == "forecast" for s, _ in receipts),
        "choices": sum(s["stage"] == "choice" for s, _ in receipts),
        "shared_forecasts": sum(len(r["call_ids"].split()) for r in results) - len(receipts),
        "input_tokens": inputs,
        "output_tokens": sum(r["response"]["usage"]["output_tokens"] for _, r in receipts),
        "estimated_usd": inputs * RATE / 1e6,
        "first_call": receipts[0][0]["start"],
        "last_call": receipts[-1][1]["end"],
    }
    return out


def rounded(x):
    if isinstance(x, float):
        return round(x, 10)
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return x


def outputs():
    for line in (
        (HERE / "frozen.sha256").read_text() + (HERE / "records.sha256").read_text()
    ).splitlines():
        digest, name = line.split()
        check(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, "Changed file " + name
        )
    traces, receipts = replay()
    rows = score(traces)
    summary = rounded(summarize(rows, receipts))
    csvfile = io.StringIO()
    writer = csv.DictWriter(csvfile, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rounded(rows))
    return {
        "tables.md": tables(summary, rows),
        "cases.csv": csvfile.getvalue(),
        "summary.json": json.dumps(summary, indent=2) + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, text in outputs().items():
        if args.write:
            (HERE / name).write_text(text)
        else:
            check((HERE / name).read_text() == text, "Changed output " + name)
    print((HERE / "summary.json").read_text())
