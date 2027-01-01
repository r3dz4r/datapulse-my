set -euo pipefail
DATAPULSE_CHECK_SOURCE_ONLY=true source scripts/check.sh
source <(sed -n '/^build_health_snapshot() {$/,/^}$/p' scripts/check.sh)
checked_at="2026-03-01T00:00:00Z"
checked_epoch="$(date -u -d "$checked_at" +%s)"
manifest="$selected_manifest_file"
printf '{"datasets":[]}\n' > "$previous_file"
for id in ckan kpdnkk; do
    jq -nc --arg id "$id" '{dataset_id:$id, http_status:200, last_modified:false, content_freshness_date:"2026-02-28"}'
done > "$results_file"
jq -s '{datasets: map({id:.dataset_id, refresh_frequency:"daily"})}' "$results_file" > "$manifest"
build_health_snapshot | jq -c '.datasets | map({dataset_id,last_modified,status,status_reason,staleness_days})' | jq -ce '., (
    length == 2 and all(.[]; .last_modified == false and .status == "unknown-freshness"
    and .status_reason == "invalid-last-modified" and .staleness_days == null))'
