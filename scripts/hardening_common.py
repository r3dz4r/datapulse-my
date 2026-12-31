#!/usr/bin/env python3
"""Wire contracts shared by evidence producers and consumers."""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Leave headroom over the full public health document and observation blob cap.
MAX_JSON_BYTES = 64 * 1024 * 1024
MAX_KEY_BYTES = 4096
MAX_DEPTH = 64
_INSTANT = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def parse_instant(value: object) -> datetime:
    """Accept zoned instants at microsecond precision and normalize to UTC."""
    if not isinstance(value, str) or not _INSTANT.fullmatch(value):
        raise ValueError("expected ISO-8601 instant with timezone offset")
    try:
        return datetime.fromisoformat(value.replace("z", "Z")).astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ValueError("invalid calendar date or UTC instant out of range") from exc


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if len(key.encode("utf-8")) > MAX_KEY_BYTES:
            raise ValueError("JSON field name exceeds byte limit")
        if key in result:
            raise ValueError(f"duplicate JSON member {key[:80]!r}")
        result[key] = value
    return result


def _finite(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite JSON number")
    return value


def _check_tree(value: Any, depth: int = 0) -> None:
    if isinstance(value, (dict, list)):
        if depth >= MAX_DEPTH:
            raise ValueError("JSON nesting exceeds limit")
        for item in value.values() if isinstance(value, dict) else value:
            _check_tree(item, depth + 1)
    elif isinstance(value, str) and not value.isascii():
        value.encode("utf-8")  # reject escaped lone surrogates before canonicalization


def strict_json(raw: bytes) -> Any:
    """Decode UTF-8 without collapsing conflicting claims at any depth."""
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError("JSON document exceeds byte limit")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                           parse_constant=_finite, parse_float=_finite)
    except RecursionError as exc:
        raise ValueError("JSON nesting exceeds limit") from exc
    _check_tree(value)
    return value


def read_bounded(path: Path) -> bytes:
    """Limit the read itself, including when the file grows after open."""
    with path.open("rb") as stream:
        data = stream.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise ValueError("JSON document exceeds byte limit")
    return data


def read_json(path: Path) -> Any:
    """Read a bounded JSON value. Callers validate the required root shape."""
    return strict_json(read_bounded(path))


def validate_dataset_file(path: Path, key: str) -> None:
    """Validate identity before the shell classifier selects its first match."""
    document = read_json(path)
    rows = document.get("datasets") if isinstance(document, dict) else None
    if not isinstance(rows, list):
        raise ValueError("expected a datasets array")
    seen: set[str] = set()
    for row in rows:
        identifier = row.get(key) if isinstance(row, dict) else None
        if not isinstance(identifier, str) or not identifier or identifier in seen:
            raise ValueError(f"invalid or duplicate dataset {key}")
        seen.add(identifier)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Validate health classifier inputs")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    try:
        validate_dataset_file(args.manifest, "id")
        if args.previous.stat().st_size:
            validate_dataset_file(args.previous, "dataset_id")
    except (OSError, ValueError) as error:
        parser.error(str(error))
