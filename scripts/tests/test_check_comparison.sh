#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fixture_dir="$(mktemp -d)"
trap 'rm -rf "$fixture_dir"' EXIT

cat > "$fixture_dir/manifest.json" <<'JSON'
{
  "datasets": [
    {
      "id": "captured-daily",
      "url": "https://example.invalid/captured.json",
      "refresh_frequency": "daily",
      "namespace": "test"
    }
  ]
}
JSON

cat > "$fixture_dir/health.json" <<'JSON'
{
  "schema": "datapulse/v0.4/dataset-health",
  "checked_at": "2099-01-01T00:00:00Z",
  "_trust_summary": {"datasets_total": 1},
  "datasets": [
    {
      "dataset_id": "captured-daily",
      "last_checked": "2099-01-01T00:00:00Z",
      "status": "fresh",
      "http_status": 200,
      "last_modified": "2098-12-31T12:00:00Z",
      "freshness_signal_source": "last_modified_header",
      "record_count": 1
    }
  ]
}
JSON

mkdir "$fixture_dir/default" "$fixture_dir/comparison"
cp "$fixture_dir/manifest.json" "$fixture_dir/default/manifest.json"
cp "$fixture_dir/health.json" "$fixture_dir/default/latest.json"
cp "$fixture_dir/manifest.json" "$fixture_dir/comparison/manifest.json"
cp "$fixture_dir/health.json" "$fixture_dir/comparison/latest.json"
mv "$fixture_dir/default/latest.json" "$fixture_dir/default/health.json"
mv "$fixture_dir/comparison/latest.json" "$fixture_dir/comparison/health.json"
mkdir "$fixture_dir/default/health" "$fixture_dir/comparison/health"
mv "$fixture_dir/default/health.json" "$fixture_dir/default/health/latest.json"
mv "$fixture_dir/comparison/health.json" "$fixture_dir/comparison/health/latest.json"

status_before="$(git -C "$repo_root" status --short)"
(
  cd "$fixture_dir/default"
  bash "$repo_root/scripts/check.sh" --due --tier daily manifest.json
) > "$fixture_dir/default-output.json"
cmp "$fixture_dir/health.json" "$fixture_dir/default-output.json"

(
  cd "$fixture_dir/comparison"
  bash "$repo_root/scripts/check.sh" --compare-health --due --tier daily manifest.json
) > "$fixture_dir/comparison-output.json" 2> "$fixture_dir/comparison-report.json"
cmp "$fixture_dir/health.json" "$fixture_dir/comparison-output.json"
jq -e '
  .datasets_compared == 1
  and .differences[0].dataset_id == "captured-daily"
  and .differences[0].fields.status_reason.new == "freshness-within-window"
' "$fixture_dir/comparison-report.json" >/dev/null

mkdir "$fixture_dir/bin" "$fixture_dir/full"
cat > "$fixture_dir/bin/curl" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
output_path=""
headers_path=""
while (( $# > 0 )); do
  case "$1" in
    --output)
      output_path="$2"
      shift 2
      ;;
    --dump-header)
      headers_path="$2"
      shift 2
      ;;
    --max-time|--write-out)
      shift 2
      ;;
    *)
      shift
      ;;
  esac
done
[[ -z "$output_path" || "$output_path" == "/dev/null" ]] \
  || printf '[{"id":1,"name":"alpha"}]\n' > "$output_path"
[[ -z "$headers_path" ]] \
  || printf 'HTTP/1.1 200 OK\r\nLast-Modified: Sat, 08 Aug 2026 12:00:00 GMT\r\n\r\n' > "$headers_path"
