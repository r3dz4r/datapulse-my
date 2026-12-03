#!/usr/bin/env python3
"""Calibrate claim resolution against frozen evidence and known traps."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from scripts.claim_harness.claim_grammar import PREDICATES, resolve


HARNESS = Path(__file__).resolve().parents[1] / "claim_harness"


@pytest.fixture(scope="module")
def calibration() -> dict[str, Any]:
    fixture: dict[str, Any] = json.loads((HARNESS / "claims.json").read_text(encoding="utf-8"))
    return fixture


@pytest.fixture(scope="module")
def claims(calibration: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {claim["id"]: claim for claim in calibration["claims"]}


def test_calibration(calibration: dict[str, Any]) -> None:
    measured = calibration["claims"]
    assert Counter(claim["expected"] for claim in measured) == {"true": 5, "false": 5}
    assert {claim["id"] for claim in measured} == {f"T{num}" for num in range(1, 11)}
    for claim in measured:
        result = resolve(claim, claim["evidence"])
        assert result["verdict"] != "unknown", (claim["id"], result)
        assert result["verdict"] == claim["expected"], (claim["id"], result)
        assert result["reason"] and result["evidence_ref"], (claim["id"], result)


def test_predicate_coverage(calibration: dict[str, Any]) -> None:
    trap_claim = calibration["traps"]["mismatch_as_content_change"]["claim"]
    measured_predicates = {claim["predicate"] for claim in calibration["claims"]}
    assert set(PREDICATES) == measured_predicates | {trap_claim["predicate"]}


def test_status_as_currency(
    calibration: dict[str, Any], claims: dict[str, dict[str, Any]]
) -> None:
    trap = calibration["traps"]["status_as_currency"]
    claim = claims[trap["claim_id"]]
    evidence = claim["evidence"]
    naive = "true" if evidence["status"] == "fresh" else "false"
    assert naive == trap["naive_expected"] == "true"
    assert resolve(claim, evidence)["verdict"] == claim["expected"] == "false"


def test_newest_date_as_freshness(
    calibration: dict[str, Any], claims: dict[str, dict[str, Any]]
) -> None:
    trap = calibration["traps"]["newest_date_as_freshness"]
    claim = claims[trap["claim_id"]]
    evidence = claim["evidence"]
    naive = "true" if evidence["newest_date"] is not None else "false"
    assert naive == trap["naive_expected"] == "true"
    assert resolve(claim, evidence)["verdict"] == claim["expected"] == "false"


def test_receipt_flag_as_attestation(
    calibration: dict[str, Any], claims: dict[str, dict[str, Any]]
) -> None:
    attest_case, receipt_case = calibration["traps"]["receipt_flag_as_attestation"]["cases"]
    attestation = claims[attest_case["claim_id"]]
    receipt = claims[receipt_case["claim_id"]]
    attest_evidence = attestation["evidence"] | claims[attest_case["evidence_from"]]["evidence"]
    receipt_evidence = receipt["evidence"] | claims[receipt_case["evidence_from"]]["evidence"]

    naive_attestation = "true" if attest_evidence["signed"] is True else "false"
    naive_receipt = "true" if receipt_evidence["levels"]["L1"]["satisfied"] is True else "false"
    assert naive_attestation == attest_case["naive_expected"] == "false"
    assert naive_receipt == receipt_case["naive_expected"] == "true"
    assert resolve(attestation, attest_evidence)["verdict"] == attestation["expected"] == "true"
    assert resolve(receipt, receipt_evidence)["verdict"] == receipt["expected"] == "false"


def test_mismatch_as_content_change(calibration: dict[str, Any]) -> None:
    trap = calibration["traps"]["mismatch_as_content_change"]
    claim = trap["claim"]
    evidence = claim["evidence"]
    naive = "true" if evidence["verdict"] == "mismatch" else "false"
    assert naive == trap["naive_expected"] == "true"
    assert resolve(claim, evidence)["verdict"] == claim["expected"] == "unknown"


@pytest.mark.parametrize(
    ("claim_id", "field"),
    [
        ("T1", "dataset_total"),
        ("T2", "status"),
        ("T3", "licence"),
        ("T4", "levels"),
        ("T5", "rows"),
        ("T6", "newest_date"),
        ("T9", "content_freshness_date"),
        ("T9", "freshness_signal_source"),
        ("T10", "signed"),
        ("T10", "bundle_http_status"),
    ],
)
def test_missing_decisive_field(
    claims: dict[str, dict[str, Any]], claim_id: str, field: str
) -> None:
    claim = claims[claim_id]
    evidence = {key: value for key, value in claim["evidence"].items() if key != field}
    assert resolve(claim, evidence)["verdict"] == "unknown"


@pytest.mark.parametrize(
    ("claim_id", "evidence", "expected"),
    [
        ("T2", {"status": "FRESH"}, "true"),
        ("T3", {"licence": " creative commons attribution 4.0 "}, "true"),
        ("T4", {"levels": {"L1": {}}}, "unknown"),
        ("T6", {"newest_date": "2026-11-03"}, "true"),
        ("T6", {"newest_date": "20261103"}, "unknown"),
        ("T8", {"rows": []}, "true"),
        ("T8", {"rows": [{}]}, "unknown"),
        ("T9", {"content_freshness_date": "2026-12-02", "freshness_signal_source": "content_date_parse"}, "true"),
        ("T9", {"content_freshness_date": "2026-12-02", "freshness_signal_source": None}, "false"),
        ("T10", {"signed": True, "bundle_http_status": 200}, "true"),
        ("T10", {"signed": True, "bundle_http_status": 404}, "false"),
        ("T10", {"signed": False, "bundle_http_status": 200}, "false"),
    ],
)
def test_decisive_values(
    claims: dict[str, dict[str, Any]], claim_id: str, evidence: dict[str, Any], expected: str
) -> None:
    assert resolve(claims[claim_id], evidence)["verdict"] == expected


@pytest.mark.parametrize(
    ("evidence", "expected"),
    [
        ({"verdict": "match"}, "false"),
        (
            {
                "verdict": "mismatch",
                "content_date_match": True,
                "record_count_match": True,
                "first_row_hash_match": True,
                "unverified_fields": ["content_length"],
            },
            "false",
        ),
        ({"verdict": "mismatch", "first_row_hash_match": False}, "true"),
        ({"verdict": "mismatch", "content_date_match": None}, "unknown"),
        ({"verdict": "mismatch"}, "unknown"),
        ({"verdict": "unreachable"}, "unknown"),
        ({"verdict": "not_verifiable"}, "unknown"),
    ],
)
def test_content_changed_verdicts(
    evidence: dict[str, Any], expected: str
) -> None:
    claim = {"predicate": "CONTENT_CHANGED", "object": True}
    assert resolve(claim, evidence)["verdict"] == expected


def test_resolutions_are_repeatable(calibration: dict[str, Any]) -> None:
    trap_claim = calibration["traps"]["mismatch_as_content_change"]["claim"]
    for claim in [*calibration["claims"], trap_claim]:
        assert resolve(claim, claim["evidence"]) == resolve(claim, claim["evidence"])


def test_cli_default_fixture_json() -> None:
    completed = subprocess.run(
        [sys.executable, str(HARNESS / "run_claims.py"), "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    scorecard = json.loads(completed.stdout)
    assert scorecard["score"] == scorecard["total"] == 10
    assert len(scorecard["claims"]) == 10
