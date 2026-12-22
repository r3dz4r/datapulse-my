"""Isolated characterization tests for ``scripts/gen_data_reports.sh``."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.tests.generator_harness import (
    GeneratorRun,
    run_generator,
    run_generator_twice,
)


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "scripts/tests/fixtures/generator/report"
GENERATOR = ROOT / "scripts/gen_data_reports.sh"
INPUTS = ["datapulse.json", "health/latest.json", "data"]
OUTPUTS = ["data/alpha.md", "data/beta.md"]


def _run_report_generator() -> GeneratorRun:
    result = run_generator(FIXTURE, GENERATOR, INPUTS, OUTPUTS)
    assert result.returncode == 0, result.stderr
    return result


def _report(result: GeneratorRun, relative: str = "data/alpha.md") -> str:
    output = result.outputs[relative]
    assert output is not None
    return output.decode("utf-8")


def _markdown_section(report: str, heading: str) -> str:
    match = re.search(
        rf"(?ms)^## {re.escape(heading)}\n.*?(?=^## |\Z)",
        report,
    )
    assert match is not None, f"missing section: {heading}"
    return match.group(0)


def test_status_section_refreshes_from_health() -> None:
    result = _run_report_generator()
    report = _report(result)
    health = json.loads((FIXTURE / "health/latest.json").read_text(encoding="utf-8"))
    alpha = next(row for row in health["datasets"] if row["dataset_id"] == "alpha")

    assert f"status: {alpha['status']}" in report
    assert f"last_checked: {alpha['last_checked']}" in report
    assert "**Status:** Fresh" in _markdown_section(report, "Status")
    assert "2026-08-08 at 01:02:03 UTC." in _markdown_section(
        report, "Last checked"
    )
    assert "old status" not in report.lower()


def test_hand_authored_section_preserved() -> None:
    result = _run_report_generator()
    before = (FIXTURE / "data/alpha.md").read_text(encoding="utf-8")
    after = _report(result)

    for heading in ("Quirks", "Schema", "Reproducibility"):
        assert _markdown_section(after, heading) == _markdown_section(before, heading)
    assert "QUIRK_SENTINEL_TEST_DO_NOT_REMOVE_ALPHA" in after

    # Cadence and descriptive metadata are hand-authored frontmatter. The health
    # refresh must not replace them with values from the point-in-time snapshot.
    for line in (
        "next_expected_update: every Monday",
        "schema_version: 1.0",
        "licence: Open Government Licence (Malaysia)",
        "attribution: Alpha Fixture Agency",
        "  - alpha values require normalization",
    ):
        assert line in before
        assert line in after


def test_missing_report_is_seeded_by_the_generator() -> None:
    """A promoted dataset receives a minimal generated report without fixture edits."""

    result = run_generator(
        FIXTURE,
        GENERATOR,
        ["datapulse.json", "health/latest.json", "data/beta.md"],
        OUTPUTS,
    )

    assert result.returncode == 0, result.stderr
    assert "Regenerated 2 dataset reports; skipped 0; failed 0." in result.stdout
    alpha = _report(result, "data/alpha.md")
    beta = _report(result, "data/beta.md")

    assert "dataset_id: alpha" in alpha
    assert "**Status:** Fresh" in alpha
    assert "Fixture alpha health is current." in alpha
    assert "QUIRK_SENTINEL_TEST_DO_NOT_REMOVE_ALPHA" not in alpha
    assert "QUIRK_SENTINEL_TEST_DO_NOT_REMOVE_BETA" in beta


def test_malformed_health_skips_or_fails(tmp_path: Path) -> None:
    """The harness rejects malformed health with code 2 before any report runs."""

    source = tmp_path / "malformed-source"
    shutil.copytree(FIXTURE, source)
    (source / "health/latest.json").write_text(
        '{"datasets": [{"dataset_id": "alpha"}', encoding="utf-8"
    )

    result = run_generator(
        source,
        GENERATOR,
        INPUTS,
        OUTPUTS,
        workdir_root=tmp_path / "malformed-run",
    )

    assert result.returncode == 2
    assert "unable to parse JSON" in result.stderr
    for relative in OUTPUTS:
        assert result.outputs[relative] == (FIXTURE / relative).read_bytes()


def test_deterministic_second_run() -> None:
    first, second, diff = run_generator_twice(
        FIXTURE,
        GENERATOR,
        INPUTS,
        OUTPUTS,
    )

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert all(diff[path] is True for path in OUTPUTS)


def test_does_not_touch_tracked_workspace(tmp_path: Path) -> None:
    tracked_paths = (ROOT / "data/alpha.md", ROOT / "data/beta.md")
    before_files = {
        path: path.read_bytes() if path.exists() else None for path in tracked_paths
    }
    before_stat = subprocess.run(
        ["git", "diff", "--stat", "--", "data/"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    result = run_generator(
        FIXTURE,
        GENERATOR,
        INPUTS,
        OUTPUTS,
        workdir_root=tmp_path / "isolated-report-run",
    )

    assert result.returncode == 0, result.stderr
    after_stat = subprocess.run(
        ["git", "diff", "--stat", "--", "data/"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    after_files = {
        path: path.read_bytes() if path.exists() else None for path in tracked_paths
    }
    assert after_stat == before_stat
    assert after_files == before_files
    assert result.workdir.is_relative_to(tmp_path)


@pytest.mark.parametrize(
    ("oldest", "newest", "expected"),
    [
        ("2017-03-30", "2026-12-10", "2017-03-30 to 2026-12-10"),
        (None, "2026-12-10", None),
        ("2017-03-30", None, None),
    ],
)
def test_date_range_uses_complete_snapshot(tmp_path: Path, oldest: str | None, newest: str | None, expected: str | None) -> None:
    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    health_path = source / "health/latest.json"
    health = json.loads(health_path.read_text())
    health["datasets"][0].update(oldest_date=oldest, newest_date=newest)
    health_path.write_text(json.dumps(health))
    report_path = source / "data/alpha.md"
    report_path.write_text(report_path.read_text().replace("schema_version:", "date_range: 2000-01-01 to 2000-02-01\nschema_version:"))
    result = run_generator(source, GENERATOR, INPUTS, OUTPUTS, workdir_root=tmp_path / "run")
    assert result.returncode == 0, result.stderr
    report = _report(result)
    if expected is None:
        # An incomplete snapshot has no canonical range: the stale value must go.
        assert "date_range:" not in report
    else:
        assert f"date_range: {expected}\n" in report


@pytest.mark.parametrize("existing", [True, False])
def test_last_observed_refreshes_or_is_inserted(tmp_path: Path, existing: bool) -> None:
    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    report_path = source / "data/alpha.md"
    if existing:
        report_path.write_text(report_path.read_text().replace("status: old status", "last_observed: 2000-01-01\nstatus: old status"))
    result = run_generator(source, GENERATOR, INPUTS, OUTPUTS, workdir_root=tmp_path / "run")
    assert result.returncode == 0, result.stderr
    report = _report(result)
    assert report.count("last_observed:") == 1
    assert "freshness_delta: 2 hours\nlast_observed: 2026-08-08\n" in report


@pytest.mark.parametrize(
    ("frequency", "existing", "expected"),
    [
        ("daily", "2020-01-01", "2026-12-11"),
        ("weekly", "2020-01-01T12:00:00Z", "2026-12-17"),
        ("monthly", "2020-01-01", "2027-01-09"),
        ("quarterly", "2020-01-01", "2027-03-10"),
        ("annual", "2020-01-01", "2027-12-10"),
        ("weekly", "monthly", "monthly"),
        (None, "2020-01-01", "2020-01-01"),
        ("unknown", "2020-01-01", "2020-01-01"),
    ],
)
def test_next_expected_update_uses_known_cadence_for_dates(tmp_path: Path, frequency: str | None, existing: str, expected: str) -> None:
    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    manifest_path = source / "datapulse.json"
    manifest = json.loads(manifest_path.read_text())
    if frequency is not None:
        manifest["datasets"][0]["refresh_frequency"] = frequency
    manifest_path.write_text(json.dumps(manifest))
    health_path = source / "health/latest.json"
    health = json.loads(health_path.read_text())
    health["datasets"][0]["newest_date"] = "2026-12-10"
    health_path.write_text(json.dumps(health))
    report_path = source / "data/alpha.md"
    report_path.write_text(report_path.read_text().replace("next_expected_update: every Monday", f"next_expected_update: {existing}"))
    result = run_generator(source, GENERATOR, INPUTS, OUTPUTS, workdir_root=tmp_path / "run")
    assert result.returncode == 0, result.stderr
    assert f"next_expected_update: {expected}\n" in _report(result)


MANAGED_ORDER = [
    "dataset_id", "last_checked", "status", "freshness_delta", "last_observed",
    "last_modified", "record_count", "column_count", "date_range",
    "file_size_bytes", "file_count",
]


def _front_keys(report: str) -> list[str]:
    front = report.split("\n---\n", 1)[0]
    return re.findall(r"(?m)^([A-Za-z_][A-Za-z0-9_-]*):", front)


def _stage(tmp_path: Path, alpha_front_edit=None) -> Path:
    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    if alpha_front_edit is not None:
        report_path = source / "data/alpha.md"
        report_path.write_text(alpha_front_edit(report_path.read_text()))
    return source


def _run(source: Path, tmp_path: Path) -> GeneratorRun:
    return run_generator(source, GENERATOR, INPUTS, OUTPUTS, workdir_root=tmp_path / "run")


def test_managed_keys_emitted_once_in_stable_order_before_editorial() -> None:
    report = _report(_run_report_generator())
    keys = _front_keys(report)
    managed = [key for key in keys if key in MANAGED_ORDER]

    assert len(keys) == len(set(keys))
    assert managed == [k for k in MANAGED_ORDER if k in managed]
    assert keys[: len(managed)] == managed
    assert keys[len(managed):] == [
        "next_expected_update", "schema_version", "schema_drift",
        "known_quirks", "breaking_changes", "licence", "attribution",
    ]
    assert "dataset_id: alpha\n" in report
    assert "file_size_bytes: 12345\n" in report and "file_count: 2\n" in report


def test_stale_aliases_ids_and_2029_date_are_removed(tmp_path: Path) -> None:
    source = _stage(
        tmp_path,
        lambda text: text.replace(
            "dataset_id: alpha\n",
            "id: legacy-alpha\ncontent_freshness_date: 2029-01-01\ndataset_id: dgm_alpha\n"
            "last_observed: 2020-01-01\n",
        ),
    )
    result = _run(source, tmp_path)

    assert result.returncode == 0, result.stderr
    report = _report(result)
    front = report.split("\n---\n", 1)[0]
    assert "dataset_id: alpha\n" in front
    assert "dgm_alpha" not in front and "legacy-alpha" not in front
    assert not re.search(r"(?m)^id:", front)
    assert "content_freshness_date" not in front and "2029" not in front
    assert "last_observed: 2026-08-08\n" in front


def test_duplicate_managed_keys_normalize_to_one(tmp_path: Path) -> None:
    source = _stage(
        tmp_path,
        lambda text: text.replace(
            "status: old status\n",
            "status: old status\nlast_checked: 1999-01-01T00:00:00Z\nstatus: older\n",
        ),
    )
    result = _run(source, tmp_path)

    assert result.returncode == 0, result.stderr
    keys = _front_keys(_report(result))
    assert len(keys) == len(set(keys))
    assert keys.count("last_checked") == 1 and keys.count("status") == 1
    assert "last_checked: 2026-08-08T01:02:03Z\n" in _report(result)


def test_duplicate_editorial_keys_fail_report_and_continue(tmp_path: Path) -> None:
    source = _stage(
        tmp_path,
        lambda text: text.replace("licence:", "attribution: Duplicate Agency\nlicence:"),
    )
    original = (source / "data/alpha.md").read_bytes()
    result = _run(source, tmp_path)

    assert result.returncode != 0
    assert "alpha: duplicate editorial front matter key: attribution" in result.stderr
    assert "Regenerated 1 dataset reports; skipped 0; failed 1." in result.stdout
    # The bad report is untouched; the other report was still refreshed.
    assert result.outputs["data/alpha.md"] == original
    assert "**Status:** Stale" in _report(result, "data/beta.md")


def test_nonzero_failed_count_exits_nonzero_and_zero_when_clean(tmp_path: Path) -> None:
    source = _stage(tmp_path)
    health_path = source / "health/latest.json"
    health = json.loads(health_path.read_text())
    health["datasets"].append({"dataset_id": "../escape", "status": "fresh", "last_checked": "2026-08-08T00:00:00Z"})
    health_path.write_text(json.dumps(health))
    result = _run(source, tmp_path)

    assert result.returncode != 0
    assert "Regenerated 2 dataset reports; skipped 0; failed 1." in result.stdout
    assert "invalid dataset_id" in result.stderr

    clean = _run_report_generator()
    assert clean.returncode == 0
    assert "failed 0." in clean.stdout


def test_dataset_id_must_match_manifest(tmp_path: Path) -> None:
    source = _stage(tmp_path)
    manifest_path = source / "datapulse.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["datasets"] = [entry for entry in manifest["datasets"] if entry["id"] != "beta"]
    manifest_path.write_text(json.dumps(manifest))
    result = _run(source, tmp_path)

    assert result.returncode != 0
    assert "beta: dataset_id 'beta' is not in datapulse.json" in result.stderr
    assert "failed 1." in result.stdout
    assert result.outputs["data/beta.md"] == (FIXTURE / "data/beta.md").read_bytes()
    assert "dataset_id: alpha\n" in _report(result)


def test_editorial_front_matter_preserved_verbatim_and_idempotent(tmp_path: Path) -> None:
    first = _run_report_generator()
    report = _report(first)
    original = (FIXTURE / "data/alpha.md").read_text(encoding="utf-8")

    def editorial(text: str) -> str:
        front = text.split("\n---\n", 1)[0].splitlines()
        managed = tuple(f"{key}:" for key in MANAGED_ORDER)
        return "\n".join(line for line in front[1:] if not line.startswith(managed))

    assert editorial(report) == editorial(original)

    # Re-running over the generated output changes nothing.
    source = _stage(tmp_path)
    (source / "data/alpha.md").write_text(report)
    second = _run(source, tmp_path)
    assert second.returncode == 0, second.stderr
    assert _report(second) == report
