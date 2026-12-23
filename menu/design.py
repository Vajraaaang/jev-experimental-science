"""Controlled final-choice experiment. The evaluator alone decodes option labels."""

import json
import random
from functools import lru_cache
from statistics import fmean

from diagnostics.prompts import variant
from experimentlab.envs import ScientistEnv
from experimentlab.jev import decision_request
from experimentlab.study import CASES, load_tasks
from paired.experiment import FIXED, ROOT, wire

IDS = tuple(range(36, 45))
SEED = 239115
N = len(CASES) * 2 * 2 * 19


def encode(obj):
    # Preserve insertion order. Sorting here would undo the stable-label manipulation.
    return json.dumps(obj, separators=(",", ":"), allow_nan=False).encode()


def orders(case):
    # A random cyclic Latin square, with independent row and column permutations.
    rng = random.Random(SEED + CASES.index(case))
    base = list(IDS)
    columns = list(range(9))
    rng.shuffle(base)
    rng.shuffle(columns)
    square = [tuple(base[(i + j) % 9] for j in columns) for i in range(9)]
    rng.shuffle(square)
    if IDS in square:
        square = [row[1::-1] + row[2:] for row in square]
    return square


def plan():
    rows = []
    for case in CASES:
        for prompt in ("original", "revised"):
            for form in ("raw", "means"):
                for mode in ("natural", "stable", "slots"):
                    for i in range(1 if mode == "natural" else 9):
                        rows.append(
                            {
                                "case": case,
                                "prompt": prompt,
                                "format": form,
                                "mode": mode,
                                "rotation": i,
                            }
                        )
    random.Random(SEED + 100).shuffle(rows)
    return rows


@lru_cache
def baseline(case):
    tasks, cfg = load_tasks(ROOT)
    env = ScientistEnv(tasks[CASES.index(case)], cfg)
    env.reset()
    for a in FIXED:
        obs, _, done, _, info = env.step(a)
        if done or info:
            raise ValueError("Invalid schedule")
    if obs["action_mask"][:36].any():
        raise ValueError("Expected only final actions")
    return wire(decision_request(obs, env.actions, {}))


def build(row):
    req = variant(json.loads(baseline(row["case"])), revised=row["prompt"] == "revised")
    state = req["state"]
    if row["format"] == "means":
        for packet in state["history"]:
            values = packet.pop("measurements")
            packet["sample_means"] = {k: round(fmean(v), 6) for k, v in values.items()}
            packet["difference_from_0.5"] = {k: round(fmean(v) - 0.5, 6) for k, v in values.items()}
        state["mean_standard_error"] = round(state["readout_sd"] / state["cohort_size"] ** 0.5, 6)
    mode = row["mode"]
    order = IDS if mode == "natural" else orders(row["case"])[row["rotation"]]
    labels = IDS if mode == "slots" else order
    mapping = {f"action_{k}": a for k, a in zip(labels, order, strict=True)}
    question = req["questions"]["next_action"]
    menu = question["criteria"]
    question["criteria"] = {key: menu[f"action_{a}"] for key, a in mapping.items()}
    state["candidate_action_ids"] = list(labels)
    state["choice_wire_order"] = list(mapping)
    if mode == "stable":
        state["candidate_order"] = "as_listed"
    return req, mapping
