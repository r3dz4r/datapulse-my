#!/usr/bin/env bash

set -u

BASE_URL="${HANSARD_BASE_URL:-https://hansard.parlimen.gov.my}"
TIMEOUT="${HANSARD_TIMEOUT:-30}"
USER_AGENT="Mozilla/5.0"
HOUSES=(dewan-rakyat dewan-negara kamar-khas)
AUTOCOMPLETE_SEEDS=(
  kwsp
  gst
  sst
  mahathir
  bnm
  1mdb
  subsidi
  cukai
  covid
)

probe_tmp="$(mktemp -d "${TMPDIR:-/tmp}/probe-hansard.XXXXXX")" || exit 1
trap 'rm -r -- "$probe_tmp"' EXIT

fetch() {
  local output_file="$1"
  local url="$2"
  shift 2
  local http_status

  http_status="$(
    curl --silent --show-error --location \
      --max-time "$TIMEOUT" \
      --user-agent "$USER_AGENT" \
      --output "$output_file" \
      --write-out '%{http_code}' \
      "$@" \
      "$url"
  )"
  if [[ ! "$http_status" =~ ^[0-9]{3}$ ]]; then
    http_status="000"
  fi
  printf '%s' "$http_status"
}

homepage="$probe_tmp/homepage.html"
homepage_status="$(fetch "$homepage" "$BASE_URL/")"
build_id=""
if [[ "$homepage_status" == "200" ]]; then
  build_id="$(python3 - "$homepage" <<'PY'
import html
import json
import re
import sys

document = open(sys.argv[1], encoding="utf-8").read()
next_data = re.search(
    r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
    document,
    flags=re.DOTALL,
)
if next_data:
    try:
        value = json.loads(html.unescape(next_data.group(1))).get("buildId")
        if value:
            print(value)
            raise SystemExit
    except (json.JSONDecodeError, TypeError):
        pass

for pattern in (
    r'["\']buildId["\']\s*:\s*["\']([^"\']+)',
    r'/_next/static/([^/]+)/_buildManifest\.js',
):
    match = re.search(pattern, document)
    if match:
        print(match.group(1))
        break
PY
)"
fi

if [[ -z "$build_id" ]]; then
  python3 - "$BASE_URL" "$homepage_status" <<'PY'
import datetime
import json
import sys

base_url, status = sys.argv[1:]
message = "homepage request failed" if status != "200" else "could not detect Next.js build ID"
print(json.dumps({
    "checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    "build_id": None,
    "status": "error",
    "error": [{"endpoint": base_url + "/", "http_status": int(status), "message": message}],
    "katalog": {},
    "takwim": {
        "current_term": None,
        "current_term_start": None,
        "current_term_end": None,
        "total_terms": None,
        "earliest_term_start": None,
    },
    "mps": {"http_status": None, "total_mps": None, "sample": []},
    "autocomplete": {"discovered_terms": []},
    "freshness": {
        "signal_source": "takwim + katalog latest",
        "content_freshness_date": None,
        "staleness_days": None,
    },
}, ensure_ascii=False, separators=(",", ":")))
PY
  exit 1
fi

data_base="$BASE_URL/_next/data/$build_id"

for house in "${HOUSES[@]}"; do
  response_file="$probe_tmp/katalog-$house.json"
  status="$(fetch "$response_file" "$data_base/katalog/$house.json")"
  printf '%s' "$status" > "$response_file.status"
done

takwim_file="$probe_tmp/takwim.json"
takwim_status="$(fetch "$takwim_file" "$data_base/cari.json" --get --data-urlencode "keyword=")"
printf '%s' "$takwim_status" > "$takwim_file.status"

for index in "${!AUTOCOMPLETE_SEEDS[@]}"; do
  seed="${AUTOCOMPLETE_SEEDS[$index]}"
  response_file="$probe_tmp/autocomplete-$index.json"
  status="$(
    fetch "$response_file" "$BASE_URL/api/autocomplete" \
      --get \
      --data-urlencode "q=$seed"
  )"
  printf '%s' "$status" > "$response_file.status"
done

mps_file="$probe_tmp/mps.json"
mps_status="$(fetch "$mps_file" "$data_base/cari-mp.json")"
printf '%s' "$mps_status" > "$mps_file.status"

python3 - "$probe_tmp" "$BASE_URL" "$build_id" <<'PY'
import datetime
import json
import pathlib
import sys

workdir = pathlib.Path(sys.argv[1])
base_url = sys.argv[2]
build_id = sys.argv[3]
data_base = f"{base_url}/_next/data/{build_id}"
houses = ("dewan-rakyat", "dewan-negara", "kamar-khas")
autocomplete_seeds = (
    "kwsp",
    "gst",
    "sst",
    "mahathir",
    "bnm",
    "1mdb",
    "subsidi",
    "cukai",
    "covid",
)
errors = []


def http_status(path):
    value = path.with_suffix(path.suffix + ".status").read_text().strip()
    return int(value) if value.isdigit() else 0


def load_response(path, endpoint):
    status = http_status(path)
    if status != 200:
        errors.append({"endpoint": endpoint, "http_status": status, "message": "HTTP request failed"})
        return None, status
    try:
        return json.loads(path.read_text(encoding="utf-8")), status
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append({"endpoint": endpoint, "http_status": status, "message": f"invalid JSON response: {exc}"})
        return None, status


