"""Replay all recorded experiments, check the publication or inspect one system."""

import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from experimentlab.analysis import analyze
from experimentlab.envs import catalogue
from experimentlab.figures import figures
from experimentlab.jev import describe
from experimentlab.study import CASES


def rounded(value):
    """Publish stable decimals across numerical runtimes. Use full precision to score."""
    if isinstance(value, float):
        return round(value, 10)
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(item) for item in value]
    return value


def outputs(summary, tables):
    yield "results/summary.json", json.dumps(rounded(summary), indent=2, allow_nan=False) + "\n"
    for name, rows in tables.items():
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rounded(rows))
        yield f"results/{name}.csv", stream.getvalue()
    for name, svg in figures(summary, tables).items():
        yield f"figures/{name}", svg


def show_case(tables, name):
    case = next(c for c in tables["cases"] if c["case"] == name)
    menu = catalogue()
    print(f"\n{name}   Target X6 = {case['target_x6']:.2f}, X7 = {case['target_x7']:.2f}")
    for i, aid in enumerate(case["measurements"].split()):
        print(f"{i + 1}. {describe(menu[int(aid)])}")
        for row in tables["purchased"]:
            if row["case"] == name and row["step"] == i:
                print(
                    f"   X{row['node']}   baseline {row['threshold']:.4f}   "
                    f"observed {row['observed_mean']:.4f}   P(increase) {row['jev']:.2f}"
                )
    print(f"Jev chose {case['jev']}   {describe(menu[case['jev']])}")
    print(
        f"{case['jev_units']:.1f} measurement units   {case['decision_calls']} calls   "
        f"${case['decision_usd']:.6f} estimated   {case['decision_seconds']:.3f} s"
    )
    print("\nAction   Target MSE   Final loss   Hindsight")
    for r in tables["final_choices"]:
        if r["case"] == name:
            print(
                f"{r['action']:>6}   {r['mse']:10.6f}   {r['loss']:10.6f}   "
                f"{'best' if r['best'] else ''}"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the tables and figures")
    parser.add_argument("--case", choices=CASES, help="print a decision path and all final options")
    args = parser.parse_args()
    summary, tables = analyze(ROOT)
    for name, content in outputs(summary, tables):
        path = ROOT / name
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != content:
            raise SystemExit(f"Recomputed output differs from {name}")
    n = summary["systems"]
    scores = summary["forecasts"]["all"]
    usage = summary["usage"]["decision"]
    print(
        f"Verified {n} systems, {len(tables['calls'])} recorded calls and {scores['n']} fixed forecasts."
    )
    print(
        f"Jev matched the best final action in {summary['decisions']['jev']['best']}/{n} systems."
    )
    print(f"Brier   Jev {scores['brier']['jev']:.5f}   Bayesian {scores['brier']['posterior']:.5f}")
    print(
        f"Decision runs   ${usage['estimated_usd']:.5f} total input cost   "
        f"{usage['median_case_s']:.3f} s median"
    )
    if args.case:
        show_case(tables, args.case)


if __name__ == "__main__":
    main()
