#!/usr/bin/env python3
"""Verify the served-health staleness gate after the production upload."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/deploy-cloudflare-pages.yml"
STEP_NAME = "Require served observation near main health (served_health_stale)"
OBSERVED_AT = "2026-11-28T12:34:56Z"


@pytest.fixture(scope="module")
def deploy_job() -> dict[str, Any]:
    job: dict[str, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["deploy"]
    return job


@pytest.fixture(scope="module")
def served_health_step(deploy_job: dict[str, Any]) -> dict[str, Any]:
    matches = [step for step in deploy_job["steps"] if step.get("name") == STEP_NAME]
    assert len(matches) == 1, "deploy must contain exactly one served_health_stale step"
    return matches[0]


def _run_step(
    step: dict[str, Any], tmp_path: Path, lag: int | str | None
) -> subprocess.CompletedProcess[str]:
    site = tmp_path / "_site"
    site.mkdir()
    (site / "publication-identity.json").write_text(
        json.dumps({
            "served_lag_seconds": lag,
            "observed_at": OBSERVED_AT,
            "served_lag_cause": "fixture",
        }),
        encoding="utf-8",
    )
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
        cwd=tmp_path,
        env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def test_stale_served_health_fails_with_observation_in_error(
    served_health_step: dict[str, Any], tmp_path: Path
) -> None:
    result = _run_step(served_health_step, tmp_path, 97_201)

    assert result.returncode != 0, result.stdout + result.stderr
    assert any(
        line.startswith(("::error ", "::error::")) and OBSERVED_AT in line
        for line in result.stdout.splitlines()
    ), result.stdout + result.stderr


@pytest.mark.parametrize("lag", [0, 97_199, 97_200])
def test_served_health_at_or_below_bound_passes(
    served_health_step: dict[str, Any], tmp_path: Path, lag: int
) -> None:
    result = _run_step(served_health_step, tmp_path, lag)

    assert result.returncode == 0, result.stdout + result.stderr
    assert not any(
        line.startswith(("::error ", "::error::")) for line in result.stdout.splitlines()
    ), result.stdout


@pytest.mark.parametrize("lag", [None, "unknown", "0"])
def test_invalid_served_lag_fails(
    served_health_step: dict[str, Any], tmp_path: Path, lag: str | None
) -> None:
    result = _run_step(served_health_step, tmp_path, lag)

    assert result.returncode != 0, f"served_health_stale accepted invalid lag {lag!r}"


def test_served_health_guard_requires_always_and_successful_upload(
    served_health_step: dict[str, Any],
) -> None:
    guard = served_health_step.get("if")
    assert isinstance(guard, str), (
        "served_health_stale must have an if guard with always() and "
        "steps.deploy.outcome == 'success'"
    )
    expression = guard.strip()
    if expression.startswith("${{") and expression.endswith("}}"):
        expression = expression[3:-2]
    clauses = [clause.strip() for clause in expression.split("&&")]

    assert "always()" in clauses, "served_health_stale must require always()"
    upload_succeeded = r"steps\.deploy\.outcome\s*==\s*'success'"
    assert any(re.fullmatch(upload_succeeded, clause) for clause in clauses), (
        "served_health_stale must require steps.deploy.outcome == 'success'"
    )
    assert len(clauses) == 2, "served_health_stale must require only those two guard clauses"


def test_upload_precedes_served_health_gate(
    deploy_job: dict[str, Any], served_health_step: dict[str, Any]
) -> None:
    steps = deploy_job["steps"]
    upload_index = next(
        (index for index, step in enumerate(steps) if step.get("id") == "deploy"), None
    )

    assert upload_index is not None, "deploy job is missing its upload step (id: deploy)"
    assert upload_index < steps.index(served_health_step), (
        "served_health_stale must run after the deploy upload"
    )


def test_served_health_failure_propagates_to_workflow(
    deploy_job: dict[str, Any], served_health_step: dict[str, Any]
) -> None:
    assert served_health_step.get("continue-on-error", False) is False, (
        "served_health_stale must fail the deploy job"
    )
    assert deploy_job.get("continue-on-error", False) is False, "deploy job must fail the workflow"
