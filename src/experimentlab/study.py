"""Load the frozen eight-system study, verifying inputs before analysis."""

import json
from hashlib import sha256
from pathlib import Path

from .dynamics import Mechanism
from .envs import PilotConfig
from .tasks import PrivateTask, mechanism_hash

CASES = tuple(f"m{i:03}" for i in range(8))
ROLES = ("decision", "probe", "planner")
MODEL = "jev-1.14.0"
PRICE_PER_MILLION = 0.042  # Historical input token estimate for this run.


def verify_inputs(root: Path) -> None:
    expected = {"data/tasks.json"} | {
        f"data/{role}/{case}.jsonl" for role in ROLES for case in CASES
    }
    records = (root / "data/checksums.sha256").read_text().splitlines()
    actual = {str(p.relative_to(root)) for p in (root / "data").rglob("*.json*")}
    if expected != actual or len(records) != len(expected):
        raise ValueError("Incomplete or unexpected study files")
    for line in records:
        digest, name = line.split("  ", 1)
        if name not in expected or sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Invalid evidence checksum for {name}")
        expected.remove(name)


def load_tasks(root: Path) -> tuple[list[PrivateTask], PilotConfig]:
    verify_inputs(root)
    data = json.loads((root / "data/tasks.json").read_text())
    config = PilotConfig(**data["config"])
    if config != PilotConfig(final_cultures=128):
        raise ValueError("Unsupported study configuration")
    tasks = []
    seen = set()
    for i, row in enumerate(data["tasks"]):
        mechanism = Mechanism(**row["mechanism"])
        key = mechanism_hash(mechanism)
        if key != row["mechanism_hash"] or key in seen or row["episode_seed"] != 991332000 + i:
            raise ValueError("Invalid or duplicate system identity")
        seen.add(key)
        tasks.append(PrivateTask(mechanism, tuple(row["target"]), row["episode_seed"]))
    if len(tasks) != len(CASES):
        raise ValueError("Expected all eight systems")
    return tasks, config
