#!/usr/bin/env python3
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "datapulse-pipeline.sh"


@pytest.mark.parametrize("override", [None, "/tmp/custom MCP/server.py"])
def test_mcp_sync_passes_deployed_path_and_result_file_without_restart_flag(
    tmp_path: Path, override: str | None
) -> None:
    # The installer takes its restart mode only from DATAPULSE_MCP_RESTART_MODE,
    # which the units export. It rejects --restart-mode as an unknown argument.
    (tmp_path / "mcp").mkdir()
    (tmp_path / "mcp" / "server.py").write_text("# frozen source\n")
    env = os.environ.copy()
    env.pop("DATAPULSE_MCP_DEPLOYED_PATH", None)
    if override is not None:
        env["DATAPULSE_MCP_DEPLOYED_PATH"] = override
    command = r'''
source "$1"
run_dir="$2"
MCP_SYNC_SCRIPT=capture_sync
capture_sync() { printf '%s\n' "$@" > "$run_dir/args"; }
read_mcp_sync_state() { printf 'none 0\n'; }
write_mcp_sync_state() { :; }
git_repo() { printf '%s 2026-12-11\n' 0123456789012345678901234567890123456789; }
STAGE_GAP_TIMING() { :; }
telemetry() { :; }
log() { :; }
run_mcp_sync
'''
    subprocess.run(["bash", "-c", command, "bash", str(SCRIPT), str(tmp_path)],
                   check=True, env=env)
    args = (tmp_path / "args").read_text().splitlines()
    assert "--restart-mode" not in args
    assert "delegated" not in args
    assert args == [
        "--source", str(tmp_path / "mcp" / "server.py"),
        "--result-file", str(tmp_path / ".mcp-sync-result"),
        "--deployed-path", override or "/srv/datapulse-mcp/server.py",
        "--source-sha", "0123456789012345678901234567890123456789",
        "--source-date", "2026-12-11",
    ]
