#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fixture="$(mktemp)"
invalid_policy="$(mktemp)"
trap 'rm -f "$fixture" "$invalid_policy"' EXIT

DATAPULSE_CHECK_SOURCE_ONLY=true source "$repo_root/scripts/check.sh"

# Load the classifier below the source-only guard without invoking a live adapter.
(
  source <(sed -n '/^build_health_snapshot() {$/,/^}$/p' "$repo_root/scripts/check.sh")
  checked_at="2026-03-01T00:00:00Z"
  checked_epoch="$(date -u -d "$checked_at" +%s)"
  manifest="$selected_manifest_file"
  printf '{"datasets":[]}\n' > "$previous_file"
  cat > "$results_file" <<'JSON'
{"dataset_id":"ckan","http_status":200,"last_modified":false,"content_freshness_date":"2026-02-28"}
{"dataset_id":"kpdnkk","http_status":200,"last_modified":false,"content_freshness_date":"2026-02-28"}
{"dataset_id":"boolean","http_status":200,"last_modified":true,"content_freshness_date":"2026-02-28"}
{"dataset_id":"future","http_status":200,"last_modified":"2026-03-01T00:00:01Z","content_freshness_date":"2026-02-28"}
{"dataset_id":"missing","http_status":200}
{"dataset_id":"content","http_status":200,"last_modified":null,"content_freshness_date":"2026-02-28"}
JSON
  jq -s '{datasets: map({id: .dataset_id, refresh_frequency: "daily"})}' "$results_file" > "$manifest"
  build_health_snapshot | jq -e '
    .datasets | map([.dataset_id, .last_modified, .status, .status_reason, .staleness_days])
    | if . == [
      ["ckan", false, "unknown-freshness", "invalid-last-modified", null],
      ["kpdnkk", false, "unknown-freshness", "invalid-last-modified", null],
      ["boolean", true, "unknown-freshness", "invalid-last-modified", null],
      ["future", "2026-03-01T00:00:01Z", "unknown-freshness", "future-last-modified", null],
      ["missing", null, "unknown-freshness", null, null],
      ["content", null, "fresh", null, 1]
    ] then true else error("unexpected freshness classification: \(.)") end' > /dev/null
)

# CSV metrics must be derived from logical records, not physical lines. This
# fixture covers a UTF-8 BOM, CRLF delimiters, a quoted comma, and an embedded
# newline in a quoted field.
printf '\357\273\277name,address,licence\r\nAlpha,"Lot 1, Jalan Test",A-1\r\nBeta,"Unit 2\nBlock B",B-2\r\n' > "$fixture"
csv_metrics="$(extract_json_metrics "$fixture")"
[[ "$(jq -r '.body_format' <<< "$csv_metrics")" == "csv" ]]
[[ "$(jq -r '.record_count' <<< "$csv_metrics")" == "2" ]]
[[ "$(jq -r '.column_count' <<< "$csv_metrics")" == "3" ]]

printf 'name,address\nAlpha,"unterminated\n' > "$fixture"
malformed_csv_metrics="$(extract_json_metrics "$fixture")"
[[ "$(jq -r '.body_format' <<< "$malformed_csv_metrics")" == "csv" ]]
[[ "$(jq -r '.record_count' <<< "$malformed_csv_metrics")" == "null" ]]
[[ "$(jq -r '.column_count' <<< "$malformed_csv_metrics")" == "null" ]]

[[ "$(probe_adapter fuelprice)" == "direct" ]]
[[ "$(probe_adapter met_weather)" == "weather" ]]
[[ "$(probe_adapter doe_apims)" == "browser" ]]
[[ "$(probe_adapter eperolehan-diklankan)" == "direct" ]]
[[ "$(probe_adapter gtfs_realtime_ktmb)" == "gtfs-realtime" ]]
[[ "$(probe_adapter hansard_sittings)" == "hansard-script" ]]
[[ "$(probe_adapter st_installed_capacity_mw)" == "st-energy" ]]
[[ "$(probe_policy_value met_weather '.freshness["extraction-mode"]')" == "max" ]]
[[ "$(probe_policy_value exchangerates_daily_0900 '.rolling["fingerprint-mode"]')" == "columns-only" ]]
[[ "$(probe_policy_value doe_apims '.browser["wait-seconds"]')" == "30" ]]

today="$(date -u +'%Y-%m-%d')"
yesterday="$(date -u -d 'yesterday' +'%Y-%m-%d')"
tomorrow="$(date -u -d 'tomorrow' +'%Y-%m-%d')"
jq -cn --arg yesterday "$yesterday" --arg today "$today" --arg tomorrow "$tomorrow" \
  '[{date:$yesterday},{date:$today},{date:$tomorrow}]' > "$fixture"
