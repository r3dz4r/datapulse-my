"""Offline-first freshness exercise; Python 3.9+, standard library only."""
import argparse
import json
import math
from datetime import datetime
from pathlib import Path


def timestamp(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a timezone-aware ISO timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{label} must be a timezone-aware ISO timestamp") from None
    if result.utcoffset() is None:
        raise ValueError(f"{label} must include a timezone")
    return result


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
        data = json.loads(args.fixture.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("fixture must be a JSON object")
        result = assess(data["observed"], data["checked"], data["max_hours"])
        print(json.dumps({**data, **result}, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, OverflowError) as exc:
        p.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
