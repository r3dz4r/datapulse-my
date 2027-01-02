#!/usr/bin/env bash
set -Eeuo pipefail

readonly DEFAULT_DEPLOYED_PATH=/home/redza/.local/share/datapulse-mcp/server.py
readonly DEFAULT_ENDPOINT=http://127.0.0.1:8788/mcp
readonly DEFAULT_SERVICE=datapulse-mcp.service
readonly DEFAULT_DROP_IN=/home/redza/.config/systemd/user/datapulse-mcp.service.d/99-source-marker.conf
readonly DEFAULT_PYTHONPATH=/home/redza/datapulse-my
# Sized against a measured production restart: the long-lived instance held
# the port closed for ~34s while draining, which the retired attempt-counted
# poll could never cover (see the readiness loop below).
readonly DEFAULT_READINESS_BUDGET_SECONDS=90
readonly ACCEPT='application/json, text/event-stream'

source_path=""
source_sha=""
source_date=""
deployed_path="${DATAPULSE_MCP_DEPLOYED_PATH:-$DEFAULT_DEPLOYED_PATH}"
deployed_path_supplied=false
[[ -z "${DATAPULSE_MCP_DEPLOYED_PATH:-}" ]] || deployed_path_supplied=true
endpoint="${DATAPULSE_MCP_ENDPOINT:-$DEFAULT_ENDPOINT}"
service="${DATAPULSE_MCP_SERVICE:-$DEFAULT_SERVICE}"
drop_in="${DATAPULSE_MCP_SOURCE_DROP_IN:-$DEFAULT_DROP_IN}"
pythonpath="${DATAPULSE_MCP_PYTHONPATH:-$DEFAULT_PYTHONPATH}"
readiness_budget_seconds="${DATAPULSE_MCP_READINESS_BUDGET_SECONDS:-$DEFAULT_READINESS_BUDGET_SECONDS}"
restart_mode="${DATAPULSE_MCP_RESTART_MODE:-user-bus}"
result_file=""
work_dir=""
source_tmp=""
drop_in_tmp=""
dry_run=false

log() {
  printf 'datapulse-mcp: %s\n' "$*"
}

write_result() {
  [[ -z "$result_file" ]] && return
  if [[ "$restart_mode" == delegated ]]; then
    printf '%s restart_mode=delegated source_marker_drop_in=skipped\n' "$1" > "$result_file"
  else
    printf '%s\n' "$1" > "$result_file"
  fi
}

fail() {
  write_result failed
  printf 'datapulse-mcp: ERROR: %s\n' "$*" >&2
  exit 1
}

cleanup() {
  [[ -z "$source_tmp" || ! -e "$source_tmp" ]] || rm -f -- "$source_tmp"
  [[ -z "$drop_in_tmp" || ! -e "$drop_in_tmp" ]] || rm -f -- "$drop_in_tmp"
  [[ -z "$work_dir" || ! -d "$work_dir" ]] || rm -rf -- "$work_dir"
}

unexpected_error() {
  local rc=$?

  trap - ERR
  write_result failed
  printf 'datapulse-mcp: ERROR: unexpected failure (exit %s)\n' "$rc" >&2
  exit "$rc"
}
trap cleanup EXIT
trap unexpected_error ERR

# Read the SOURCE_COMMIT_SHA / SOURCE_COMMIT_DATE marker literals from a file.
# Prints "<sha>\n<date>"; exits non-zero when either marker is missing.
read_source_markers() {
  python3 - "$1" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8")
markers = {}
for name in ("DATAPULSE_MCP_SOURCE_SHA", "DATAPULSE_MCP_SOURCE_DATE"):
    match = re.search(r'os\.getenv\("%s",\s*"([^"]+)"\)' % name, text)
    if match is None:
        raise SystemExit("%s marker not found" % name)
    markers[name] = match.group(1)
print(markers["DATAPULSE_MCP_SOURCE_SHA"])
print(markers["DATAPULSE_MCP_SOURCE_DATE"])
PY
}

