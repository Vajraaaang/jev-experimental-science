# Paired Jev results

Each row covers the same eight systems. Hits count ties. Lower total loss is better.
The last column rescores the same purchases with a Bayesian final decision.

| Test | Prompt | Jev hits | Active tests / purchases | Mean units | Mean total loss | Bayes hits |
|---|---|---:|---:|---:|---:|---:|
| Adaptive | Original | 2/8 | 2 / 8 | 2.475 | 0.66475 | 3/8 |
| Adaptive | Revised | 2/8 | 1 / 1 | 0.350 | 0.64350 | 2/8 |
| Fixed | Original | 2/8 | 24 / 24 | 6.400 | 0.70400 | 8/8 |
| Fixed | Revised | 2/8 | 24 / 24 | 6.400 | 0.70400 | 8/8 |

## Changes within the same systems

Differences are revised minus original. Brackets show paired 95% bootstrap intervals.

| Test | Accuracy change (percentage points) | Mean total loss change |
|---|---:|---:|
| Adaptive | +0.0 [+0.0, +0.0] | -0.02125 [-0.03950, -0.00725] |
| Fixed | +0.0 [+0.0, +0.0] | +0.00000 [+0.00000, +0.00000] |

## Decisions by system

Adaptive paths show purchased measurement IDs followed by the final action. Fixed columns show only the final choice after measurements 7, 12 and 20. Bold choices are optimal. Action 36 leaves all inputs unchanged.

| System | Original path | Revised path | Fixed original | Fixed revised | Best final IDs |
|---|---|---|---:|---:|---|
| m000 | 3 → **36** | **36** | **36** | **36** | 36 |
| m001 | 3 → 36 | 7 → 36 | 36 | 36 | 40 |
| m002 | 3 → 36 | 36 | 36 | 36 | 38 |
| m003 | **36** | **36** | **36** | **36** | 36 |
| m004 | 3 → 36 | 36 | 36 | 36 | 42 |
| m005 | 0 → 36 | 36 | 36 | 36 | 42 |
| m006 | 36 | 36 | 36 | 36 | 38 |
| m007 | 3 → 7 → 5 → 36 | 36 | 36 | 36 | 38 40 |

## API usage

Jev answered 41 choice calls and 16 forecast batches. Both arms reused 8 identical forecast batches within pairs. The 57 unique calls used 412,495 input and 34,838 output tokens, for an estimated $0.017325.

[Methods](methods.md) · [Scores](cases.csv) · [Summary](summary.json) · [Paths](records/traces.json) · [Requests and replies](records/calls.jsonl)