printf '200'
SH
chmod +x "$fixture_dir/bin/curl"
cat > "$fixture_dir/full/manifest.json" <<'JSON'
{
  "datasets": [
    {
      "id": "captured-json",
      "url": "https://example.invalid/captured.json",
      "refresh_frequency": "daily",
      "namespace": "test"
    }
  ]
}
JSON
(
  cd "$fixture_dir/full"
  PATH="$fixture_dir/bin:$PATH" bash "$repo_root/scripts/check.sh" manifest.json
) > "$fixture_dir/full-output.json"
jq -e '
  (.datasets | length) == 1
  and (.datasets[0].first_row_hash | startswith("shape-v1:"))
  and .datasets[0].shape_basis == "json-array"
  and .datasets[0].content_shape_changed == false
  and .datasets[0].newest_date == null
  and .datasets[0].oldest_date == null
  and .datasets[0].distinct_dates == 0
  and .datasets[0].rows_per_date == null
  and .datasets[0].largest_gap_days == null
  and .datasets[0].dimension_cardinality == {"name": 1}
' "$fixture_dir/full-output.json" >/dev/null

# A JSON object without a row array still has a value-insensitive structural
# contract. This must not fall through to the binary/untyped path.
mkdir "$fixture_dir/object" "$fixture_dir/object-bin"
cp "$fixture_dir/full/manifest.json" "$fixture_dir/object/manifest.json"
cat > "$fixture_dir/object-bin/curl" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
output_path=""
headers_path=""
while (( $# > 0 )); do
  case "$1" in
    --output) output_path="$2"; shift 2 ;;
    --dump-header) headers_path="$2"; shift 2 ;;
    --max-time|--write-out) shift 2 ;;
    *) shift ;;
  esac
done
[[ -z "$output_path" || "$output_path" == "/dev/null" ]] \
  || printf '{"meta":{"version":"one"},"rate":3.0}\n' > "$output_path"
[[ -z "$headers_path" ]] \
  || printf 'HTTP/1.1 200 OK\r\nLast-Modified: Sat, 08 Aug 2026 12:00:00 GMT\r\n\r\n' > "$headers_path"
printf '200'
SH
chmod +x "$fixture_dir/object-bin/curl"
(
  cd "$fixture_dir/object"
  PATH="$fixture_dir/object-bin:$PATH" bash "$repo_root/scripts/check.sh" manifest.json
) > "$fixture_dir/object-output.json"
jq -e '
  .datasets[0].shape_basis == "json-object"
  and (.datasets[0].first_row_hash | startswith("shape-v1:"))
' "$fixture_dir/object-output.json" >/dev/null

mkdir "$fixture_dir/full-comparison"
cp "$fixture_dir/full/manifest.json" "$fixture_dir/full-comparison/manifest.json"
(
  cd "$fixture_dir/full-comparison"
  PATH="$fixture_dir/bin:$PATH" bash "$repo_root/scripts/check.sh" \
    --compare-health manifest.json
) > "$fixture_dir/full-comparison-output.json" \
  2> "$fixture_dir/full-comparison-report.json"
jq -e '.datasets_compared == 1 and (.differences | length) == 1' \
  "$fixture_dir/full-comparison-report.json" >/dev/null

# A probe result without a shape digest must default to null, while an
# explicitly examined shapeless payload must retain its legitimate basis.
mkdir "$fixture_dir/binary" "$fixture_dir/binary-bin"
cat > "$fixture_dir/binary/manifest.json" <<'JSON'
{"datasets":[{"id":"captured-binary","url":"https://example.invalid/captured.bin","refresh_frequency":"daily","namespace":"test"}]}
JSON
cat > "$fixture_dir/binary-bin/curl" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
output_path=""
headers_path=""
while (( $# > 0 )); do
  case "$1" in
    --output) output_path="$2"; shift 2 ;;
    --dump-header) headers_path="$2"; shift 2 ;;
    --max-time|--write-out) shift 2 ;;
    *) shift ;;
  esac
done
[[ -z "$output_path" || "$output_path" == "/dev/null" ]] \
  || printf '\000binary-payload' > "$output_path"
[[ -z "$headers_path" ]] \
  || printf 'HTTP/1.1 200 OK\r\nLast-Modified: Sat, 08 Aug 2026 12:00:00 GMT\r\n\r\n' > "$headers_path"
printf '200'
SH
chmod +x "$fixture_dir/binary-bin/curl"
(
  cd "$fixture_dir/binary"
  PATH="$fixture_dir/binary-bin:$PATH" bash "$repo_root/scripts/check.sh" manifest.json
) > "$fixture_dir/binary-output.json"
jq -e '.datasets[0].shape_basis == "untyped"' \
  "$fixture_dir/binary-output.json" >/dev/null