[[ "$(extract_max_date "$fixture" date)" == "$today" ]]
[[ "$(extract_min_date "$fixture" date)" == "$yesterday" ]]
# extract_content_freshness.sh has no future-filter; re-use fixture without the future date.
jq -cn --arg yesterday "$yesterday" --arg today "$today" \
  '[{date:$yesterday},{date:$today}]' > "$fixture"
[[ "$(DATAPULSE_CONTENT_FILE="$fixture" "$repo_root/scripts/extract_content_freshness.sh" ignored met_weather)" == "$today" ]]

printf '%s\n' 'Updated 2026-08-07; previous 01/08/2026' > "$fixture"
browser_pattern="$(probe_policy_value doe_apims '.browser["date-pattern"]')"
[[ "$(extract_browser_dates "$fixture" "$browser_pattern")" == "2026-08-07" ]]

printf '%s\n' '{"version":1,"defaults":{"adapter":"direct","freshness-fallback":"last-modified"},"datasets":{"broken":{"adapter":"browser"}}}' > "$invalid_policy"
probe_policy="$invalid_policy"
if validate_adapter_config broken browser 2>/dev/null; then
  printf 'browser adapter unexpectedly accepted missing configuration\n' >&2
  exit 1
fi
probe_policy="$repo_root/scripts/probe-policy.json"

# The second date in each notice is its closing date, not page freshness.
cat > "$fixture" <<'HTML'
<table><tbody>
<tr data-ri="0"><td><a>Notice A closes 31/12/2026</a></td><td>Agency A</td><td>02/10/2026 12:00 PM</td><td>30/10/2026 12:00 PM</td></tr>
<tr data-ri="1"><td><a>Notice B</a></td><td>Agency B</td><td>03/10/2026 12:00 PM</td><td>14/10/2026 12:00 PM</td></tr>
<tr data-ri="2"><td><a>Notice C</a></td><td>Agency C</td><td>01/10/2026 12:00 PM</td><td>31/10/2026 12:00 PM</td></tr>
</tbody></table>
HTML
html_pattern="$(probe_policy_value eperolehan-diklankan '.html["date-pattern"]')"
html_row_attribute="$(probe_policy_value eperolehan-diklankan '.html["row-attribute"]')"
html_date_cell_index="$(probe_policy_value eperolehan-diklankan '.html["date-cell-index"]')"
[[ "$(python3 "$repo_root/scripts/extract_html_listing_date.py" --row-attribute "$html_row_attribute" --date-cell-index "$html_date_cell_index" --date-pattern "$html_pattern" "$fixture")" == "2026-10-03" ]]
printf '%s\n' '{"version":1,"defaults":{"adapter":"direct","freshness-fallback":"last-modified"},"datasets":{"broken":{"adapter":"direct","format":"html","html":{"row-attribute":"data-ri","date-cell-index":2}}}}' > "$invalid_policy"
probe_policy="$invalid_policy"
if validate_adapter_config broken direct 2>/dev/null; then
  printf 'direct HTML adapter unexpectedly accepted missing date-pattern\n' >&2
  exit 1
fi
printf '%s\n' '{"version":1,"defaults":{"adapter":"direct","freshness-fallback":"last-modified"},"datasets":{"broken":{"adapter":"direct","format":"html","html":{"row-attribute":"data-ri","date-pattern":"[0-9]{4}-[0-9]{2}-[0-9]{2}"}}}}' > "$invalid_policy"
if validate_adapter_config broken direct 2>/dev/null; then
  printf 'direct HTML adapter unexpectedly accepted missing date-cell-index\n' >&2
  exit 1
fi
printf '%s\n' '{"version":1,"defaults":{"adapter":"direct","freshness-fallback":"last-modified"},"datasets":{"broken":{"adapter":"direct","format":"html"}}}' > "$invalid_policy"
if validate_adapter_config broken direct 2>/dev/null; then
  printf 'direct HTML adapter unexpectedly accepted missing HTML rule\n' >&2
  exit 1
fi

probe_policy="$repo_root/scripts/probe-policy.json"
check_direct_dataset() { printf 'direct:%s\n' "$1"; }
check_weather_dataset() { printf 'weather:%s\n' "$1"; }
check_browser_dataset() { printf 'browser:%s:%s\n' "$1" "$3"; }
check_gtfs_dataset() { printf 'gtfs:%s\n' "$1"; }
check_hansard_script_dataset() { printf 'hansard:%s\n' "$1"; }
check_st_energy_dataset() { printf 'st-energy:%s\n' "$1"; }

