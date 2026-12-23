"""Render the protocol's descriptive comparisons for GitHub."""


def ratio(pair):
    return f"{pair[0]}/{pair[1]}"


def tables(data):
    labels = {"natural": "Original order", "stable": "Fixed IDs", "slots": "Reassigned IDs"}
    lines = [
        "# Menu experiment results",
        "",
        "The first column of counts measures missed interventions. The second measures correct decisions to leave the system unchanged. Lower loss is better. Counts include repeated presentations of the same eight systems.",
        "",
        "| Menu | No change when intervention best | No change when optimal | Best choice | Mean final loss | First option picked |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, label in labels.items():
        r = data[mode]["overall"]
        lines.append(
            f"| {label} | {ratio(r['no_change_when_active_best'])} | {ratio(r['no_change_when_unchanged_best'])} | {ratio(r['correct'])} | {r['mean_loss']:.5f} | {r['first_chosen']}/{r['correct'][1]} |"
        )
    lines.extend(
        [
            "",
            "## What changed with simpler measurements?",
            "",
            "Each raw and summary pair uses the same system, prompt and menu. P(no change) is Jev’s mean probability assigned to that option. It describes how Jev distributed probability across the menu.",
            "",
            "| Menu | Prompt | No change, raw → summary | Accuracy, raw → summary | P(no change), raw → summary |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for mode, label in labels.items():
        for prompt in ("original", "revised"):
            raw = data[mode][prompt]["raw"]
            means = data[mode][prompt]["means"]
            lines.append(
                f"| {label} | {prompt.title()} | {ratio(raw['no_change'])} → {ratio(means['no_change'])} | {ratio(raw['correct'])} → {ratio(means['correct'])} | {raw['p_no_change']:.3f} → {means['p_no_change']:.3f} |"
            )
    lines.extend(
        [
            "",
            "## Where was no change in the menu?",
            "",
            "Each row per scheme contains 32 decisions across eight systems, two prompts and two measurement formats. Positions refer to the outgoing request. Fixed IDs keep the same label for every action. Reassigned IDs keep the same label for every position.",
            "",
            "| Position | No change, fixed IDs | P(no change) | No change, reassigned IDs | P(no change) |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for i, (a, b) in enumerate(
        zip(data["stable"]["by_position"], data["slots"]["by_position"], strict=True), 1
    ):
        lines.append(
            f"| {i} | {ratio(a['no_change'])} | {a['p_no_change']:.3f} | {ratio(b['no_change'])} | {b['p_no_change']:.3f} |"
        )
    lines.extend(
        [
            "",
            "[Interpretation](README.md) · [Protocol](protocol.md) · [Decisions](decisions.csv) · [Summary](summary.json)",
            "",
        ]
    )
    return "\n".join(lines)
