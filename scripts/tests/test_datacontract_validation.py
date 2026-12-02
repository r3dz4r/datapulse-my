"""End-to-end contract-gate tests for canonical DataPulse JSON artifacts."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts" / "run_datacontract_validation.sh"


@pytest.fixture
def isolated_runner(tmp_path: Path) -> Path:
    runner = tmp_path / "scripts" / RUNNER.name
    runner.parent.mkdir()
    shutil.copyfile(RUNNER, runner)
    (tmp_path / "datacontract").symlink_to(ROOT / "datacontract", target_is_directory=True)
    (tmp_path / "requirements-dev.txt").symlink_to(ROOT / "requirements-dev.txt")
    return runner


def run_validation(
    health: Path, manifest: Path, *, runner: Path = RUNNER
) -> subprocess.CompletedProcess[str]:
    """Run the shell gate with explicit fixture paths."""
    return subprocess.run(
        ["bash", str(runner)],
        cwd=ROOT,
        env={
            **os.environ,
            "DATAPULSE_HEALTH_PATH": str(health),
            "DATAPULSE_MANIFEST_PATH": str(manifest),
        },
        capture_output=True,
        check=False,
        text=True,
    )


def test_datacontract_validation_accepts_canonical_health_snapshot() -> None:
    """The committed canonical health and manifest inputs satisfy the ODCS gate."""
    result = run_validation(ROOT / "health/latest.json", ROOT / "datapulse.json")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "DataPulse contract validation: OK" in result.stdout


def test_datacontract_validation_uses_repo_venv_with_stripped_path(
    tmp_path: Path, isolated_runner: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli = shutil.which("datacontract", path=str(ROOT / ".venv/bin")) or shutil.which("datacontract")
    assert cli is not None
    venv_cli = tmp_path / ".venv/bin/datacontract"
    venv_cli.parent.mkdir(parents=True)
    venv_cli.symlink_to(Path(cli).absolute())
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    assert shutil.which("datacontract") is None

    result = run_validation(
        ROOT / "health/latest.json", ROOT / "datapulse.json", runner=isolated_runner
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "DataPulse contract validation: OK" in result.stdout


def test_datacontract_validation_reports_both_missing_cli_locations(
    tmp_path: Path, isolated_runner: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("bash", "dirname", "grep"):
        tool = shutil.which(name)
        assert tool is not None
        (bin_dir / name).symlink_to(Path(tool).absolute())
    monkeypatch.setenv("PATH", str(bin_dir))

    result = run_validation(
        ROOT / "health/latest.json", ROOT / "datapulse.json", runner=isolated_runner
    )

    assert result.returncode == 127, result.stdout + result.stderr
    assert str(tmp_path / ".venv/bin/datacontract") in result.stderr
    assert "PATH (command -v datacontract)" in result.stderr
    pin = next(
        line for line in (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").splitlines()
        if line.startswith("datacontract-cli[")
    )
    assert pin in result.stderr


def test_datacontract_validation_refuses_non_executable_venv_cli(
    tmp_path: Path, isolated_runner: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    venv_cli = tmp_path / ".venv/bin/datacontract"
    venv_cli.parent.mkdir(parents=True)
    venv_cli.touch(mode=0o644)
    path_cli = tmp_path / "bin/datacontract"
    path_cli.parent.mkdir()
    path_cli.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    path_cli.chmod(0o755)
    monkeypatch.setenv("PATH", str(path_cli.parent), prepend=os.pathsep)

    result = run_validation(
        ROOT / "health/latest.json", ROOT / "datapulse.json", runner=isolated_runner
    )

    assert result.returncode == 126, result.stdout + result.stderr
    assert str(venv_cli) in result.stderr
    assert "datacontract-cli pin in requirements-dev.txt" in result.stderr


def test_datacontract_validation_rejects_missing_manifest_dataset_id(tmp_path: Path) -> None:
    """Removing a required manifest field is a release-blocking contract drift."""
    health = tmp_path / "health.json"
    manifest = tmp_path / "datapulse.json"
    shutil.copyfile(ROOT / "health/latest.json", health)
    payload = json.loads((ROOT / "datapulse.json").read_text(encoding="utf-8"))
    del payload["datasets"][0]["id"]
    manifest.write_text(json.dumps(payload), encoding="utf-8")

    result = run_validation(health, manifest)

    assert result.returncode != 0
    assert "id" in result.stdout + result.stderr


def test_datacontract_validation_rejects_unknown_health_status(tmp_path: Path) -> None:
    """A status outside the stable taxonomy cannot pass the release gate."""
    health = tmp_path / "health.json"
    manifest = tmp_path / "datapulse.json"
    payload = json.loads((ROOT / "health/latest.json").read_text(encoding="utf-8"))
    payload["datasets"][0]["status"] = "made-up-status"
    health.write_text(json.dumps(payload), encoding="utf-8")
    shutil.copyfile(ROOT / "datapulse.json", manifest)

    result = run_validation(health, manifest)

    assert result.returncode != 0
    assert "status" in result.stdout + result.stderr
