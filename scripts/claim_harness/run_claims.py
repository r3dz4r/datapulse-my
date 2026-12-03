#!/usr/bin/env python3
"""Score the ten frozen DataPulse claims."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from claim_grammar import resolve


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).with_name("claims.json"))
    parser.add_argument("--json", action="store_true", help="Emit the scorecard as JSON.")
    args = parser.parse_args()

    try:
        fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
        results = []
        for claim in fixture["claims"]:
            resolution = resolve(claim, claim["evidence"])
            results.append({
                "id": claim["id"],
                "expected": claim["expected"],
                "actual": resolution["verdict"],
                "reason": resolution["reason"],
                "evidence_ref": resolution["evidence_ref"],
            })
    except (OSError, TypeError, KeyError, ValueError) as error:
        parser.exit(1, f"Could not score fixture: {error}\n")

    score = sum(row["actual"] != "unknown" and row["actual"] == row["expected"] for row in results)
    total = len(results)
    if args.json:
        json.dump({"claims": results, "score": score, "total": total}, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        for row in results:
            sys.stdout.write(f"{row['id']} expected {row['expected']} actual {row['actual']}\n")
        sys.stdout.write(f"score {score}/{total}\n")
    return 0 if score == total == 10 else 1


if __name__ == "__main__":
    raise SystemExit(main())
