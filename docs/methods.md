# Methods and limitations

This study asks two distinct questions. Can Jev choose useful measurements and a final intervention? Can it assign accurate probabilities to future observations when someone else chooses the experiment?

The unit of comparison is a **synthetic system**. Each of the eight systems appears once per condition. The fixed schedule gives six related forecast events per system. All conditions completed. These are development observations from one hosted service version. No human scientist comparison or physical experiment took place.

## Experimental decisions

The [simulator](../src/experimentlab/dynamics.py) has four inputs (X0–X3), two intermediate variables (X4–X5) and two outputs (X6–X7). All systems share an untreated equilibrium of 0.5. Signs, gains and rates vary. Each target independently takes value 0.42 or 0.58. Cases were drawn without filtering on whether a target could be reached.

1. Jev sees the target, a noisy baseline for all variables, the generator description and a budget of eight units. The realized parameters, random seeds and final evaluation stay hidden.
2. Each experiment combines one of nine input settings, a duration of one or six time units and either the intermediate or output pair. The nine settings are unchanged inputs or a reduction of 0.4 or 0.8 on one of the four inputs. An experiment costs `1 + 0.2 × time + 0.25 × panel size + 0.25 × dose`. A common setup cost of three units sits outside the variable budget.
3. Before each choice, Jev forecasts two events per affordable experiment in one request. A separate choice request includes those probabilities and all legal options. Only Jev supplies the decisions. If no experiment remains, the choice request goes directly to the nine final actions.
4. A purchase reveals eight noisy replicates for each variable on the chosen panel. Each test starts from a fresh baseline. After at most four purchases Jev must commit. The final input acts for six time units.

The [request builder](jev.md) reproduces the recorded prompt wording and menu order. The choice prompt refers to optional advice but no external action recommendations were provided. That wording is a potential confound.

## Decision accuracy and cost

For each final action the evaluator computes the mean squared error (MSE) across the two outputs and 128 final samples, without readout noise. The sample offset is zero here, so the final state is deterministic. Those 128 samples supply no extra independent evidence.

```text
final loss = 100 × target MSE + 0.05 × final dose
total loss = final loss + 0.01 × purchased measurement units
```

The retrospective [grader](../src/experimentlab/grading.py) tries every final choice against the true simulator with the same seed. It accepts any action within 1e-12 of the minimum final loss. The assay costs already incurred are identical across these alternatives. This check measures choice quality in hindsight. It gives no credit for choosing the best experiment sequence. The total loss separately accounts for the cost of gathering information.

For the **same-data comparison**, the Bayesian model sees exactly the baseline and measurements Jev bought, then chooses the final action minimizing expected loss. Only [m007](decision.md) changes. For the fixed comparison the same estimator sees experiments 4, 12 and 31. For the adaptive comparison the [planner](../src/experimentlab/baselines.py) also decides what to buy, using one-step expected value of information and 12 hypothetical noise draws per design and hypothesis.

The Bayesian model has an important advantage. It implements the known simulator family numerically. It integrates 32 possible sign patterns and two Gauss–Legendre nodes each for gain and rate, giving 128 hypotheses. It updates their weights using the readout likelihood. The true parameters are never inserted into this grid. Jev receives a text description of the same family.

## What the forecast task measures

A forecast asks whether the next noisy sample mean is **strictly greater than the observed baseline mean** for that variable. It says nothing about effect magnitude. The Brier score is the mean of `(probability − binary outcome)²`. The event differs from hitting a target or choosing the best action.

Jev made 972 probability estimates during decision runs. Just 14 had observed outcomes, because Jev chose which measurements to buy. The separate fixed schedule prevents that selection effect. It supplies the same events to every forecaster, and forecasts cannot change the schedule.

| Fixed experiment | Time | Readouts | What could respond? |
|---|---:|---|---|
| 4 · reduce X0 by 0.4 | 1 | X4, X5 | X4 only |
| 12 · reduce X1 by 0.4 | 1 | X4, X5 | X4 only |
| 31 · reduce X3 by 0.4 | 6 | X6, X7 | Both outputs |

**Noise control.** The input has no path to X5 in the first two experiments. The next X5 sample mean has mean 0.5 and standard deviation `0.02 / √8`. For observed baseline mean `b`, the probability of exceeding it is `Φ((0.5 − b) × √8 / 0.02)`, where Φ is the standard normal cumulative distribution function. This matches the posterior within 1e-12 on all 16 unaffected questions. Predicting that probability there and 0.5 on the other 32 questions scores **0.22185** across all 48.

| Forecaster | Brier ↓ |
|---|---:|
| Jev | 0.26511 |
| Constant 0.5 | 0.25000 |
| Bayesian prior without updates | 0.22488 |
| Bayesian posterior | 0.22480 |
| Noise control designed after inspection | 0.22185 |

The 68% share is the sum of Jev minus posterior squared errors on the 16 unaffected events divided by the same sum on all 48. The noise control and this decomposition are **post hoc**. Their main implication is that this task offers little evidence of learning a hidden mechanism from measurements. A stronger test would ask for effect size and score affected and unaffected outputs separately.

**Threshold sensitivity.** The event occurred 31/48 times. Jev assigned mean probability 0.4725 and stayed within 0.43–0.53. Six forecasts were exactly 0.5. Counting ties as positive gives 18/48 correct and counting them as negative gives 16/48. The narrow range and small number of systems limit calibration claims.

**Uncertainty.** The recorded fixed-probe comparison used the Jev minus posterior Brier difference. Resampling eight complete systems with replacement 10,000 times (seed 991499) yields **+0.04030**, with a paired percentile 95% interval of **[+0.01002, +0.07051]**. The original analysis adjusted for three comparisons, giving a 98.33% interval of [+0.00444, +0.07652]. Jev had lower error on two of eight systems. Omitting m000, also used as an engineering fixture, gives +0.03395. Eight clusters make both intervals exploratory.

## Other possible biases

- **Default and menu order.** No intervention comes first among the final choices. The ordering never changed. The data cannot distinguish position bias from a preference to avoid risk.
- **Target direction.** Jev tested before committing in all five cases with X6 target 0.58 and stopped immediately in all three with X6 target 0.42. Systems and noise differed. The next test should flip target direction within each case and independently shuffle the menu.
- **Control measurements.** Untreated observations have the same distribution across systems. Six such measurements used 15.2 of the 18 variable units Jev spent. This property is specific to the matched baseline and known noise level.
- **Scope.** The best-action counts, same-data comparison and bias checks were computed after seeing the runs. One response per system cannot establish repeatability. A new evaluation should freeze these diagnostics before dispatch and use fresh systems.

## Operating measurements

The [53 receipts](../results/calls.csv) record 29 calls in decision runs (14 forecast batches and 15 choices) and 24 calls for fixed forecasts. Decision runs used 250,318 input and 25,606 output tokens. Fixed forecasts used 86,101 input and 1,040 output tokens. All usage was recorded. The study estimated input cost at **$0.042 per million** and assigned no output charge. This is a historical estimate, independent of the virtual budget.

Transport latency covers an individual request. Median and 95th percentile were 227 and 299 ms for decisions including forecasts, and 196 and 295 ms for fixed forecasts. Elapsed time per system begins before reset and includes local reference computation, simulator calls and synchronous logging. It excludes one-time setup of the hypothesis bank. Timings describe one hosted run and are read from the original receipts during replay.

[Study overview](../README.md) · [Evidence and provenance](../data/README.md) · [Analysis](../src/experimentlab/analysis.py)
