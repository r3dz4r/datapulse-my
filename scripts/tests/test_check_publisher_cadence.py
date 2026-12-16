#!/usr/bin/env python3
"""Exercise the publisher cadence command with offline fixtures."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from scripts import check_publisher_cadence as gate


@pytest.mark.parametrize(("declared", "publisher"), [("annual", "YEARLY"), ("daily (weekdays, 0900 MYT)", "DAILY")])
def test_agreement(tmp_path, monkeypatch, capsys, declared: str, publisher: str) -> None:
    assert _run(tmp_path, monkeypatch, {"example": declared}, {"example": publisher}) == 0
    assert "compared=1 agreed=1 allowlisted=0 unexplained=0 unresolved=0" in capsys.readouterr().out


def test_unallowlisted_mismatch(tmp_path, monkeypatch, capsys) -> None:
    assert _run(tmp_path, monkeypatch, {"example": "monthly"}, {"example": "QUARTERLY"}) == 1
    output = capsys.readouterr().out
    assert "example: declared 'monthly', publisher 'QUARTERLY'" in output
    assert "compared=1 agreed=0 allowlisted=0 unexplained=1 unresolved=0" in output


@pytest.mark.parametrize(
    ("publisher", "exit_code", "expected"),
    [("DAILY", 0, "allowlisted=1 unexplained=0"), ("YEARLY", 1, "stale allowlist entry"),
     ("MONTHLY", 1, "obsolete allowlist entry")],
)
def test_allowlist_matches_live_pair(tmp_path, monkeypatch, capsys, publisher: str, exit_code: int, expected: str) -> None:
    declared = {"payment_channels": "monthly"}
    assert _run(tmp_path, monkeypatch, declared, {"payment_channels": publisher}) == exit_code
    assert expected in capsys.readouterr().out


def test_review_date_expires_allowlist_entry(tmp_path, monkeypatch, capsys) -> None:
    assert _run(
        tmp_path, monkeypatch, {"payment_channels": "monthly"}, {"payment_channels": "DAILY"},
        review_by=date.today() - timedelta(days=1),
    ) == 1
    assert "review date expired" in capsys.readouterr().out


def test_unresolved_half_is_unavailable(tmp_path, monkeypatch, capsys) -> None:
    declared = {"first": "daily", "second": "daily"}
    assert _run(tmp_path, monkeypatch, declared, {"first": "DAILY"}) == 3
    assert "compared=1 agreed=1 allowlisted=0 unexplained=0 unresolved=1" in capsys.readouterr().out


def test_reachable_page_without_cadence_is_unresolved(tmp_path, monkeypatch, capsys) -> None:
    assert _run(tmp_path, monkeypatch, {"example": "daily"}, {"example": None}) == 0
    assert "compared=0 agreed=0 allowlisted=0 unexplained=0 unresolved=1" in capsys.readouterr().out


def test_unresolved_allowlist_entry_fails(tmp_path, monkeypatch, capsys) -> None:
    assert _run(tmp_path, monkeypatch, {"payment_channels": "monthly"}, {"payment_channels": None}) == 1
    assert "allowlist entry could not be verified" in capsys.readouterr().out


def test_invalid_fixture_is_input_error(tmp_path, monkeypatch, capsys) -> None:
    with pytest.raises(SystemExit, match="^2$"):
        _run(tmp_path, monkeypatch, {"example": "daily"}, {"example": 42})
    assert "fixture must map dataset IDs" in capsys.readouterr().err


def _run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    declared: dict[str, str],
    publisher: dict[str, str | int | None],
    *,
    review_by: date | None = None,
) -> int:
    monkeypatch.setattr(gate, "ALLOWLIST", {
        key: replace(entry, review_by=review_by or date.today() + timedelta(days=1))
        for key, entry in gate.ALLOWLIST.items() if key in declared
    })
    manifest = tmp_path / "datapulse.json"
    manifest.write_text(json.dumps({"datasets": [
        {"id": key, "refresh_frequency": frequency} for key, frequency in declared.items()
    ]}), encoding="utf-8")
    fixture = tmp_path / "publisher.json"
    fixture.write_text(json.dumps(publisher), encoding="utf-8")
    return gate.main(["--manifest", str(manifest), "--fixture", str(fixture)])
