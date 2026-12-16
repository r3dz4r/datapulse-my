#!/usr/bin/env python3
"""Exercise pending-base squash recovery through the pipeline entrypoint."""
from __future__ import annotations

import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

PIPELINE = Path(__file__).resolve().parents[1] / "datapulse-pipeline.sh"
PENDING_BASE = "refs/datapulse/pending-base"
HEALTH_SUBJECT = "chore(health): update due dataset health"


def git(repo: Path, env: dict[str, str], *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True,
    ).stdout.strip()


def commit(repo: Path, env: dict[str, str], path: str, content: str, subject: str) -> str:
    file = repo / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")
    git(repo, env, "add", "--", path)
    git(repo, env, "commit", "-qm", subject)
    return git(repo, env, "rev-parse", "HEAD")


@pytest.fixture
def checkout() -> Iterator[tuple[Path, Path, dict[str, str]]]:
    with TemporaryDirectory(prefix="datapulse-squash-") as directory:
        root = Path(directory)
        origin = root / "origin"
        repo = root / "checkout"
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_AUTHOR_NAME": "Pipeline test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Pipeline test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "DATAPULSE_REPO": str(repo),
            "DATAPULSE_HEALTH_LOCK": str(root / "health.lock"),
            "DATAPULSE_FETCH_ATTEMPTS": "1",
        }
        git(root, env, "init", "-q", "--template=", "-b", "main", str(origin))
        commit(origin, env, "health/latest.json", "base\n", "Initial commit")
        git(root, env, "clone", "-q", "--template=", str(origin), str(repo))
        yield repo, origin, env


def preflight(repo: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(PIPELINE), "--preflight"], cwd=repo, env=env,
        capture_output=True, text=True, timeout=30,
    )


@pytest.mark.parametrize("commit_above_pending", [False, True], ids=["at-base", "above-base"])
def test_recovers_squashed_pending_base(
    checkout: tuple[Path, Path, dict[str, str]], commit_above_pending: bool,
) -> None:
    repo, origin, env = checkout
    pending = commit(repo, env, "health/latest.json", "local\n", HEALTH_SUBJECT)
    git(repo, env, "update-ref", PENDING_BASE, pending)
    if commit_above_pending:
        path = "docs/generated.html"
        commit(repo, env, path, "generated\n", HEALTH_SUBJECT)
        # This overlaps the reset and lives outside the artifact-clean guard.
        (repo / path).write_text("regenerated\n", encoding="utf-8")

    upstream = commit(origin, env, "health/latest.json", "promoted\n", "Promote health")
    result = preflight(repo, env)
    output = result.stdout + result.stderr

    assert result.returncode == 0, output
    assert f"pending base {pending} was squashed away by origin/main {upstream}" in output
    assert git(repo, env, "rev-parse", "HEAD") == git(repo, env, "rev-parse", "origin/main") == upstream
    assert git(repo, env, "for-each-ref", PENDING_BASE) == ""
    assert (repo / "health/latest.json").read_text(encoding="utf-8") == "promoted\n"
    assert git(repo, env, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    ("path", "subject", "refusal", "commit_above_refused"),
    [
        ("health/local.json", "Operator health edit", "local-only commit is not pipeline-managed:", False),
        ("scripts/local.py", HEALTH_SUBJECT, "changed disallowed path: scripts/local.py", True),
    ],
    ids=["subject-at-base", "path-below-base"],
)
def test_refuses_to_discard_unmanaged_commit(
    checkout: tuple[Path, Path, dict[str, str]], path: str, subject: str, refusal: str,
    commit_above_refused: bool,
) -> None:
    repo, origin, env = checkout
    refused = commit(repo, env, path, "operator work\n", subject)
    pending = refused
    if commit_above_refused:
        pending = commit(repo, env, "health/pending.json", "pending\n", HEALTH_SUBJECT)
    git(repo, env, "update-ref", PENDING_BASE, pending)
    upstream = commit(origin, env, "health/latest.json", "promoted\n", "Promote health")

    result = preflight(repo, env)
    output = result.stdout + result.stderr

    assert result.returncode != 0, output
    assert f"pending base {pending} was squashed away by origin/main {upstream}" in output
    assert any(
        refused in line and refusal in line
        for line in output.splitlines() if "control-plane degraded:" in line
    ), output
    assert git(repo, env, "rev-parse", "HEAD") == git(repo, env, "rev-parse", PENDING_BASE) == pending
    assert (repo / path).read_text(encoding="utf-8") == "operator work\n"
    assert (repo / "health/latest.json").read_text(encoding="utf-8") == "base\n"


def test_recovers_pending_base_still_reachable_from_an_origin_branch(
    checkout: tuple[Path, Path, dict[str, str]],
) -> None:
    repo, origin, env = checkout
    path = "scripts/published.py"
    pending = commit(repo, env, path, "published work\n", "Change published on another branch")
    git(origin, env, "fetch", "-q", str(repo), "HEAD:refs/heads/published")
    git(repo, env, "fetch", "-q", "origin", "published")
    git(repo, env, "update-ref", PENDING_BASE, pending)
    upstream = commit(origin, env, "health/latest.json", "promoted\n", "Promote health")

    result = preflight(repo, env)
    output = result.stdout + result.stderr

    assert result.returncode == 0, output
    assert f"pending base {pending} was squashed away by origin/main {upstream}" in output
    assert git(repo, env, "rev-parse", "HEAD") == upstream
    assert git(repo, env, "for-each-ref", PENDING_BASE) == ""
    assert git(repo, env, "rev-parse", "origin/published") == pending
    assert not (repo / path).exists()


def test_refuses_disallowed_path_added_by_local_merge(
    checkout: tuple[Path, Path, dict[str, str]],
) -> None:
    repo, origin, env = checkout
    git(repo, env, "switch", "-qc", "side")
    commit(repo, env, "health/side.json", "side\n", HEALTH_SUBJECT)
    git(repo, env, "switch", "-q", "main")
    git(repo, env, "merge", "-q", "--no-ff", "--no-commit", "side")
    path = "scripts/local.py"
    pending = commit(repo, env, path, "operator work\n", HEALTH_SUBJECT)
    git(repo, env, "update-ref", PENDING_BASE, pending)
    commit(origin, env, "health/latest.json", "promoted\n", "Promote health")

    result = preflight(repo, env)
    output = result.stdout + result.stderr

    assert result.returncode != 0, output
    assert f"control-plane degraded: pipeline commit {pending} changed disallowed path: {path}" in output
    assert git(repo, env, "rev-parse", "HEAD") == git(repo, env, "rev-parse", PENDING_BASE) == pending
    assert (repo / path).read_text(encoding="utf-8") == "operator work\n"
