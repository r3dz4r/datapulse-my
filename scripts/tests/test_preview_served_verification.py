"""Contract for the pull-request preview served verification.

The preview lane used to verify its deployed preview with
``scripts/verify_external.py``, whose first check refuses any origin that is not
the production site. The step could therefore never pass. It now uses the
repository's own served-release verifier, ``scripts/verify_served_release.sh``,
with the preview URL and the assembled ``_site`` artifact.

These tests pin four properties:

* the workflow invokes the served-release verifier with the preview URL, the
  assembled site, the unsigned declaration, the full-release health mode and an
  explicit source commit, and never calls the production-only verifier;
* the unsigned run needs no ``--sigstore-publication`` while a signed run still
  requires it, because that directory stages a signature the unsigned preview
  does not carry;
* the verifier passes end to end against a local fixture site, so the happy
  path is real and not a skipped check;
* a deliberately mismatched built artifact fails the served comparison for the
  behavioural reason, which is the bounded negative control the workflow also
  runs against the deployed preview.

The fixture serves the verifier through a stub ``curl`` and a no-op ``sleep`` so
the test stays offline; no preview is uploaded and no production origin is
contacted.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
PREVIEW_WORKFLOW = ROOT / ".github/workflows/preview-verify.yml"
PRODUCTION_WORKFLOW = ROOT / ".github/workflows/deploy-cloudflare-pages.yml"
SERVED_VERIFIER = ROOT / "scripts/verify_served_release.sh"
PUBLIC_SURFACES = ROOT / "config/public-surfaces.json"

BASE_URL = "https://preview.example.test"
SOURCE_COMMIT = "a" * 40
HEALTH_CHECKED_AT = "2026-10-01T00:00:00Z"
STALE_SERVED_CHECKED_AT = "2025-01-01T00:00:00Z"
STALER_PROJECTION_CHECKED_AT = "2024-01-01T00:00:00Z"
KV_EXCLUSION_FLAG = "--kv-surfaces-published-elsewhere"
VERIFY_STEP = "Verify served preview"
NEGATIVE_CONTROL_STEP = (
    "Negative control: a mismatched built artifact must fail served verification"
)

CURL_STUB = '''#!__PYTHON__
"""Serve fixture files for the verifier and report curl-shaped metrics."""
from __future__ import annotations

import os
import sys
from pathlib import Path


VALUE_FLAGS = {
    "--output",
    "--dump-header",
    "--write-out",
    "--proto",
    "--retry",
    "--retry-delay",
    "--connect-timeout",
    "--max-time",
}


def main() -> int:
    output = None
    dump = None
    url = None
    args = sys.argv[1:]
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in VALUE_FLAGS:
            if arg == "--output":
                output = args[index + 1]
            elif arg == "--dump-header":
                dump = args[index + 1]
            index += 2
        elif arg.startswith("https://"):
            url = arg
            index += 1
        else:
            index += 1
    if url is None:
        raise SystemExit("curl stub requires an https URL")
    served = Path(os.environ["FIXTURE_SERVED_ROOT"])
    path = url.split("://", 1)[1]
    path = path[path.index("/"):] if "/" in path else "/"
    candidate = served / ("index.html" if path == "/" else path.lstrip("/"))
    if candidate.is_dir() and (candidate / "index.html").is_file():
        candidate = candidate / "index.html"
    if candidate.is_file():
        body = candidate.read_bytes()
        status = 200
    else:
        body = b""
        status = 404
    if dump is not None:
        header_path = Path(dump)
        header_path.parent.mkdir(parents=True, exist_ok=True)
        header_path.write_text(f"HTTP/2 {status}\\n", encoding="utf-8")
    if output is not None:
        body_path = Path(output)
        body_path.parent.mkdir(parents=True, exist_ok=True)
        body_path.write_bytes(body)
    sys.stdout.write(f"{status} 0.001 {len(body)}")
    return 0


raise SystemExit(main())
'''


def _preview_steps() -> list[dict]:
    workflow = yaml.safe_load(PREVIEW_WORKFLOW.read_text(encoding="utf-8"))
    return workflow["jobs"]["preview"]["steps"]


def _step(name: str) -> dict:
    return next(step for step in _preview_steps() if step.get("name") == name)


def test_preview_workflow_verifies_the_served_preview_with_the_release_verifier() -> None:
    run = _step(VERIFY_STEP)["run"]

    assert "bash scripts/verify_served_release.sh" in run
    assert '--base-url "$PREVIEW_URL"' in run
    assert "--site _site" in run
    assert "--sigstore-signed false" in run
    assert "--health-only false" in run
    assert '--source-commit "$GITHUB_SHA"' in run
    # The unsigned preview carries no signature to compare, so it must not claim
    # staged signing inputs.
    assert "--sigstore-publication" not in run
    assert "verify_external" not in run


def test_preview_workflow_never_calls_the_production_only_verifier() -> None:
    workflow = PREVIEW_WORKFLOW.read_text(encoding="utf-8")

    assert "verify_external.py" not in workflow
    assert "verify_served_release.sh" in workflow


def test_preview_workflow_negative_control_is_bounded_and_behavioural() -> None:
    run = _step(NEGATIVE_CONTROL_STEP)["run"]

    # It reuses the served verifier against the real preview URL with a tampered
    # copy of the built artifact, and demands the specific comparison failure.
    assert "bash scripts/verify_served_release.sh" in run
    assert '--base-url "$PREVIEW_URL"' in run
    assert "negative_site" in run
    assert "datapulse.json" in run
    assert "origin root register rows mismatch" in run
    assert "exit 1" in run


def test_preview_workflow_negative_control_runs_after_the_happy_path() -> None:
    names = [step.get("name") for step in _preview_steps()]

    assert names.index(VERIFY_STEP) < names.index(NEGATIVE_CONTROL_STEP)


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _proof(tool_count: int, dataset_count: int, source_commit: str) -> str:
    return "\n".join(
        (
            "<!-- generated: scripts/verify_release_reproducible.py; do not hand-edit -->",
            "# Release reproducibility verification",
            "",
            "- Status: `current generated release proof`",
            f"- Source SHA: `{source_commit}`",
            f"- MCP tool count: `{tool_count}`",
            "- Protocol result: `byte-identical isolated release-build runs`",
            f"- Health checked at: `{HEALTH_CHECKED_AT}`",
            f"- Dataset count: `{dataset_count}`",
            "",
        )
    )


def _stage_attestation_plane(built: Path, served: Path) -> None:
    day = "2026-10-01"
    canonical = f"attestations/{day}"
    revision = f"{canonical}/revisions/{'a' * 64}"
    latest = f"{revision}/chain_head.json"
    files = {
        "attestations/latest/index.json": {"schema": "datapulse/v1/attestation-index", "date": day, "chain_head_ref": latest, "attestations": {"alpha": f"{revision}/alpha.json"}},
        "attestations/latest/chain_head.json": {"schema": "datapulse/v1/daily-chain-head-envelope"},
        "attestations/latest/binding.json": {"schema": "datapulse/v1/attestation-binding-envelope"},
        "attestations/latest/scores.json": {"datasets": []},
        "attestations/chain-index.json": {"schema": "datapulse/v1/chain-index", "heads": {"0": f"{canonical}/chain_head.json", "1": latest}},
        ".well-known/datapulse-probe-keys.json": {"schema": "datapulse/v2/probe-key-registry"},
    }
    for set_dir in (canonical, revision):
        files[f"{set_dir}/chain_head.json"] = {"schema": "datapulse/v1/daily-chain-head-envelope"}
        files[f"{set_dir}/binding.json"] = {"schema": "datapulse/v1/attestation-binding-envelope"}
        files[f"{set_dir}/index.json"] = {"schema": "datapulse/v1/attestation-index", "date": day, "attestations": {"alpha": f"{set_dir}/alpha.json"}}
        files[f"{set_dir}/health.json"] = {"checked_at": HEALTH_CHECKED_AT}
        files[f"{set_dir}/alpha.json"] = {"dataset_id": "alpha"}
    for path, body in files.items():
        content = json.dumps(body) + "\n"
        _write(built / path, content)
        _write(served / path, content)


def _set_chain_index_schema(built: Path, served: Path, schema: str) -> None:
    """Rewrite the chain-index schema in both the built and served copies.

    The verifier compares the two bodies byte for byte before it looks at the
    schema, so a schema-only fixture change must touch both sides.
    """
    for root in (built, served):
        path = root / "attestations/chain-index.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["schema"] = schema
        _write(path, json.dumps(document) + "\n")


def _stage_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Assemble a built site, a matching served fixture and a verifier root."""
    root = tmp_path / "fixture-root"
    built = root / "_site"
    served = tmp_path / "served"
    datasets = [{"dataset_id": "alpha"}, {"dataset_id": "beta"}]
    health = {"checked_at": HEALTH_CHECKED_AT, "datasets": datasets}
    mcp = {"tools": [{"name": "get_fixture", "inputSchema": {}}]}
    proof = _proof(len(mcp["tools"]), len(datasets), SOURCE_COMMIT)

    _write(built / "datapulse.json", json.dumps({"datasets": datasets}))
    _write(built / "health/latest.json", json.dumps(health))
    _write(built / "okf/index.md", "okf fixture\n")
    _write(built / "badges/badge.svg", "<svg/>\n")

    alias_body = (
        "<title>DataPulse dataset register</title>\n"
        '<link rel="canonical" href="/">\n'
        '<meta http-equiv="refresh" content="0; url=/">\n'
        '<a href="/">DataPulse dataset register</a>\n'
    )
    _write(
        served / "index.html",
        "<!doctype html>\n"
        "<title>DataPulse Dataset Register</title>\n"
        "<script>fetch('/health/index.json')</script>\n"
        '<article class="register-row">alpha</article>\n'
        '<article class="register-row">beta</article>\n',
    )
    _write(served / "health/latest.json", json.dumps(health))
    _write(served / "health/index.json", json.dumps(health))
    _write(
        served / "health/trends.json",
        json.dumps(
            {
                "schema": "datapulse/v1/dataset-trends",
                "datasets": [{} for _ in datasets],
                "summary": {"datasets_total": len(datasets)},
            }
        ),
    )
    _write(
        served / "health/drift.json",
        json.dumps(
            {
                "schema": "datapulse/v1/dataset-drift",
                "datasets": [{} for _ in datasets],
                "summary": {"datasets_total": len(datasets)},
            }
        ),
    )
    _write(
        served / "health/reconciliation.json",
        json.dumps(
            {
                "schema": "datapulse/v1/dataset-reconciliation",
                "summary": {
                    "datasets_total": len(datasets),
                    "datasets_grouped": 1,
                    "datasets_single_source": 1,
                },
            }
        ),
    )
    _write(served / "mcp.json", json.dumps(mcp))
    _write(
        served / "llms.txt",
        "<!-- BEGIN mcp-tools -->\nget_fixture\n<!-- END mcp-tools -->\n",
    )
    _write(served / "release-verification.md", proof)
    _write(
        served / "observation-receipts/chain_head.json",
        json.dumps({"schema": "datapulse/v1/observation-chain-head", "head": "fixture"}),
    )
    for alias in ("landing.html", "landing", "dashboard", "register"):
        _write(served / alias, alias_body)

    # The declared-surface loop resolves collection paths against the built site
    # and fetches the resolved path. Give every declared page and artifact a
    # served 2xx body; the chain head keeps its schema marker above.
    surfaces = json.loads(PUBLIC_SURFACES.read_text(encoding="utf-8"))
    for declared in surfaces["pages"] + surfaces["artifacts"]:
        if declared.endswith("/"):
            directory = built / declared.lstrip("/")
            resolved = sorted(path for path in directory.rglob("*") if path.is_file())[0]
            target = served / resolved.relative_to(built)
        else:
            target = served / declared.lstrip("/")
        if not target.exists():
            _write(target, "fixture surface\n")
    _stage_attestation_plane(built, served)

    # The verifier reads the script, the public-surface config, mcp.json and the
    # staged proof relative to its working directory.
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir(parents=True, exist_ok=True)
    shutil.copy2(SERVED_VERIFIER, root / "scripts/verify_served_release.sh")
    shutil.copy2(PUBLIC_SURFACES, root / "config/public-surfaces.json")
    _write(root / "mcp.json", json.dumps(mcp))
    _write(root / "docs/release-verification.md", proof)
    return root, built, served


