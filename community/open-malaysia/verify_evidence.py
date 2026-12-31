"""Read-only verification of a captured CSV against its evidence manifest."""
import argparse
import csv
import hashlib
import io
import json
from datetime import datetime
from pathlib import Path


def verify(folder):
    raw = (folder / "source.csv").read_bytes()
    evidence = json.loads((folder / "evidence.json").read_text(encoding="utf-8"))
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    rows = list(reader)
    dates = [datetime.strptime(row["date"], "%Y-%m-%d").date() for row in rows]
    if not dates:
        raise ValueError("No data rows")
    expected = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                "rows": len(rows), "columns": reader.fieldnames,
                "earliest_effective_date": min(dates).isoformat(),
                "latest_effective_date": max(dates).isoformat()}
    for key, value in expected.items():
        if evidence.get(key) != value:
            raise ValueError(f"Mismatch: {key}")
    return expected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps({"verified": True, **verify(args.folder)}, indent=2))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        p.exit(2, f"Verification failed: {exc}\n")


if __name__ == "__main__":
    main()
