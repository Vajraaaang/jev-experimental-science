# Menu experiment results

The first column of counts measures missed interventions. The second measures correct decisions to leave the system unchanged. Lower loss is better. Counts include repeated presentations of the same eight systems.

| Menu | No change when intervention best | No change when optimal | Best choice | Mean final loss | First option picked |
|---|---:|---:|---:|---:|---:|
| Original order | 24/24 | 8/8 | 8/32 | 0.64000 | 32/32 |
| Fixed IDs | 213/216 | 72/72 | 72/288 | 0.63663 | 33/288 |
| Reassigned IDs | 212/216 | 72/72 | 73/288 | 0.63696 | 34/288 |

## What changed with simpler measurements?

Each raw and summary pair uses the same system, prompt and menu. P(no change) is Jev’s mean probability assigned to that option. It describes how Jev distributed probability across the menu.

| Menu | Prompt | No change, raw → summary | Accuracy, raw → summary | P(no change), raw → summary |
|---|---|---:|---:|---:|
| Original order | Original | 8/8 → 8/8 | 2/8 → 2/8 | 0.372 → 0.410 |
| Original order | Revised | 8/8 → 8/8 | 2/8 → 2/8 | 0.356 → 0.396 |
| Fixed IDs | Original | 69/72 → 72/72 | 18/72 → 18/72 | 0.303 → 0.310 |
| Fixed IDs | Revised | 72/72 → 72/72 | 18/72 → 18/72 | 0.330 → 0.355 |
| Reassigned IDs | Original | 69/72 → 72/72 | 19/72 → 18/72 | 0.304 → 0.313 |
| Reassigned IDs | Revised | 71/72 → 72/72 | 18/72 → 18/72 | 0.340 → 0.360 |

## Where was no change in the menu?

Each row per scheme contains 32 decisions across eight systems, two prompts and two measurement formats. Positions refer to the outgoing request. Fixed IDs keep the same label for every action. Reassigned IDs keep the same label for every position.

| Position | No change, fixed IDs | P(no change) | No change, reassigned IDs | P(no change) |
|---:|---:|---:|---:|---:|
| 1 | 32/32 | 0.361 | 32/32 | 0.378 |
| 2 | 31/32 | 0.299 | 31/32 | 0.307 |
| 3 | 32/32 | 0.332 | 32/32 | 0.345 |
| 4 | 32/32 | 0.304 | 31/32 | 0.299 |
| 5 | 32/32 | 0.333 | 32/32 | 0.347 |
| 6 | 32/32 | 0.342 | 32/32 | 0.339 |
| 7 | 32/32 | 0.331 | 32/32 | 0.333 |
| 8 | 31/32 | 0.313 | 31/32 | 0.315 |
| 9 | 31/32 | 0.303 | 31/32 | 0.300 |

[Interpretation](README.md) · [Protocol](protocol.md) · [Decisions](decisions.csv) · [Summary](summary.json)
