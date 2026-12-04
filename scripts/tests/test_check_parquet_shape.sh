#!/usr/bin/env bash
# check.sh reads a parquet body's real shape from its footer, and falls back
# to the labelled byte-length estimate -- without changing the probe status --
# when the footer reader cannot run.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ -n "${DATAPULSE_PYTHON_BIN:-}" ]]; then
  python_bin="$DATAPULSE_PYTHON_BIN"
elif [[ -x "$repo_root/.venv/bin/python" ]]; then
  python_bin="$repo_root/.venv/bin/python"
else
  python_bin="python3"
fi
fixture_dir="$(mktemp -d)"
trap 'rm -rf "$fixture_dir"' EXIT
mkdir "$fixture_dir/bin" "$fixture_dir/real" "$fixture_dir/fallback"

fail() {
  printf 'test_check_parquet_shape: %s\n' "$*" >&2
  exit 1
}

# Pricecatcher-shaped body: 1,912,731 rows, 4 typed columns, 30 days, one row
# group per day so the footer proves the per-date facts.
"$python_bin" - "$fixture_dir/body.parquet" <<'PY'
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
body_bytes="$(wc -c < "$fixture_dir/body.parquet" | tr -d '[:space:]')"

cat > "$fixture_dir/policy.json" <<'JSON'
{
  "version": 1,
  "defaults": {"adapter": "direct"},
  "datasets": {"parquet-fixture": {"adapter": "direct"}}
}
JSON

cat > "$fixture_dir/manifest.json" <<'JSON'
{"datasets":[{"id":"parquet-fixture","url":"https://example.invalid/pricecatcher_2026-11.parquet","refresh_frequency":"monthly","namespace":"test"}]}
JSON

# Fake curl: robots.txt is empty; the parquet URL serves the fixture body.
cat > "$fixture_dir/bin/curl" <<SH
#!/usr/bin/env bash
set -euo pipefail
url="" output="" headers="" write_out=""
while (( \$# )); do
  case "\$1" in
    --output) output="\$2"; shift 2 ;;
    --dump-header) headers="\$2"; shift 2 ;;
    --write-out) write_out="\$2"; shift 2 ;;
    --max-time|--header) shift 2 ;;
    http://*|https://*) url="\$1"; shift ;;
    *) shift ;;
  esac
done
if [[ "\$url" == */robots.txt ]]; then
  [[ -z "\$output" ]] || : > "\$output"
  exit 0
fi
[[ -z "\$headers" ]] || printf 'HTTP/1.1 200 OK\r\nLast-Modified: Mon, 30 Nov 2026 03:00:00 GMT\r\n\r\n' > "\$headers"
[[ -z "\$output" ]] || cp "$fixture_dir/body.parquet" "\$output"
[[ -z "\$write_out" ]] || printf '200'
SH
chmod +x "$fixture_dir/bin/curl"

# An interpreter that cannot run the footer reader (as when pyarrow is
# missing) but still runs every other DATAPULSE_PYTHON_BIN consumer.
cat > "$fixture_dir/bin/broken-python" <<SH
#!/usr/bin/env bash
if [[ "\${1:-}" == */parquet_shape.py ]]; then
  printf 'ModuleNotFoundError: No module named pyarrow\\n' >&2
  exit 1
fi
exec "$python_bin" "\$@"
SH
chmod +x "$fixture_dir/bin/broken-python"

run_check() {
  local destination="$1" helper_python="$2"
  cp "$fixture_dir/manifest.json" "$destination/manifest.json"
  (
    cd "$destination"
    PATH="$fixture_dir/bin:$PATH" \
      DATAPULSE_PYTHON_BIN="$helper_python" \
      DATAPULSE_PROBE_POLICY="$fixture_dir/policy.json" \
      DATAPULSE_CHECKED_AT=2026-12-01T12:00:00Z \
      bash "$repo_root/scripts/check.sh" manifest.json
  )
}

# Real footer read: exact counts, not estimated, typed shape basis.
run_check "$fixture_dir/real" "$python_bin" > "$fixture_dir/real/output.json"
jq -e '
  .datasets[0] as $d
  | $d.status == "fresh"
  and $d.message == "HTTP 200"
  and $d.record_count == 1912731
  and $d.estimated_record_count == null
  and $d.record_count_estimated == false
  and $d.incomplete == false
  and $d.column_count == 4
  and $d.distinct_dates == 30
  and $d.oldest_date == "2026-11-01" and $d.newest_date == "2026-11-30"
  and $d.date_range == {start: "2026-11-01", end: "2026-11-30"}
  and $d.rows_per_date.min == 63757 and $d.rows_per_date.max == 63758
  and $d.largest_gap_days == 1
  and $d.shape_basis == "parquet-metadata"
' "$fixture_dir/real/output.json" >/dev/null || {
  jq '.datasets[0]' "$fixture_dir/real/output.json" >&2
  fail "real footer read did not produce exact facts"
}

# Helper failure: silent fallback to the labelled estimate, status untouched.
expected_estimate=$(( (body_bytes - 16 + 119) / 120 ))
run_check "$fixture_dir/fallback" "$fixture_dir/bin/broken-python" > "$fixture_dir/fallback/output.json"
jq -e --argjson estimate "$expected_estimate" \
  --slurpfile real "$fixture_dir/real/output.json" '
  .datasets[0] as $d
  | $d.status == $real[0].datasets[0].status
  and $d.message == $real[0].datasets[0].message
  and $d.status == "fresh"
  and $d.record_count == $estimate
  and $d.estimated_record_count == $estimate
  and $d.record_count_estimated == true
  and $d.incomplete == true
  and $d.column_count == null
  and $d.distinct_dates == 0
  and $d.shape_basis == "untyped"
' "$fixture_dir/fallback/output.json" >/dev/null || {
  jq '.datasets[0]' "$fixture_dir/fallback/output.json" >&2
  fail "fallback did not keep the labelled estimate"
}

printf 'test_check_parquet_shape: ok (body %s bytes; estimate %s; exact %s)\n' \
  "$body_bytes" "$expected_estimate" 1912731
