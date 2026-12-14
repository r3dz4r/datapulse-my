#!/usr/bin/env python3
"""The mcp-sync installer breaker defers and retries; it never latches.

Each case drives the real run_mcp_sync, read_mcp_sync_state and
write_mcp_sync_state from the pipeline against a temporary state directory and
a stub installer that records its invocations. Nothing touches the live state
file or the real installer.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import time
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "datapulse-pipeline.sh"
SOURCE = "# frozen source\n"
SOURCE_SHA = hashlib.sha256(SOURCE.encode()).hexdigest()
THRESHOLD = 3

DRIVER = r'''
source "$1"
run_dir="$2"
MCP_SYNC_SCRIPT="$run_dir/fake_installer"
DATAPULSE_MCP_SYNC_STATE="$run_dir/state/.mcp-sync-state"
fake_installer() { :; }
git_repo() { printf '%s 2026-12-11\n' 0123456789012345678901234567890123456789; }
STAGE_GAP_TIMING() { :; }
telemetry() { printf 'telemetry %s\n' "$*" >> "$run_dir/telemetry.log"; }
log() { printf '%s\n' "$*" >> "$run_dir/pipeline.log"; }
set +e
run_mcp_sync
echo "$?" > "$run_dir/rc"
'''


class Result:
    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.rc = int((run_dir / "rc").read_text())
        self.calls = (
            (run_dir / "installer.calls").read_text().splitlines()
            if (run_dir / "installer.calls").exists()
            else []
        )
        self.log = (run_dir / "pipeline.log").read_text() if (run_dir / "pipeline.log").exists() else ""
        self.telemetry = (
            (run_dir / "telemetry.log").read_text() if (run_dir / "telemetry.log").exists() else ""
        )

    @property
    def state(self) -> dict[str, str]:
        path = self.run_dir / "state" / ".mcp-sync-state"
        out: dict[str, str] = {}
        for line in path.read_text().splitlines():
            key, _, value = line.partition("=")
            out[key] = value
        return out


@pytest.fixture
def run_dir(tmp_path: Path) -> Path:
    (tmp_path / "mcp").mkdir()
    (tmp_path / "mcp" / "server.py").write_text(SOURCE)
    (tmp_path / "state").mkdir()
    return tmp_path


def _installer(run_dir: Path, exit_code: int) -> None:
    installer = run_dir / "fake_installer"
    installer.write_text(
        f'#!/usr/bin/env bash\necho invoked >> "{run_dir}/installer.calls"\n'
        f'[ "{exit_code}" = 0 ] && echo "deployed ok" > "{run_dir}/.mcp-sync-result"\n'
        f"exit {exit_code}\n"
    )
    installer.chmod(0o755)


def _state(run_dir: Path, text: str) -> None:
    (run_dir / "state" / ".mcp-sync-state").write_text(text)


def _run(run_dir: Path, **env_extra: str) -> Result:
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("DATAPULSE_MCP_SYNC"):
            del env[key]
    env["DATAPULSE_MCP_SYNC_MAX_FAILURES"] = str(THRESHOLD)
    env.update(env_extra)
    subprocess.run(["bash", "-c", DRIVER, "bash", str(SCRIPT), str(run_dir)], check=True, env=env)
    return Result(run_dir)


def _open_state(run_dir: Path, failures: int, cooldown_until: int) -> None:
    _state(
        run_dir,
        f"source_sha256={SOURCE_SHA}\nconsecutive_failures={failures}\ncooldown_until={cooldown_until}\n",
    )


def test_fresh_state_retries_immediately(run_dir: Path) -> None:
    _installer(run_dir, 0)
    result = _run(run_dir)
    assert result.calls == ["invoked"]
    assert result.rc == 0
    assert result.state["consecutive_failures"] == "0"


def test_deferred_state_skips_installer_and_does_not_fail(run_dir: Path) -> None:
    _installer(run_dir, 1)
    _open_state(run_dir, THRESHOLD, int(time.time()) + 1000)
    result = _run(run_dir)
    assert result.calls == [], "installer must not run while the cooldown holds"
    assert result.rc == 0, "a deferral must not fail the health cycle"
    assert "telemetry mcp-sync 0 skipped" in result.telemetry
    assert "circuit deferred" in result.log
    remaining = int(result.log.split("remaining_seconds=")[1].split(")")[0])
    assert 900 < remaining <= 1000
    # a deferral leaves the state untouched
    assert result.state["consecutive_failures"] == str(THRESHOLD)


def test_expired_cooldown_retries_with_sha_unchanged(run_dir: Path) -> None:
    _installer(run_dir, 0)
    _open_state(run_dir, THRESHOLD, int(time.time()) - 5)
    result = _run(run_dir)
    assert result.calls == ["invoked"]
    assert result.rc == 0
    assert "cooldown expired; retrying" in result.log


def test_success_clears_cooldown_and_count(run_dir: Path) -> None:
    _installer(run_dir, 0)
    _open_state(run_dir, THRESHOLD + 2, int(time.time()) - 5)
    result = _run(run_dir)
    assert result.state == {
        "source_sha256": SOURCE_SHA,
        "consecutive_failures": "0",
        "cooldown_until": "0",
    }
    assert "circuit healed" in result.log


def test_failure_opens_then_extends_the_wait(run_dir: Path) -> None:
    _installer(run_dir, 7)
    base, cap = 100, 100000
    env = {
        "DATAPULSE_MCP_SYNC_COOLDOWN_BASE_SECONDS": str(base),
        "DATAPULSE_MCP_SYNC_COOLDOWN_CAP_SECONDS": str(cap),
    }
    # below the threshold: fails the cycle as before, no cooldown is recorded
    _state(run_dir, f"source_sha256={SOURCE_SHA}\nconsecutive_failures=1\n")
    result = _run(run_dir, **env)
    assert result.rc == 7
    assert result.state["consecutive_failures"] == "2"
    assert result.state["cooldown_until"] == "0"

    # crossing the threshold opens the breaker
    before = int(time.time())
    result = _run(run_dir, **env)
    assert result.state["consecutive_failures"] == str(THRESHOLD)
    first = int(result.state["cooldown_until"])
    assert before + base <= first <= int(time.time()) + base
    assert "circuit opened" in result.log

    # a failed retry extends it: the wait doubles
    _open_state(run_dir, THRESHOLD, int(time.time()) - 1)
    before = int(time.time())
    result = _run(run_dir, **env)
    assert result.state["consecutive_failures"] == str(THRESHOLD + 1)
    second = int(result.state["cooldown_until"])
    assert before + 2 * base <= second <= int(time.time()) + 2 * base
    assert "cooldown extended" in result.log


def test_wait_is_capped(run_dir: Path) -> None:
    _installer(run_dir, 7)
    _open_state(run_dir, 500, int(time.time()) - 1)
    before = int(time.time())
    result = _run(
        run_dir,
        DATAPULSE_MCP_SYNC_COOLDOWN_BASE_SECONDS="100",
        DATAPULSE_MCP_SYNC_COOLDOWN_CAP_SECONDS="250",
    )
    until = int(result.state["cooldown_until"])
    assert before + 250 <= until <= int(time.time()) + 250


def test_legacy_two_field_state_is_treated_as_expired(run_dir: Path) -> None:
    _installer(run_dir, 0)
    _state(
        run_dir,
        f"source_sha256={SOURCE_SHA}\nconsecutive_failures={THRESHOLD + 4}\n",
    )
    result = _run(run_dir)
    assert result.calls == ["invoked"], "legacy open state must retry once, not latch"
    assert result.rc == 0
    assert result.state["consecutive_failures"] == "0"


def test_new_state_file_keeps_the_two_legacy_fields_first(run_dir: Path) -> None:
    _installer(run_dir, 7)
    _state(run_dir, f"source_sha256={SOURCE_SHA}\nconsecutive_failures=2\n")
    _run(run_dir)
    lines = (run_dir / "state" / ".mcp-sync-state").read_text().splitlines()
    assert lines[0] == f"source_sha256={SOURCE_SHA}"
    assert lines[1] == f"consecutive_failures={THRESHOLD}"
    assert lines[2].startswith("cooldown_until=")