# Rewrite the two source-marker defaults in-place with the HEAD values.
# The deployed copy is the only file that ever carries the stamped values; the
# repository's mcp/server.py keeps its release-build literal untouched.
stamp_source_markers() {
  python3 - "$1" "$2" "$3" <<'PY'
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
replacements = {
    "DATAPULSE_MCP_SOURCE_SHA": sys.argv[2],
    "DATAPULSE_MCP_SOURCE_DATE": sys.argv[3],
}
text = path.read_text(encoding="utf-8")
for name, value in replacements.items():
    text, count = re.subn(
        r'(os\.getenv\("%s",\s*")[^"]+(")' % name,
        lambda match, value=value: match.group(1) + value + match.group(2),
        text,
    )
    if count != 1:
        raise SystemExit("expected exactly one %s marker, found %d" % (name, count))
path.write_text(text, encoding="utf-8")
PY
}

# Emit the file with both marker defaults normalised to a fixed placeholder, so
# the copy-integrity digest compares every byte EXCEPT the stamped markers.
normalized_marker_body() {
  python3 - "$1" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8")
for name in ("DATAPULSE_MCP_SOURCE_SHA", "DATAPULSE_MCP_SOURCE_DATE"):
    text = re.sub(
        r'(os\.getenv\("%s",\s*")[^"]+(")' % name,
        lambda match: match.group(1) + "<normalised-marker>" + match.group(2),
        text,
        count=1,
    )
sys.stdout.write(text)
PY
}

normalized_marker_sha256() {
  normalized_marker_body "$1" | sha256sum | awk '{print $1}'
}

usage() {
  cat <<'EOF'
Usage: sync_mcp_deployment.sh --source PATH [options]

Options:
  --deployed-path PATH  Frozen deployed server.py path
  --endpoint URL        Local MCP endpoint used for post-restart verification
  --service NAME        systemd user service to restart
  --drop-in PATH        systemd drop-in that removes legacy source-marker overrides
  --result-file PATH    Write no-change, deployed, or failed for pipeline telemetry
  --source-sha SHA      Explicit advertised commit for callers outside a git
                        checkout (requires --source-date)
  --source-date DATE    Commit date (YYYY-MM-DD) paired with --source-sha
  --dry-run             Report planned actions without copying, restarting, or writing
EOF
}

