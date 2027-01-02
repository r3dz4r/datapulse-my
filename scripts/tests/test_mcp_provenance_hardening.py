#!/usr/bin/env python3
"""Hermetic regression tests for MCP identity and inventory checks."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import verify_mcp_deployment as verifier

ROOT = Path(__file__).resolve().parents[2]
SHA = "abcdef0" + "1" * 33
TOOLS = json.loads((ROOT / "mcp.json").read_text())["tools"]


@pytest.mark.parametrize(("name", "sha", "tools", "expected"), [
    ("DataPulse", SHA, TOOLS, 0),
    ("DataPulse Pro", SHA, TOOLS, 1),
    ("DataPulse", "abcdef0" + "2" * 33, TOOLS, 1),
    ("DataPulse", SHA, [], 1),
    ("DataPulse", SHA, TOOLS + [{"name": "pro_tool"}], 1),
    ("DataPulse", SHA, TOOLS[:-1], 1),
])
def test_identity_and_inventory(monkeypatch, name, sha, tools, expected):
    monkeypatch.setattr(verifier, "parse_args", lambda: SimpleNamespace(repo_path=ROOT, default_branch=None, endpoint="fixture"))
    monkeypatch.setattr(verifier, "newest_mcp_sha", lambda *_: SHA)
    def post(_endpoint, message, **_kwargs):
        if message["method"] == "initialize":
            return {"result": {"serverInfo": {"name": name, "source_commit_sha": sha}}}, None
        return {"result": {"tools": tools}}, None
    monkeypatch.setattr(verifier, "_post", post)
    assert verifier.main() == expected


def test_version_prefix_is_the_only_short_marker_accepted(monkeypatch, capsys):
    monkeypatch.setattr(verifier, "parse_args", lambda: SimpleNamespace(repo_path=ROOT, default_branch=None, endpoint="fixture"))
    monkeypatch.setattr(verifier, "newest_mcp_sha", lambda *_: SHA)
    def post(_endpoint, message, **_kwargs):
        if message["method"] == "initialize":
            return {"result": {"serverInfo": {"name": "DataPulse", "version": "v1+abcdef0"}}}, None
        return {"result": {"tools": TOOLS}}, None
    monkeypatch.setattr(verifier, "_post", post)
    assert verifier.main() == 0
    assert "seven-character version prefix" in capsys.readouterr().out


@pytest.mark.parametrize("helper_path", [
    "scripts/health_policy.py",
    "scripts/gen_sigstore_bundle.py",
])
def test_runtime_paths_drive_pipeline_stamp_after_helper_commit(
    tmp_path: Path, helper_path: str,
) -> None:
    import subprocess

    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    for path in ("mcp/server.py", helper_path):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("initial\n", encoding="utf-8")
    git("add", "mcp/server.py", helper_path)
    git("commit", "-qm", "initial")
    initial = git("rev-parse", "HEAD")
    assert verifier.newest_mcp_sha(tmp_path) == initial

    (tmp_path / helper_path).write_text("updated\n", encoding="utf-8")
    git("commit", "-qm", "helper", "--", helper_path)
    expected = git("rev-parse", "HEAD")
    assert git("diff", "--name-only", initial, expected) == helper_path
    assert verifier.newest_mcp_sha(tmp_path) == expected

    run_dir = tmp_path / "run"
    (run_dir / "mcp").mkdir(parents=True)
    (run_dir / "mcp/server.py").write_bytes((tmp_path / "mcp/server.py").read_bytes())
    shell = r'''source "$1"
repo="$2"
run_dir="$3"
MCP_SYNC_SCRIPT=capture_sync
capture_sync() { printf '%s\n' "$@" > "$run_dir/args"; }
read_mcp_sync_state() { printf 'none 0 0\n'; }
write_mcp_sync_state() { :; }
STAGE_GAP_TIMING() { :; }
telemetry() { :; }
log() { :; }
run_mcp_sync
'''
    # Keep the canonical module importable while git queries the fixture repo.
    (tmp_path / "scripts/verify_mcp_deployment.py").write_bytes((ROOT / "scripts/verify_mcp_deployment.py").read_bytes())
    subprocess.run(
        ["bash", "-c", shell, "bash", str(ROOT / "scripts/datapulse-pipeline.sh"),
         str(tmp_path), str(run_dir)],
        cwd=tmp_path, check=True, capture_output=True, text=True,
    )
    args = (run_dir / "args").read_text(encoding="utf-8").splitlines()
    assert args[args.index("--source-sha") + 1] == expected


def test_publication_runtime_identity_and_recovery_workflow():
    import yaml
    publication = yaml.safe_load((ROOT / ".github/workflows/publish-publication.yml").read_text())
    steps = publication["jobs"]["build"]["steps"]
    generation = next(step["run"] for step in steps if step.get("name", "").startswith("Run release-build"))
    assert 'DEPLOYED_MCP_PATHS' in generation
    assert 'git log -1 --format=%H "$PROMOTION_SOURCE_SHA"' in generation
    assert 'DATAPULSE_SOURCE_COMMIT_SHA="$PROMOTION_SOURCE_SHA"' not in generation
    workflow = yaml.safe_load((ROOT / ".github/workflows/provenance-drift.yml").read_text())
    recovery = next(step for step in workflow["jobs"]["provenance"]["steps"] if step.get("name") == "Record provenance recovery")
    assert "exit_code == '0'" in recovery["if"]
    script = recovery["with"]["script"]
    assert "issues.createComment" in script and "state: 'closed'" in script
    assert "issue_number: existing.number, body" in script
    assert "issue_number: existing.number, state: 'closed'" in script


def test_discovery_generators_use_runtime_identity_during_publication(monkeypatch, tmp_path):
    import subprocess
    from scripts import gen_ai_catalog, gen_mcp_reference

    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    (tmp_path / "mcp").mkdir()
    (tmp_path / "mcp/server.py").write_text("runtime\n")
    git("add", ".")
    git("commit", "-qm", "runtime")
    (tmp_path / "publication").write_text("publication\n")
    git("add", ".")
    git("commit", "-qm", "publication")
    publication_sha = git("rev-parse", "HEAD")
    runtime_sha = git("log", "-1", "--format=%H", publication_sha, "--", *verifier.DEPLOYED_MCP_PATHS)
    runtime_date = verifier.source_commit_date(tmp_path, runtime_sha)
    assert runtime_sha != publication_sha
    monkeypatch.setenv("DATAPULSE_ISOLATED_REPRODUCIBILITY_BUILD", "1")
    monkeypatch.setenv("DATAPULSE_SOURCE_COMMIT_SHA", publication_sha)
    monkeypatch.setenv("DATAPULSE_SOURCE_COMMIT_DATE", "2000-01-01")
    assert verifier.resolve_source_identity(tmp_path) == (runtime_sha, runtime_date)
    isolated_build = tmp_path / "isolated-build"
    isolated_build.mkdir()
    monkeypatch.setenv("GIT_DIR", str(tmp_path / ".git"))
    assert verifier.resolve_source_identity(isolated_build) == (runtime_sha, runtime_date)
    monkeypatch.delenv("GIT_DIR")
    monkeypatch.delenv("DATAPULSE_ISOLATED_REPRODUCIBILITY_BUILD")
    monkeypatch.setenv("DATAPULSE_SOURCE_COMMIT_SHA", runtime_sha)
    monkeypatch.setenv("DATAPULSE_SOURCE_COMMIT_DATE", runtime_date)
    assert gen_mcp_reference._source_identity(ROOT, None, None) == (runtime_sha, runtime_date)
    _, cards = gen_ai_catalog.build_outputs(ROOT)
    assert {json.loads(card)["source"]["commit_sha"] for card in cards.values()} == {runtime_sha}
