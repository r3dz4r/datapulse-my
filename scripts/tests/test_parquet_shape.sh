#!/usr/bin/env bash
# parquet_shape.py reads exact shape facts from a parquet footer and fails
# closed (non-zero, empty stdout) on anything it cannot read.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ -n "${DATAPULSE_PYTHON_BIN:-}" ]]; then
  python_bin="$DATAPULSE_PYTHON_BIN"
elif [[ -x "$repo_root/.venv/bin/python" ]]; then
  python_bin="$repo_root/.venv/bin/python"
else
  python_bin="python3"
fi
helper="$repo_root/scripts/parquet_shape.py"
fixture_dir="$(mktemp -d)"
trap 'rm -rf "$fixture_dir"' EXIT

fail() {
  printf 'test_parquet_shape: %s\n' "$*" >&2
  exit 1
}

# Self-check round-trips synthetic parquet files and must agree.
"$python_bin" "$helper" --self-check 2>/dev/null || fail "self-check did not pass"

# Real fixture: one multi-date row group, so bounds are exact and the per-date
# split is honestly unknown rather than guessed.
output="$("$python_bin" "$helper" "$repo_root/scripts/tests/fixtures/kkmnow_blood_01_stock_timeseries.parquet")"
[[ "$(wc -l <<< "$output")" -eq 1 ]] || fail "stdout was not one line: $output"
jq -e '
  .record_count == 1330 and .column_count == 6
  and .oldest_date == "2022-07-24" and .newest_date == "2022-10-26"
  and .date_range == {start: "2022-07-24", end: "2022-10-26"}
  and .distinct_dates == null and .rows_per_date == null
  and .largest_gap_days == null and .shape_basis == "parquet-metadata"
' <<< "$output" >/dev/null || fail "unexpected fixture facts: $output"

# Pricecatcher-shaped file written one row group per day: the footer proves
# every per-date fact exactly.
"$python_bin" - "$fixture_dir/pricecatcher.parquet" <<'PY'
import sys
from datetime import date, timedelta

import pyarrow as pa
import pyarrow.parquet as pq

total, days = 1_912_731, 30
schema = pa.schema([("date", pa.date32()), ("premise_code", pa.int32()),
                    ("item_code", pa.int32()), ("price", pa.float64())])
with pq.ParquetWriter(sys.argv[1], schema) as writer:
    for offset in range(days):
        rows = total // days + (1 if offset < total % days else 0)
        first = sum(total // days + (1 if day < total % days else 0) for day in range(offset))
        ids = range(first, first + rows)
        writer.write_table(pa.table({
            "date": pa.array([date(2026, 11, 1) + timedelta(days=offset)] * rows, pa.date32()),
            "premise_code": pa.array([i % 2731 for i in ids], pa.int32()),
            "item_code": pa.array([(i * 7) % 487 for i in ids], pa.int32()),
            "price": pa.array([(i % 1000) / 100 for i in ids], pa.float64()),
        }, schema=schema))
PY
output="$("$python_bin" "$helper" "$fixture_dir/pricecatcher.parquet")"
jq -e '
  .record_count == 1912731 and .column_count == 4
  and .distinct_dates == 30
  and .oldest_date == "2026-11-01" and .newest_date == "2026-11-30"
  and .date_range == {start: "2026-11-01", end: "2026-11-30"}
  and .rows_per_date.min == 63757 and .rows_per_date.max == 63758
  and .largest_gap_days == 1 and .shape_basis == "parquet-metadata"
' <<< "$output" >/dev/null || fail "unexpected pricecatcher facts: $output"

# Non-parquet input: non-zero exit, nothing on stdout, diagnostic on stderr.
printf 'date,value\n2026-11-01,1\n' > "$fixture_dir/not-parquet.csv"
if output="$("$python_bin" "$helper" "$fixture_dir/not-parquet.csv" 2>"$fixture_dir/stderr")"; then
  fail "non-parquet input exited zero"
fi
[[ -z "$output" ]] || fail "non-parquet input wrote stdout: $output"
[[ -s "$fixture_dir/stderr" ]] || fail "non-parquet input wrote no diagnostic"

# Truncated footer: the same fail-closed contract.
head -c 64 "$fixture_dir/pricecatcher.parquet" > "$fixture_dir/truncated.parquet"
if output="$("$python_bin" "$helper" "$fixture_dir/truncated.parquet" 2>/dev/null)"; then
  fail "truncated parquet exited zero"
fi
[[ -z "$output" ]] || fail "truncated parquet wrote stdout: $output"

printf 'test_parquet_shape: ok\n'
