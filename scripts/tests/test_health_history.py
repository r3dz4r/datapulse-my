from __future__ import annotations

import gzip
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WRITER = ROOT / "scripts/gen_health_history.py"
FIXTURE = ROOT / "scripts/tests/fixtures/health-history-snapshot.json"


def _snapshot(tmp_path: Path, *, count: int = 375, checked_at: str | None = None) -> Path:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if checked_at is not None:
        payload["checked_at"] = checked_at
    template = payload["datasets"][0]
    payload["datasets"] = [
        {**template, "dataset_id": f"dataset-{number:03d}", "record_count": number}
        for number in range(count)
    ]
    path = tmp_path / "latest.json"
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    return path


def _run(
    tmp_path: Path,
    snapshot: Path,
    *,
    cycle: str = "2026-08-12T18:00",
    compact: bool = False,
    retention_days: int = 90,
    now: str = "2026-08-12T18:00:05+08:00",
    archives_dir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(WRITER),
        "--snapshot",
        str(snapshot),
        "--history",
        str(tmp_path / "history.jsonl"),
        "--daily",
        str(tmp_path / "history_daily.json"),
        "--cycle",
        cycle,
        "--retention-days",
        str(retention_days),
        "--now",
        now,
    ]
    command.extend(["--archives-dir", str(archives_dir or (tmp_path / "archives"))])
    if compact:
        command.append("--compact")
    return subprocess.run(command, capture_output=True, text=True, check=False)