def _stub_bin(tmp_path: Path) -> Path:
    stub = tmp_path / "stub-bin"
    stub.mkdir(exist_ok=True)
    curl = stub / "curl"
    curl.write_text(CURL_STUB.replace("__PYTHON__", sys.executable), encoding="utf-8")
    curl.chmod(0o755)
    sleep = stub / "sleep"
    sleep.write_text(
        "#!/usr/bin/env bash\n"
        'printf "%s\\n" "$*" >> "${FIXTURE_SLEEP_LOG:?}"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    sleep.chmod(0o755)
    return stub


def _run_verifier(
    tmp_path: Path,
    root: Path,
    site: Path,
    served: Path,
    *,
    sigstore_signed: str = "false",
    publication: Path | None = None,
    kv_surfaces_published_elsewhere: bool = False,
) -> subprocess.CompletedProcess[str]:
    stub = _stub_bin(tmp_path)
    tmpdir = tmp_path / "tmp"
    tmpdir.mkdir(exist_ok=True)
    environment = os.environ.copy()
    environment["PATH"] = f"{stub}{os.pathsep}{environment.get('PATH', os.defpath)}"
    environment["FIXTURE_SERVED_ROOT"] = str(served)
    environment["FIXTURE_SLEEP_LOG"] = str(tmp_path / "sleep.log")
    environment["TMPDIR"] = str(tmpdir)
    environment["RUNNER_TEMP"] = str(root / "runner")
    command = [
        "bash",
        "scripts/verify_served_release.sh",
        "--base-url",
        BASE_URL,
        "--site",
        str(site),
        "--sigstore-signed",
        sigstore_signed,
        "--health-only",
        "false",
        "--source-commit",
        SOURCE_COMMIT,
    ]
    if publication is not None:
        command += ["--sigstore-publication", str(publication)]
    if kv_surfaces_published_elsewhere:
        command.append(KV_EXCLUSION_FLAG)
    return subprocess.run(
        command,
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_unsigned_fixture_site_passes_served_verification(tmp_path: Path) -> None:
    """The happy path runs without a publication directory and proves comparison."""
    root, built, served = _stage_fixture(tmp_path)

    result = _run_verifier(tmp_path, root, built, served)

    assert result.returncode == 0, result.stderr
    # The bounded propagation wait ran, so this is the real terminal path rather
    # than an early return.
    assert (tmp_path / "sleep.log").read_text(encoding="utf-8").strip() == "30"
    assert "served surface=dataset register" in result.stdout
    assert "served surface=health snapshot" in result.stdout
    assert "served surface=attestation plane attestations/latest/index.json" in result.stdout


def test_served_attestation_plane_rejects_a_changed_revision_file(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    revision_health = next((served / "attestations/2026-10-01/revisions").glob("*/health.json"))
    _write(revision_health, '{"checked_at":"stale"}\n')

    result = _run_verifier(tmp_path, root, built, served)

    assert result.returncode != 0
    assert "attestation plane attestations/2026-10-01/revisions/" in result.stdout
    assert "health.json differs from assembled artifact" in result.stdout


def test_served_attestation_plane_requires_404_for_absent_binding(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    binding = Path("attestations/latest/binding.json")
    (built / binding).unlink()
    (served / binding).unlink()

    absent = _run_verifier(tmp_path, root, built, served)
    assert absent.returncode == 0, absent.stdout + absent.stderr

    _write(served / binding, '{"schema":"datapulse/v1/attestation-binding-envelope"}\n')
    stale = _run_verifier(tmp_path, root, built, served)
    assert stale.returncode != 0
    assert "attestation plane attestations/latest/binding.json must be absent but served HTTP 200" in stale.stdout


@pytest.mark.parametrize(
    "schema", ["datapulse/v1/chain-index", "datapulse/v2/chain-index"]
)
def test_chain_index_accepts_both_published_schemas(tmp_path: Path, schema: str) -> None:
    """v2 is the producer's current output; v1 stays valid for history."""
    root, built, served = _stage_fixture(tmp_path)
    _set_chain_index_schema(built, served, schema)

    result = _run_verifier(tmp_path, root, built, served)

    assert result.returncode == 0, result.stderr


def test_chain_index_rejects_an_unknown_schema(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    _set_chain_index_schema(built, served, "datapulse/v3/chain-index")

    result = _run_verifier(tmp_path, root, built, served)
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert (
        "attestation plane attestations/chain-index.json lacks "
        "datapulse/v1/chain-index or datapulse/v2/chain-index schema" in combined
    )


def test_signed_verification_still_requires_a_publication_directory(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)

    result = _run_verifier(tmp_path, root, built, served, sigstore_signed="true")
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert "missing staged signing inputs" in combined
    # The refusal is the staging contract, not a URL or site validation error.
    assert "invalid served base URL" not in combined


def test_negative_control_fails_because_the_served_surface_differs(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    manifest_path = built / "datapulse.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["datasets"].append({"dataset_id": "tampered"})
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    result = _run_verifier(tmp_path, root, built, served)
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert "origin root register rows mismatch" in combined
    # A usage or transport error would not prove the served comparison ran.
    assert "usage:" not in combined
    assert "invalid served base URL" not in combined
    assert "transport failure" not in combined


def _stale_served_health(served: Path) -> None:
    """Age and diverge the served KV-backed health surfaces.

    The snapshot is older than the assembled one *and* the dashboard projection
    is older and differently shaped than the served snapshot, so each of the two
    excluded comparisons fails on its own if the verifier still runs it.
    """
    latest_path = served / "health/latest.json"
    latest = json.loads(latest_path.read_text(encoding="utf-8"))
    latest["checked_at"] = STALE_SERVED_CHECKED_AT
    _write(latest_path, json.dumps(latest))

    projection_path = served / "health/index.json"
    projection = json.loads(projection_path.read_text(encoding="utf-8"))
    projection["checked_at"] = STALER_PROJECTION_CHECKED_AT
    projection["datasets"] = [*projection["datasets"], {"dataset_id": "projection-only"}]
    _write(projection_path, json.dumps(projection))


def test_default_still_fails_on_a_stale_served_health_snapshot(tmp_path: Path) -> None:
    """The exclusion is opt-in: without it the freshness comparison stays strict."""
    root, built, served = _stage_fixture(tmp_path)
    _stale_served_health(served)

    result = _run_verifier(tmp_path, root, built, served)
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert "served health digest differs from the pinned data bytes" in combined
    assert "published by another lane on its own cadence" not in combined


def test_environment_cannot_enable_kv_surface_exclusion(tmp_path: Path, monkeypatch) -> None:
    """A runner environment cannot relax the default strict comparison."""
    root, built, served = _stage_fixture(tmp_path)
    _stale_served_health(served)
    monkeypatch.setenv("DATAPULSE_KV_SURFACES_PUBLISHED_ELSEWHERE", "true")

    result = _run_verifier(tmp_path, root, built, served)
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert "served health digest differs from the pinned data bytes" in combined
    assert "published by another lane on its own cadence" not in combined


def test_option_skips_the_kv_backed_surfaces_and_names_them(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    _stale_served_health(served)

    result = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=True
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    notices = [
        line
        for line in result.stdout.splitlines()
        if "published by another lane on its own cadence" in line
    ]
    # One loud line, naming every excluded surface and the reason.
    assert len(notices) == 1
    assert "/health/latest.json" in notices[0]
    assert "accepted report digest and signed age checks remain mandatory" in notices[0]
    assert "/health/index.json" in notices[0]
    # The static surfaces were still fetched and compared under the option.
    assert "served surface=dataset register" in result.stdout
    assert "served surface=release reproducibility proof" in result.stdout


@pytest.mark.parametrize("kv_excluded", [True, False])
def test_kv_backed_fetches_are_opt_in_excluded_when_origin_is_missing(
    tmp_path: Path, kv_excluded: bool
) -> None:
    root, built, served = _stage_fixture(tmp_path)
    (served / "health/latest.json").unlink()
    (served / "health/index.json").unlink()

    result = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=kv_excluded
    )
    combined = result.stdout + result.stderr

    if kv_excluded:
        assert result.returncode == 0, combined
        assert "/health/latest.json" in combined
        assert "/health/index.json" in combined
        assert "not fetched or compared" in combined
        assert "served surface=health snapshot" not in combined
        assert "served surface=dashboard health projection" not in combined
        assert "served surface=declared public surface /health/latest.json" not in combined
        assert "served surface=release reproducibility proof" in combined
        assert "served surface=trends snapshot" not in combined
    else:
        assert result.returncode == 1, combined
        assert "missing or stale served surface: health snapshot (HTTP 404)" in combined
        assert "not fetched or compared" not in combined


def test_kv_exclusion_applies_to_a_root_collection_resolving_to_health(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    _write(root / "config/public-surfaces.json", json.dumps({"pages": ["/"], "artifacts": []}))
    for name in ("okf", "badges"):
        shutil.rmtree(built / name)

    # find -type f ignores symlinks; leave only the health file eligible so
    # resolving the root collection cannot depend on filesystem traversal order.
    health_latest = built / "health/latest.json"
    parked = root / "parked-site-files"
    for path in list(built.rglob("*")):
        if not path.is_file() or path.is_symlink() or path == health_latest:
            continue
        destination = parked / path.relative_to(built)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(destination))
        path.symlink_to(destination)
    assert [path for path in built.rglob("*") if path.is_file() and not path.is_symlink()] == [health_latest]
    (served / "health/latest.json").unlink()
    (served / "health/index.json").unlink()

    result = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=True
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    notices = [line for line in result.stdout.splitlines() if "::warning" in line]
    assert len(notices) == 1
    assert "not fetched or compared" in notices[0]
    for path in ("/health/latest.json", "/health/index.json"):
        assert notices[0].count(path) == 1
        assert f"served surface=declared public surface {path}" not in combined
    assert "served surface=health snapshot" not in combined
    assert "served surface=dashboard health projection" not in combined
    assert "served surface=release reproducibility proof" in combined


def test_strict_mode_still_rejects_a_wrong_served_trends_count(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    trends_path = served / "health/trends.json"
    trends = json.loads(trends_path.read_text(encoding="utf-8"))
    trends["summary"]["datasets_total"] = 1
    _write(trends_path, json.dumps(trends))

    result = _run_verifier(tmp_path, root, built, served)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "served trends are invalid" in result.stdout


def test_health_namespace_exclusion_names_all_missing_declared_paths(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    surfaces = json.loads((root / "config/public-surfaces.json").read_text(encoding="utf-8"))
    health_paths = [
        path for path in surfaces["pages"] + surfaces["artifacts"]
        if path.startswith("/health/")
    ]
    for path in (*health_paths, "/health/index.json"):
        (served / path.lstrip("/")).unlink()

    result = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=True
    )
    combined = result.stdout + result.stderr

    assert result.returncode == 0, combined
    notices = [line for line in result.stdout.splitlines() if "::warning" in line]
    assert len(notices) == 1
    for path in (*health_paths, "/health/index.json"):
        assert path in notices[0]
        assert f"served surface=declared public surface {path}" not in combined
    assert "served surface=trends snapshot" not in combined
    assert "served surface=drift snapshot" not in combined
    assert "served surface=reconciliation snapshot" not in combined
    assert "served surface=declared public surface /mcp.json" in combined


def test_health_namespace_strict_mode_rejects_missing_reconciliation(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    (served / "health/reconciliation.json").unlink()

    result = _run_verifier(tmp_path, root, built, served)
    combined = result.stdout + result.stderr

    assert result.returncode == 1, combined
    assert "missing or stale served surface: declared public surface /health/reconciliation.json (HTTP 404)" in combined
    assert "::warning" not in combined


def test_health_namespace_rule_excludes_new_declared_path(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    config = root / "config/public-surfaces.json"
    surfaces = json.loads(config.read_text(encoding="utf-8"))
    surfaces["artifacts"].append("/health/future.json")
    _write(config, json.dumps(surfaces))

    flagged = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=True
    )
    strict = _run_verifier(tmp_path, root, built, served)

    assert flagged.returncode == 0, flagged.stdout + flagged.stderr
    assert "/health/future.json" in flagged.stdout
    assert "served surface=declared public surface /health/future.json" not in flagged.stdout
    assert strict.returncode == 1, strict.stdout + strict.stderr
    assert "missing or stale served surface: declared public surface /health/future.json (HTTP 404)" in strict.stdout


def test_option_present_still_fails_on_a_tampered_static_surface(tmp_path: Path) -> None:
    """The exclusion must not widen to the register the lane can genuinely prove."""
    root, built, served = _stage_fixture(tmp_path)
    _stale_served_health(served)
    manifest_path = built / "datapulse.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["datasets"].append({"dataset_id": "tampered"})
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    result = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=True
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert "origin root register rows mismatch" in combined
    assert "usage:" not in combined
    assert "transport failure" not in combined


def test_option_present_still_compares_the_release_proof(tmp_path: Path) -> None:
    root, built, served = _stage_fixture(tmp_path)
    _stale_served_health(served)
    _write(root / "docs/release-verification.md", "tampered assembled proof\n")

    result = _run_verifier(
        tmp_path, root, built, served, kv_surfaces_published_elsewhere=True
    )
    combined = result.stdout + result.stderr

    assert result.returncode != 0
    assert "served release proof differs from staged artifact" in combined


def test_preview_workflow_passes_the_exclusion_only_to_the_served_verification() -> None:
    workflow = PREVIEW_WORKFLOW.read_text(encoding="utf-8")
    verify_run = _step(VERIFY_STEP)["run"]
    control_run = _step(NEGATIVE_CONTROL_STEP)["run"]

    assert KV_EXCLUSION_FLAG in verify_run
    # Requirement: the exclusion is opted into exactly once, on the served
    # verification, never on the bounded negative control or the deploy step.
    assert workflow.count(KV_EXCLUSION_FLAG) == 1
    assert KV_EXCLUSION_FLAG not in control_run


def test_production_deploy_workflow_does_not_pass_the_exclusion() -> None:
    workflow = PRODUCTION_WORKFLOW.read_text(encoding="utf-8")

    assert "bash scripts/verify_served_release.sh" in workflow
    assert KV_EXCLUSION_FLAG not in workflow


def _stage_accepted_fixture(tmp_path: Path, *, age_hours: int = 2) -> tuple[Path, Path, Path, Path]:
    """An accepted observation predates a newer, differently sized code build."""
    from scripts.verify_release_artifact import create_manifest

    root, built, served = _stage_fixture(tmp_path)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    observed = (now - timedelta(hours=age_hours)).isoformat()
    health = {"checked_at": observed, "datasets": [{"dataset_id": "alpha"}, {"dataset_id": "beta"}]}
    for directory in (built, served):
        _write(directory / "health/latest.json", json.dumps(health))
    _write(served / "health/index.json", json.dumps(health))
    # Accepted evidence stays H0; publication data comes from a newer pinned H1.
    evidence = (built / "health/latest.json").read_bytes()
    for directory in (built, served):
        _write(directory / "health/accepted/latest.json", evidence.decode())
    dataset_ids = sorted(row["dataset_id"] for row in health["datasets"])
    claim = {
        "artifact_ref": "health/latest.json",
        "artifact_sha256": hashlib.sha256(evidence).hexdigest(),
        "dataset_count": len(dataset_ids),
        "dataset_ids_sha256": hashlib.sha256(json.dumps(
            dataset_ids, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        ).encode()).hexdigest(),
        "observed_at": observed,
    }
    data = health | {"checked_at": now.isoformat()}
    for directory in (built, served):
        _write(directory / "health/latest.json", json.dumps(data))
    _write(served / "health/index.json", json.dumps(data))
    head = "b" * 64
    payload = {"health": claim, "published_at": (now - timedelta(hours=1)).isoformat(),
               "freshness": {"max_age_seconds": 129600}, "ed25519": {"chain_head": head}}
    binding = {"schema": "datapulse/v1/attestation-binding-envelope", "payload": payload}
    identity = {"accepted_main_commit": SOURCE_COMMIT, "accepted_chain_head": head,
                "health_sha256": payload["health"]["artifact_sha256"], "dataset_count": 2,
                "observed_at": observed, "published_at": payload["published_at"], "max_age_seconds": 129600}
    publication = root / "runner/sigstore-publication"
    _write(publication / "health/latest.json", evidence.decode())
    for directory in (built, served, publication):
        _write(directory / "publication-identity.json", json.dumps(identity))
        _write(directory / "attestations/latest/binding.json", json.dumps(binding))
    # A code build's health clock/count describe its own inputs, not this report.
    proof = _proof(1, 99, SOURCE_COMMIT).replace(HEALTH_CHECKED_AT, now.isoformat())
    _write(root / "docs/release-verification.md", proof)
    _write(served / "release-verification.md", proof)
    for name in ("select_accepted_health.py", "verify_release_artifact.py"):
        shutil.copy2(ROOT / "scripts" / name, root / "scripts" / name)
    create_manifest(built, root / "runner/release-artifact-manifest.json", SOURCE_COMMIT)
    return root, built, served, publication


def test_accepted_report_passes_newer_build_proof_and_uses_report_count(tmp_path: Path) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path)
    result = _run_verifier(tmp_path, root, built, served, publication=publication)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Report age:' in result.stdout
    assert '"report_age_status": "current"' in result.stdout


@pytest.mark.parametrize("damage,refusal", [
    ("health", "served health digest differs from the pinned data bytes"),
    ("evidence", "served accepted evidence differs from staged artifact"),
    ("age", "accepted report exceeds 36-hour signed policy"),
    ("code", "release proof drift:"),
    ("manifest", "source commit mismatch"),
    ("inventory", "accepted publication build identity drift"),
])
def test_accepted_report_mutations_refuse_publication(tmp_path: Path, damage: str, refusal: str) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path, age_hours=37 if damage == "age" else 2)
    if damage in ("health", "evidence"):
        path = served / ("health/accepted/latest.json" if damage == "evidence" else "health/latest.json")
        health = json.loads(path.read_bytes())
        health["datasets"][0]["status"] = "stale"  # Same clock and membership; different bytes.
        _write(path, json.dumps(health))
    elif damage == "code":
        for path in (root / "docs/release-verification.md", served / "release-verification.md"):
            _write(path, path.read_text().replace(SOURCE_COMMIT, "c" * 40))
    elif damage == "manifest":
        path = root / "runner/release-artifact-manifest.json"
        manifest = json.loads(path.read_bytes())
        manifest["source_commit"] = "c" * 40
        _write(path, json.dumps(manifest))
    elif damage == "inventory":
        (built / "okf/index.md").write_text("tampered build")
    result = _run_verifier(tmp_path, root, built, served, publication=publication)
    assert result.returncode != 0, result.stdout + result.stderr
    assert refusal in result.stdout + result.stderr


def test_existing_kv_option_cannot_bypass_health_attribution_without_receipt(tmp_path: Path) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path)
    _stale_served_health(served)
    result = _run_verifier(tmp_path, root, built, served, publication=publication,
                           kv_surfaces_published_elsewhere=True)
    assert result.returncode != 0
    assert "served health digest differs from the pinned data bytes" in result.stderr


def _stage_receipt_snapshot(
    root: Path, built: Path, served: Path, *, damage: str = "none",
) -> None:
    """Sign exact snapshot bytes with an ephemeral, release-pinned public key."""
    import base64

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from scripts.observation_receipt import build_payload, canonical_bytes, create_receipt, health_binding
    from scripts.verify_release_artifact import create_manifest

    now = datetime.now(timezone.utc).replace(microsecond=0)
    health = {"checked_at": (now - timedelta(minutes=5)).isoformat(),
              "datasets": [{"dataset_id": "alpha", "status": "fresh"},
                           {"dataset_id": "beta", "status": "fresh"}]}
    content = canonical_bytes(health)
    (served / "health/latest.json").write_bytes(content)
    (served / "health/index.json").write_bytes(content)
    key = Ed25519PrivateKey.generate()
    key_id = "fixture-observation-key"
    registry = {"schema": "datapulse/v2/probe-key-registry", "keys": [{
        "key_id": key_id, "scope": "observation-receipts", "status": "active",
        "not_before": (now - timedelta(days=1)).isoformat(),
        "not_after": (now + timedelta(days=1)).isoformat(),
        "public_key_base64": base64.b64encode(key.public_key().public_bytes(
            Encoding.Raw, PublicFormat.Raw)).decode(),
    }]}
    if damage == "wrong-scope":
        registry["keys"][0]["scope"] = "cycle-attestation"
    for directory in (built, served):
        _write(directory / ".well-known/datapulse-probe-keys.json", json.dumps(registry))
    payload = build_payload(binding=health_binding(health), observed_at=now.isoformat(),
        key_id=key_id, sequence_number=1, previous_receipt_id=None, policy=None,
        profile_version="fixture", artifact_commit=SOURCE_COMMIT,
        artifact_path="other.json" if damage == "wrong-path" else "health/latest.json")
    assert payload["health_artifact_sha256"] == hashlib.sha256(content).hexdigest()
    if damage == "normalized-only":
        # A normalized digest cannot substitute for the required byte digest.
        (served / "health/latest.json").write_bytes(content + b"\n")
    if damage == "wrong-hash":
        payload["health_artifact_sha256"] = "0" * 64
    receipt = create_receipt(payload, key)
    if damage == "bad-signature":
        receipt["signature_base64"] = base64.b64encode(bytes(64)).decode()
    if damage == "bad-identity":
        receipt["receipt_id"] = "0" * 64
    day = {"schema": "datapulse/v1/observation-day", "cycle_date": payload["cycle_date"],
           "receipts": [receipt]}
    if damage == "bad-schema":
        day["schema"] = "unexpected"
    if damage != "absent":
        _write(served / f"observation-receipts/days/{payload['cycle_date']}.json", json.dumps(day))
    for name in ("observation_verify.py", "observation_receipt.py", "artifact_modes.py", "hardening_common.py"):
        shutil.copy2(ROOT / "scripts" / name, root / "scripts" / name)
    create_manifest(built, root / "runner/release-artifact-manifest.json", SOURCE_COMMIT)


@pytest.mark.parametrize("state", ["pinned_source_data", "receipt_covered_served_snapshot", "neither"])
@pytest.mark.parametrize("kv_excluded", [False, True])
def test_two_source_served_health_attribution(tmp_path: Path, state: str, kv_excluded: bool) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path)
    if state != "pinned_source_data":
        _stage_receipt_snapshot(root, built, served, damage="absent" if state == "neither" else "none")
    result = _run_verifier(tmp_path, root, built, served, publication=publication,
                           kv_surfaces_published_elsewhere=kv_excluded)
    output = result.stdout + result.stderr
    evidence = "\n".join(line for line in output.splitlines() if line.startswith(
        ("health attribution:", "verified observation receipt:", "::error")))
    print(f"fixture={state} kv_excluded={kv_excluded} exit={result.returncode}\n{evidence}")
    if state == "neither":
        assert result.returncode != 0, output
        assert "served health digest differs from the pinned data bytes" in output
        for path in (served / "health/latest.json", built / "health/latest.json"):
            assert hashlib.sha256(path.read_bytes()).hexdigest() in output
    else:
        assert result.returncode == 0, output
        assert f"health attribution: {state}" in output
        assert "Report age:" in output


@pytest.mark.parametrize("damage", ["wrong-hash", "bad-signature", "wrong-path", "bad-identity",
                                   "wrong-scope", "bad-schema", "normalized-only", "absent"])
def test_receipt_cannot_cover_unattributable_served_bytes(tmp_path: Path, damage: str) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path)
    _stage_receipt_snapshot(root, built, served, damage=damage)
    result = _run_verifier(tmp_path, root, built, served, publication=publication)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "served health digest differs from the pinned data bytes" in output
    assert "health attribution: receipt_covered_served_snapshot" not in output


def test_receipt_coverage_preserves_accepted_report_age_gate(tmp_path: Path) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path, age_hours=37)
    _stage_receipt_snapshot(root, built, served)
    result = _run_verifier(tmp_path, root, built, served, publication=publication)
    output = result.stdout + result.stderr
    assert "health attribution: receipt_covered_served_snapshot" in output
    assert "health attribution: accepted_evidence" in output
    assert result.returncode != 0, output
    assert "accepted report exceeds 36-hour signed policy" in output


@pytest.mark.parametrize("damage", ["missing", "html", "same-clock-different-bytes"])
@pytest.mark.parametrize("kv_excluded", [False, True])
def test_accepted_evidence_cannot_be_replaced_by_data_or_kv_exclusion(
    tmp_path: Path, damage: str, kv_excluded: bool,
) -> None:
    root, built, served, publication = _stage_accepted_fixture(tmp_path)
    evidence = served / "health/accepted/latest.json"
    if damage == "missing":
        evidence.unlink()
    elif damage == "html":
        evidence.write_text("<html>SPA fallback</html>")
    else:
        evidence.write_bytes(evidence.read_bytes() + b" ")
    result = _run_verifier(tmp_path, root, built, served, publication=publication,
                           kv_surfaces_published_elsewhere=kv_excluded)
    assert result.returncode != 0, result.stdout + result.stderr
    assert ("accepted evidence differs" in result.stdout
            or "missing or stale served surface: accepted health evidence" in result.stdout)


def test_data_age_is_independent_of_signed_evidence_policy(tmp_path: Path) -> None:
    from scripts.verify_release_artifact import create_manifest

    root, built, served, publication = _stage_accepted_fixture(tmp_path)
    data = json.loads((built / "health/latest.json").read_bytes())
    data["checked_at"] = (datetime.now(timezone.utc) - timedelta(hours=40)).isoformat()
    for directory in (built, served):
        _write(directory / "health/latest.json", json.dumps(data))
    _write(served / "health/index.json", json.dumps(data))
    create_manifest(built, root / "runner/release-artifact-manifest.json", SOURCE_COMMIT)
    result = _run_verifier(tmp_path, root, built, served, publication=publication)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '"report_age_status": "current"' in result.stdout
    assert "health attribution: pinned_source_data" in result.stdout
    assert "health attribution: accepted_evidence" in result.stdout
