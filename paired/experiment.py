"""Two prompts, same eight systems. No network access on replay."""

import json
import math
import random
from pathlib import Path

from diagnostics.prompts import variant
from experimentlab.envs import ScientistEnv
from experimentlab.jev import decision_request, run_decisions
from experimentlab.study import CASES, MODEL, load_tasks

ROOT = Path(__file__).resolve().parents[1]
FIXED = (7, 12, 20)
MAX_CALLS = 8 * 2 * (9 + 1)
RESERVE = 65536
RATE = 0.042
LIMIT = 3.0


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def plan():
    rng = random.Random(632109)
    for phase in ("adaptive", "fixed"):
        names = list(CASES)
        rng.shuffle(names)
        first = ["original", "revised"] * 4
        rng.shuffle(first)
        for case, arm in zip(names, first, strict=True):
            for label in (arm, "original" if arm == "revised" else "revised"):
                yield phase, case, label


def probability(x):
    return type(x) in (float, int) and 0 <= x <= 1


def clean(req, reply):
    """Allowlist only numeric results, legal action labels, model name and usage."""
    usage = {k: reply["usage"][k] for k in ("input_tokens", "output_tokens")}
    if (
        reply["model"] != MODEL
        or set(reply["answers"]) != set(req["questions"])
        or any(type(n) is not int or n < 0 for n in usage.values())
        or not 0 < usage["input_tokens"] <= RESERVE
    ):
        raise ValueError("Invalid model, answers or token counts")
    answers = {}
    for name, q in req["questions"].items():
        a = reply["answers"][name]
        if a["type"] != q["type"]:
            raise ValueError("Wrong answer type")
        if q["type"] == "noul":
            if not probability(a["noul"]):
                raise ValueError("Invalid forecast")
            answers[name] = {"type": "noul", "noul": a["noul"]}
        else:
            p, choice = a["probabilities"], a["choice"]
            if (
                set(p) != set(q["criteria"])
                or choice not in p
                or not probability(a["confidence"])
                or not all(map(probability, p.values()))
                or abs(math.fsum(p.values()) - 1) > 0.001000000001
                or p[choice] < max(p.values()) - 1e-6
            ):
                raise ValueError("Invalid choice")
            answers[name] = {
                "type": "choice",
                "choice": choice,
                "probabilities": p,
                "confidence": a["confidence"],
            }
    return {"answers": answers, "model": MODEL, "usage": usage}


def run(dispatch):
    tasks, config = load_tasks(ROOT)
    traces = []
    shared = {}
    for phase, case, arm in plan():
        env = ScientistEnv(tasks[CASES.index(case)], config)
        calls = []

        def ask(req, arm=arm, case=case, phase=phase, env=env, calls=calls):
            forecast = "next_action" not in req["questions"]
            if not forecast:
                req = variant(req, revised=arm == "revised")
            key = (case, wire(req))
            if forecast and key in shared:
                call_id, response = shared[key]
            else:
                meta = {
                    "phase": phase,
                    "case": case,
                    "arm": arm,
                    "stage": "forecast" if forecast else "choice",
                    "step": env.count,
                }
                call_id, response = dispatch(meta, req)
                response = clean(req, response)
                if forecast:
                    shared[key] = (call_id, response)
            calls.append(call_id)
            return response

        if phase == "adaptive":
            ids = [s.action_id for s in run_decisions(env, ask)]
        else:
            env.reset()
            for i in FIXED:
                obs, _, done, _, info = env.step(i)
                if info or done:
                    raise ValueError("Invalid schedule")
            if obs["action_mask"][:36].any():
                raise ValueError("Expected only commitments")
            reply = ask(decision_request(obs, env.actions, {}))
            choice = int(reply["answers"]["next_action"]["choice"].removeprefix("action_"))
            env.step(choice)
            ids = [*FIXED, choice]
        traces.append({"phase": phase, "case": case, "arm": arm, "actions": ids, "calls": calls})
    return traces
