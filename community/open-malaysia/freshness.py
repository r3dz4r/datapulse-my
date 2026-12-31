"""Offline-first freshness exercise; Python 3.9+, standard library only."""
import argparse
import json
import math
from pathlib import Path
from evidence_core import MAX_JSON, read_bounded, strict_object, timestamp


def assess(observed, checked, max_hours):
    if (type(max_hours) not in (int, float) or max_hours <= 0
            or (isinstance(max_hours, float) and not math.isfinite(max_hours))):
        raise ValueError("max_hours must be a finite positive number (not boolean)")
    c = timestamp(checked, "checked")
    if observed is None:
        return {"status": "unknown", "age_hours": None}
    a = timestamp(observed, "observed")
    age = (c-a).total_seconds()/3600
    return {"status": "unknown" if age < 0 else "stale" if age > max_hours else "fresh",
            "age_hours": age}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fixture", type=Path)
    args = p.parse_args()
    try:
        data = strict_object(read_bounded(args.fixture, MAX_JSON))
        result = assess(data["observed"], data["checked"], data["max_hours"])
        print(json.dumps({**data, **result}, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, OverflowError, RecursionError) as exc:
        p.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
