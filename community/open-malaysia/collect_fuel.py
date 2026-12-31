"""Collect public fuel CSV evidence; no freshness verdict inferred."""
import csv, hashlib, io, json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
URL = "https://storage.data.gov.my/commodities/fuelprice.csv"
def collect():
    with urlopen(URL, timeout=30) as response:
        raw = response.read(20_000_001)
    if len(raw) > 20_000_000:
        raise ValueError("Unexpectedly large response")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    rows = list(reader)
    if not rows or "date" not in (reader.fieldnames or []):
        raise ValueError("Missing rows or date column")
    dates = [datetime.strptime(row["date"], "%Y-%m-%d").date() for row in rows]
    latest = max(dates).isoformat()
    evidence = {"source": URL, "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                "rows": len(rows), "latest_effective_date": latest,
                "publication_freshness": "unknown",
                "limitation": "Effective date is not publication time."}
    out = Path("fuel-evidence-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    out.mkdir()
    (out / "source.csv").write_bytes(raw)
    (out / "evidence.json").write_text(json.dumps(evidence, indent=2))
    (out / "REPORT.md").write_text("# Fuel price evidence\n\n" + "\n".join("- " + k + ": " + str(v) for k,v in evidence.items()) + "\n")
    print(out)
if __name__ == "__main__":
    collect()
