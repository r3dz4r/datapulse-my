"""Contract between the pipeline's mcp-sync argument vector and the installer it calls.

The vector is captured from the real run_mcp_sync in scripts/datapulse-pipeline.sh,
then handed unchanged to the real scripts/sync_mcp_deployment.sh with --dry-run.
Everything the installer touches lives under tmp_path: the deployed path is
redirected there through DATAPULSE_MCP_DEPLOYED_PATH, which the pipeline honours.
No /srv path, systemd unit or live endpoint is used.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "scripts" / "datapulse-pipeline.sh"
INSTALLER = ROOT / "scripts" / "sync_mcp_deployment.sh"
SHA = "0123456789012345678901234567890123456789"
DATE = "2026-12-11"

# Sources the pipeline and stubs everything except the vector construction.
# The installer is replaced by a recorder that writes the argv, NUL-separated.
CAPTURE = r'''
source "$1"
run_dir="$2"
MCP_SYNC_SCRIPT=capture_sync
capture_sync() { printf '%s\0' "$@" > "$run_dir/args"; }
read_mcp_sync_state() { printf 'none 0\n'; }
write_mcp_sync_state() { :; }
git_repo() { [[ "${SOURCE_HISTORY:-yes}" == yes ]] && printf '%s %s\n' "$SHA" "$DATE"; :; }
STAGE_GAP_TIMING() { :; }
telemetry() { :; }
log() { :; }
run_mcp_sync
'''


SERVER_TEXT = '''FASTMCP_VERSION = "4.0.0b3"
SOURCE_COMMIT_SHA = os.getenv("DATAPULSE_MCP_SOURCE_SHA", "400a6b121d03a40fb1d83c0353ae328b3927ea39")
SOURCE_COMMIT_DATE = os.getenv("DATAPULSE_MCP_SOURCE_DATE", "2026-09-30")
'''


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    source = tmp_path / "mcp" / "server.py"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(SERVER_TEXT, encoding="utf-8")
    deployed = tmp_path / "deployed" / "server.py"
    deployed.parent.mkdir(parents=True, exist_ok=True)
    deployed.write_text(SERVER_TEXT, encoding="utf-8")
    return source, deployed


def _pipeline_vector(tmp_path: Path, with_history: bool) -> list[str]:
    """Return the argv the pipeline hands to the installer, read from run_mcp_sync."""
    _, deployed = _fixture(tmp_path)
    env = os.environ.copy()
    env["DATAPULSE_MCP_DEPLOYED_PATH"] = str(deployed)
    env["SHA"] = SHA
    env["DATE"] = DATE
    env["SOURCE_HISTORY"] = "yes" if with_history else "no"
    subprocess.run(
        ["bash", "-c", CAPTURE, "bash", str(PIPELINE), str(tmp_path)],
        check=True,
        env=env,
    )
    raw = (tmp_path / "args").read_bytes()
    return raw.decode("utf-8").split("\0")[:-1]


def _run_installer(tmp_path: Path, argv: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATAPULSE_MCP_RESTART_MODE"] = "delegated"
    env["DATAPULSE_MCP_SOURCE_DROP_IN"] = str(tmp_path / "unused-drop-in.conf")
    env["DATAPULSE_MCP_ENDPOINT"] = "http://127.0.0.1:9/mcp"
    return subprocess.run(
        [str(INSTALLER), *argv],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("with_history", [True, False], ids=["with-sha", "without-sha"])
def test_pipeline_vector_is_accepted_by_installer(tmp_path: Path, with_history: bool) -> None:
    source, deployed = _fixture(tmp_path)
    vector = _pipeline_vector(tmp_path, with_history)
    assert "--restart-mode" not in vector
    assert vector[: 6] == [
        "--source", str(source),
        "--result-file", str(tmp_path / ".mcp-sync-result"),
        "--deployed-path", str(deployed),
    ]
    if with_history:
        assert vector[6:] == ["--source-sha", SHA, "--source-date", DATE]
    else:
        assert vector[6:] == []

    before = (source.read_bytes(), deployed.read_bytes())
    result = _run_installer(tmp_path, [*vector, "--dry-run"])
    output = result.stdout + result.stderr

    assert "unknown argument" not in output
    if with_history:
        assert result.returncode == 0, output
        assert "dry-run" in output or "no change" in output
    else:
        # Outside a checkout with no advertised sha the installer must refuse
        # with its own typed error; that is the designed outcome, not an argv break.
        assert result.returncode != 0, output
        assert "no source sha available" in output
    assert (source.read_bytes(), deployed.read_bytes()) == before


def test_installer_rejects_a_deliberately_unknown_argument(tmp_path: Path) -> None:
    _fixture(tmp_path)
    vector = _pipeline_vector(tmp_path, with_history=True)
    result = _run_installer(tmp_path, [*vector, "--dry-run", "--datapulse-not-a-flag"])
    assert result.returncode != 0
    assert "unknown argument: --datapulse-not-a-flag" in result.stderr


def test_installer_rejects_the_restart_flag_that_caused_the_outage(tmp_path: Path) -> None:
    _fixture(tmp_path)
    vector = _pipeline_vector(tmp_path, with_history=True)
    result = _run_installer(
        tmp_path, [*vector, "--dry-run", "--restart-mode", "delegated"]
    )
    assert result.returncode != 0
    assert "unknown argument: --restart-mode" in result.stderr
