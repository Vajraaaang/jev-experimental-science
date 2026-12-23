# How the prompt comparison works

The pilot reuses m000–m007 and their original simulation seeds. Both arms call `jev-1.14.0` afresh. The [November study](../README.md) is a historical reference and contributes no replies to either arm. This is a development comparison because the revision was written after inspecting those eight trajectories.

[Results by system](tables.md) · [Frozen protocol](protocol.md) · [Call records](records/calls.jsonl)

## What the new evidence changes

Both prompts got m000 and m003 right and missed the other six systems in both comparisons. When Jev selected the experiments, the original prompt stopped immediately in two systems and the revised prompt stopped immediately in seven. Each tested an active intervention in just one system. Mean measurement spending fell from 2.475 to 0.350 units. The target MSE was 0.0064 under both prompts. The revision fell short of the protocol’s accuracy criterion.

In the fixed test, both prompts saw three active experiments and only the nine final choices. For example, in m007 the first test moved X6 to 0.5373 and X7 to 0.4715, both toward the targets of 0.58 and 0.42 from the known equilibrium of 0.5. In calls 50 and 51, Jev assigned the highest choice probability to leaving the system unchanged (0.27 original, 0.32 revised). The stronger X0 intervention, one of two best choices, received 0.13 and 0.14. These are menu probabilities. The replies do not explain why Jev favored no change.

The Bayesian model chose a best action in all eight fixed cases. In the [November forecast probe](../docs/methods.md), it scored 6/8 on a different schedule (4, 12, 31). This new test supplies Jev with actual measurements and asks it to commit. The result makes final interpretation a separate concern alongside experiment selection. Testing randomized menu positions and simplified summaries on new systems could help distinguish the effects of presentation from the ability to use the evidence.

## The intervention

The original [choice instruction](../src/experimentlab/jev.py) asks Jev to minimize loss and costs, cautions against interpreting sign forecasts as effect sizes, and permits immediate commitment. The [revision](../diagnostics/prompts.py) explicitly states the untreated equilibrium, sample-mean uncertainty, cost of doing nothing, and how to compare information value and dose alternatives. It leaves the exact experiment and dose to Jev. Any measured difference belongs to this package of changes, including length.

The arms use the same public simulator family, legal menus in the original wire order, forecast procedure, targets, scoring and budgets. Each case receives both prompts consecutively. A seeded shuffle balances which prompt goes first across systems within each comparison. One run per prompt and system cannot measure response variability.

## Two paired comparisons

**Adaptive experiment.** Each prompt controls its entire trajectory. Jev forecasts the next noisy measurements, then chooses one action. If the two trajectories reach identical public forecast requests in the same system, one fresh forecast response supplies both choice requests. All choices are separate calls. Different purchases can lead to different future requests. A secondary analysis replaces just the final choice with a Bayesian estimator applied to the measurements that arm purchased. It shows how useful those histories were to a numerical model with access to the public family.

**Interpretation test.** The simulator runs three tests before either prompt chooses. Action 7 suppresses X0 by 0.4 and reads X6 and X7 at time 6. Actions 12 and 20 separately suppress X1 and X2 by 0.4 and read X4 and X5 at time 1. That spends 6.4 of 8 units. The remaining 1.6 cannot buy another measurement. Both prompts get the same history, an empty forecast table and nine final choices. This schedule was selected after inspecting the eight development cases. Its results describe interpretation on these particular histories.

## Scoring and uncertainty

A hit means the chosen final action is within 1e-12 of the minimum realized final loss across all nine choices. A tie counts for either winner. Total loss adds measurement costs to the final loss. Lower is better.

```text
final loss = 100 × target MSE + 0.05 × final dose
total loss = final loss + 0.01 × purchased measurement units
```

The [analysis](replay.py) subtracts original from revised within each system and resamples the eight system pairs together 10,000 times to form percentile intervals. These exploratory intervals reflect differences between cases. A zero-width interval can occur if all observed differences are identical. This gives little information about variation in future runs. The [protocol](protocol.md) defines the decision criteria.

## Records and reproduction

Each request in `records/calls.jsonl` precedes its sanitized response. Request IDs here are local sequence numbers. The response keeps the version, typed answers, probabilities and usage. Shared forecast IDs can appear in both arms in `records/traces.json`. The usage total counts each dispatched call once. The estimate uses [TypeSafe's Jev 1.14 price](https://docs.typesafe.ai/models) of $0.042 per million input tokens with free output. It is calculated from reported usage, independently of billing credits and the simulator budget.

Run these commands from the repository root using the environment in the main README. Replay requires no API key.

```bash
PYTHONPATH=src python -m paired.replay
python -m pytest
```

Replay checks the frozen files, reconstructs the public requests and menu order, validates each answer and action, reruns the simulator and compares the output files. Numerical request values allow absolute differences up to 1e-12. Hashes bind records to this repository version and cannot independently certify their origin or time. The separate live collector requires an explicit flag and a new output directory.
