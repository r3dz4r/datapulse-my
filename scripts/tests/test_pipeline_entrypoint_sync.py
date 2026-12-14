"""The executed pipeline entrypoint is an observer-owned copy that refreshes itself.

scripts/AGENTS.md line 79 forbids executing the pipeline out of the checkout, because
each cycle checks out artifact commits in that same tree and a script mutating
mid-read corrupts execution. The copy is therefore deliberate; these tests pin the
mechanism that keeps it current without root.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SYNC = ROOT / "scripts" / "sync_pipeline_entrypoint.sh"
HEALTH = ROOT / "deploy" / "systemd" / "datapulse-health.service"
PUBLISH = ROOT / "deploy" / "systemd" / "datapulse-health-publish.service"

DESTINATION_DIR = "/var/lib/datapulse-observer/bin"
DESTINATION = f"{DESTINATION_DIR}/datapulse-pipeline.sh"


def _read(path: Path) -> str:
    assert path.is_file(), f"missing: {path}"
    return path.read_text(encoding="utf-8")


def test_sync_script_is_executable_and_never_escalates() -> None:
    text = _read(SYNC)
    mode = SYNC.stat().st_mode
    assert mode & stat.S_IXUSR, "sync script must be executable"
    # No privilege escalation anywhere in the refresh path. The script's comments
    # explain why root is NOT used, so assert the mechanisms are absent rather than
    # the word: no sudo, no EUID check, no setuid.
    assert "sudo" not in text
    assert "EUID" not in text
    assert "setuid" not in text
    assert "doas " not in text


def test_sync_script_writes_only_the_observer_owned_copy() -> None:
    text = _read(SYNC)
    assert f'destination_dir="{DESTINATION_DIR}"' in text
    assert 'destination="$destination_dir/datapulse-pipeline.sh"' in text
    assert "/usr/local/sbin" not in text
    # The source is read, never executed from the checkout.
    assert 'source_file="$repo/scripts/datapulse-pipeline.sh"' in text


def test_sync_script_replaces_atomically() -> None:
    text = _read(SYNC)
    assert "mktemp" in text
    assert "mv -fT" in text, "the replace must be a rename, not an in-place copy"
    # A plain copy onto the live path would corrupt a running cycle mid-read.
    assert 'cp -- "$source_file" "$destination"' not in text
    assert "chmod 0755" in text


def test_sync_script_fails_closed_with_named_reasons() -> None:
    text = _read(SYNC)
    assert 'fail "checkout missing' in text
    assert 'fail "source missing' in text
    assert "not executable" in text
    assert 'fail "destination directory missing' in text
    assert "not writable" in text
    assert "uncommitted changes" in text
    # Digest equality is the no-op path, so a quiet cycle costs one comparison.
    assert 'if [[ "$source_digest" == "$destination_digest" ]]; then' in text


def test_units_execute_the_observer_owned_copy_after_refreshing_it() -> None:
    for unit in (HEALTH, PUBLISH):
        text = _read(unit)
        assert f"ExecStartPre=/srv/datapulse-my/scripts/sync_pipeline_entrypoint.sh" in text, unit.name
        assert f"ExecStart={DESTINATION} " in text, unit.name
        assert "ExecStart=/usr/local/sbin/datapulse-pipeline.sh" not in text, unit.name
        assert "User=datapulse-observer" in text, unit.name
        assert "WorkingDirectory=/srv/datapulse-my" in text, unit.name
        assert "StandardOutput=append:/var/lib/datapulse-observer/health.err" in text, unit.name
        assert "StandardError=append:/var/lib/datapulse-observer/health.err" in text, unit.name


def test_health_unit_keeps_its_ordering_and_publish_handoff() -> None:
    text = _read(HEALTH)
    assert "OnSuccess=datapulse-health-publish.service" in text
    assert "Type=oneshot" in text
    assert "SupplementaryGroups=datapulse-signer" in text
    # The PATH line is field fidelity, not an executed path: it keeps /usr/local/sbin.
    assert "Environment=PATH=" in text and "/usr/local/sbin" in text
    assert "Environment=CAMOFOX_BASE_URL=" in text