while (( $# > 0 )); do
  case "$1" in
    --source)
      [[ $# -ge 2 ]] || fail '--source requires a path'
      source_path="$2"
      shift 2
      ;;
    --deployed-path)
      [[ $# -ge 2 ]] || fail '--deployed-path requires a path'
      deployed_path="$2"
      deployed_path_supplied=true
      shift 2
      ;;
    --endpoint)
      [[ $# -ge 2 ]] || fail '--endpoint requires a URL'
      endpoint="$2"
      shift 2
      ;;
    --service)
      [[ $# -ge 2 ]] || fail '--service requires a name'
      service="$2"
      shift 2
      ;;
    --drop-in)
      [[ $# -ge 2 ]] || fail '--drop-in requires a path'
      drop_in="$2"
      shift 2
      ;;
    --result-file)
      [[ $# -ge 2 ]] || fail '--result-file requires a path'
      result_file="$2"
      shift 2
      ;;
    --source-sha)
      [[ $# -ge 2 ]] || fail '--source-sha requires a sha'
      source_sha="$2"
      shift 2
      ;;
    --source-date)
      [[ $# -ge 2 ]] || fail '--source-date requires a date'
      source_date="$2"
      shift 2
      ;;
    --dry-run)
      dry_run=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      fail "unknown argument: $1"
      ;;
  esac
done

[[ -n "$source_path" ]] || fail '--source is required'
[[ -f "$source_path" ]] || fail "source is not a regular file: $source_path"
case "$restart_mode" in
  user-bus|delegated)
    ;;
  *)
    fail "DATAPULSE_MCP_RESTART_MODE must be one of: user-bus, delegated; got: $restart_mode"
    ;;
esac
if [[ "$restart_mode" == delegated && "$deployed_path_supplied" != true ]]; then
  fail 'delegated mode requires --deployed-path or DATAPULSE_MCP_DEPLOYED_PATH; the user-bus default is not accessible to the delegated deployer'
fi
[[ -f "$deployed_path" ]] || fail "deployed copy is not a regular file: $deployed_path"
[[ "$pythonpath" != *$'\n'* && "$pythonpath" != *$'\r'* && "$pythonpath" != *'"'* && "$pythonpath" != *"'"* ]] \
  || fail 'DATAPULSE_MCP_PYTHONPATH contains unsupported systemd Environment characters'
[[ "$readiness_budget_seconds" =~ ^[0-9]+$ ]] && (( readiness_budget_seconds >= 1 )) \
  || fail "DATAPULSE_MCP_READINESS_BUDGET_SECONDS must be a positive integer number of seconds, got: $readiness_budget_seconds"
command -v curl >/dev/null || fail 'curl is required'
command -v jq >/dev/null || fail 'jq is required'
if [[ "$restart_mode" == user-bus ]]; then
  command -v systemctl >/dev/null || fail 'systemctl is required'
  uid="$(id -u)"
  runtime_dir="/run/user/$uid"
  [[ -d "$runtime_dir" ]] || fail "user runtime directory is missing: $runtime_dir"
  export XDG_RUNTIME_DIR="$runtime_dir"
fi

# The advertised commit is the repository HEAD of the source tree, never the
# release-build literal: the literal can go stale between releases, HEAD cannot.
# This is what makes the endpoint assertion a drift detector instead of a
# tautology over the copied file. Callers outside a checkout (CI driving a
# synthetic source tree) must supply the commit explicitly instead. Precedence
# is flag > HEAD > environment pair: a stray exported pair must never mask HEAD
# in a real checkout — the same authority rule the drop-in's UnsetEnvironment
# enforces for the service. When no input exists at all, fail naming the
# missing input; an empty sha is never an option.
head_sha=""
head_date=""
if [[ -n "$source_sha" ]]; then
  [[ -n "$source_date" ]] \
    || fail '--source-sha requires --source-date: the stamp writes both marker defaults'
  head_sha="$source_sha"
  head_date="$source_date"
  log "using explicit source sha=$head_sha date=$head_date from --source-sha/--source-date"
elif command -v git >/dev/null \
  && repo_root="$(git -C "$(dirname -- "$source_path")" rev-parse --show-toplevel 2>/dev/null)"; then
  head_sha="$(git -C "$repo_root" rev-parse HEAD)" \
    || fail "could not resolve repository HEAD in $repo_root"
  head_date="$(git -C "$repo_root" show -s --format=%cd --date=format:%Y-%m-%d HEAD)" \
    || fail "could not resolve repository HEAD date in $repo_root"
elif [[ -n "${DATAPULSE_MCP_SOURCE_SHA:-}" ]]; then
  [[ -n "${DATAPULSE_MCP_SOURCE_DATE:-}" ]] \
    || fail 'DATAPULSE_MCP_SOURCE_SHA is set without DATAPULSE_MCP_SOURCE_DATE: the stamp writes both marker defaults'
  head_sha="$DATAPULSE_MCP_SOURCE_SHA"
  head_date="$DATAPULSE_MCP_SOURCE_DATE"
  log "using source sha=$head_sha date=$head_date from DATAPULSE_MCP_SOURCE_SHA/DATAPULSE_MCP_SOURCE_DATE"
else
  fail "no source sha available: $source_path is not inside a git work tree and no override was given — pass --source-sha with --source-date, or set DATAPULSE_MCP_SOURCE_SHA and DATAPULSE_MCP_SOURCE_DATE"
fi
head_short_sha="${head_sha:0:7}"

source_sha256="$(sha256sum "$source_path" | awk '{print $1}')"
deployed_sha256="$(sha256sum "$deployed_path" | awk '{print $1}')"
normalized_source_sha256="$(normalized_marker_sha256 "$source_path")" \
  || fail "could not normalise $source_path for the copy-integrity digest"
# An unreadable or marker-less deployed copy must trigger a re-copy, not a crash.
normalized_deployed_sha256="$(normalized_marker_sha256 "$deployed_path" 2>/dev/null || printf 'unreadable')"

source_markers="$(read_source_markers "$source_path")" \
  || fail "could not read SOURCE_COMMIT_SHA/SOURCE_COMMIT_DATE markers from $source_path"
source_marker_sha="${source_markers%%$'\n'*}"
source_marker_date="${source_markers##*$'\n'}"
deployed_markers="$(read_source_markers "$deployed_path" 2>/dev/null || true)"
deployed_marker_sha="${deployed_markers%%$'\n'*}"
deployed_marker_date="${deployed_markers##*$'\n'}"

expected_fastmcp_version="$(python3 - "$source_path" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8")
match = re.search(r'FASTMCP_VERSION\s*=\s*["\']([^"\']+)["\']', text)
if match is None:
    raise SystemExit("FASTMCP_VERSION marker not found")
print(match.group(1))
PY
)" || fail "could not read FASTMCP_VERSION from $source_path"
expected_source_sha="$head_sha"
expected_source_version="v${expected_fastmcp_version}+${head_short_sha}"

if [[ "$source_marker_sha" != "$head_sha" ]]; then
  log "source marker literal $source_marker_sha is stale against HEAD $head_sha; deployed copy will be stamped from HEAD"
fi

readonly drop_in_content="[Service]
# The deployed file is authoritative; stale manual environment overrides must not
# mask the SOURCE_COMMIT_SHA/SOURCE_COMMIT_DATE embedded by release-build.
UnsetEnvironment=DATAPULSE_MCP_SOURCE_SHA DATAPULSE_MCP_SOURCE_DATE
Environment=PYTHONPATH=$pythonpath"

drop_in_changed=false
if [[ "$restart_mode" == delegated ]]; then
  # The path unit owns restart coordination and the redza-owned user-unit
  # drop-in is intentionally outside the delegated deployer's authority. Do
  # not even inspect it: the deployer may be unable to traverse its home.
  log 'source-marker drop-in skipped (restart_mode=delegated; operator-managed and unverified)'
else
  if [[ ! -f "$drop_in" ]] || [[ "$(<"$drop_in")" != "$drop_in_content" ]]; then
    drop_in_changed=true
  fi
fi

# Copy is needed when the files differ anywhere outside the two stamped marker
# lines; stamping is needed whenever the deployed markers are not exactly HEAD.
copy_needed=false
stamp_needed=false
[[ "$normalized_source_sha256" == "$normalized_deployed_sha256" ]] || copy_needed=true
[[ "$deployed_marker_sha" == "$head_sha" && "$deployed_marker_date" == "$head_date" ]] || stamp_needed=true

if [[ "$copy_needed" == false && "$stamp_needed" == false && "$drop_in_changed" == false ]]; then
  write_result no-change
  log "no change normalized_sha256=$normalized_source_sha256 raw_source_sha256=$source_sha256 raw_deployed_sha256=$deployed_sha256"
  log "deployed markers already at HEAD sha=$head_sha date=$head_date"
  exit 0
fi

if [[ "$dry_run" == true ]]; then
  log 'dry-run: no changes made'
  if [[ "$copy_needed" == true ]]; then
    log "dry-run: would copy $source_path (source_sha256=$source_sha256) to $deployed_path and stamp HEAD markers"
  else
    log "dry-run: deployed copy already matches source outside the markers (normalized_sha256=$normalized_source_sha256)"
  fi
  if [[ "$stamp_needed" == true ]]; then
    log "dry-run: would stamp deployed markers sha=$head_sha date=$head_date (currently sha=${deployed_marker_sha:-<missing>} date=${deployed_marker_date:-<missing>})"
  else
    log "dry-run: deployed markers already at HEAD"
  fi
  if [[ "$restart_mode" == delegated ]]; then
    log 'dry-run: source-marker drop-in skipped (restart_mode=delegated; operator-managed and unverified)'
  elif [[ "$drop_in_changed" == true ]]; then
    log "dry-run: would install source-marker drop-in $drop_in"
  else
    log "dry-run: drop-in already current"
  fi
  log "dry-run: would restart $service and verify $endpoint reports $expected_source_version"
  exit 0
fi

timestamp="$(date -u +'%Y%m%dT%H%M%SZ')"
backup_path="${deployed_path}.${timestamp}.$$.bak"
drop_in_backup=""
cp -p -- "$deployed_path" "$backup_path" || fail "backup failed: $backup_path"
log "backup created $backup_path"

if [[ "$drop_in_changed" == true && -f "$drop_in" ]]; then
  drop_in_backup="${drop_in}.${timestamp}.$$.bak"
  cp -p -- "$drop_in" "$drop_in_backup" || fail "drop-in backup failed: $drop_in_backup"
  log "drop-in backup created $drop_in_backup"
fi

rollback() {
  local rollback_failed=false

  log 'rolling back failed deployment'
  cp -p -- "$backup_path" "$deployed_path" || rollback_failed=true
  if [[ -n "$drop_in_backup" ]]; then
    cp -p -- "$drop_in_backup" "$drop_in" || rollback_failed=true
  elif [[ "$drop_in_changed" == true ]]; then
    rm -f -- "$drop_in" || rollback_failed=true
  fi
  if [[ "$restart_mode" == user-bus ]]; then
    systemctl --user daemon-reload || rollback_failed=true
    systemctl --user restart "$service" || rollback_failed=true
  fi
  if [[ "$rollback_failed" == true ]]; then
    log 'ERROR: rollback was incomplete'
  else
    log 'rollback complete'
  fi
}

install_failure() {
  local reason="$1" observed_sha256

  observed_sha256="$(sha256sum "$deployed_path" | awk '{print $1}')" \
    || observed_sha256='<unreadable>'
  rollback
  fail "install verification failed ($reason): source=$source_path deployed=$deployed_path source_sha256=$source_sha256 deployed_sha256=$observed_sha256"
}

work_dir="$(mktemp -d "${TMPDIR:-/tmp}/datapulse-mcp-sync.XXXXXX")"
if [[ "$copy_needed" == true || "$stamp_needed" == true ]]; then
  expected_payload="$work_dir/server.py"
  cp -- "$source_path" "$expected_payload" || install_failure 'source staging copy failed'
  cmp -s -- "$source_path" "$expected_payload" || install_failure 'source staging bytes differ'
  source_tmp="$(mktemp "$(dirname "$deployed_path")/.server.py.sync.XXXXXX")"
  stamp_source_markers "$expected_payload" "$head_sha" "$head_date" \
    || fail "stamping deployed copy with HEAD sha=$head_sha date=$head_date failed"
  # Read the stamp back: the deployed file must advertise HEAD, provably.
  stamped_markers="$(read_source_markers "$expected_payload")" \
    || fail 'could not read back stamped markers from the deployment temporary file'
  stamped_marker_sha="${stamped_markers%%$'\n'*}"
  stamped_marker_date="${stamped_markers##*$'\n'}"
  [[ "$stamped_marker_sha" == "$head_sha" && "$stamped_marker_date" == "$head_date" ]] \
    || fail "stamped markers do not match HEAD: stamped_sha=$stamped_marker_sha stamped_date=$stamped_marker_date head_sha=$head_sha head_date=$head_date"
  # Copy integrity, honest about the stamp: normalise the two marker lines on
  # both sides and require every other byte to be identical. Both raw and
  # normalised digests are logged so a reader can see exactly what compared equal.
  normalized_tmp_sha256="$(normalized_marker_sha256 "$expected_payload")" \
    || fail 'could not normalise the deployment temporary file for the copy-integrity digest'
  [[ "$normalized_tmp_sha256" == "$normalized_source_sha256" ]] \
    || fail "copy integrity failed before install: normalized_source=$normalized_source_sha256 normalized_copy=$normalized_tmp_sha256"
  cp -- "$expected_payload" "$source_tmp" || install_failure 'deployment staging copy failed'
  chmod --reference="$deployed_path" "$source_tmp" || install_failure 'preserving deployed mode failed'
  mv -f -- "$source_tmp" "$deployed_path" || install_failure 'rename failed'
  # Keep an independent expected payload: a successful mv exit and a matching
  # normalized body cannot prove that the stamped bytes reached the target.
  cmp -s -- "$expected_payload" "$deployed_path" || install_failure 'installed bytes differ'
  source_tmp=""
  installed_sha256="$(sha256sum "$deployed_path" | awk '{print $1}')"
  installed_normalized_sha256="$(normalized_marker_sha256 "$deployed_path")" \
    || fail 'could not normalise the installed deployed file for the copy-integrity digest'
  [[ "$installed_normalized_sha256" == "$normalized_source_sha256" ]] \
    || fail "copy integrity failed after install: normalized_source=$normalized_source_sha256 normalized_deployed=$installed_normalized_sha256"
  log "copied source_sha256=$source_sha256 stamped_deployed_sha256=$installed_sha256 to $deployed_path"
  log "copy integrity normalized_source=$normalized_source_sha256 normalized_deployed=$installed_normalized_sha256"
  log "deployed markers stamped from HEAD sha=$head_sha date=$head_date"
else
  log "server copy unchanged normalized_sha256=$normalized_source_sha256 markers already at HEAD"
fi

if [[ "$drop_in_changed" == true ]]; then
  mkdir -p -- "$(dirname "$drop_in")"
  drop_in_tmp="$(mktemp "$(dirname "$drop_in")/.99-source-marker.conf.sync.XXXXXX")"
  printf '%s\n' "$drop_in_content" > "$drop_in_tmp"
  chmod 0644 "$drop_in_tmp"
  mv -f -- "$drop_in_tmp" "$drop_in"
  drop_in_tmp=""
  log "installed source-marker drop-in $drop_in"
  if [[ "$restart_mode" == user-bus ]]; then
    if ! systemctl --user daemon-reload; then
      rollback
      fail 'systemd user daemon-reload failed'
    fi
  fi
fi

if [[ "$restart_mode" == user-bus ]]; then
  if ! systemctl --user restart "$service"; then
    rollback
    fail "restart failed for $service"
  fi
  log "restarted $service via XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR"
else
  log 'restart is delegated to the path unit (restart_mode=delegated)'
fi

initialize_payload='{"jsonrpc":"2.0","method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"datapulse-mcp-sync","version":"1"}},"id":1}'
served_identity_surface() {
  jq -er \
    --arg sha "$expected_source_sha" \
    --arg source_version "$expected_source_version" \
    '(.result.serverInfo // {}) as $info
     | if $info.source_commit_sha == $sha and $info.version == $source_version
       then "legacy serverInfo.source_commit_sha"
       elif ($info.source_commit_sha == null or $info.source_commit_sha == "")
            and $info.version == $source_version
       then "FastMCP serverInfo.version source marker"
       else false
       end' \
    "$1" 2>/dev/null
}

# Turn one served initialize response into an explicit verdict over the three
# inputs the identity assertion compares: the served marker, the HEAD marker,
# and the marker actually stamped into the deployed file right now. Prints
#   <verdict>: served_short_sha=… head_short_sha=… deployed_marker=… … wrong_input=… — <attribution>
# where <verdict> is marker-absent, marker-different, or marker-matching.
# "Absent" (the response carries neither serverInfo.source_commit_sha nor a
# +<sha> version suffix) is never folded into "different". For a different
# marker, the pre-deploy marker of the deployed file and the unstamped literal
# of the source name which input is wrong.
served_identity_diagnosis() {
  local json_file="$1" served_sha served_version served_marker="" marker_field=""
  local current_deployed_marker verdict wrong_input attribution version_note=""

  served_sha="$(jq -r '.result.serverInfo.source_commit_sha // "" | tostring' "$json_file" 2>/dev/null)" \
    || served_sha='<invalid>'
  served_version="$(jq -r '.result.serverInfo.version // "" | tostring' "$json_file" 2>/dev/null)" \
    || served_version='<invalid>'
  if [[ "$served_sha" =~ ^[0-9a-f]{7,40}$ ]]; then
    served_marker="$served_sha"
    marker_field='serverInfo.source_commit_sha'
  elif [[ "$served_version" =~ \+([0-9a-f]{7,40})$ ]]; then
    served_marker="${BASH_REMATCH[1]}"
    marker_field='serverInfo.version'
  fi
  current_deployed_marker="$(read_source_markers "$deployed_path" 2>/dev/null | head -n 1)" || true
  [[ -n "$current_deployed_marker" ]] || current_deployed_marker='<unreadable>'

  # A marker is "the same commit" as a full sha when it is a >=7-char prefix of it.
  marker_is() {
    [[ -n "$1" && -n "$2" && ${#1} -ge 7 && "${2:0:${#1}}" == "$1" ]]
  }

  if [[ -z "$served_marker" ]]; then
    verdict=marker-absent
    wrong_input=served-response
    attribution='the endpoint answered but its serverInfo carries no source marker (neither source_commit_sha nor a +<sha> version suffix); this is an absent marker, not a different one'
  elif marker_is "$served_marker" "$head_sha"; then
    verdict=marker-matching
    wrong_input=none
    attribution='the served marker is the HEAD marker'
    if [[ "$served_version" != "$expected_source_version" ]]; then
      wrong_input=served-version
      version_note=" served_version=$served_version differs from expected_version=$expected_source_version"
      attribution="the served marker is the HEAD marker but the version string is not the expected one"
    fi
  else
    verdict=marker-different
    if [[ "$current_deployed_marker" != "$head_sha" ]]; then
      wrong_input=deployed-file
      attribution="$deployed_path does not carry the HEAD marker"
    elif marker_is "$served_marker" "$deployed_marker_sha" && marker_is "$served_marker" "$source_marker_sha"; then
      wrong_input=served-process
      attribution="the served marker equals both the pre-deploy marker of $deployed_path and the unstamped literal of $source_path: either the restart has not taken effect or the service executes a file other than $deployed_path"
    elif marker_is "$served_marker" "$deployed_marker_sha"; then
      wrong_input=served-process-restart
      attribution="the served marker is the pre-deploy marker of $deployed_path: the served process predates this deploy (restart not taken effect)"
    elif marker_is "$served_marker" "$source_marker_sha"; then
      wrong_input=served-marker-source
      attribution="$deployed_path carries HEAD but the served marker is the unstamped release literal of the source: the service executes a copy of the source other than $deployed_path (check its ExecStart)"
    else
      wrong_input=unknown
      attribution='the served marker matches neither HEAD, the pre-deploy deployed marker, nor the source literal'
    fi
  fi
  printf '%s: served_short_sha=%s head_short_sha=%s deployed_marker=%s served_marker_field=%s served_version=%s served_sha=%s expected_version=%s head_sha=%s%s wrong_input=%s — %s\n' \
    "$verdict" "${served_marker:0:7}" "$head_short_sha" "$current_deployed_marker" \
    "${marker_field:-<none>}" "${served_version:-<missing>}" "${served_sha:-<missing>}" \
    "$expected_source_version" "$head_sha" "$version_note" "$wrong_input" "$attribution"
}

# Readiness is a wall-clock deadline, not an attempt count. In delegated mode
# the old process can still answer while the path unit waits to restart it, so
# reachability alone is not readiness: only the response carrying this copy's
# stamped identity may end the wait. Every change in the served identity is
# logged with its offset into the wait, so the log shows where the restart
# boundary fell (old identity -> new identity) instead of only the total wait.
initialize_ok=false
identity_surface=""
last_initialize_json=""
last_observed_identity=""
readiness_started=$SECONDS
while (( SECONDS - readiness_started < readiness_budget_seconds )); do
  attempt_suffix="${SECONDS}.${RANDOM}"
  attempt_headers="$work_dir/headers.$attempt_suffix"
  attempt_initialize="$work_dir/initialize.$attempt_suffix"
  attempt_initialize_json="$work_dir/initialize.$attempt_suffix.json"
  if curl -fsS --connect-timeout 2 --max-time 5 \
      -D "$attempt_headers" -o "$attempt_initialize" "$endpoint" \
      -H "Accept: $ACCEPT" -H 'Content-Type: application/json' \
      -d "$initialize_payload" 2> "$work_dir/curl-error"; then
    awk '/^data: / {sub(/^data: /, ""); print; exit}' "$attempt_initialize" > "$attempt_initialize_json"
    observed_identity="$(jq -r '"served_version=\(.result.serverInfo.version // "<missing>") served_sha=\(.result.serverInfo.source_commit_sha // "<missing>")"' \
      "$attempt_initialize_json" 2>/dev/null)" || observed_identity='unparseable initialize response'
    if [[ "$observed_identity" != "$last_observed_identity" ]]; then
      log "readiness t=$(( SECONDS - readiness_started ))s endpoint answered $observed_identity"
      last_observed_identity="$observed_identity"
    fi
    if identity_surface="$(served_identity_surface "$attempt_initialize_json")"; then
      mv -f -- "$attempt_headers" "$work_dir/headers"
      mv -f -- "$attempt_initialize" "$work_dir/initialize"
      mv -f -- "$attempt_initialize_json" "$work_dir/initialize.json"
      initialize_ok=true
      break
    fi
    last_initialize_json="$attempt_initialize_json"
  fi
  sleep 1
done
readiness_wait=$(( SECONDS - readiness_started ))
log "initialize readiness wait=${readiness_wait}s budget=${readiness_budget_seconds}s endpoint=$endpoint"
if [[ "$initialize_ok" != true ]]; then
  if [[ -n "$last_initialize_json" && -f "$last_initialize_json" ]]; then
    # Measured cause of the 2026-11-02 production mismatch (served 400a6b1,
    # head def5579, served_sha=<missing>, wait=91s budget=90s), case (b):
    #   - Not (a) a missed restart: datapulse-mcp-restart.service fired at
    #     20:54:33, the user unit restarted at 20:54:34 and the new process
    #     logged "Started server process" at 20:54:49 — 16s into a 90s budget.
    #     It then answered 400a6b1 for the remaining ~75s; the 20:56:05 restart
    #     was the rollback's own copy re-firing the path unit.
    #   - Not (c) an absent field: served_sha is absent because FastMCP omits
    #     source_commit_sha, but serverInfo.version carried a real, different
    #     marker (v4.0.0b3+400a6b1), and served_identity_surface already reads it.
    #   - (b): the user unit's operator drop-in override.conf replaces ExecStart
    #     with /srv/datapulse-my/mcp/server.py (cwd /srv/datapulse-my), so the
    #     restarted process never executes the stamped $deployed_path
    #     (/srv/datapulse-mcp/server.py). That checkout file holds the unstamped
    #     release literal 400a6b1. The same drop-in's static
    #     DATAPULSE_MCP_SOURCE_SHA pin is removed by 99-source-marker.conf's
    #     UnsetEnvironment (absent from /proc/<pid>/environ), so the literal wins.
    #     The live endpoint still reports v4.0.0b3+400a6b1.
    # The assertion stays: no HEAD marker from the endpoint, no deploy. The
    # diagnosis names which input is wrong instead of a bare mismatch. The cure
    # for (b) is the unit's ExecStart, which this unprivileged stage does not own.
    diagnosis="$(served_identity_diagnosis "$last_initialize_json")"
    verdict="${diagnosis%%:*}"
    log "served identity verdict=$verdict"
    rollback
    fail "live identity mismatch: verdict=$diagnosis"
  fi
  rollback
  fail "local endpoint did not initialize after restart: $endpoint — waited ${readiness_wait}s of ${readiness_budget_seconds}s readiness budget (override: DATAPULSE_MCP_READINESS_BUDGET_SECONDS)"
fi

# mcp/server.py runs stateless_http=True (def5579), and a stateless
# streamable-HTTP server never issues Mcp-Session-Id, so its absence is not a
# fault. Echo the id when a stateful server issues one; either way the
# follow-up tools/list and its annotations are what prove the server healthy.
session_id="$(awk 'tolower($1)=="mcp-session-id:" {gsub("\r", "", $2); print $2}' "$work_dir/headers")"
session_header=()
if [[ -n "$session_id" ]]; then
  session_header=(-H "Mcp-Session-Id: $session_id")
  log 'initialize issued Mcp-Session-Id (session=stateful)'
else
  log 'initialize issued no Mcp-Session-Id (session=stateless)'
fi
awk '/^data: / {sub(/^data: /, ""); print; exit}' "$work_dir/initialize" > "$work_dir/initialize.json"

if ! curl -fsS --connect-timeout 2 --max-time 5 "$endpoint" \
    -H "Accept: $ACCEPT" -H 'Content-Type: application/json' \
    "${session_header[@]}" \
    -d '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
    >/dev/null 2> "$work_dir/curl-error"; then
  rollback
  fail 'MCP initialized notification failed'
fi
if ! curl -fsS --connect-timeout 2 --max-time 5 "$endpoint" \
    -H "Accept: $ACCEPT" -H 'Content-Type: application/json' \
    "${session_header[@]}" \
    -d '{"jsonrpc":"2.0","method":"tools/list","id":2}' \
    > "$work_dir/tools" 2> "$work_dir/curl-error"; then
  rollback
  fail 'MCP tools/list verification failed'
fi
awk '/^data: / {sub(/^data: /, ""); print; exit}' "$work_dir/tools" > "$work_dir/tools.json"
if ! jq -e '
    (.result.tools | type == "array" and length > 0)
    and all(.result.tools[];
      .annotations.readOnlyHint == true
      and .annotations.destructiveHint == false
      and .annotations.idempotentHint == true
      and .annotations.openWorldHint == true)
  ' "$work_dir/tools.json" >/dev/null; then
  rollback
  fail 'live tools/list is missing the complete read-only annotations'
fi

tool_count="$(jq -r '.result.tools | length' "$work_dir/tools.json")"
write_result deployed
log "verified endpoint=$endpoint source_commit_sha=$expected_source_sha head_short_sha=$head_short_sha tools=$tool_count annotations=complete"
log "identity surface=$identity_surface expected_version=$expected_source_version"
log "served identity verdict=$(served_identity_diagnosis "$work_dir/initialize.json")"
log 'deployment complete'
