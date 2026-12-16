from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from scripts.gen_public_summary import GenerationError, STATUS_KEYS, generate

ROOT = Path(__file__).resolve().parents[2]
SCHEDULE_FILES = ("README.md", "scripts/templates/README.md.tmpl", "docs/one-pager.md", "docs/datapulse-intro.md", "docs/datapulse-intro.html")
SENTENCE = "It observes Malaysia's official open datasets — those published through data.gov.my, Bank Negara Malaysia, DOSM, the Department of Environment, the Ministry of Health, KPDN and MET Malaysia — on a published tiered schedule (15 minutes for realtime sources, 24 hours for daily sources, 7 days for weekly to quarterly sources, and 30 days for annual or as-required sources) and publishes machine-readable evidence about each one:"


@pytest.mark.parametrize("path", (*SCHEDULE_FILES, "PRIVACY.md", "AGENTS.md"))
def test_no_continuous_observation_claims(path: str) -> None:
    content = (ROOT / path).read_text().lower()
    for phrase in ("continuously observes", "continuously watches", "continuously verified", "continuously probed"):
        assert phrase not in content


@pytest.mark.parametrize("path", SCHEDULE_FILES)
def test_schedule_wording(path: str) -> None:
    content = (ROOT / path).read_text()
    for phrase in ("published tiered schedule", "15 minutes", "24 hours", "7 days", "30 days"):
        assert phrase in content


def test_canonical_and_other_wording() -> None:
    for path in ("README.md", "docs/one-pager.md"):
        assert SENTENCE in (ROOT / path).read_text()
    assert "independently observed catalogue" in (ROOT / "PRIVACY.md").read_text()
    assert "probed on a published tiered schedule" in (ROOT / "AGENTS.md").read_text()


def _fixture(root: Path, rows: list[dict]) -> None:
    statuses = {key: 0 for key in STATUS_KEYS}
    statuses["fresh"] = len(rows)
    health = {"checked_at": "2026-01-02T00:00:00Z", "_trust_summary": {"checked_at": "2026-01-10T00:00:00Z", "datasets_total": len(rows), "by_status": statuses}, "datasets": rows}
    (root / "health").mkdir()
    (root / "health/latest.json").write_text(json.dumps(health))
    (root / "mcp.json").write_text(json.dumps({"tools": []}))


def test_observation_age_and_schema(tmp_path: Path) -> None:
    _fixture(tmp_path, [{"last_checked": "2026-01-10T00:00:00Z"}, {"last_checked": "2026-01-09T00:00:00Z"}, {"last_checked": "2026-01-03T00:00:00Z"}, {"last_checked": "2026-01-02T00:00:00Z"}, {}, {"last_checked": "invalid"}])
    generate(tmp_path)
    summary = json.loads((tmp_path / "datapulse_summary.json").read_text())
    assert summary["observation_age"] == {"datasets_measured": 4, "datasets_missing_last_checked": 2, "median_hours": 96.0, "p75_hours": 168.0, "max_hours": 192.0, "within_24h_datasets": 2, "older_than_7d_datasets": 1}
    jsonschema.validate(summary, json.loads((ROOT / "datapulse_summary.schema.json").read_text()))


def test_uncomputable_age_fails_closed(tmp_path: Path) -> None:
    _fixture(tmp_path, [{}, {"last_checked": "invalid"}])
    with pytest.raises(GenerationError):
        generate(tmp_path)


def test_reference_fallback_and_invalid_reference(tmp_path: Path) -> None:
    _fixture(tmp_path, [{"last_checked": "2026-01-01T00:00:00Z"}])
    path = tmp_path / "health/latest.json"
    health = json.loads(path.read_text())
    del health["_trust_summary"]["checked_at"]
    path.write_text(json.dumps(health))
    generate(tmp_path)
    summary = json.loads((tmp_path / "datapulse_summary.json").read_text())
    assert summary["source_checked_at"] == "2026-01-02T00:00:00Z"
    assert summary["observation_age"]["median_hours"] == 24.0
    health["_trust_summary"]["checked_at"] = "invalid"
    path.write_text(json.dumps(health))
    with pytest.raises(GenerationError):
        generate(tmp_path)