def sitting_records(value):
    records = []

    def visit(node):
        if isinstance(node, dict):
            if {"sitting_id", "date", "filename"}.issubset(node):
                records.append(node)
                return
            for child in node.values():
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)

    visit(value)
    unique = {}
    for record in records:
        unique[(record["sitting_id"], record["date"], record["filename"])] = record
    return list(unique.values())


katalog = {}
latest_dates = []
for house in houses:
    endpoint = f"{data_base}/katalog/{house}.json"
    path = workdir / f"katalog-{house}.json"
    payload, status = load_response(path, endpoint)
    summary = {
        "http_status": status,
        "sittings_total": None,
        "earliest": None,
        "latest": None,
    }
    if payload is not None:
        records = sitting_records(payload.get("pageProps", {}).get("archive", {}))
        dates = sorted(record.get("date") for record in records if record.get("date"))
        if not records or not dates:
            errors.append({"endpoint": endpoint, "http_status": status, "message": "no sitting records found"})
        else:
            summary.update({
                "sittings_total": len(records),
                "earliest": dates[0],
                "latest": dates[-1],
            })
            latest_dates.append(dates[-1])
    katalog[house] = summary

takwim_endpoint = f"{data_base}/cari.json?keyword="
takwim_payload, takwim_status = load_response(workdir / "takwim.json", takwim_endpoint)
takwim = {
    "current_term": None,
    "current_term_start": None,
    "current_term_end": None,
    "total_terms": None,
    "earliest_term_start": None,
}
if takwim_payload is not None:
    terms = takwim_payload.get("pageProps", {}).get("takwim")
    valid_terms = [term for term in terms if isinstance(term, dict)] if isinstance(terms, list) else []
    if not valid_terms or any(not isinstance(term.get("term"), int) for term in valid_terms):
        errors.append({"endpoint": takwim_endpoint, "http_status": takwim_status, "message": "takwim terms are missing or invalid"})
    else:
        current_term = max(valid_terms, key=lambda term: term["term"])
        start_dates = sorted(
            term["start_date"] for term in valid_terms if isinstance(term.get("start_date"), str)
        )
        current_start = current_term.get("start_date")
        current_end = current_term.get("end_date")
        try:
            if not isinstance(current_start, str) or not isinstance(current_end, str):
                raise ValueError("current term dates are missing")
            datetime.date.fromisoformat(current_start)
            datetime.date.fromisoformat(current_end)
            if not start_dates:
                raise ValueError("term start dates are missing")
            for value in start_dates:
                datetime.date.fromisoformat(value)
        except ValueError as exc:
            errors.append({"endpoint": takwim_endpoint, "http_status": takwim_status, "message": f"invalid takwim date: {exc}"})
        else:
            takwim.update({
                "current_term": current_term["term"],
                "current_term_start": current_start,
                "current_term_end": current_end,
                "total_terms": len(valid_terms),
                "earliest_term_start": start_dates[0],
            })
            latest_dates.append(current_end)

discovered_terms = []
seen_terms = set()
for index, seed in enumerate(autocomplete_seeds):
    endpoint = f"{base_url}/api/autocomplete?q={seed}"
    payload, status = load_response(workdir / f"autocomplete-{index}.json", endpoint)
    if payload is None:
        continue
    suggestions = payload.get("suggestions")
    if not isinstance(suggestions, list) or any(not isinstance(term, str) for term in suggestions):
        errors.append({"endpoint": endpoint, "http_status": status, "message": "autocomplete suggestions are missing or invalid"})
        continue
    for term in suggestions:
        if term not in seen_terms:
            seen_terms.add(term)
            discovered_terms.append(term)

mps_endpoint = f"{data_base}/cari-mp.json"
mps_payload, mps_status = load_response(workdir / "mps.json", mps_endpoint)
mps = {"http_status": mps_status, "total_mps": None, "sample": []}
if mps_payload is not None:
    speakers = mps_payload.get("pageProps", {}).get("speakers")
    if not isinstance(speakers, list):
        errors.append({"endpoint": mps_endpoint, "http_status": mps_status, "message": "MP speaker directory is missing or invalid"})
    else:
        mps["total_mps"] = len(speakers)
        mps["sample"] = speakers[:3]

checked_at = datetime.datetime.now(datetime.timezone.utc)
content_freshness_date = max(latest_dates) if latest_dates else None
staleness_days = None
if content_freshness_date is not None:
    try:
        freshness_date = datetime.date.fromisoformat(content_freshness_date)
    except ValueError as exc:
        errors.append({"endpoint": takwim_endpoint, "http_status": takwim_status, "message": f"invalid freshness date: {exc}"})
    else:
        staleness_days = max(0, (checked_at.date() - freshness_date).days)

output = {
    "checked_at": checked_at.isoformat().replace("+00:00", "Z"),
    "build_id": build_id,
    "status": "error" if errors else "ok",
    "error": errors or None,
    "katalog": katalog,
    "takwim": takwim,
    "mps": mps,
    "autocomplete": {"discovered_terms": discovered_terms},
    "freshness": {
        "signal_source": "takwim + katalog latest",
        "content_freshness_date": content_freshness_date,
        "staleness_days": staleness_days,
    },
}
print(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
raise SystemExit(1 if errors else 0)
PY
exit $?
