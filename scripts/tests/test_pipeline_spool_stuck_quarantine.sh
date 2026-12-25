#!/usr/bin/env bash
# A publish that fails before the artifact commit must not wedge the spool.
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
pipeline="${PIPELINE_SCRIPT:-$root/scripts/datapulse-pipeline.sh}"
fixture="$(mktemp -d)"
trap 'rm -rf -- "$fixture"' EXIT
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null

fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }

# Real spool_control, run_publisher and cleanup; git transport and external
# stages are stubbed. $1=mode $2=case directory.
drive() {
  bash -c '
    source "$1"
    mode="$2"; repo="$3/repo"; spool_root="$3/spool"
    telemetry_file="$3/stages.jsonl"; export DATAPULSE_TELEMETRY_FILE="$telemetry_file"
    export DATAPULSE_PUBLISH_DEFERRAL_STATE="$3/deferrals.state"
    if [[ "$mode" == seed ]]; then
      spool_control init
      spool_control begin fixture
      mkdir -p "$spool_root/building/health" "$spool_root/building/scripts"
      printf "{\"checked_at\":\"2026-01-01T00:00:00Z\"}\n" > "$spool_root/building/health/latest.json"
      printf "exit 1\n" > "$spool_root/building/scripts/gen_badges.sh"
      spool_control handoff "$(git -C "$repo" rev-parse HEAD)" fixture 0 2026-01-01T00:00:00Z
      exit 0
    fi
    preflight() { :; }
    fetch_origin() { fetched_origin="$(git_repo rev-parse HEAD)"; }
    ensure_main_merged() { :; }
    publisher_admission() { :; }
    publish_base_current() { :; }
    spool_commit_pushed() { :; }
    run_shadow_snapshot() { :; }
    run_observation_signing() { :; }
    run_mcp_sync() { :; }
    run_observation_capture() { :; }
    run_shadow_health_publication() { :; }
    run_pipeline_receipt() { :; }
    reconcile_after_publish() { :; }
    log_stage_timing_summary() { :; }
    if [[ "$mode" == push-fails ]]; then
      spool_commit_pushed() { return 1; }
      push_head() { die "injected push failure"; }
    fi
    run_publisher
  ' _ "$pipeline" "$1" "$2"
}

seed() {
  dir="$fixture/$1"
  mkdir -p "$dir"
  git init -q --initial-branch=main "$dir/repo"
  git -C "$dir/repo" -c user.name=t -c user.email=t@example.invalid commit -q --allow-empty -m initial
  drive seed "$dir" >/dev/null
  pending="$dir/spool/pending"
  [[ -d "$pending" ]] || fail "$1: no pending observation seeded"
}

publish() {
  local expected="$1" mode="${2:-publish}" rc=0
  drive "$mode" "$dir" > "$dir/publish.log" 2>&1 || rc=$?
  [[ "$rc" == "$expected" ]] || { cat "$dir/publish.log" >&2; fail "publish exit $rc, expected $expected"; }
}

quarantined() { find "$dir/spool" -maxdepth 1 -name 'pending.orphaned-*'; }

# Failing deltas stage: retained below the limit, quarantined intact at it.
seed deltas
for attempt in 1 2; do
  publish 1
  [[ -d "$pending" && -z "$(quarantined)" ]] || fail "quarantined early on attempt $attempt"
done
publish 1
target="$(quarantined)"
[[ ! -e "$pending" && -n "$target" ]] || { cat "$dir/publish.log" >&2; fail 'not quarantined at limit'; }
[[ "${target##*/}" =~ ^pending\.orphaned-[0-9]{8}T[0-9]{6}Z$ ]] || fail "bad quarantine name $target"
[[ -f "$target/health/latest.json" && -f "$target/scripts/gen_badges.sh" ]] || fail 'quarantined tree lost files'
publish 0  # the slot is free again

# An artifact commit belongs to the existing recovery path, however often it fails.
seed committed
git -C "$dir/repo" rev-parse HEAD > "$pending/.handoff/artifact-commit"
git -C "$dir/repo" branch --show-current > "$pending/.handoff/artifact-branch"
printf '9\n' > "$pending/.handoff/publish-failed-attempts"
publish 1 push-fails
[[ -d "$pending" && -z "$(quarantined)" ]] || fail 'committed observation was quarantined'

# A successful publish retires the observation normally.
publish 0
[[ ! -e "$pending" && ! -e "$dir/spool/finished" && -z "$(quarantined)" ]] \
  || { cat "$dir/publish.log" >&2; fail 'successful publish did not retire'; }

printf 'PASS: spool stuck quarantine\n'
