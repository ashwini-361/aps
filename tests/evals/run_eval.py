"""Eval harness (P1 curates). Runs each gold idea, scores E1..E10, writes report.md.
Usage: python tests/evals/run_eval.py --gold tests/evals/gold --out tests/evals/report.md
Uses real keys (live sources). CI runs unit tests only, never this."""
from __future__ import annotations
import json
import argparse
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="tests/evals/gold")
    ap.add_argument("--out", default="tests/evals/report.md")
    a = ap.parse_args()
    gold = json.loads((Path(a.gold) / "gold.json").read_text())
    # TODO(P1): for each item -> run orchestrator -> collect trace -> scorers.py
    rows = [f"| {g['id']} | {g['idea'][:40]} | TODO | TODO |" for g in gold]
    Path(a.out).write_text(
        "# Eval report\n\n| id | idea | E7 e2e | E4 evidence |\n|---|---|---|---|\n"
        + "\n".join(rows) + "\n")
    print(f"wrote {a.out} ({len(gold)} gold items)")


if __name__ == "__main__":
    main()
