# Rebuild a Jev decision

The [Jev interface](../src/experimentlab/jev.py) uses one callable, `transport(request) -> dict`. It sends the public task, targets, budget and measurements. The hidden system parameters and evaluation seed stay in the simulator. The callable returns a decoded `jev-1.14.0` response with one typed answer per question.

From the repository root, run the following after installing the dependencies. The example uses the [saved replies for system 7](../data/decision/m007.jsonl).

```bash
PYTHONPATH=src python - <<'PY'
import json
from pathlib import Path

from experimentlab.envs import ScientistEnv
from experimentlab.jev import run_decisions
from experimentlab.study import load_tasks

root = Path.cwd()
tasks, config = load_tasks(root)
events = [json.loads(line)["event"] for line in
          (root / "data/decision/m007.jsonl").read_text().splitlines()]
replies = iter(e["response"] for e in events if e["kind"] == "api_response")
env = ScientistEnv(tasks[7], config)
steps = run_decisions(env, lambda request: next(replies))
print([s.action_id for s in steps])  # [3, 7, 1, 36]
PY
```

- `run_decisions(env, transport)` asks for the probability that each affordable measurement will exceed its observed baseline. It passes those probabilities to a separate choice request. Jev may measure again or make its final choice. When only final choices remain, it skips the forecast call.
- `run_probe(env, transport)` forecasts and executes the fixed measurements 4, 12 and 31. It stops before the local reference method makes the final choice. Use the corresponding [probe replies](../data/probe/m007.jsonl).
- Both reset the simulator and return a list of `Step(action_id, forecasts)`. Each forecast key identifies an assay and variable, such as `a7_x6`. Invalid responses raise an error. There is no network client or automatic retry.

The example consumes saved replies in sequence. For a full check, run `python -m pytest tests/test_jev.py`. It compares all 53 rebuilt requests to their records, including menu order, and checks the resulting actions. It permits absolute numerical differences up to 1e-12.
