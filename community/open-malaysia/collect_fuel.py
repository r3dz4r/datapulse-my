"""Collect public fuel CSV evidence; no freshness verdict inferred."""
import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import mkdtemp
from urllib.request import urlopen

URL = "https://storage.data.gov.my/commodities/fuelprice.csv"
CATALOGUE = "https://data.gov.my/data-catalogue/fuelprice"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
MAX_BYTES = 20_000_000


def collect(output_dir=Path(".")):
    with urlopen(URL, timeout=30) as response:
        status = response.status
        if status != 200:
            raise ValueError(f"Expected HTTP 200; received {status}")
        raw = response.read(MAX_BYTES + 1)
        retrieved = datetime.now(timezone.utc)
    if len(raw) > MAX_BYTES:
        raise ValueError("Unexpectedly large response")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    columns = reader.fieldnames or []
    if not {"date", "series_type"}.issubset(columns) or len(columns) != len(set(columns)):
        raise ValueError("Missing required or duplicate CSV columns")
    rows = list(reader)
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError("Empty or malformed CSV")
    dates = [datetime.strptime(row["date"], "%Y-%m-%d").date() for row in rows]
    evidence = {"source": URL, "catalogue": CATALOGUE, "publisher": "Ministry of Finance, Malaysia",
                "license": "CC BY 4.0", "license_url": LICENSE,
                "http_status": status, "retrieved_utc": retrieved.isoformat(),
                "retrieved_myt": retrieved.astimezone(timezone(timedelta(hours=8))).isoformat(),
                "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                "rows": len(rows), "columns": columns,
                "earliest_effective_date": min(dates).isoformat(),
                "latest_effective_date": max(dates).isoformat(),
                "publication_freshness": "unknown",
                "limitation": "Effective date is not publication time. CSV copied unchanged; report derived from it."}
    out = Path(mkdtemp(prefix="fuel-evidence-" + retrieved.strftime("%Y%m%dT%H%M%SZ-"),
                       dir=output_dir))
    (out / "source.csv").write_bytes(raw)
    (out / "evidence.json").write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (out / "REPORT.md").write_text("# Fuel price evidence\n\n" +
        "\n".join("- " + k + ": " + str(v) for k, v in evidence.items()) + "\n", encoding="utf-8")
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
