# Evidence guide

The run used TypeSafe Jev `jev-1.14.0` on November 14, 2026. This archive includes every system from the standalone decision condition, the fixed forecast condition and the paired local planner. Those conditions use the same eight systems. Only the first two make hosted requests.

| Folder | What it contains | Hosted calls | How to read the final choice |
|---|---|---:|---|
| [decision](decision) | Eight Jev decision histories | 29 | Jev chose the measurements and final action |
| [probe](probe) | Eight fixed histories, three experiments each | 24 | Jev forecast the measurements. A local Bayesian model chose the final action |
| [planner](planner) | Eight adaptive reference histories | 0 | A local Bayesian planner chose both |

## Provenance

The 24 JSON Lines journals are byte-for-byte copies from public revision `07b33ea53800e059fa637195602ecdf781d70781`. The file names now identify just the condition and system. To locate their source blobs in Git history, use the original file stems `mNNN-jev_only-snone`, `mNNN-probe-snone` and `mNNN-voi-snone`. The run was part of a larger evaluation. Gaps between call indices reflect other conditions excluded from this question. No runs were selected by score.

[tasks.json](tasks.json) combines the eight recorded parameter sets, targets, episode seeds and original run configuration. The source generator used seed 991331 and episode seeds 991332000 through 991332007. System m000 also appeared in an engineering fixture. The archive covers the development set only.

Each journal line contains a sequence number, timestamp, event and hash of the previous line’s record. A record’s SHA-256 covers the canonical JSON excluding its own hash. [checksums.sha256](checksums.sha256) binds the files used by the replay. These checks detect changes relative to the release. They do not certify service internals or independently attest timestamps.

## Reading the outputs

- [cases.csv](../results/cases.csv) lists the target pair, ordered measurement IDs, final decisions, all tied best choices, costs and durations. An empty measurement field means immediate commitment. `same_data` is the Bayesian decision on Jev’s history.
- [final_choices.csv](../results/final_choices.csv) gives all nine final actions per system. ID 36 leaves inputs alone. IDs 37–44 apply 0.4 or 0.8 to X0, then X1, X2 and X3 in order.
- [purchased.csv](../results/purchased.csv) contains only the 14 outcomes observed after Jev chose to measure. [probe.csv](../results/probe.csv) contains the 48 fixed outcomes and the probabilities for each comparison. `reachable` indicates a directed path from the input to the readout.
- [calls.csv](../results/calls.csv) joins each API call to its role, system and zero-based step. Each forecast request can contain many questions. Latency uses milliseconds. [summary.json](../results/summary.json) contains the aggregate results and bootstrap intervals.

## Reproduction boundary

`python reproduce.py` replays recorded actions with the original simulator settings, checks the reference calculations and compares all generated outputs. The tests also reconstruct the Jev requests from public observations. The repository supplies recorded replies, with no credentials, service calls or model weights required. Formatted results retain up to ten decimal places. Scoring uses full precision.

The repository has no explicit reuse license. See [citation metadata](../CITATION.cff) and [methods](../docs/methods.md).
