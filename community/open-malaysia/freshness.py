"""Offline-first freshness exercise; Python 3.9+, standard library only."""
import argparse, json
from datetime import datetime, timezone
from pathlib import Path

def assess(observed, checked, max_hours):
    if max_hours <= 0:
        raise ValueError("Cadence threshold must be positive")
    if not observed:
        return {"status": "unknown", "age_hours": None}
    a = datetime.fromisoformat(observed.replace("Z", "+00:00"))
    c = datetime.fromisoformat(checked.replace("Z", "+00:00"))
    if a.tzinfo is None or c.tzinfo is None:
        raise ValueError("Timezone required")
    age = (c-a).total_seconds()/3600
    return {"status": "unknown" if age < 0 else "stale" if age > max_hours else "fresh", "age_hours": age}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("fixture", type=Path)
    args = p.parse_args()
    data = json.loads(args.fixture.read_text())
    print(json.dumps({**data, **assess(data["observed"], data["checked"], data["max_hours"])}, indent=2))