# Realtime GTFS staleness: a live 30-second feed must classify `fresh` from its
# second-resolution vehicle timestamp, not from the day-granular calendar date.
# The fixture pins content_freshness_date to an ancient calendar date so the
# whole-day path would report ~9,600 stale days; the realtime path must win.
real_python3="$(command -v python3)"
mkdir "$fixture_dir/realtime-bin" "$fixture_dir/realtime-fresh" "$fixture_dir/realtime-stale"
cat > "$fixture_dir/realtime-bin/python3" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
for arg in "$@"; do
  case "$arg" in
    *probe_gtfs.py)
      now="$(date -u +%s)"
      ts=$(( now - GTFS_AGE_SECONDS ))
      printf '{"dataset_id":"gtfs_realtime_mybas_ipoh","url":"https://example.invalid/rt.pb","request_url":"https://example.invalid/rt.pb","access_method":"direct curl","http_status":200,"content_length":1200,"status":"fresh","message":"HTTP 200; valid GTFS realtime protobuf (22 vehicles)","vehicle_count":22,"record_count":22,"header_timestamp":%s,"newest_vehicle_timestamp":%s,"response_timestamp":%s,"realtime_timestamp":%s,"realtime_timestamp_source":"header","rejected_timestamp_count":0,"content_freshness_date":"2000-01-01","shape_basis":"untyped"}\n' "$ts" "$ts" "$now" "$ts"
      exit 0
      ;;
  esac
done
exec "$REAL_PYTHON3" "$@"
SH
chmod +x "$fixture_dir/realtime-bin/python3"

cat > "$fixture_dir/realtime-manifest.json" <<'JSON'
{"datasets":[{"id":"gtfs_realtime_mybas_ipoh","url":"https://example.invalid/rt.pb","refresh_frequency":"30 seconds","namespace":"test"}]}
JSON
cp "$fixture_dir/realtime-manifest.json" "$fixture_dir/realtime-fresh/manifest.json"
cp "$fixture_dir/realtime-manifest.json" "$fixture_dir/realtime-stale/manifest.json"

(
  cd "$fixture_dir/realtime-fresh"
  PATH="$fixture_dir/realtime-bin:$PATH" REAL_PYTHON3="$real_python3" GTFS_AGE_SECONDS=10 \
    bash "$repo_root/scripts/check.sh" manifest.json
) > "$fixture_dir/realtime-fresh-output.json"
jq -e '
  (.datasets | length) == 1
  and .datasets[0].status == "fresh"
  and .datasets[0].staleness_status == "fresh"
  and .datasets[0].newest_vehicle_timestamp > 0
  and .datasets[0].content_freshness_date == "2000-01-01"
  and .datasets[0].shape_basis == "untyped"
  and .datasets[0].staleness_days < 0.00045
' "$fixture_dir/realtime-fresh-output.json" >/dev/null

(
  cd "$fixture_dir/realtime-stale"
  PATH="$fixture_dir/realtime-bin:$PATH" REAL_PYTHON3="$real_python3" GTFS_AGE_SECONDS=9000 \
    bash "$repo_root/scripts/check.sh" manifest.json
) > "$fixture_dir/realtime-stale-output.json"
jq -e '
  (.datasets | length) == 1
  and .datasets[0].status == "stale"
  and .datasets[0].staleness_status == "stale"
  and .datasets[0].staleness_days > 0.0009
' "$fixture_dir/realtime-stale-output.json" >/dev/null


# Exact realtime boundaries and clock validation, using a fixed checked_at and
# a stub probe that emits caller-supplied clocks.
rt_checked="2026-06-01T12:00:00Z"
rt_checked_epoch="$(date -u -d "$rt_checked" +%s)"
cat > "$fixture_dir/realtime-bin/python3" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
for arg in "$@"; do
  case "$arg" in
    *probe_gtfs.py)
      printf '%s\n' "$RT_PROBE_JSON"
      exit 0
      ;;
  esac
