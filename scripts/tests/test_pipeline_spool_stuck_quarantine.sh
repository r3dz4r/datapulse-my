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
# stages are stubbed. $1=mode $2=case directory. GEN_BADGES is the body of the
# frozen gen_badges.sh written at seed time.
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
      printf "{\"checked_at\":\"2026-01-01T00:00:00Z\",\"datasets\":[]}\n" > "$spool_root/building/health/latest.json"
      printf "%s\n" "${GEN_BADGES:-exit 1}" > "$spool_root/building/scripts/gen_badges.sh"
      # The other generators succeed, so only gen_badges decides the outcome.
      for name in gen_rss gen_readme_summary; do : > "$spool_root/building/scripts/$name.sh"; done
      for name in gen_catalog_snapshot gen_record_evidence gen_evidence_coverage gen_catalog_graph \
        gen_public_summary gen_dataset_passports gen_dataset_pages publish_health_index; do
        : > "$spool_root/building/scripts/$name.py"
      done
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
    if [[ "$mode" == full || "$mode" == post-gate-fails ]]; then
      validate_staged_output() { :; }
      prepare_observation_receipts() { :; }
      run_okf_refresh() { :; }
      publication_admission_guard() { :; }
      publish_base_gate() { :; }
      align_publish_base() { :; }
      assert_artifacts_clean() { :; }
      history_daily_newest_aggregate_day() { :; }
      # The fixture repo carries only this one artifact.
      begin_publish_checkout() { publish_artifact_paths=(health/latest.json); }
      stage_artifacts() { :; }
      swap_artifacts() { :; }
      push_head() { :; }
    fi
    if [[ "$mode" == post-gate-fails ]]; then
      begin_publish_checkout() { die "injected post-gate failure"; }
    fi
    run_publisher
  ' _ "$pipeline" "$1" "$2"
}

seed() {
  dir="$fixture/$1"
  mkdir -p "$dir"
  git init -q --initial-branch=main "$dir/repo"
  mkdir -p "$dir/repo/health"
  printf '{"datasets":[]}\n' > "$dir/repo/health/latest.json"
  git -C "$dir/repo" add health/latest.json
  git -C "$dir/repo" -c user.name=t -c user.email=t@example.invalid commit -q -m initial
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

uncounted() {
  [[ -d "$pending" && -z "$(quarantined)" && ! -e "$pending/.handoff/publish-failed-attempts" ]] \
    || { cat "$dir/publish.log" >&2; fail "$1"; }
}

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

# The failure-path quarantine keeps only the two newest quarantined trees.
seed retention
old="$dir/spool/pending.orphaned-20200101T000000Z"
kept="$dir/spool/pending.orphaned-20200102T000000Z"
mkdir "$old" "$kept"
for attempt in 1 2 3; do publish 1; done
[[ ! -e "$pending" && ! -e "$old" && -d "$kept" && "$(quarantined | wc -l)" == 2 ]] \
  || { cat "$dir/publish.log" >&2; fail 'failure-path quarantine did not keep the newest two'; }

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

# Signal exits are an interrupted host and are never counted.
GEN_BADGES='exit 143' seed signal
for attempt in 1 2 3; do publish 143; done
uncounted 'signal exit was counted'

# Failures after the publish gate do not belong to the observation.
GEN_BADGES=':' seed post-gate
for attempt in 1 2 3; do
  publish 1 post-gate-fails
  grep -q 'injected post-gate failure' "$dir/publish.log" \
    || { cat "$dir/publish.log" >&2; fail 'post-gate failure not reached'; }
done
uncounted 'post-gate failure was counted'

# A failure while still armed, with an artifact commit present, is not counted.
GEN_BADGES='echo committed > .handoff/artifact-commit; exit 1' seed armed-commit
publish 1
uncounted 'observation with an artifact commit was counted'

# One counted failure, then a normal publish retires the observation.
export GEN_FAILED="$fixture/flaky.failed"
GEN_BADGES='[[ -e "$GEN_FAILED" ]] || { : > "$GEN_FAILED"; exit 1; }' seed flaky
publish 1
[[ "$(<"$pending/.handoff/publish-failed-attempts")" == 1 ]] || fail 'first failure not counted'
publish 0 full
[[ ! -e "$pending" && ! -e "$dir/spool/finished" && -z "$(quarantined)" ]] \
  || { cat "$dir/publish.log" >&2; fail 'publish after one failure did not retire'; }

printf 'PASS: spool stuck quarantine\n'
