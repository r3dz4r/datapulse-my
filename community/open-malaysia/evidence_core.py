"""Local evidence validation primitives; consistency is not authentication."""
import csv
import hashlib
import io
import json
import math
import re
from datetime import date, datetime, timedelta, timezone

URL = "https://storage.data.gov.my/commodities/fuelprice.csv"
CATALOGUE = "https://data.gov.my/data-catalogue/fuelprice"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
MAX_BYTES = 20_000_000
MAX_JSON = 65_536
MAX_REPORT = 65_536
MAX_DEPTH = 32
MYT = timezone(timedelta(hours=8))
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")
HEX = re.compile(r"[0-9a-f]{64}")
FILES = ("source.csv", "evidence.json", "REPORT.md")


def read_bounded(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{path.name} exceeds size limit")
    return raw


def timestamp(value, label):
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise ValueError(f"{label} must be a timezone-aware ISO timestamp with seconds and valid offset")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError:
        raise ValueError(f"{label} is not a valid calendar timestamp") from None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        result[key] = value
    return result


def bad_constant(value):
    raise ValueError(f"Invalid JSON number: {value}")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite JSON number")
    return number


def strict_object(raw):
    if len(raw) > MAX_JSON:
        raise ValueError("JSON exceeds size limit")
    # Count only structural brackets outside JSON strings, before decoding.
    depth = 0
    quoted = escaped = False
    for ch in raw:
        if quoted:
            if escaped:
                escaped = False
            elif ch == 92:
                escaped = True
            elif ch == 34:
                quoted = False
        elif ch == 34:
            quoted = True
        elif ch in (91, 123):
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("JSON exceeds nesting limit")
        elif ch in (93, 125):
            depth -= 1
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                           parse_constant=bad_constant, parse_float=finite_float)
    except RecursionError:
        raise ValueError("JSON exceeds nesting limit") from None
    if type(value) is not dict:
        raise ValueError("JSON must be an object")
    return value


def csv_properties(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Unexpectedly large CSV")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    columns = reader.fieldnames or []
    if (not {"date", "series_type"}.issubset(columns)
            or len(columns) != len(set(columns))
            or any(not c or not re.fullmatch(r"[A-Za-z0-9_]+", c) for c in columns)):
        raise ValueError("Missing required, invalid or duplicate CSV columns")
    count = 0
    earliest = latest = None
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Malformed CSV row")
        value = row["date"]
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Invalid effective date")
        day = date.fromisoformat(value)
        earliest = day if earliest is None else min(day, earliest)
        latest = day if latest is None else max(day, latest)
        count += 1
    if not count:
        raise ValueError("No data rows")
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "rows": count, "columns": columns,
            "earliest_effective_date": earliest.isoformat(),
            "latest_effective_date": latest.isoformat()}


def manifest(raw, utc, myt):
    # Validate recorded clock claims, not their historical truth.
    u = timestamp(utc, "retrieved_utc")
    m = timestamp(myt, "retrieved_myt")
    if u.utcoffset() != timedelta(0) or m.utcoffset() != timedelta(hours=8) or u != m:
        raise ValueError("Retrieval timestamps must represent the same instant in UTC and MYT")
    return {"source": URL, "catalogue": CATALOGUE, "publisher": "Ministry of Finance, Malaysia",
            "license": "CC BY 4.0", "license_url": LICENSE, "http_status": 200,
            "retrieved_utc": utc, "retrieved_myt": myt, **csv_properties(raw),
            "publication_freshness": "unknown",
            "limitation": "Effective date is not publication time. CSV copied unchanged; report derived from it."}


def render_report(evidence):
    # Explicit UTF-8/LF on all platforms. Canonical key order from manifest().
    return ("# Fuel price evidence\n\n" +
            "\n".join("- " + k + ": " + str(v) for k, v in evidence.items()) + "\n").encode("utf-8")


def bundle_digest(blobs):
    # Domain separation, fixed file order, length-framed exact bytes.
    h = hashlib.sha256(b"DataPulse Open Malaysia evidence bundle v1\0")
    for name in FILES:
        raw = blobs[name]
        h.update(name.encode("ascii") + b"\0")
        h.update(len(raw).to_bytes(8, "big"))
        h.update(raw)
    return h.hexdigest()