def _history(tmp_path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in (tmp_path / "history.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def test_history_append(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path)

    result = _run(tmp_path, snapshot)

    assert result.returncode == 0, result.stderr
    rows = _history(tmp_path)
    assert len(rows) == 375
    assert rows[0] == {
        "dataset_id": "dataset-000",
        "observed_at": "2026-08-12T10:00:05Z",
        "cycle": "2026-08-12T18:00",
        "status": "fresh",
        "freshness_signal": "content-date-parse",
        "last_modified": "2026-08-08T09:55:45Z",
        "content_date": "2026-08-12",
        "record_count": 0,
        "record_count_estimated": False,
        "http_status": 200,
        "latency_ms": None,
        "probe_outcome": "success",
        "message": "HTTP 200",
    }


def test_history_upsert_idempotent(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path)
    first = _run(tmp_path, snapshot)
    assert first.returncode == 0, first.stderr
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    payload["datasets"][0]["record_count"] = 999
    snapshot.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    second = _run(tmp_path, snapshot)

    assert second.returncode == 0, second.stderr
    rows = _history(tmp_path)
    assert len(rows) == 375
    assert next(row for row in rows if row["dataset_id"] == "dataset-000")[
        "record_count"
    ] == 999


def test_history_carries_delta_comparison_fields(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path, count=1)
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    payload["datasets"][0].update(
        {
            "url": "https://example.test/dataset-000.csv",
            "first_row_hash": "shape-v1:fixture",
            "column_count": 7,
        }
    )
    snapshot.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    result = _run(tmp_path, snapshot)

    assert result.returncode == 0, result.stderr
    row = _history(tmp_path)[0]
    assert row["url"] == "https://example.test/dataset-000.csv"
    assert row["shape_hash"] == "shape-v1:fixture"
    assert row["column_count"] == 7


def test_history_retention(tmp_path: Path) -> None:
    old_snapshot = _snapshot(tmp_path, count=2, checked_at="2026-05-01T00:00:05Z")
    old = _run(
        tmp_path,
        old_snapshot,
        cycle="2026-05-01T08:00",
        now="2026-05-01T08:00:05+08:00",
    )
    assert old.returncode == 0, old.stderr
    current_snapshot = _snapshot(tmp_path, count=2)

    compacted = _run(tmp_path, current_snapshot, compact=True, retention_days=90)

    assert compacted.returncode == 0, compacted.stderr
    assert len(_history(tmp_path)) == 2
    daily = json.loads((tmp_path / "history_daily.json").read_text(encoding="utf-8"))
    assert sum(row["observations"] for row in daily["aggregates"]) == 2
    assert {row["dataset_id"] for row in daily["aggregates"]} == {
        "dataset-000",
        "dataset-001",
    }


def test_history_compaction_shape(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path, count=1, checked_at="2026-05-01T00:00:05Z")
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    payload["datasets"][0].update(
        {
            "anomaly_detected": True,
            "first_row_hash": "shape-v1:fixture",
            "column_count": 7,
        }
    )
    snapshot.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    result = _run(tmp_path, snapshot, compact=True, retention_days=1, now="2026-05-15T00:00:05+00:00")

    assert result.returncode == 0, result.stderr
    daily = json.loads((tmp_path / "history_daily.json").read_text(encoding="utf-8"))
    assert daily["schema"] == "datapulse/v1/health-history-daily"
    assert daily["retention_days"] == 1
    aggregate = daily["aggregates"][0]
    assert set(aggregate) == {
        "dataset_id",
        "date",
        "first_observed_at",
        "last_observed_at",
        "observations",
        "status_distribution",
        "probe_outcome_distribution",
        "availability_percent",
        "record_count",
        "latency_ms",
        "latest_observation",
        "latest_successful_observation",
        "latest_successful_evaluable_observation",
    }
    assert aggregate["record_count"] == {
        "min": 0,
        "mean": 0.0,
        "max": 0,
        "samples": 1,
        "sum": 0,
    }
    assert aggregate["latency_ms"] == {"mean": None, "samples": 0, "sum": 0}
    assert aggregate["latest_observation"]["probe_outcome"] == "success"
    assert aggregate["latest_observation"]["anomaly_detected"] is True
    assert aggregate["latest_observation"]["shape_hash"] == "shape-v1:fixture"
    assert aggregate["latest_observation"]["column_count"] == 7
    # Future freshness metadata is not evidence for this historical observation.
    assert aggregate["latest_successful_evaluable_observation"] is None


def test_history_compaction_is_idempotent(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path, count=2, checked_at="2026-05-01T00:00:05Z")
    first = _run(tmp_path, snapshot, compact=True, retention_days=1)
    assert first.returncode == 0, first.stderr
    first_daily = (tmp_path / "history_daily.json").read_bytes()

    second = _run(tmp_path, snapshot, compact=True, retention_days=1)

    assert second.returncode == 0, second.stderr
    daily = json.loads((tmp_path / "history_daily.json").read_text(encoding="utf-8"))
    assert daily["compacted_cycles"] == ["2026-08-12T18:00"]
    assert sum(row["observations"] for row in daily["aggregates"]) == 2
    assert _history(tmp_path) == []
    assert (tmp_path / "history_daily.json").read_bytes() == first_daily


def test_archives_expired_rows(tmp_path: Path) -> None:
    history_path = tmp_path / "history.jsonl"
    rows = []
    for day in range(90):
        observed_at = (
            datetime(2026, 5, 19) + timedelta(days=day)
        ).strftime("%Y-%m-%dT00:00:05Z")
        rows.append(
            {
                "dataset_id": "dataset-000",
                "observed_at": observed_at,
                "cycle": observed_at[:16],
                "status": "fresh",
                "probe_outcome": "success",
                "record_count": day,
                "latency_ms": 10,
            }
        )
    history_path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    snapshot = _snapshot(tmp_path, count=1, checked_at="2026-08-16T00:00:05Z")
    archives_dir = tmp_path / "archives"

    first = _run(
        tmp_path,
        snapshot,
        cycle="2026-08-16T00:00",
        compact=True,
        retention_days=30,
        now="2026-08-16T00:00:05+00:00",
        archives_dir=archives_dir,
    )

    assert first.returncode == 0, first.stderr
    hot_rows = _history(tmp_path)
    assert len(hot_rows) == 31
    assert min(row["observed_at"] for row in hot_rows) >= "2026-07-17T00:00:00Z"
    archive_rows = []
    for archive_path in sorted(archives_dir.glob("*.jsonl.gz")):
        with gzip.open(archive_path, "rt", encoding="utf-8") as archive:
            archive_rows.extend(json.loads(line) for line in archive)
    assert len(archive_rows) == 59
    assert {row["cycle"] for row in archive_rows} == {
        row["cycle"] for row in rows if row["observed_at"] < "2026-07-17T00:00:00Z"
    }

    second = _run(
        tmp_path,
        snapshot,
        cycle="2026-08-16T00:00",
        compact=True,
        retention_days=30,
        now="2026-08-16T00:00:05+00:00",
        archives_dir=archives_dir,
    )

    assert second.returncode == 0, second.stderr
    reread_archive_rows = []
    for archive_path in sorted(archives_dir.glob("*.jsonl.gz")):
        with gzip.open(archive_path, "rt", encoding="utf-8") as archive:
            reread_archive_rows.extend(json.loads(line) for line in archive)
    assert reread_archive_rows == archive_rows


def test_history_latest_unchanged(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path)
    before = snapshot.read_bytes()

    result = _run(tmp_path, snapshot, compact=True)

    assert result.returncode == 0, result.stderr
    assert snapshot.read_bytes() == before


def _history_row(dataset_id: str, observed_at: str, probed_at: str | None) -> dict:
    row = {
        "dataset_id": dataset_id,
        "observed_at": observed_at,
        "cycle": observed_at[:16],
        "status": "fresh",
        "probe_outcome": "success",
        "record_count": 1,
        "latency_ms": 10,
    }
    if probed_at is not None:
        row["probed_at"] = probed_at
    return row


def _write_history(tmp_path: Path, rows: list[dict]) -> None:
    (tmp_path / "history.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


def _probe_counts(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "probe_counts.json").read_text(encoding="utf-8"))


def test_probe_counts_artifact_counts_probes_in_window(tmp_path: Path) -> None:
    rows = [
        _history_row("dataset-000", observed_at, observed_at)
        for observed_at in (
            "2026-08-12T06:00:05Z",
            "2026-08-09T18:00:05Z",
            "2026-07-30T18:00:05Z",
            "2026-07-10T18:00:05Z",
        )
    ]
    rows.append(_history_row("dataset-001", "2026-08-10T18:00:05Z", "2026-08-10T18:00:05Z"))
    rows.append(_history_row("dataset-002", "2026-07-10T18:00:05Z", "2026-07-10T18:00:05Z"))
    _write_history(tmp_path, rows)
    snapshot = _snapshot(tmp_path, count=2, checked_at="2026-07-01T00:00:05Z")

    result = _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00")

    assert result.returncode == 0, result.stderr
    document = _probe_counts(tmp_path)
    assert document["schema"] == "datapulse/v1/probe-counts"
    assert document["generated_at"] == "2026-08-12T18:00:05Z"
    assert document["window_days"] == 14
    assert document["counts"]["dataset-000"] == {"d1": 1, "d14": 3}
    assert document["counts"]["dataset-001"] == {"d1": 0, "d14": 1}
    assert document["counts"]["dataset-002"] == {"d1": 0, "d14": 0}


def test_probe_counts_do_not_count_carried_forward_rows(tmp_path: Path) -> None:
    """Every dataset sits in every snapshot; only real probes may be counted.

    Regression for every dataset signing the same counts: a dataset that was
    last probed weeks ago (as hansard_sittings was, on 5 Sep) appeared in every
    cycle with the snapshot's time and was counted once per cycle.
    """
    cycles = [f"2026-08-12T{hour:02d}:00:05Z" for hour in range(0, 18, 2)]
    # Anchor: history reaching past the 14-day cutoff proves window coverage.
    rows = [_history_row("anchor", "2026-07-20T00:00:05Z", "2026-07-20T00:00:05Z")]
    for observed_at in cycles:
        # Probed every cycle.
        rows.append(_history_row("busy", observed_at, observed_at))
        # Probed in the first cycle and carried forward afterwards.
        rows.append(_history_row("daily", observed_at, cycles[0]))
        # Last probed long before the window and carried forward every cycle.
        rows.append(_history_row("stuck", observed_at, "2026-07-05T02:34:56Z"))
    _write_history(tmp_path, rows)
    snapshot = _snapshot(tmp_path, count=0, checked_at="2026-07-01T00:00:05Z")

    result = _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00")

    assert result.returncode == 0, result.stderr
    counts = _probe_counts(tmp_path)["counts"]
    assert counts["busy"] == {"d1": len(cycles), "d14": len(cycles)}
    assert counts["daily"] == {"d1": 1, "d14": 1}
    assert counts["stuck"] == {"d1": 0, "d14": 0}
    assert len({(row["d1"], row["d14"]) for row in counts.values()}) == 3


def test_probe_counts_come_from_snapshot_last_checked(tmp_path: Path) -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    template = payload["datasets"][0]
    payload["checked_at"] = "2026-08-12T18:00:00Z"
    payload["datasets"] = [
        {**template, "dataset_id": "probed-now", "last_checked": "2026-08-12T17:59:40Z"},
        {**template, "dataset_id": "carried", "last_checked": "2026-07-05T02:34:56+00:00"},
        {**template, "dataset_id": "no-time"},
    ]
    snapshot = tmp_path / "latest.json"
    snapshot.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    # Anchor: history reaching past the 14-day cutoff proves window coverage.
    _write_history(
        tmp_path, [_history_row("anchor", "2026-07-20T00:00:05Z", "2026-07-20T00:00:05Z")]
    )

    result = _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00")

    assert result.returncode == 0, result.stderr
    history = [
        json.loads(line)
        for line in (tmp_path / "history.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    by_id = {row["dataset_id"]: row for row in history}
    assert by_id["probed-now"]["probed_at"] == "2026-08-12T17:59:40Z"
    assert by_id["carried"]["probed_at"] == "2026-07-05T02:34:56Z"
    assert "probed_at" not in by_id["no-time"]
    counts = _probe_counts(tmp_path)["counts"]
    assert counts["probed-now"] == {"d1": 1, "d14": 1}
    assert counts["carried"] == {"d1": 0, "d14": 0}
    assert counts["no-time"] == {"d1": None, "d14": None}


def test_probe_counts_null_a_window_holding_rows_without_probed_at(tmp_path: Path) -> None:
    """History written before probed_at existed cannot be attributed to probes."""
    _write_history(
        tmp_path,
        [
            # Legacy row: inside 14 days, outside 24 hours.
            _history_row("legacy", "2026-08-05T18:00:05Z", None),
            _history_row("legacy", "2026-08-12T12:00:05Z", "2026-08-12T12:00:05Z"),
            # Legacy row older than both windows: no effect.
            _history_row("old-legacy", "2026-07-01T18:00:05Z", None),
            _history_row("old-legacy", "2026-08-12T12:00:05Z", "2026-08-12T12:00:05Z"),
        ],
    )
    snapshot = _snapshot(tmp_path, count=0, checked_at="2026-07-01T00:00:05Z")

    result = _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00")

    assert result.returncode == 0, result.stderr
    counts = _probe_counts(tmp_path)["counts"]
    assert counts["legacy"] == {"d1": 1, "d14": None}
    assert counts["old-legacy"] == {"d1": 1, "d14": 1}


def test_probe_counts_artifact_only_written_with_compaction(tmp_path: Path) -> None:
    snapshot = _snapshot(tmp_path, count=1)

    result = _run(tmp_path, snapshot)

    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "probe_counts.json").exists()


# --- durable 14-day probe ledger -------------------------------------------


def _probe_cycle(tmp_path: Path, when: str, *, retention_days: int = 7, probed: str | None = None) -> None:
    """Run one compacting cycle in which dataset 'solo' is probed at ``probed``."""
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["checked_at"] = when
    template = payload["datasets"][0]
    payload["datasets"] = [{**template, "dataset_id": "solo", "last_checked": probed or when}]
    snapshot = tmp_path / "latest.json"
    snapshot.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    result = _run(
        tmp_path, snapshot, cycle=when[:16], compact=True,
        retention_days=retention_days, now=when,
    )
    assert result.returncode == 0, result.stderr


def _daily_probe_days(tmp_path: Path, last_day: int, *, first_day: int = 1) -> None:
    for day in range(first_day, last_day + 1):
        _probe_cycle(tmp_path, f"2026-08-{day:02d}T12:00:00Z")


def test_compaction_keeps_every_probe_in_window(tmp_path: Path) -> None:
    """16 days, one probe a day, 7-day raw retention: no prior-window probe is lost."""
    _daily_probe_days(tmp_path, 16)

    document = _probe_counts(tmp_path)
    # Cutoff is 08-02T12:00; the probe exactly at the cutoff is counted: 02..16.
    # d1 cutoff is 08-15T12:00: the probe exactly on it and the latest probe.
    assert document["counts"]["solo"] == {"d1": 2, "d14": 15}
    assert document["window_complete"] == {"d1": True, "d14": True}
    assert document["ledger"]["complete"] == {"d1": True, "d14": True}
    assert len(document["ledger"]["probes"]["solo"]) == 15
    # The raw file kept only the retention window, so the ledger did the work.
    assert len(_history(tmp_path)) <= 8


def test_probe_counts_null_until_window_is_proven(tmp_path: Path) -> None:
    _daily_probe_days(tmp_path, 10)

    document = _probe_counts(tmp_path)
    assert document["counts"]["solo"] == {"d1": 2, "d14": None}
    assert document["window_complete"] == {"d1": True, "d14": False}


def test_repeated_due_cycle_and_restart_do_not_double_count(tmp_path: Path) -> None:
    _daily_probe_days(tmp_path, 16)
    before = _probe_counts(tmp_path)["counts"]
    for _ in range(3):
        # Same cycle re-run (overlapping due cycles) and restart from the ledger.
        _probe_cycle(tmp_path, "2026-08-16T12:00:00Z")
    assert _probe_counts(tmp_path)["counts"] == before
    # A fresh process continuing from the persisted ledger still counts the window.
    _probe_cycle(tmp_path, "2026-08-17T12:00:00Z")
    assert _probe_counts(tmp_path)["counts"]["solo"] == {"d1": 2, "d14": 15}


def test_probe_counts_exact_cutoff_boundary(tmp_path: Path) -> None:
    older = _history_row("edge", "2026-07-30T00:00:00Z", "2026-07-29T18:00:04Z")
    older["cycle"] = "2026-07-30T00:00"
    _write_history(
        tmp_path,
        [
            _history_row("edge", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
            # Exactly 14 days before now: counted.
            _history_row("edge", "2026-07-29T18:00:05Z", "2026-07-29T18:00:05Z"),
            # One second older: pruned.
            older,
            # Recent observation: the ledger must be current to be complete.
            _history_row("edge", "2026-08-12T12:00:00Z", "2026-08-12T12:00:00Z"),
        ],
    )
    snapshot = _snapshot(tmp_path, count=0, checked_at="2026-07-01T00:00:05Z")

    result = _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00")

    assert result.returncode == 0, result.stderr
    document = _probe_counts(tmp_path)
    assert document["counts"]["edge"]["d14"] == 2
    assert document["ledger"]["probes"]["edge"] == [
        "2026-07-29T18:00:05+00:00",
        "2026-08-12T12:00:00+00:00",
    ]


def test_probe_counts_deduplicate_probe_times(tmp_path: Path) -> None:
    probe = "2026-08-12T10:00:00Z"
    _write_history(
        tmp_path,
        [
            _history_row("dup", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
            _history_row("dup", "2026-08-12T10:05:00Z", probe),
            _history_row("dup", "2026-08-12T12:05:00Z", probe),
            # Same instant, different offset spelling.
            _history_row("dup", "2026-08-12T14:05:00Z", "2026-08-12T18:00:00+08:00"),
        ],
    )
    snapshot = _snapshot(tmp_path, count=0, checked_at="2026-07-01T00:00:05Z")

    assert _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00").returncode == 0

    assert _probe_counts(tmp_path)["counts"]["dup"]["d14"] == 1


def test_probe_ledger_gap_resets_coverage(tmp_path: Path) -> None:
    """History that does not overlap the prior ledger cannot bridge the gap."""
    _daily_probe_days(tmp_path, 16)
    (tmp_path / "history.jsonl").unlink()
    (tmp_path / "history_daily.json").unlink()
    # Next run happens long after the ledger was generated: rows do not overlap.
    _probe_cycle(tmp_path, "2026-08-30T12:00:00Z")

    document = _probe_counts(tmp_path)
    # One lone row proves neither window: unproven means null, not a partial 1.
    assert document["counts"]["solo"] == {"d1": None, "d14": None}
    assert document["window_complete"] == {"d1": False, "d14": False}


def test_probe_counts_ignore_corrupt_prior_ledger(tmp_path: Path) -> None:
    (tmp_path / "probe_counts.json").write_text('{"ledger": 3}', encoding="utf-8")
    _probe_cycle(tmp_path, "2026-08-12T12:00:00Z")

    document = _probe_counts(tmp_path)
    assert document["counts"]["solo"] == {"d1": None, "d14": None}


def test_legacy_missing_probed_at_stays_null_with_ledger(tmp_path: Path) -> None:
    _write_history(
        tmp_path,
        [
            _history_row("legacy", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
            _history_row("legacy", "2026-08-05T18:00:05Z", None),
            _history_row("legacy", "2026-08-12T12:00:05Z", "2026-08-12T12:00:05Z"),
        ],
    )
    snapshot = _snapshot(tmp_path, count=0, checked_at="2026-07-01T00:00:05Z")
    assert _run(tmp_path, snapshot, compact=True, now="2026-08-12T18:00:05+00:00").returncode == 0
    assert _probe_counts(tmp_path)["counts"]["legacy"] == {"d1": 1, "d14": None}

    # The gap is remembered in the ledger after the raw legacy row is compacted away.
    (tmp_path / "history.jsonl").write_text("", encoding="utf-8")
    assert _run(tmp_path, snapshot, compact=True, now="2026-08-13T18:00:05+00:00").returncode == 0
    assert _probe_counts(tmp_path)["counts"]["legacy"]["d14"] is None


def test_probe_count_consumers_read_unchanged_fields(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_attestations

    _daily_probe_days(tmp_path, 16)
    document = _probe_counts(tmp_path)
    assert document["schema"] == "datapulse/v1/probe-counts"
    assert document["window_days"] == 14
    assert gen_attestations.probe_counts_for_dataset(document["counts"], "solo") == (15, 2)


# --- observation lag, covers_to and flag/null agreement ---------------------


def _compact_at(tmp_path: Path, now: str) -> dict:
    snapshot = _snapshot(tmp_path, count=0, checked_at="2026-07-01T00:00:05Z")
    assert _run(tmp_path, snapshot, compact=True, now=now).returncode == 0
    return _probe_counts(tmp_path)


def test_lag_constant_is_36_hours() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_health_history

    assert gen_health_history.PROBE_COUNTS_MAX_OBSERVATION_LAG == timedelta(hours=36)


def test_stale_snapshot_is_incomplete_with_null_counts(tmp_path: Path) -> None:
    _write_history(
        tmp_path,
        [
            _history_row("a", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
            _history_row("a", "2026-08-05T00:00:00Z", "2026-08-05T00:00:00Z"),
        ],
    )
    document = _compact_at(tmp_path, "2026-08-12T18:00:05+00:00")
    assert document["counts"]["a"] == {"d1": None, "d14": None}
    assert document["window_complete"] == {"d1": False, "d14": False}
    assert document["ledger"]["covers_to"] == "2026-08-05T00:00:00+00:00"


def test_zero_rows_never_completes_with_zero_counts(tmp_path: Path) -> None:
    document = _compact_at(tmp_path, "2026-08-12T18:00:05+00:00")
    assert document["counts"] == {}
    assert document["window_complete"] == {"d1": False, "d14": False}
    assert document["ledger"]["covers_from"] is None
    assert document["ledger"]["covers_to"] is None


def test_observation_lag_boundary_is_inclusive_at_36_hours(tmp_path: Path) -> None:
    rows = [
        _history_row("a", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
        # Exactly 36 hours before now.
        _history_row("a", "2026-08-11T06:00:05Z", "2026-08-11T06:00:05Z"),
    ]
    _write_history(tmp_path, rows)
    inside = _compact_at(tmp_path, "2026-08-12T18:00:05+00:00")
    assert inside["window_complete"] == {"d1": True, "d14": True}
    assert inside["counts"]["a"] == {"d1": 0, "d14": 1}

    # One second later the newest observation is 36h01s old.
    _write_history(tmp_path, rows)
    (tmp_path / "probe_counts.json").unlink()
    outside = _compact_at(tmp_path, "2026-08-12T18:00:06+00:00")
    assert outside["window_complete"] == {"d1": False, "d14": False}
    assert outside["counts"]["a"] == {"d1": None, "d14": None}


def test_prior_covers_to_is_read_and_stale_when_no_new_rows(tmp_path: Path) -> None:
    _daily_probe_days(tmp_path, 16)
    first = _probe_counts(tmp_path)
    assert first["ledger"]["covers_to"] == "2026-08-16T12:00:00+00:00"
    # No new rows and 3 days later: proof carried over but now too old.
    (tmp_path / "history.jsonl").write_text("", encoding="utf-8")
    later = _compact_at(tmp_path, "2026-08-19T12:00:00+00:00")
    assert later["ledger"]["covers_to"] == "2026-08-16T12:00:00+00:00"
    assert later["window_complete"] == {"d1": False, "d14": False}
    assert later["counts"]["solo"] == {"d1": None, "d14": None}


def test_unattributed_dataset_makes_global_flag_false(tmp_path: Path) -> None:
    _write_history(
        tmp_path,
        [
            _history_row("ok", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
            _history_row("ok", "2026-08-12T12:00:05Z", "2026-08-12T12:00:05Z"),
            _history_row("gap", "2026-08-05T18:00:05Z", None),
            _history_row("gap", "2026-08-12T12:00:05Z", "2026-08-12T12:00:05Z"),
        ],
    )
    document = _compact_at(tmp_path, "2026-08-12T18:00:05+00:00")
    assert document["counts"]["gap"] == {"d1": 1, "d14": None}
    assert document["counts"]["ok"] == {"d1": 1, "d14": 1}
    # d14 holds an unattributed row for one dataset: the flag must say so.
    assert document["window_complete"] == {"d1": True, "d14": False}
    assert document["ledger"]["complete"] == document["window_complete"]


def test_unattributed_inside_d1_makes_both_flags_false(tmp_path: Path) -> None:
    _write_history(
        tmp_path,
        [
            _history_row("ok", "2026-07-20T00:00:00Z", "2026-07-20T00:00:00Z"),
            _history_row("gap", "2026-08-12T12:00:05Z", None),
        ],
    )
    document = _compact_at(tmp_path, "2026-08-12T18:00:05+00:00")
    assert document["counts"]["gap"] == {"d1": None, "d14": None}
    assert document["window_complete"] == {"d1": False, "d14": False}
    for counts in document["counts"].values():
        assert (counts["d1"] is None) <= (not document["window_complete"]["d1"])
