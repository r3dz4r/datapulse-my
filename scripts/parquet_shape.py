#!/usr/bin/env python3
"""Exact shape facts for a downloaded parquet body, read from its footer.

The health probe used to guess a parquet row count by dividing the compressed
byte length by 120. Parquet already records the truth in its footer: the file
metadata carries ``num_rows``, the schema carries every physical leaf column,
and each row group carries per-column min/max/null statistics. This helper
reads only that footer -- never the data pages -- and emits one compact JSON
object on stdout:

* ``record_count``      -- file metadata ``num_rows``.
* ``column_count``      -- physical leaf columns; the synthetic root group is
  not a column and is not counted.
* ``newest_date`` / ``oldest_date`` / ``date_range`` -- the max/min of every
  typed date or timestamp column's row-group statistics.
* ``distinct_dates`` / ``rows_per_date`` / ``largest_gap_days`` -- the same
  semantics as ``probe_facts.py``. They are exact only when the footer proves
  them: every row group holds a single date (min == max) per date column.
  A row group that spans several dates hides its per-date split inside the
  data pages, so those facts are reported as ``null`` (unknown) rather than
  guessed. ``distinct_dates`` is ``0`` only when the schema has no date column.
* ``shape_basis``       -- always ``parquet-metadata``.

Only columns whose *schema type* is a date or timestamp are date columns; a
string column that happens to hold ISO dates is not inferred, because the
footer cannot prove every value parses.

Any failure (pyarrow missing, unreadable footer, not parquet) exits non-zero
with a diagnostic on stderr and nothing on stdout, so the shell probe falls
back to its labelled byte-length estimate without changing the probe outcome.

``--self-check`` writes a synthetic parquet with pyarrow, reads it back and
asserts every fact matches what it wrote.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

SHAPE_BASIS = "parquet-metadata"


def _as_date(value: object) -> date | None:
    """Return the calendar date of a statistics value, else ``None``."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _date_columns(parquet_file: Any) -> list[int]:
    """Leaf column indices whose Arrow type is a date or timestamp."""
    import pyarrow.types as pa_types

    schema = parquet_file.metadata.schema
    arrow_schema = parquet_file.schema_arrow
    indices: list[int] = []
    for index in range(len(schema)):
        path = schema.column(index).path
        # Only top-level date columns map cleanly onto rows; a date nested in
        # a list or struct is not a per-row date.
        if "." in path or path not in arrow_schema.names:
            continue
        field_type = arrow_schema.field(path).type
        if pa_types.is_date(field_type) or pa_types.is_timestamp(field_type):
            indices.append(index)
    return indices


def _date_facts(metadata: Any, date_columns: list[int]) -> dict[str, Any]:
    """Derive date facts from row-group statistics alone."""
    unknown_split = {"distinct_dates": None, "rows_per_date": None, "largest_gap_days": None}
    if not date_columns:
        return {
            "newest_date": None,
            "oldest_date": None,
            "distinct_dates": 0,
            "rows_per_date": None,
            "largest_gap_days": None,
        }

    bounds_known = True
    split_known = True
    newest: date | None = None
    oldest: date | None = None
    rows_by_date: dict[date, int] = {}

    for group_index in range(metadata.num_row_groups):
        group = metadata.row_group(group_index)
        group_rows = group.num_rows
        if group_rows == 0:
            continue
        group_dates: set[date] = set()
        for column_index in date_columns:
            stats = group.column(column_index).statistics
            if stats is None or stats.null_count is None:
                bounds_known = split_known = False
                continue
            if stats.null_count >= group_rows:
                continue  # an all-null column chunk carries no date evidence
            if not stats.has_min_max:
                bounds_known = split_known = False
                continue
            low, high = _as_date(stats.min), _as_date(stats.max)
            if low is None or high is None:
                bounds_known = split_known = False
                continue
            oldest = low if oldest is None else min(oldest, low)
            newest = high if newest is None else max(newest, high)
            if low != high or stats.null_count:
                # Several dates, or a mix of dated and undated rows, in one
                # chunk: the per-date row split lives in the data pages.
                split_known = False
            else:
                group_dates.add(low)
        if split_known:
            # Every row in this group carries exactly ``group_dates``; a row
            # counts once per distinct date, matching probe_facts.py.
            for observed in group_dates:
                rows_by_date[observed] = rows_by_date.get(observed, 0) + group_rows

    if not bounds_known or newest is None or oldest is None:
        return {"newest_date": None, "oldest_date": None, **unknown_split}

    facts: dict[str, Any] = {
        "newest_date": newest.isoformat(),
        "oldest_date": oldest.isoformat(),
        **unknown_split,
    }
    if split_known and rows_by_date:
        ordered = sorted(rows_by_date)
        counts = [rows_by_date[observed] for observed in ordered]
        facts["distinct_dates"] = len(ordered)
        facts["rows_per_date"] = {
            "min": min(counts),
            "mean": sum(counts) / len(counts),
            "max": max(counts),
        }
        if len(ordered) >= 2:
            facts["largest_gap_days"] = max(
                (second - first).days for first, second in zip(ordered, ordered[1:])
            )
    return facts


