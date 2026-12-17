#!/usr/bin/env python3
"""Exercise producer recovery against real Git ancestry and a real spool."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "scripts/datapulse-pipeline.sh"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          text=True, capture_output=True).stdout.strip()


def run_pending_artifact_recovery(
    tmp_path: Path, reachability: str, retention: bool = False, deletion_failure: bool = False
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    repo.chmod(0o700)
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Test")
    (repo / "scripts").mkdir()
    (repo / "scripts").chmod(0o700)
    (repo / "health").mkdir()
    (repo / "health").chmod(0o700)
    (repo / "health/latest.json").write_text('{"checked_at":"old"}\n')
    shutil.copy(ROOT / "scripts/check_heartbeat.py", repo / "scripts/check_heartbeat.py")
    (repo / "scripts/check.sh").write_text('#!/bin/bash\nprintf \'{"checked_at":"new"}\\n\'\n')
    for name in ("gen_dynamic_manifest_urls", "gen_quality_profile", "validate_at_runtime",
                 "gen_health_history", "gen_trends", "gen_drift", "gen_reconciliation"):
        (repo / f"scripts/{name}.py").write_text("pass\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    git(repo, "commit", "--allow-empty", "-m", "observation")
    commit = git(repo, "rev-parse", "HEAD")
    if reachability != "head":
        git(repo, "reset", "--hard", base)
    if reachability == "main":
        git(repo, "update-ref", "refs/remotes/origin/main", commit)
    if reachability == "missing":
        commit = "a" * 40
    spool = tmp_path / "spool"
    pending = spool / "pending"
    handoff = pending / ".handoff"
    for directory in (spool, pending, handoff):
        directory.mkdir()
        directory.chmod(0o700)
    (handoff / "artifact-commit").write_text(commit + "\n")
    (pending / "payload").write_bytes(b"preserve exactly\x00\n")
    (spool / "owner.json").write_text(json.dumps({"uid": os.getuid(), "repo": str(repo.resolve()), "cycle": "old"}))
    if retention:
        old = [spool / f"pending.orphaned-2020010{day}T000000Z" for day in range(1, 4)]
        for directory in old:
            directory.mkdir()
        if deletion_failure:
            (old[0] / "locked").write_text("keep")
            old[0].chmod(0o500)
        stale = spool / "pending.stale-operator"
        stale.mkdir()
        unrelated = spool / "unrelated"
        unrelated.write_text("keep")
        invalid = spool / "pending.orphaned-20190101T000000Z"
        invalid.write_text("keep")
        sentinel = tmp_path / "sentinel"
        sentinel.mkdir()
        (sentinel / "keep").write_text("safe")
        link = spool / "pending.orphaned-20180101T000000Z"
        link.symlink_to(sentinel, target_is_directory=True)
    telemetry = tmp_path / "stages.jsonl"
    # Keep the producer and spool implementation real; isolate network and
    # fixture-irrelevant artifact seeding from this ancestry regression.
    shell = '''source "$1"
preflight() { fetched_origin="$(git_repo rev-parse HEAD)"; }
seed_buffered_artifacts() { :; }
seed_committed_okf_bundle() { :; }
run_pipeline
'''
    result = subprocess.run(["bash", "-c", shell, "bash", str(PIPELINE)], text=True,
                            capture_output=True, env={**os.environ, "DATAPULSE_REPO": str(repo),
                            "DATAPULSE_HEALTH_SPOOL": str(spool),
                            "DATAPULSE_TELEMETRY_FILE": str(telemetry)})
    assert result.returncode == 0, result.stdout + result.stderr
    if retention:
        assert stale.is_dir() and unrelated.read_text() == "keep"
        assert invalid.read_text() == "keep" and link.is_symlink()
        assert (sentinel / "keep").read_text() == "safe"
        if reachability in ("head", "main"):
            assert all(path.is_dir() for path in old)
            assert "pruned orphaned observation path=" not in result.stdout + result.stderr
        else:
            if deletion_failure:
                assert (old[0] / "locked").read_text() == "keep"
                assert f"failed to prune orphaned observation path={old[0]}" in result.stderr
                old[0].chmod(0o700)
            else:
                assert not old[0].exists()
            assert not old[1].exists() and old[2].is_dir()
            for path in (old[1:2] if deletion_failure else old[:2]):
                assert f"pruned orphaned observation path={path}" in result.stdout + result.stderr
            assert str(invalid) in result.stdout + result.stderr
            assert str(link) in result.stdout + result.stderr
    quarantines = [path for path in spool.glob("pending.orphaned-*")
                   if not retention or path not in (*old, invalid, link)]
    if reachability in ("head", "main"):
        assert not quarantines
        assert "producer spool occupied" in result.stdout
        assert (pending / "payload").read_bytes() == b"preserve exactly\x00\n"
        return
    assert len(quarantines) == 1
    quarantine = quarantines[0]
    assert (quarantine / "payload").read_bytes() == b"preserve exactly\x00\n"
    assert (quarantine / ".handoff/artifact-commit").read_text() == commit + "\n"
    lines = [line for line in result.stdout.splitlines() if "quarantined" in line]
    assert len(lines) == 1 and commit in lines[0] and str(quarantine) in lines[0]
    assert "producer handed off" in result.stdout
    assert json.loads((pending / "health/latest.json").read_text())["checked_at"] == "new"
    rows = [json.loads(line) for line in telemetry.read_text().splitlines()]
    assert any(row["stage"] == "publish.gate" and row["extra"]["reason"] == "orphaned_pending_observation" for row in rows)


@pytest.mark.parametrize("reachability", ["orphan", "missing", "head", "main"])
def test_pending_artifact_recovery(tmp_path: Path, reachability: str) -> None:
    run_pending_artifact_recovery(tmp_path, reachability)


@pytest.mark.parametrize("reachability", ["orphan", "head", "main"])
def test_orphan_retention(tmp_path: Path, reachability: str) -> None:
    run_pending_artifact_recovery(tmp_path, reachability, retention=True)


def test_prune_failure_does_not_block_handoff(tmp_path: Path) -> None:
    if os.getuid() == 0:
        pytest.skip("root bypasses directory permissions")
    run_pending_artifact_recovery(tmp_path, "orphan", retention=True, deletion_failure=True)
