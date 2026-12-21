"""Deterministic tests for per-dataset freshness trends."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("gen_trends", ROOT / "scripts/gen_trends.py")
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _row(dataset_id: str, day: int, staleness: int, **extra: object) -> dict:
    observed_day = 10 + day
    content_day = observed_day - staleness
    return {
        "dataset_id": dataset_id,
        "observed_at": f"2026-08-{observed_day:02d}T12:00:00Z",
        "cycle": f"2026-08-{observed_day:02d}T20:00",
        "status": extra.pop("status", "fresh"),
        "probe_outcome": "success",
        "content_date": f"2026-08-{content_day:02d}T12:00:00Z",
        # Each fixture day is its own probe unless a test overrides probed_at.
        "probed_at": f"2026-08-{observed_day:02d}T11:59:00Z",
        **extra,
    }


def _history(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "history.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def _daily(tmp_path: Path, aggregates: list[dict]) -> Path:
    path = tmp_path / "history_daily.json"
    path.write_text(json.dumps({"schema": "datapulse/v1/health-history-daily", "aggregates": aggregates}), encoding="utf-8")
    return path


def _daily_evaluable(dataset_id: str, day: int, staleness: int, **extra: object) -> dict:
    observed_day = 10 + day
    return {
        "dataset_id": dataset_id,
        "date": f"2026-08-{observed_day:02d}",
        "latest_successful_evaluable_observation": {
            "observed_at": f"2026-08-{observed_day:02d}T12:00:00Z",
            "status": extra.pop("status", "fresh"),
            "probe_outcome": extra.pop("probe_outcome", "success"),
            "content_date": f"2026-08-{observed_day - staleness:02d}T12:00:00Z",
            **extra,
        },
    }


def _manifest() -> dict:
    return {
        "datasets": [
            {"id": "down", "name": "Down", "refresh_frequency": "daily"},
            {"id": "up", "name": "Up", "refresh_frequency": "daily"},
            {"id": "flat", "name": "Flat", "refresh_frequency": "daily"},
            {"id": "short", "name": "Short", "refresh_frequency": "daily"},
        ]
    }


def test_classifies_deteriorating_recovering_stable_and_insufficient(tmp_path: Path) -> None:
    rows = [
        *[_row("down", day, value, status="aging") for day, value in enumerate([2, 3, 4])],
        *[_row("up", day, value) for day, value in enumerate([4, 2, 0])],
        *[_row("flat", day, value) for day, value in enumerate([1, 1, 1])],
        *[_row("short", day, value) for day, value in enumerate([1, 2])],
    ]
    result = MODULE.generate(
        _manifest(), _history(tmp_path, rows), MODULE.parse_time("2026-08-12T12:00:00Z")
    )
    by_id = {row["dataset_id"]: row for row in result["datasets"]}

    assert by_id["down"]["trend"] == "deteriorating"
    assert by_id["down"]["slope_days_per_week"] == 7.0
    assert by_id["up"]["trend"] == "recovering"
    assert by_id["up"]["slope_days_per_week"] == -14.0
    assert by_id["flat"]["trend"] == "stable"
    assert by_id["short"]["trend"] == "insufficient_data"
    assert by_id["short"]["slope_days_per_week"] is None
    assert result["summary"]["by_trend"] == {
        "deteriorating": 1,
        "recovering": 1,
        "stable": 1,
        "insufficient_data": 1,
    }


def test_increasing_but_on_time_is_stable(tmp_path: Path) -> None:
    manifest = {"datasets": [{"id": "monthly", "name": "Monthly", "refresh_frequency": "monthly"}]}
    rows = [_row("monthly", day, value) for day, value in enumerate([2, 3, 4])]
    result = MODULE.generate(
        manifest, _history(tmp_path, rows), MODULE.parse_time("2026-08-12T12:00:00Z")
    )
    row = result["datasets"][0]
    assert row["slope_days_per_day"] == 1.0
    assert row["trend"] == "stable"
    assert "remains on time" in row["reason"]


def test_reliability_grades_and_anomaly_rate(tmp_path: Path) -> None:
    manifest = {"datasets": [{"id": "x", "name": "X", "refresh_frequency": "daily"}]}
    rows = [
        _row("x", 0, 0, anomaly_detected=False),
        _row("x", 1, 1, anomaly_detected=True),
        _row("x", 2, 3),
        _row("x", 3, 4, anomaly_detected=True, status="aging"),
    ]
    result = MODULE.generate(
        manifest, _history(tmp_path, rows), MODULE.parse_time("2026-08-13T12:00:00Z")
    )
    row = result["datasets"][0]
    assert row["publish_on_time_pct"] == 50.0
    assert row["reliability_grade"] == "D"
    assert row["reliability_sample_days"] == 4
    assert row["anomaly_rate_pct"] == 66.7
    assert row["anomaly_sample_days"] == 3
    assert MODULE.reliability_grade(95) == "A"
    assert MODULE.reliability_grade(85) == "B"
    assert MODULE.reliability_grade(70) == "C"
    assert MODULE.reliability_grade(50) == "D"
    assert MODULE.reliability_grade(49.9) == "F"
    assert MODULE.reliability_grade(None) == "insufficient_data"


def test_daily_dedup_uses_latest_successful_evaluable_row(tmp_path: Path) -> None:
    rows = [
        _row("x", 0, 0),
        {**_row("x", 0, 2), "observed_at": "2026-08-10T20:00:00Z"},
        {**_row("x", 1, 2), "probe_outcome": "error"},
    ]
    daily = MODULE.latest_daily_rows(
        _history(tmp_path, rows), generated_at=MODULE.parse_time("2026-08-11T23:00:00Z")
    )
    assert len(daily["x"]) == 1
    assert daily["x"][0]["_staleness_days"] == 2 + 8 / 24


def test_daily_older_evidence_is_used_and_raw_wins_same_day(tmp_path: Path) -> None:
    history = _history(tmp_path, [_row("x", 2, 0)])
    _daily(tmp_path, [
        _daily_evaluable("x", 0, 0),
        _daily_evaluable("x", 1, 1),
        _daily_evaluable("x", 2, 99),
    ])
    result = MODULE.generate(
        {"datasets": [{"id": "x", "name": "X", "refresh_frequency": "daily"}]},
        history,
        MODULE.parse_time("2026-08-12T12:00:00Z"),
    )["datasets"][0]
    assert result["trend_sample_days"] == 3
    assert result["latest_staleness_days"] == 0.0
    assert result["trend"] == "stable"


def test_compacted_daily_history_sets_history_end_and_generation_time(tmp_path: Path) -> None:
    history = _history(tmp_path, [])
    _daily(tmp_path, [
        _daily_evaluable("x", 0, 2),
        _daily_evaluable("x", 1, 1),
        _daily_evaluable("x", 2, 0),
    ])

    expected_end = MODULE.parse_time("2026-08-12T12:00:00Z")
    assert MODULE.history_end(history) == expected_end

    result = MODULE.generate(
        {"datasets": [{"id": "x", "name": "X", "refresh_frequency": "daily"}]},
        history,
    )
    assert result["generated_at"] == "2026-08-12T12:00:00Z"
    assert result["datasets"][0]["trend_sample_days"] == 3


def test_history_end_rejects_empty_or_invalid_raw_and_daily_history(tmp_path: Path) -> None:
    history = _history(tmp_path, [])
    _daily(tmp_path, [
        {"dataset_id": "legacy", "date": "2026-08-10", "record_count": {"mean": 1}},
        {
            "dataset_id": "invalid",
            "latest_successful_evaluable_observation": {
                "observed_at": "not-a-timestamp",
                "probe_outcome": "success",
                "content_date": "2026-08-10",
            },
        },
    ])

    with pytest.raises(ValueError, match="history contains no valid observed_at timestamps"):
        MODULE.history_end(history)


def test_legacy_and_failed_daily_evidence_are_not_freshness_evaluable(tmp_path: Path) -> None:
    history = _history(tmp_path, [])
    _daily(tmp_path, [
        {"dataset_id": "legacy", "date": "2026-08-10", "record_count": {"mean": 1}},
        {"dataset_id": "failed", "date": "2026-08-10", "latest_successful_evaluable_observation": {"observed_at": "2026-08-10T12:00:00Z", "probe_outcome": "timeout", "content_date": "2026-08-10"}},
    ])
    result = MODULE.generate(
        {"datasets": [{"id": "legacy", "name": "Legacy", "refresh_frequency": "daily"}, {"id": "failed", "name": "Failed", "refresh_frequency": "daily"}]},
        history,
        MODULE.parse_time("2026-08-12T12:00:00Z"),
    )
    assert all(row["trend"] == "insufficient_data" for row in result["datasets"])


def test_cli_writes_complete_artifact_and_skips_malformed_lines(tmp_path: Path) -> None:
    manifest = tmp_path / "datapulse.json"
    manifest.write_text(
        json.dumps({"datasets": [{"id": "x", "name": "X", "refresh_frequency": "daily"}]}),
        encoding="utf-8",
    )
    history = _history(tmp_path, [_row("x", day, value) for day, value in enumerate([0, 1, 2])])
    with history.open("a", encoding="utf-8") as output:
        output.write("not-json\n")
    destination = tmp_path / "health/trends.json"

    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/gen_trends.py"),
            "--manifest",
            str(manifest),
            "--history",
            str(history),
            "--output",
            str(destination),
            "--now",
            "2026-08-12T12:00:00Z",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(destination.read_text(encoding="utf-8"))
    assert payload["schema"] == "datapulse/v1/dataset-trends"
    assert payload["generated_at"] == "2026-08-12T12:00:00Z"
    assert payload["summary"]["datasets_total"] == 1
    first = destination.read_bytes()
    assert completed.returncode == 0
    second = subprocess.run(completed.args, capture_output=True, text=True, check=False)
    assert second.returncode == 0, second.stderr
    assert destination.read_bytes() == first


def _grade_manifest() -> dict:
    return {"datasets": [{"id": "x", "name": "X", "refresh_frequency": "daily"}]}


def test_one_repeated_probe_is_not_reliability_evidence(tmp_path: Path) -> None:
    """Five snapshot days all carrying one old probe: trend yes, grade no."""
    rows = [
        _row("x", day, 1, probed_at="2026-08-10T01:00:00Z") for day in range(5)
    ]
    result = MODULE.generate(
        _grade_manifest(), _history(tmp_path, rows), MODULE.parse_time("2026-08-14T12:00:00Z")
    )
    row = result["datasets"][0]
    assert row["trend_sample_days"] == 5
    assert row["trend"] == "stable"
    assert row["distinct_probe_days"] == 1
    assert row["last_probed_at"] == "2026-08-10T01:00:00Z"
    assert row["reliability_grade"] == "insufficient_data"
    assert row["publish_on_time_pct"] is None
    assert row["reliability_sample_days"] == 0


def test_three_genuine_probes_support_a_grade(tmp_path: Path) -> None:
    rows = [_row("x", day, 1) for day in range(3)]
    result = MODULE.generate(
        _grade_manifest(), _history(tmp_path, rows), MODULE.parse_time("2026-08-12T12:00:00Z")
    )
    row = result["datasets"][0]
    assert row["distinct_probe_days"] == 3
    assert row["last_probed_at"] == "2026-08-12T11:59:00Z"
    assert row["publish_on_time_pct"] == 100.0
    assert row["reliability_grade"] == "A"
    assert row["reliability_sample_days"] == 3


def test_two_probe_days_are_below_the_threshold(tmp_path: Path) -> None:
    rows = [
        _row("x", 0, 1),
        _row("x", 1, 1),
        _row("x", 2, 1, probed_at="2026-08-11T11:59:00Z"),
        _row("x", 3, 1, probed_at="2026-08-11T11:59:00Z"),
    ]
    result = MODULE.generate(
        _grade_manifest(), _history(tmp_path, rows), MODULE.parse_time("2026-08-13T12:00:00Z")
    )
    row = result["datasets"][0]
    assert row["distinct_probe_days"] == 2
    assert row["reliability_grade"] == "insufficient_data"
    assert row["publish_on_time_pct"] is None
    assert row["trend_sample_days"] == 4


def test_missing_probed_at_is_reported_not_graded(tmp_path: Path) -> None:
    rows = []
    for day in range(4):
        row = _row("x", day, 1)
        del row["probed_at"]
        rows.append(row)
    result = MODULE.generate(
        _grade_manifest(), _history(tmp_path, rows), MODULE.parse_time("2026-08-13T12:00:00Z")
    )
    row = result["datasets"][0]
    assert row["trend"] == "stable"
    assert row["distinct_probe_days"] == 0
    assert row["last_probed_at"] is None
    assert row["probed_at_missing_days"] == 4
    assert row["reliability_grade"] == "insufficient_data"
    assert row["publish_on_time_pct"] is None


def test_compacted_daily_evidence_retains_probed_at(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_health_history

    kept = gen_health_history.evidence_row(_row("x", 0, 1))
    assert kept["probed_at"] == "2026-08-10T11:59:00Z"

    aggregates = [
        _daily_evaluable("x", day, 1, probed_at=f"2026-08-{10 + day:02d}T11:59:00Z")
        for day in range(3)
    ]
    history = _history(tmp_path, [])
    daily = _daily(tmp_path, aggregates)
    result = MODULE.generate(
        _grade_manifest(), history, MODULE.parse_time("2026-08-12T12:00:00Z"), daily
    )
    row = result["datasets"][0]
    assert row["distinct_probe_days"] == 3
    assert row["last_probed_at"] == "2026-08-12T11:59:00Z"
    assert row["reliability_grade"] == "A"
    assert result["methodology"]["reliability_minimum_distinct_probe_days"] == 3


def _grade(tmp_path: Path, rows: list[dict], now: str, daily: Path | None = None) -> dict:
    result = MODULE.generate(
        _grade_manifest(), _history(tmp_path, rows), MODULE.parse_time(now), daily
    )
    return result["datasets"][0]


def test_out_of_window_carried_probe_cannot_supply_a_probe_day(tmp_path: Path) -> None:
    """A 27-day-old probe carried in a recent row is not reliability evidence."""
    rows = [
        _row("x", 0, 1, probed_at="2026-07-17T08:00:00Z"),  # ~27d before generated_at
        _row("x", 1, 1, probed_at="2026-07-17T08:00:00Z"),
        _row("x", 2, 1),
        _row("x", 3, 1),
    ]
    row = _grade(tmp_path, rows, "2026-08-13T12:00:00Z")
    assert row["distinct_probe_days"] == 2
    assert row["last_probed_at"] == "2026-08-13T11:59:00Z"
    assert row["reliability_grade"] == "insufficient_data"
    assert row["publish_on_time_pct"] is None
    assert row["reliability_sample_days"] == 0


def test_window_boundaries_are_inclusive_and_future_probes_excluded(tmp_path: Path) -> None:
    rows = [
        # Exactly generated_at - 14d: counted.
        _row("x", 0, 1, probed_at="2026-07-30T12:00:00Z"),
        _row("x", 1, 1, probed_at="2026-07-30T11:59:59Z"),  # one second too old
        _row("x", 2, 1, probed_at="2026-08-12T12:00:00Z"),
        # Probe after its own observation: impossible, not evidence.
        _row("x", 3, 1, probed_at="2026-08-13T12:00:01Z"),
    ]
    row = _grade(tmp_path, rows, "2026-08-13T12:00:00Z")
    # Day 0 (exactly window_start) and day 2 count; too-old and future probes do not.
    assert row["distinct_probe_days"] == 2


def test_probe_equal_to_generated_at_counts(tmp_path: Path) -> None:
    rows = [_row("x", day, 1) for day in range(2)]
    rows.append(_row("x", 2, 1, probed_at="2026-08-12T12:00:00Z"))
    row = _grade(tmp_path, rows, "2026-08-12T12:00:00Z")
    assert row["distinct_probe_days"] == 3
    assert row["reliability_grade"] == "A"


def test_partial_missing_probed_at_makes_reliability_non_evaluable(tmp_path: Path) -> None:
    rows = [_row("x", day, 1) for day in range(4)]
    del rows[1]["probed_at"]
    rows[2]["probed_at"] = "not a time"
    row = _grade(tmp_path, rows, "2026-08-13T12:00:00Z")
    assert row["distinct_probe_days"] == 2
    assert row["probed_at_missing_days"] == 2
    assert row["reliability_grade"] == "insufficient_data"
    assert row["publish_on_time_pct"] is None
    assert row["reliability_sample_days"] == 0

    only_one = [_row("x", day, 1) for day in range(5)]
    del only_one[0]["probed_at"]
    row = _grade(tmp_path, only_one, "2026-08-14T12:00:00Z")
    assert row["distinct_probe_days"] == 4  # plenty of probe days, still not graded
    assert row["reliability_grade"] == "insufficient_data"
    assert row["publish_on_time_pct"] is None
    assert row["reliability_sample_days"] == 0
    assert row["probed_at_missing_days"] == 1


def test_one_reliability_sample_per_probe_day(tmp_path: Path) -> None:
    """Two probes on one calendar day are one sample; on-time uses daily samples."""
    rows = [
        _row("x", 0, 1, probed_at="2026-08-10T01:00:00Z"),
        _row("x", 1, 5, probed_at="2026-08-10T09:00:00Z"),  # same day, different probe, late
        _row("x", 2, 1, probed_at="2026-08-12T01:00:00Z"),
        _row("x", 3, 1, probed_at="2026-08-13T01:00:00Z"),
    ]
    row = _grade(tmp_path, rows, "2026-08-13T12:00:00Z")
    assert row["distinct_probe_days"] == 3
    assert row["reliability_sample_days"] == row["distinct_probe_days"] == 3
    # The first observation of the 08-10 probe day (staleness 1) is the sample.
    assert row["publish_on_time_pct"] == 100.0
    assert row["reliability_grade"] == "A"


def test_daily_samples_set_publish_on_time_pct(tmp_path: Path) -> None:
    rows = [
        _row("x", 0, 1),
        _row("x", 1, 1),
        _row("x", 2, 6),  # beyond 1.5 * daily cadence
        _row("x", 3, 6),
    ]
    row = _grade(tmp_path, rows, "2026-08-13T12:00:00Z")
    assert row["reliability_sample_days"] == row["distinct_probe_days"] == 4
    assert row["publish_on_time_pct"] == 50.0


def test_compaction_to_daily_to_trends_grading_path(tmp_path: Path) -> None:
    """Real compaction output, not hand-built aggregates, feeds gen_trends."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_health_history

    source = tmp_path / "source"
    source.mkdir()
    fixture = json.loads(
        (ROOT / "scripts/tests/fixtures/health-history-snapshot.json").read_text(encoding="utf-8")
    )
    template = fixture["datasets"][0]
    history = source / "history.jsonl"
    daily_path = source / "history_daily.json"
    for day in range(1, 11):
        checked = f"2026-08-{day:02d}T12:00:00Z"
        fixture["checked_at"] = checked
        fixture["datasets"] = [
            {
                **template,
                "dataset_id": "x",
                "last_checked": f"2026-08-{day:02d}T11:59:00Z",
                "last_modified": f"2026-08-{day:02d}T00:00:00Z",
                "content_freshness_date": f"2026-08-{day:02d}",
            }
        ]
        snapshot = source / "latest.json"
        snapshot.write_text(json.dumps(fixture) + "\n", encoding="utf-8")
        completed = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts/gen_health_history.py"),
                "--snapshot", str(snapshot), "--history", str(history),
                "--daily", str(daily_path), "--cycle", checked[:16],
                "--retention-days", "3", "--now", checked, "--compact",
                "--archives-dir", str(source / "archives"),
            ],
            capture_output=True, text=True, check=False,
        )
        assert completed.returncode == 0, completed.stderr
    aggregates = json.loads(daily_path.read_text(encoding="utf-8"))["aggregates"]
    retained = [
        a["latest_successful_evaluable_observation"]
        for a in aggregates
        if a.get("dataset_id") == "x" and a.get("latest_successful_evaluable_observation")
    ]
    assert retained and all(item.get("probed_at") for item in retained)
    assert gen_health_history.evidence_row  # contract stays public

    result = MODULE.generate(
        _grade_manifest(), history, MODULE.parse_time("2026-08-10T12:00:00Z"), daily_path
    )
    row = result["datasets"][0]
    assert row["distinct_probe_days"] >= 3
    assert row["probed_at_missing_days"] == 0
    assert row["reliability_sample_days"] == row["distinct_probe_days"]
    assert row["reliability_grade"] != "insufficient_data"
    assert row["publish_on_time_pct"] is not None
