"""Generate the GitHub comparison tables from replayed decisions."""


def tables(summary, rows):
    lines = [
        "# Paired Jev results",
        "",
        "Each row covers the same eight systems. Hits count ties. Lower total loss is better.",
        "The last column rescores the same purchases with a Bayesian final decision.",
        "",
        "| Test | Prompt | Jev hits | Active tests / purchases | Mean units | Mean total loss | Bayes hits |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for phase in ("adaptive", "fixed"):
        for arm in ("original", "revised"):
            r = summary[phase][arm]
            lines.append(
                f"| {phase.title()} | {arm.title()} | {r['hits']}/8 | {r['active_tests']} / "
                f"{r['purchases']} | {r['mean_units']:.3f} | {r['mean_total_loss']:.5f} | "
                f"{r['bayes_hits']}/8 |"
            )
    lines.extend(
        [
            "",
            "## Changes within the same systems",
            "",
            "Differences are revised minus original. Brackets show paired 95% bootstrap intervals.",
            "",
            "| Test | Accuracy change (percentage points) | Mean total loss change |",
            "|---|---:|---:|",
        ]
    )
    for phase in ("adaptive", "fixed"):
        a, b = [summary[phase][k + "_difference"] for k in ("accuracy", "total_loss")]
        lines.append(
            f"| {phase.title()} | {100 * a['mean']:+.1f} "
            f"[{100 * a['ci95'][0]:+.1f}, {100 * a['ci95'][1]:+.1f}] | "
            f"{b['mean']:+.5f} [{b['ci95'][0]:+.5f}, {b['ci95'][1]:+.5f}] |"
        )
    lines.extend(
        [
            "",
            "## Decisions by system",
            "",
            (
                "Adaptive paths show purchased measurement IDs followed by the final action. "
                "Fixed columns show only the final choice after measurements 7, 12 and 20. "
                "Bold choices are optimal. Action 36 leaves all inputs unchanged."
            ),
            "",
            "| System | Original path | Revised path | Fixed original | Fixed revised | Best final IDs |",
            "|---|---|---|---:|---:|---|",
        ]
    )
    for case in sorted({r["case"] for r in rows}):
        cells = []
        for phase in ("adaptive", "fixed"):
            for arm in ("original", "revised"):
                r = next(r for r in rows if (r["phase"], r["arm"], r["case"]) == (phase, arm, case))
                choice = f"**{r['final']}**" if r["hit"] else str(r["final"])
                tests = r["tests"].split() if phase == "adaptive" else []
                cells.append(" → ".join([*tests, choice]))
        lines.append("| " + " | ".join([case, *cells, r["best"]]) + " |")
    u = summary["usage"]
    lines.extend(
        [
            "",
            "## API usage",
            "",
            (
                f"Jev answered {u['choices']} choice calls and {u['forecasts']} forecast batches. "
                f"Both arms reused {u['shared_forecasts']} identical forecast batches within pairs. "
                f"The {u['calls']} unique calls used {u['input_tokens']:,} input and "
                f"{u['output_tokens']:,} output tokens, for an estimated ${u['estimated_usd']:.6f}."
            ),
            "",
            (
                "[Methods](methods.md) · [Scores](cases.csv) · [Summary](summary.json) · "
                "[Paths](records/traces.json) · [Requests and replies](records/calls.jsonl)"
            ),
            "",
        ]
    )
    return "\n".join(lines)
