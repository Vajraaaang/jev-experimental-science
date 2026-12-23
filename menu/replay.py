"""Verify the recorded Jev menus and score actual decisions offline."""

import argparse
import csv
import hashlib
import io
import json
from datetime import datetime
from statistics import fmean

from experimentlab.grading import final_choices
from experimentlab.study import CASES, load_tasks
from paired.experiment import RATE, RESERVE, ROOT, clean
from paired.replay import check, check_request, rounded

from .collect import EXTRA, LIMIT
from .design import IDS, N, build, encode, plan
from .tables import tables

HERE = ROOT / "menu"
MODES = ("natural", "stable", "slots")


def decisions(path):
    """Accept exactly the planned sequence. Rebuild the option mapping independently."""
    tasks, cfg = load_tasks(ROOT)
    scores = {
        name: {r["action"]: r for r in final_choices(t, cfg)}
        for name, t in zip(CASES, tasks, strict=True)
    }
    records = iter(map(json.loads, path.read_text().splitlines()))
    rows = []
    failures = []
    for i, condition in enumerate(plan(), 1):
        req, mapping = build(condition)
        for attempt in range(1, 4):
            sent, got = next(records, None), next(records, None)
            check(sent and got, "Missing request or response")
            check(
                {k: v for k, v in sent.items() if k not in ("start", "request")}
                == {"id": i, "attempt": attempt, **condition},
                "Unexpected condition",
            )
            check_request(sent["request"], req)
            check(
                len(encode(req)) <= 65536
                and got["id"] == i
                and got["attempt"] == attempt
                and datetime.fromisoformat(sent["start"]) <= datetime.fromisoformat(got["end"]),
                "Invalid receipt",
            )
            if "failure" in got:
                check(
                    set(got) == {"id", "attempt", "end", "failure"}
                    and attempt < 3
                    and got["failure"] in {"HTTP 429", "HTTP 503", "HTTP 529"},
                    "Unrecoverable provider failure",
                )
                failures.append(got)
                continue
            check(set(got) == {"id", "attempt", "end", "response"}, "Unexpected response fields")
            reply = clean(req, got["response"])
            check(reply == got["response"], "Unexpected answer metadata")
            break
        answer = reply["answers"]["next_action"]
        order = list(mapping.values())
        action = mapping[answer["choice"]]
        probabilities = {mapping[key]: v for key, v in answer["probabilities"].items()}
        menu = scores[condition["case"]]
        winner = menu[action]
        rows.append(
            {
                "id": i,
                **condition,
                "order": " ".join(map(str, order)),
                "no_change_position": order.index(36) + 1,
                "label": answer["choice"],
                "action": action,
                "choice_position": order.index(action) + 1,
                "p_no_change": probabilities[36],
                "p_first": probabilities[order[0]],
                "margin": probabilities[36] - max(probabilities[j] for j in IDS[1:]),
                "best": " ".join(str(a) for a in IDS if menu[a]["best"]),
                "hit": int(winner["best"]),
                "final_loss": winner["loss"],
                **reply["usage"],
            }
        )
    check(
        next(records, None) is None and len(rows) == N and len(failures) <= EXTRA,
        "Unexpected call count",
    )
    check((len(rows) + len(failures)) * RESERVE * RATE / 1e6 <= LIMIT, "Budget exceeded")
    return rows, failures


def subset(rows, **kwargs):
    return [r for r in rows if all(r[k] == v for k, v in kwargs.items())]


def stats(rows):
    groups = {case: subset(rows, case=case) for case in CASES}
    active = [r for r in rows if r["best"] != "36"]
    idle = [r for r in rows if r["best"] == "36"]

    def avg(fn):
        return fmean(fmean(fn(r) for r in group) for group in groups.values())

    def counts(group):
        return [sum(r["action"] == 36 for r in group), len(group)]

    return {
        "no_change_when_active_best": counts(active),
        "no_change_when_unchanged_best": counts(idle),
        "no_change": counts(rows),
        "correct": [sum(r["hit"] for r in rows), len(rows)],
        "accuracy": avg(lambda r: r["hit"]),
        "mean_loss": avg(lambda r: r["final_loss"]),
        "p_no_change": avg(lambda r: r["p_no_change"]),
        "first_chosen": sum(r["choice_position"] == 1 for r in rows),
        "tied_no_change": sum(abs(r["margin"]) < 1e-10 for r in rows),
    }


def contrasts(rows):
    paired = {}
    for r in rows:
        key = r["case"], r["prompt"], r["rotation"]
        paired.setdefault(key, {})[r["format"]] = r

    def mean_diff(fn):
        return fmean(
            fmean(fn(d["means"]) - fn(d["raw"]) for k, d in paired.items() if k[0] == case)
            for case in CASES
        )

    return {
        "matched_orders": len(paired),
        "choice_changes": sum(d["raw"]["action"] != d["means"]["action"] for d in paired.values()),
        "means_minus_raw_no_change": mean_diff(lambda r: r["action"] == 36),
        "means_minus_raw_p_no_change": mean_diff(lambda r: r["p_no_change"]),
        "means_minus_raw_accuracy": mean_diff(lambda r: r["hit"]),
        "means_minus_raw_loss": mean_diff(lambda r: r["final_loss"]),
    }


def summarize(rows, failures):
    total = sum(r["input_tokens"] for r in rows)
    data = {
        "usage": {
            "completed": len(rows),
            "failures": failures,
            "input_tokens": total,
            "output_tokens": sum(r["output_tokens"] for r in rows),
            "estimated_usd_successes": total * RATE / 1e6,
            "reserved_usd_failures": len(failures) * RESERVE * RATE / 1e6,
        },
        "all": stats(rows),
    }
    for mode in MODES:
        block = subset(rows, mode=mode)
        data[mode] = {"overall": stats(block), "paired": contrasts(block)}
        for prompt in ("original", "revised"):
            data[mode][prompt] = {
                form: stats(subset(block, prompt=prompt, format=form)) for form in ("raw", "means")
            }
        if mode != "natural":
            first = stats(subset(block, no_change_position=1))
            later = stats([r for r in block if r["no_change_position"] != 1])
            data[mode].update(
                first=first,
                later=later,
                first_minus_later_p_no_change=first["p_no_change"] - later["p_no_change"],
                by_position=[stats(subset(block, no_change_position=j)) for j in range(1, 10)],
            )
    return rounded(data)


def outputs():
    for filename in ("frozen.sha256", "records.sha256"):
        for line in (HERE / filename).read_text().splitlines():
            digest, name = line.split()
            check(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest,
                "Changed file " + name,
            )
    rows, failures = decisions(HERE / "records/calls.jsonl")
    summary = summarize(rows, failures)
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rounded(rows))
    return {
        "tables.md": tables(summary),
        "decisions.csv": stream.getvalue(),
        "summary.json": json.dumps(summary, indent=2) + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, text in outputs().items():
        if args.write:
            (HERE / name).write_text(text)
        else:
            check((HERE / name).read_text() == text, "Output mismatch " + name)
    result = json.loads((HERE / "summary.json").read_text())
    print(result["usage"], result["all"])