done
exec "$REAL_PYTHON3" "$@"
SH
rt_case() { # name freq response_ts realtime_ts
  local name="$1" freq="$2" resp="$3" rt="$4" dir="$fixture_dir/rt-$1" json
  mkdir "$dir"
  printf '{"datasets":[{"id":"gtfs_realtime_mybas_ipoh","url":"https://example.invalid/rt.pb","refresh_frequency":"%s","namespace":"test"}]}\n' "$freq" > "$dir/manifest.json"
  json="$(jq -nc --argjson resp "$resp" --argjson rt "$rt" '{dataset_id:"gtfs_realtime_mybas_ipoh",url:"https://example.invalid/rt.pb",request_url:"https://example.invalid/rt.pb",access_method:"direct curl",http_status:200,content_length:1200,status:"fresh",message:"HTTP 200; valid GTFS realtime protobuf (22 vehicles)",vehicle_count:22,record_count:22,header_timestamp:$rt,newest_vehicle_timestamp:$rt,response_timestamp:$resp,realtime_timestamp:$rt,realtime_timestamp_source:"header",rejected_timestamp_count:0,content_freshness_date:"2000-01-01",shape_basis:"untyped"}')"
  (
    cd "$dir"
    PATH="$fixture_dir/realtime-bin:$PATH" REAL_PYTHON3="$real_python3" RT_PROBE_JSON="$json" \
      DATAPULSE_CHECKED_AT="$rt_checked" bash "$repo_root/scripts/check.sh" manifest.json
  ) > "$dir/out.json"
}
rt_expect() { # name expected_status
  jq -e --arg s "$2" '.datasets[0].staleness_status == $s' "$fixture_dir/rt-$1/out.json" >/dev/null \
    || { printf 'realtime case %s: expected %s, got %s\n' "$1" "$2" "$(jq -c '.datasets[0] | [.staleness_status, .staleness_days]' "$fixture_dir/rt-$1/out.json")" >&2; exit 1; }
}
rt_case b45 "30 seconds" "$rt_checked_epoch" "$((rt_checked_epoch - 45))"; rt_expect b45 fresh
rt_case b46 "30 seconds" "$rt_checked_epoch" "$((rt_checked_epoch - 46))"; rt_expect b46 aging
rt_case b90 "30 seconds" "$rt_checked_epoch" "$((rt_checked_epoch - 90))"; rt_expect b90 aging
rt_case b91 "30 seconds" "$rt_checked_epoch" "$((rt_checked_epoch - 91))"; rt_expect b91 stale
rt_case h5400 hourly "$rt_checked_epoch" "$((rt_checked_epoch - 5400))"; rt_expect h5400 fresh
rt_case h5401 hourly "$rt_checked_epoch" "$((rt_checked_epoch - 5401))"; rt_expect h5401 aging
# A timestamp later than the response clock is rejected even though checked_at is later.
rt_case future "30 seconds" "$((rt_checked_epoch - 100))" "$((rt_checked_epoch - 50))"
rt_expect future unknown-freshness
jq -e '.datasets[0].staleness_days == null' "$fixture_dir/rt-future/out.json" >/dev/null
rt_case noresp "30 seconds" null "$((rt_checked_epoch - 10))"; rt_expect noresp unknown-freshness
rt_case nosel "30 seconds" "$rt_checked_epoch" null; rt_expect nosel unknown-freshness
rt_case zero "30 seconds" "$rt_checked_epoch" 0; rt_expect zero unknown-freshness

