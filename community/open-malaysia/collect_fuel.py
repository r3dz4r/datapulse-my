"""Collect public fuel CSV evidence; no freshness verdict inferred."""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp
from urllib.request import urlopen

from evidence_core import URL, MAX_BYTES, MYT, manifest, render_report

def collect(output_dir=Path(".")):
    with urlopen(URL, timeout=30) as response:
        status = response.status
        if status != 200:
            raise ValueError(f"Expected HTTP 200; received {status}")
        raw = response.read(MAX_BYTES + 1)
        retrieved = datetime.now(timezone.utc)
    evidence = manifest(raw, retrieved.isoformat(), retrieved.astimezone(MYT).isoformat())
    out = Path(mkdtemp(prefix="fuel-evidence-" + retrieved.strftime("%Y%m%dT%H%M%SZ-"),
                       dir=output_dir))
    (out / "source.csv").write_bytes(raw)
    (out / "evidence.json").write_bytes((json.dumps(evidence, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    (out / "REPORT.md").write_bytes(render_report(evidence))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", type=Path, default=Path("."),
                   help="Existing directory for a new evidence folder")
    args = p.parse_args()
    try:
        print(collect(args.output_dir))
    except (OSError, ValueError, csv.Error) as exc:
        p.exit(2, f"Collection failed: {exc}\n")


if __name__ == "__main__":
    main()