[[ "$(dispatch_policy_adapter fuelprice https://example.invalid)" == "direct:fuelprice" ]]
[[ "$(dispatch_policy_adapter eperolehan-diklankan https://example.invalid)" == "direct:eperolehan-diklankan" ]]
[[ "$(dispatch_policy_adapter met_weather https://example.invalid)" == "weather:met_weather" ]]
[[ "$(dispatch_policy_adapter doe_apims https://example.invalid)" == "browser:doe_apims:30" ]]
[[ "$(dispatch_policy_adapter gtfs_realtime_ktmb https://example.invalid)" == "gtfs:gtfs_realtime_ktmb" ]]
[[ "$(dispatch_policy_adapter hansard_sittings https://example.invalid)" == "hansard:hansard_sittings" ]]
[[ "$(dispatch_policy_adapter st_installed_capacity_mw https://meih.st.gov.my/statistics)" == "st-energy:st_installed_capacity_mw" ]]

printf '%s\n' '{"status":"ok","katalog":{"dewan-rakyat":{"http_status":200,"sittings_total":4086,"latest":"2026-07-16"},"dewan-negara":{"http_status":200,"sittings_total":1522,"latest":"2026-08-04"},"kamar-khas":{"http_status":200,"sittings_total":584,"latest":"2026-07-16"}},"takwim":{"current_term_end":"2026-08-04","total_terms":15},"mps":{"http_status":200,"total_mps":2017},"freshness":{"content_freshness_date":"2026-08-04"}}' > "$fixture"
[[ "$(extract_hansard_probe_metrics hansard_sittings "$fixture")" == '{"http_status":200,"record_count":6192,"content_freshness_date":"2026-08-04"}' ]]
[[ "$(extract_hansard_probe_metrics hansard_parliamentary_terms "$fixture")" == '{"http_status":200,"record_count":15,"content_freshness_date":"2026-08-04"}' ]]
[[ "$(extract_hansard_probe_metrics hansard_mps "$fixture")" == '{"http_status":200,"record_count":2017,"content_freshness_date":"2026-08-04"}' ]]
jq '.mps.last_modified = "2026-08-09T12:34:56Z"' "$fixture" > "$invalid_policy"
[[ "$(extract_hansard_probe_metrics hansard_mps "$invalid_policy")" == '{"http_status":200,"record_count":2017,"content_freshness_date":"2026-08-09"}' ]]

[[ "$(render_dynamic_url pricecatcher 2025-12-31)" == "https://storage.data.gov.my/pricecatcher/pricecatcher_2025-12.parquet" ]]
[[ "$(render_dynamic_url pricecatcher 2026-01-01)" == "https://storage.data.gov.my/pricecatcher/pricecatcher_2026-01.parquet" ]]
[[ "$(render_dynamic_url ridership_od_komuter 2025-12-31)" == "https://storage.data.gov.my/transportation/ktmb/komuter_2025.csv" ]]
[[ "$(render_dynamic_url ridership_od_komuter 2026-01-01)" == "https://storage.data.gov.my/transportation/ktmb/komuter_2026.csv" ]]
[[ "$(render_dynamic_url registration_transactions_all 2027-01-01)" == "https://storage.data.gov.my/transportation/vehicles_2027.csv" ]]
[[ "$(render_dynamic_url registration_transactions_car 2027-01-01)" == "https://storage.data.gov.my/transportation/cars_2027.csv" ]]
[[ "$(render_dynamic_url registration_transactions_motorcycle 2027-01-01)" == "https://storage.data.gov.my/transportation/motorcycles_2027.csv" ]]
[[ "$(render_dynamic_url ridership_od_brt_daily 2027-01-01)" == "https://storage.data.gov.my/transportation/bus/brt_2027_daily.csv" ]]
[[ "$(render_dynamic_url ridership_od_rapidrail_daily 2027-01-01)" == "https://storage.data.gov.my/transportation/rail/rapidrail_2027_daily.csv" ]]

printf '%s\n' '{"version":1,"defaults":{"adapter":"direct","freshness-fallback":"last-modified"},"datasets":{"pricecatcher":{"dynamic-url":{"template":"http://example.invalid/{YYYY-MM}"}}}}' > "$invalid_policy"
probe_policy="$invalid_policy"
if render_dynamic_url pricecatcher 2026-01-01 >/dev/null 2>&1; then
  printf 'unsafe dynamic URL template unexpectedly rendered\n' >&2
  exit 1
fi
probe_policy="$repo_root/scripts/probe-policy.json"

check_npra_guidance_dataset() { printf 'guidance:%s\n' "$1"; }
[[ "$(dispatch_dataset npra_drug_registration_guidance https://example.invalid "$fixture")" == "guidance:npra_drug_registration_guidance" ]]
[[ "$(dispatch_dataset npra_products_registered https://example.invalid "$fixture")" == "direct:npra_products_registered" ]]
[[ "$(probe_policy_value npra_products_registered '.["special-validator"]')" == "npra-registration-format" ]]
[[ "$(probe_policy_value npra_drug_registration_guidance '.["special-validator"]')" == "npra-guidance-appendices" ]]

if declare -F check_head_dataset >/dev/null; then
  printf 'dead check_head_dataset helper still exists\n' >&2
  exit 1
fi

printf 'Probe adapter tests passed.\n'
