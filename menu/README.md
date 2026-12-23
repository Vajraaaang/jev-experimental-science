# Would Jev still choose no intervention if it appeared last?

**Yes, in 62 of 64 last-position decisions.** Jev chose no intervention 601 times across 608 fresh requests. In the six systems where an intervention was optimal, Jev still left the system unchanged in **449 of 456** presentations. In the two systems where leaving it alone was optimal, Jev did so in all 152.

These are repeated presentations of **eight systems**, with both previous prompts. This experiment tests how Jev 1.14 uses evidence when making a final choice. Jev had no opportunity to buy a different experiment.

[Results by prompt and position](tables.md) · [Protocol](protocol.md) · [All decisions](decisions.csv) · [Replay](#replay-without-an-api-key)

## Did Jev just pick the first option?

For each system we gave Jev the same three experiments as the [paired interpretation test](../paired/methods.md). We kept the descriptions of all nine final actions. In one block the actions kept their IDs as they moved. In the other block the IDs stayed with the positions, so the no-intervention description appeared under every ID. The same nine balanced orders were used in both blocks. Each action occupied each position once per system, prompt and measurement format.

| Position of no intervention in the shuffled menus | No intervention chosen | Mean probability assigned to it |
|---|---:|---:|
| First | 64/64 (100%) | 36.9% |
| Second through ninth | 505/512 (98.6%) | 32.1% |

Moving no intervention away from first was associated with a 4.8 percentage point drop in its average choice probability. The chosen action rarely changed. In the block where both label and position varied, Jev still picked no intervention **252/256** times when it appeared after the first slot. A preference for the first position or the label `action_36` alone cannot explain these decisions.

The 576 shuffled presentations above exclude the 32 original-order controls. We verified the order sent in each request. The service's internal representation is unknown. Other options also move in each permutation, and a position carries its label in the reassigned block. The probability difference cannot isolate a pure position effect.

## Did simpler measurements help?

The raw condition reported eight measurements per variable. The summary gave their mean, the change from the known untreated value of 0.5, and the common standard error. It gave no suggested action. Each pair shared a system, prompt and menu order.

| Measurement format | No intervention | Best final action | Mean final loss ↓ |
|---|---:|---:|---:|
| Raw replicates | 297/304 | 77/304 (25.3%) | 0.63393 |
| Means and changes | 304/304 | 76/304 (25.0%) | 0.64000 |

The summaries changed seven choices, all toward no intervention. Six changes came from a single system. This gives little evidence about whether summaries would hurt accuracy on new systems.

## What happened in the seven exceptions?

- **m007** accounts for six interventions. Five chose the tested X0 dose of 0.4, which lowered final loss from 0.640 to 0.316. The stronger X0 dose of 0.8 was optimal and appeared once, in request 560. Its loss was 0.130. The best-action score gives no credit for the five partial improvements.
- **m005** accounts for one intervention. Request 597 chose X0 at 0.8, increasing loss to 0.923. The optimal choice was X2 at 0.8.
- Jev chose no intervention on every presentation of the other six systems. The unchanged option never received more than half of the reported probability, but it usually outranked every individual alternative. The eight active options divide the remaining probability. One intervention and one no-change decision were tied for first with another option. We retain the API's returned choice in both cases.

The result supports a strong preference for no intervention under this nine-choice interface. It leaves open whether the cause is the wording of the action, how probability is distributed across eight active alternatives, or difficulty comparing effects and doses. A focused next test would first ask whether any intervention beats leaving the system alone, and then ask which one. Both false interventions and missed interventions would matter.

## Evidence and scope

The December 23, 2026 run used `jev-1.14.0` for 608 separate decisions with no failed calls. At the [published rate](https://docs.typesafe.ai/models), 2,269,512 input tokens and 67,488 free output tokens cost an estimated **$0.09532**. There were no new forecasts. The simulation used purchases 7, 12 and 20. They cost 6.4 units in every condition, so total loss is final loss plus 0.064. Tied optimal actions count as correct.

The systems and fixed measurement schedule were studied previously. Every system contributes equally to the averages. Neither the 608 requests nor the 304 format pairs represent independent systems. These descriptive results are specific to the tested interface, version, prompts and development systems.

## Replay without an API key

From the repository root with the [project dependencies](../requirements.lock) installed, run

```bash
PYTHONPATH=src python -m menu.replay
python -m pytest tests/test_menu.py
```

The [replay](replay.py) verifies the [frozen inputs](frozen.sha256) and [record checksum](records.sha256), rebuilds each ordered request, validates the reported answer, maps its label to a simulator action and recomputes all scores. The [JSON Lines journal](records/calls.jsonl) contains the requests and sanitized replies. Each request precedes its reply. The [CSV](decisions.csv) uses one-based positions and records both the literal label and decoded action. The [summary](summary.json) gives counts as numerator and denominator pairs. The hashes support reproducibility, without independent attestation of the provider or time.
