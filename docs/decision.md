# The experiment Jev almost solved

In system **m007**, the goal was to move two outputs from around 0.50 toward **X6 = 0.58** and **X7 = 0.42**. Only the simulator knew how the four adjustable inputs connected to those outputs. Jev received the family of possible connections, the noise level, a baseline sample and the legal options.

## What Jev saw

Each row below is the mean of eight noisy readings per output from a fresh simulation. The final two columns show the probabilities Jev assigned **before** each purchase to the event that the new mean would exceed the initial baseline.

| Step | Input and time | Units | X6 | X7 | P(X6 rises) | P(X7 rises) |
|---|---|---:|---:|---:|---:|---:|
| Baseline | Unchanged, time 0 | Setup | 0.4918 | 0.4926 | — | — |
| 1 · action 3 | Unchanged, time 6 | 2.7 | 0.5117 | 0.4971 | 0.57 | 0.43 |
| 2 · action 7 | Reduce X0 by 0.4, time 6 | 2.8 | 0.5176 | 0.4732 | 0.59 | 0.49 |
| 3 · action 1 | Unchanged, time 1 | 1.7 | 0.5022 | 0.4950 | 0.57 | 0.51 |

The second experiment moved both sample means in the desired directions relative to baseline. The third measured the untreated system again. It could tell Jev about a fresh noise realization, but every candidate system had the same untreated equilibrium. That measurement could not distinguish their responses to X0.

Jev had 0.8 units left. The cheapest measurement cost 1.7, so only the nine final actions remained. It selected **action 36**, leaving all inputs unchanged. The recorded choice gives no reliable explanation of why.

## What would have changed the result?

I kept the measurement history fixed and replaced the final choice with the action minimizing expected loss under the Bayesian model. It chose action 38. I then scored every final option using the same hidden system and evaluation seed. The scores below exclude the 0.072 measurement penalty already incurred by all three choices.

| Final choice | Target MSE | Final loss |
|---|---:|---:|
| Jev, no intervention (36) | 0.006400 | 0.640000 |
| Repeat the tested dose on X0 (37) | 0.002962 | 0.316167 |
| Bayesian choice, reduce X0 by 0.8 (38) | 0.000899 | 0.129862 |

Reducing X1 by 0.8 (40) tied action 38. The grader accepts both. Only the retrospective grader can evaluate all nine actions against the true system.

This was the only Jev run with an active experiment. It illustrates a failure to turn informative measurements into a final action. The other five missed opportunities require a different test of how Jev selects measurements.

## Inspect the evidence

```bash
python reproduce.py --case m007
```

[Public requests and responses](../data/decision/m007.jsonl) · [Measured events](../results/purchased.csv) · [Scored alternatives](../results/final_choices.csv) · [All calls](../results/calls.csv) · [Study overview](../README.md)
