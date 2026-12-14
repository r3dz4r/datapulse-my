#!/usr/bin/env bash
# Refresh the executed pipeline entrypoint from the checkout, without root.
#
# Why a copy exists at all: scripts/AGENTS.md line 79 forbids the service from
# executing the script out of the checkout, because each cycle checks out
# artifact commits in that same tree and a script mutating mid-read corrupts
# execution. The copy is deliberate; what was missing was anything refreshing it,
# so a merged pipeline fix stayed inert until an operator installed it by hand.
#
# Why this runs as the observer and never as root: the source tree is owned by
# the observer, so a root process reading code from it would let that account
# substitute root-executed code. Here the account that writes the bytes is the
# account that executes them, which is already true of every script the pipeline
# runs. No privilege boundary is crossed, and none is created.
set -Eeuo pipefail

repo="${DATAPULSE_REPO:-/srv/datapulse-my}"
source_file="$repo/scripts/datapulse-pipeline.sh"
destination_dir="/var/lib/datapulse-observer/bin"
destination="$destination_dir/datapulse-pipeline.sh"

fail() {
  printf 'pipeline-entrypoint-sync: %s\n' "$1" >&2
  exit "$2"
}

[[ -d "$repo" ]] || fail "checkout missing: $repo" 3
[[ -f "$source_file" ]] || fail "source missing: $source_file" 3
[[ -x "$source_file" ]] || fail "source is not executable: $source_file" 3

if [[ ! -d "$destination_dir" ]]; then
  fail "destination directory missing: $destination_dir (operator creates it once, observer-owned)" 4
fi
[[ -w "$destination_dir" ]] || fail "destination directory not writable by $(id -un): $destination_dir" 4

# A dirty tree means the bytes on disk are not the bytes that merged.
if [[ -n "$(git -C "$repo" status --porcelain -- scripts/datapulse-pipeline.sh 2>/dev/null)" ]]; then
  fail "source has uncommitted changes: $source_file" 5
fi

source_digest="$(sha256sum -- "$source_file")"
source_digest="${source_digest%% *}"

if [[ -f "$destination" ]]; then
  destination_digest="$(sha256sum -- "$destination")"
  destination_digest="${destination_digest%% *}"
  if [[ "$source_digest" == "$destination_digest" ]]; then
    exit 0
  fi
else
  destination_digest="absent"
fi

# Atomic replace: a running cycle keeps its old inode and is never corrupted
# mid-read, and the next cycle starts on the new bytes.
temp_file="$(mktemp -- "$destination_dir/.datapulse-pipeline.sh.XXXXXX")"
trap 'rm -f -- "$temp_file"' EXIT
cp -- "$source_file" "$temp_file"
chmod 0755 -- "$temp_file"
mv -fT -- "$temp_file" "$destination"
trap - EXIT

printf 'pipeline-entrypoint-sync: refreshed %s (%s -> %s)\n' \
  "$destination" "$destination_digest" "$source_digest"
