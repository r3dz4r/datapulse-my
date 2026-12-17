from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from gen_drift import read_history
from gen_trends import _daily_evaluable_rows
from scripts.gen_health_history import (
    DAILY_DETAIL_DAYS,
    DAILY_RETENTION_DAYS,
    DAILY_SCHEMA,
    compact_upserted_history,
)

NOW = datetime(2026, 12, 16, tzinfo=UTC)


def _row(dataset_id: str, days_old: int) -> dict:
    day = (NOW.date() - timedelta(days=days_old)).isoformat()
    evidence = {"observed_at": f"{day}T00:00:00Z", "cycle": f"{day}T00:00", "record_count": days_old, "probe_outcome": "success", "content_date": f"{day}T00:00:00Z"}
    return {
        "dataset_id": dataset_id,
        "date": day,
        "observations": 3,
        "record_count": {"sum": 42, "samples": 3},
        "latest_observation": evidence,
        "latest_successful_observation": evidence.copy(),
        "latest_successful_evaluable_observation": evidence.copy(),
    }


def test_retention_preserves_recent_detail_and_drift_baseline(tmp_path: Path) -> None:
    recent = _row("a", DAILY_DETAIL_DAYS)
    baseline = _row("a", DAILY_DETAIL_DAYS + 1)
    old = _row("a", DAILY_DETAIL_DAYS + 2)
    other = _row("b", DAILY_DETAIL_DAYS + 3)
    boundary = _row("b", DAILY_RETENTION_DAYS)
    expired = _row("a", DAILY_RETENTION_DAYS + 1)
    cycles = [f'{row["date"]}T00:00' for row in (recent, boundary, expired)]
    daily_path = tmp_path / "daily.json"
    daily_path.write_text(json.dumps({"schema": DAILY_SCHEMA, "aggregates": [old, recent, expired, baseline, other, boundary], "compacted_cycles": cycles}), encoding="utf-8")
    history_path = tmp_path / "history.jsonl"

    def compact() -> dict:
        return compact_upserted_history(history_path, [], daily_path, retention_days=7, archives_dir=tmp_path / "archives", now=NOW)[0]

    document = compact()
    rows = {(row["dataset_id"], row["date"]): row for row in document["aggregates"]}
    assert rows[("a", recent["date"])] == recent
    assert rows[("a", baseline["date"])] == {key: value for key, value in baseline.items() if key != "latest_successful_observation"}
    assert rows[("a", old["date"])] == {key: value for key, value in old.items() if not key.startswith("latest_")}
    assert rows[("b", other["date"])]["latest_observation"] == other["latest_observation"]
    assert "latest_observation" not in rows[("b", boundary["date"])]
    assert ("a", expired["date"]) not in rows
    assert document["compacted_cycles"] == sorted(cycles[:2])

    daily_path.write_text(json.dumps(document), encoding="utf-8")
    assert compact() == document
    evaluable = _daily_evaluable_rows(daily_path, generated_at=None, within_window=False)
    assert {row["dataset_id"]: row["observed_at"] for row in evaluable}["b"] == other["latest_successful_evaluable_observation"]["observed_at"]
    observations = read_history(history_path, generated_at=NOW, daily=daily_path)
    assert observations["a"][0]["observed_at"] == baseline["latest_observation"]["observed_at"]
    assert observations["a"][0]["_in_window"] is False


def test_compact_cli_writes_single_line_json(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"checked_at": "2026-12-16T12:00:00Z", "datasets": []}), encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"datasets": []}', encoding="utf-8")
    daily = tmp_path / "daily.json"
    result = subprocess.run([
        sys.executable, str(ROOT / "scripts/gen_health_history.py"),
        "--snapshot", str(snapshot), "--manifest", str(manifest),
        "--history", str(tmp_path / "history.jsonl"), "--daily", str(daily),
        "--archives-dir", str(tmp_path / "archives"), "--compact", "--now", NOW.isoformat(),
    ], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    content = daily.read_text(encoding="utf-8")
    assert content.startswith('{"schema"')
    assert content.endswith("\n") and "\n" not in content[:-1]
    assert content == json.dumps(json.loads(content), ensure_ascii=False, separators=(",", ":")) + "\n"