def parquet_shape(path: str | Path) -> dict[str, Any]:
    """Return the shape facts of the parquet file at ``path``.

    ``pq.ParquetFile`` parses only the footer; no row group is read.
    """
    import pyarrow.parquet as pq

    parquet_file = pq.ParquetFile(path)
    metadata = parquet_file.metadata
    facts = _date_facts(metadata, _date_columns(parquet_file))
    newest, oldest = facts["newest_date"], facts["oldest_date"]
    return {
        "record_count": metadata.num_rows,
        "column_count": metadata.num_columns,
        **facts,
        "date_range": (
            {"start": oldest, "end": newest} if newest is not None else None
        ),
        "shape_basis": SHAPE_BASIS,
    }


def _emit(facts: dict[str, Any]) -> None:
    print(json.dumps(facts, sort_keys=True, separators=(",", ":")))


def self_check() -> int:
    """Write synthetic parquet files, read them back, assert the facts."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    start = date(2026, 11, 1)
    # Single-date row groups: 3 rows on Nov 1, 2 on Nov 2, 4 on Nov 5.
    day_rows = [(start, 3), (start + timedelta(days=1), 2), (start + timedelta(days=4), 4)]
    expected_rows = sum(count for _, count in day_rows)
    failures: list[str] = []

    def check(label: str, actual: object, expected: object) -> None:
        if actual != expected:
            failures.append(f"{label}: expected {expected!r}, got {actual!r}")

    with tempfile.TemporaryDirectory() as directory:
        split_path = Path(directory) / "split.parquet"
        with pq.ParquetWriter(
            split_path,
            pa.schema(
                [
                    ("date", pa.date32()),
                    ("item_code", pa.int32()),
                    ("premise_code", pa.int32()),
                    ("price", pa.float64()),
                ]
            ),
        ) as writer:
            for day, count in day_rows:
                writer.write_table(
                    pa.table(
                        {
                            "date": pa.array([day] * count, pa.date32()),
                            "item_code": pa.array(range(count), pa.int32()),
                            "premise_code": pa.array(range(count), pa.int32()),
                            "price": pa.array([1.5] * count, pa.float64()),
                        }
                    )
                )
        facts = parquet_shape(split_path)
        check("split.record_count", facts["record_count"], expected_rows)
        check("split.column_count", facts["column_count"], 4)
        check("split.oldest_date", facts["oldest_date"], "2026-11-01")
        check("split.newest_date", facts["newest_date"], "2026-11-05")
        check("split.distinct_dates", facts["distinct_dates"], 3)
        check("split.rows_per_date", facts["rows_per_date"], {"min": 2, "mean": 3.0, "max": 4})
        check("split.largest_gap_days", facts["largest_gap_days"], 3)
        check("split.date_range", facts["date_range"], {"start": "2026-11-01", "end": "2026-11-05"})
        check("split.shape_basis", facts["shape_basis"], SHAPE_BASIS)

        # One row group spanning several dates, a timestamp column and a
        # nested column: bounds are exact, the per-date split is unknown, and
        # the struct counts as its two physical leaves.
        mixed_path = Path(directory) / "mixed.parquet"
        pq.write_table(
            pa.table(
                {
                    "observed_at": pa.array(
                        [datetime(2026, 10, 30, 23, 0), datetime(2026, 11, 2, 1, 0)],
                        pa.timestamp("us"),
                    ),
                    "location": pa.array(
                        [{"lat": 1.0, "lon": 2.0}, {"lat": 3.0, "lon": 4.0}]
                    ),
                }
            ),
            mixed_path,
        )
        facts = parquet_shape(mixed_path)
        check("mixed.record_count", facts["record_count"], 2)
        check("mixed.column_count", facts["column_count"], 3)
        check("mixed.oldest_date", facts["oldest_date"], "2026-10-30")
        check("mixed.newest_date", facts["newest_date"], "2026-11-02")
        check("mixed.distinct_dates", facts["distinct_dates"], None)
        check("mixed.rows_per_date", facts["rows_per_date"], None)
        check("mixed.largest_gap_days", facts["largest_gap_days"], None)

        # No typed date column: no date facts, distinct_dates is 0.
        plain_path = Path(directory) / "plain.parquet"
        pq.write_table(pa.table({"name": ["a", "b", "c"]}), plain_path)
        facts = parquet_shape(plain_path)
        check("plain.record_count", facts["record_count"], 3)
        check("plain.column_count", facts["column_count"], 1)
        check("plain.distinct_dates", facts["distinct_dates"], 0)
        check("plain.date_range", facts["date_range"], None)

    for failure in failures:
        print(f"parquet_shape self-check failed: {failure}", file=sys.stderr)
    if failures:
        return 1
    print("parquet_shape self-check passed", file=sys.stderr)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Emit exact parquet shape facts read from the file footer."
    )
    parser.add_argument("path", nargs="?", help="parquet body path")
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="round-trip a synthetic parquet and assert the facts",
    )
    args = parser.parse_args()

    if args.self_check:
        try:
            return self_check()
        except Exception as error:  # noqa: BLE001 - report any self-check failure
            print(f"parquet_shape self-check failed: {error}", file=sys.stderr)
            return 1
    if not args.path:
        parser.error("a parquet body path is required")

    try:
        facts = parquet_shape(args.path)
    except Exception as error:  # noqa: BLE001 - any failure means "fall back"
        print(f"parquet_shape: cannot read footer of {args.path}: {error}", file=sys.stderr)
        return 1
    _emit(facts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
