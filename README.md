# Jev as an experimental scientist

**Can Jev decide what to measure, when to stop, and what to change?** In each of eight synthetic systems, I gave TypeSafe’s `jev-1.14.0` a noisy baseline, two target values and a budget for up to four experiments. It could choose from 36 measurements and nine final actions. The simulator kept the true system hidden.

**Jev chose no intervention in all eight systems.** That was the best action in two. A fresh paired experiment tested whether clearer instructions or better measurements would change Jev’s decisions.

## Was Jev picking the first option?

**Jev chose no intervention 505 of 512 times when it appeared after the first position.** In a follow-up on the same eight systems, I shuffled the nine final actions, varied their labels and compared raw measurements with summaries. In the six systems where intervention was best, Jev still chose no change in 449 of 456 presentations.

| Evidence shown to Jev | No intervention | Best action | Mean final loss ↓ |
|---|---:|---:|---:|
| Raw readings | 297/304 | 77/304 | 0.63393 |
| Means and changes from baseline | 304/304 | 76/304 | 0.64000 |

The reported probability of no change averaged 36.9% when it appeared first in shuffled menus and 32.1% in later positions. Summarizing the measurements did not improve accuracy. These 608 decisions are repeated presentations of eight systems with the two prompts below.

[Menu experiment and seven exceptions](menu/README.md) · [Results by position and prompt](menu/tables.md) · [All 608 decisions](menu/decisions.csv)

## Did the revised prompt help?

On December 23, 2026, I ran both prompts on the same eight systems using `jev-1.14.0`. The revision explained the known baseline, the value of testing and how to compare doses. **Both prompts scored 2/8 in both tests.** Jev chose no intervention in all 32 final decisions.

| Test | Original prompt | Revised prompt | Mean total loss, original → revised ↓ |
|---|---:|---:|---:|
| Jev chose its own measurements | 2/8 | 2/8 | 0.66475 → 0.64350 |
| Both prompts received the same three active measurements | 2/8 | 2/8 | 0.70400 → 0.70400 |

The revised prompt cut purchases from eight to one. That accounts for the entire decrease in loss. Stopping immediately without intervening would have scored 2/8 at a loss of 0.64000.

The second test isolates the final decision. A Bayesian estimator using the same readings got **8/8**, so measurement selection alone cannot explain Jev’s misses. The estimator implements the simulator family numerically. The prompt and the fixed schedule were developed on these cases, and each condition ran once per system.

[Paired results and per-system paths](paired/tables.md) · [What changed](paired/methods.md) · [Revised prompt](diagnostics/prompts.py) · [All 57 new API calls](paired/records/calls.jsonl)

## Original study · November 14, 2026

The following figures and original results describe the earlier run. Six of the seven measurements Jev bought could not distinguish the possible systems, even with perfect readout precision.

[Replay a decision](#replay-a-decision) · [Methods](docs/methods.md) · [Recorded requests](data/decision) · [Results](results/summary.json) · [Linux and macOS checks](https://github.com/Vajraaaang/jev-experimental-science/actions/workflows/tests.yml)

![Three systems stopped immediately, four bought one control, and one bought three measurements. Jev left all eight unchanged. Six had a better option.](figures/decisions.svg)

## What happened in one experiment?

In [system m007](docs/decision.md), Jev needed to raise X6 to 0.58 and lower X7 to 0.42. It first paid to observe the unchanged system. It then reduced input X0 and saw both readings move toward their targets. Jev ordered another unchanged measurement and stopped without intervening.

The run used **7.2 of 8 measurement units**, seven API calls and 1.89 seconds. A Bayesian model given exactly those readings chose a stronger reduction of X0. Replaying that choice cut mean squared error (MSE) from 0.006400 to 0.000899.

## How good were the decisions?

I scored every possible final action after each run. A match means the chosen action minimized 100 × target MSE + 0.05 × final dose. Ties count. Total loss adds 0.01 per measurement unit.

| Who chose the measurements → final action | Best action | Mean target MSE ↓ | Mean units ↓ | Mean total loss ↓ |
|---|---:|---:|---:|---:|
| Stop immediately → no change | 2/8 | 0.006400 | 0.00 | 0.64000 |
| **Jev → Jev** | **2/8** | **0.006400** | **2.25** | **0.66250** |
| Jev → Bayesian model | 3/8 | 0.005712 | 2.25 | 0.59873 |
| Fixed schedule → Bayesian model | 6/8 | 0.003674 | 6.40 | 0.45137 |
| Bayesian planner → Bayesian model | 8/8 | 0.002308 | 4.40 | 0.30475 |

Changing only the final decision helped in one case. The other five misses had no measurements with an active intervention. The planner knew the simulator’s mathematical family, which makes it a strong reference. [All 72 final actions](results/final_choices.csv) · [Per-system choices](results/cases.csv)

## What did the forecast task reward?

A separate test fixed the measurements in advance. Jev predicted whether the mean of eight noisy readings would exceed the observed baseline mean. Across **48 forecasts** its Brier score was **0.26511**, compared with 0.25000 for predicting 50% every time and 0.22480 for the Bayesian model. Lower scores indicate better probabilities.

The Jev minus Bayesian difference was +0.04030. A paired 95% bootstrap interval of +0.01002 to +0.07051 treats each system as one unit.

![The Jev minus Bayesian Brier gap was 0.082 for 16 unaffected readings and 0.019 for 32 readings the intervention could affect.](figures/forecast-gap.svg)

**One third of the questions accounted for 68% of the error gap.** The input could never affect X5 in those 16 questions. Knowing the baseline and noise level was enough to match the Bayesian forecast on them. This post hoc check shows how the benchmark rewards modeling measurement noise. [Bias analysis and uncertainty](docs/methods.md#what-the-forecast-task-measures) · [All 48 forecasts](results/probe.csv)

## Cost and latency

| Eight runs each | API calls | Estimated input cost, total | Median call | Median run |
|---|---:|---:|---:|---:|
| Jev chooses experiments | 29 | $0.01051 | 227 ms | 1.203 s |
| Jev forecasts fixed experiments | 24 | $0.00362 | 196 ms | 0.833 s |

![Case times ranged from 0.59 to 1.89 seconds, split by forecast calls, choice calls and local work.](figures/time-and-cost.svg)

During decision runs, 14 forecast requests covered 972 possible outcomes and consumed 63% of the input tokens. Jev bought measurements for just 14 of those outcomes. The estimates use the recorded rate of $0.042 per million input tokens. Measurement units are virtual. Run times include simulation, reference calculations and logging. [Call records](results/calls.csv)

## Replay a decision

From a clone with Python 3.12, run the following in a virtual environment. Replay needs no API key.

```bash
python -m pip install -r requirements.lock
python reproduce.py --case m007
PYTHONPATH=src python -m paired.replay
PYTHONPATH=src python -m menu.replay
python -m pytest
```

The first replay verifies the original journals, reruns the simulator, checks the Bayesian reference and compares the original tables and figures with the committed version. The second replay verifies the paired requests, responses, paths and results. The third checks the randomized menus, label mappings and summary comparisons. [Jev request builder](docs/jev.md) · [Scoring code](src/experimentlab/grading.py) · [Evidence guide](data/README.md)

**Scope.** This is a development study of eight synthetic systems, with one run per condition per system. One system also served in an engineering check. The follow-ups reused these systems. Testing on new systems and flipping target directions while holding the evidence fixed remain open questions.