# Non-realtime hourly / 30 second rows: only Last-Modified, no realtime evidence
# field. The Last-Modified fallback must still apply and classify stale.
lm_case() { # name freq
  local name="$1" freq="$2" dir="$fixture_dir/rt-$1" json
  mkdir "$dir"
  printf '{"datasets":[{"id":"gtfs_realtime_mybas_ipoh","url":"https://example.invalid/rt.pb","refresh_frequency":"%s","namespace":"test"}]}\n' "$freq" > "$dir/manifest.json"
  json='{"dataset_id":"gtfs_realtime_mybas_ipoh","url":"https://example.invalid/rt.pb","request_url":"https://example.invalid/rt.pb","access_method":"direct curl","http_status":200,"content_length":1200,"status":"fresh","message":"HTTP 200","last_modified":"2026-05-01T00:00:00Z"}'
  (
    cd "$dir"
    PATH="$fixture_dir/realtime-bin:$PATH" REAL_PYTHON3="$real_python3" RT_PROBE_JSON="$json" \
      DATAPULSE_CHECKED_AT="$rt_checked" bash "$repo_root/scripts/check.sh" manifest.json
  ) > "$dir/out.json"
}
lm_case lmhourly hourly
lm_case lm30 "30 seconds"
for c in lmhourly lm30; do
  jq -e '.datasets[0] | .staleness_status == "stale" and (.staleness_days | type) == "number" and .staleness_days >= 30' \
    "$fixture_dir/rt-$c/out.json" >/dev/null \
    || { printf 'Last-Modified fallback case %s failed: %s\n' "$c" "$(jq -c '.datasets[0]' "$fixture_dir/rt-$c/out.json")" >&2; exit 1; }
done

# Carried rows (--due, other tier): validated selection is preserved and aged
# from the checked clock; a legacy row without validated fields fails closed.
mkdir "$fixture_dir/rt-carry" "$fixture_dir/rt-carry/health"
cat > "$fixture_dir/rt-carry/manifest.json" <<'JSON'
{"datasets":[
{"id":"gtfs_realtime_carry","url":"https://example.invalid/a.pb","refresh_frequency":"30 seconds","namespace":"test"},
{"id":"gtfs_realtime_legacy","url":"https://example.invalid/b.pb","refresh_frequency":"30 seconds","namespace":"test"},
{"id":"captured-daily","url":"https://example.invalid/c.json","refresh_frequency":"daily","namespace":"test"}]}
JSON
carry_rt=$((rt_checked_epoch - 60))
jq -n --argjson rt "$carry_rt" --argjson resp "$((rt_checked_epoch - 20))" '{checked_at:"2026-06-01T11:00:00Z",datasets:[
 {dataset_id:"gtfs_realtime_carry",status:"fresh",staleness_status:"fresh",response_timestamp:$resp,realtime_timestamp:$rt,realtime_timestamp_source:"header",header_timestamp:$rt,newest_vehicle_timestamp:$rt},
 {dataset_id:"gtfs_realtime_legacy",status:"fresh",staleness_status:"fresh",header_timestamp:$rt,newest_vehicle_timestamp:$rt}]}' > "$fixture_dir/rt-carry/health/latest.json"
(
  cd "$fixture_dir/rt-carry"
  PATH="$fixture_dir/bin:$PATH" DATAPULSE_CHECKED_AT="$rt_checked" \
    bash "$repo_root/scripts/check.sh" --due --tier daily manifest.json
) > "$fixture_dir/rt-carry/out.json"
jq -e --argjson rt "$carry_rt" '
  (.datasets[] | select(.dataset_id == "gtfs_realtime_carry")) as $c
  | $c.realtime_timestamp == $rt
  and $c.staleness_days == (60 / 86400)
  and $c.staleness_status == "aging"
' "$fixture_dir/rt-carry/out.json" >/dev/null
jq -e '
  (.datasets[] | select(.dataset_id == "gtfs_realtime_legacy"))
  | .staleness_days == null and .staleness_status == "unknown-freshness"
' "$fixture_dir/rt-carry/out.json" >/dev/null

cat > "$fixture_dir/bad-manifest.json" <<'JSON'
{"datasets":[{"id":"captured-daily","refresh_frequency":"fortnightly"}]}
JSON
if python3 "$repo_root/scripts/compare_health.py" \
  "$fixture_dir/health.json" "$fixture_dir/bad-manifest.json" \
  > /dev/null 2> "$fixture_dir/failure.txt"; then
  printf 'Expected internal classifier failure\n' >&2
  exit 1
fi
grep -E -q 'Health comparison failed.*unsupported refresh_frequency' "$fixture_dir/failure.txt"

status_after="$(git -C "$repo_root" status --short)"
[[ "$status_before" == "$status_after" ]]
printf 'check.sh comparison mode passed\n'
