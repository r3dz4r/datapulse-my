#!/usr/bin/env python3
"""Resolve DataPulse claims from their recorded evidence."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime
from typing import Any, Literal, TypedDict


_Verdict = Literal["true", "false", "unknown"]


class Resolution(TypedDict):
    verdict: _Verdict
    reason: str
    evidence_ref: str | None


_Record = Mapping[str, Any]
_Decision = tuple[bool | None, str]


def _count(claim: _Record, evidence: _Record) -> _Decision:
    dataset_total = evidence.get("dataset_total")
    if dataset_total is None:
        return None, "Dataset total is missing."
    expected = claim["object"]
    return dataset_total == expected, f"Recorded dataset total is {dataset_total}, compared with {expected}."


def _status(claim: _Record, evidence: _Record) -> _Decision:
    status = evidence.get("status")
    if not isinstance(status, str):
        return None, "Dataset status is missing or invalid."
    expected = claim["object"]
    matches = status.casefold() == expected.casefold()
    return matches, f"Recorded status is {status!r}, compared with {expected!r}."


def _licence(claim: _Record, evidence: _Record) -> _Decision:
    licence = evidence.get("licence")
    if not isinstance(licence, str):
        return None, "Dataset licence is missing or invalid."
    expected = claim["object"]
    matches = licence.strip().casefold() == expected.strip().casefold()
    return matches, f"Recorded licence is {licence!r}, compared with {expected!r}."


def _content_age(claim: _Record, evidence: _Record) -> _Decision:
    newest = evidence.get("newest_date")
    if not isinstance(newest, str):
        return None, "Newest observation date is missing."
    try:
        observed_on = date.fromisoformat(newest)
        as_of = datetime.fromisoformat(claim["as_of"]).date()
    except (KeyError, TypeError, ValueError):
        return None, "Newest observation date or claim as-of date is invalid."
    if newest != observed_on.isoformat():
        return None, "Newest observation date must use YYYY-MM-DD."
    age = (as_of - observed_on).days
    max_age = claim["object"]["max_age_days"]
    return age <= max_age, f"Newest observation is {age} days old and the limit is {max_age} days."


def _attestation_l1(_claim: _Record, evidence: _Record) -> _Decision:
    levels = evidence.get("levels")
    level = levels.get("L1") if isinstance(levels, dict) else None
    if not isinstance(level, dict) or "satisfied" not in level:
        return None, "L1 satisfaction flag is missing."
    satisfied = level["satisfied"] is True
    return satisfied, "L1 verification passed." if satisfied else "L1 verification did not pass."


def _drift_exists(claim: _Record, evidence: _Record) -> _Decision:
    rows = evidence.get("rows")
    if not isinstance(rows, list):
        return None, "Drift rows are missing or invalid."
    verdicts = [row.get("verdict") if isinstance(row, dict) else None for row in rows]
    if "drift_detected" in verdicts:
        return claim["object"] is True, "At least one row reports detected drift."
    if None in verdicts:
        return None, "At least one drift row has no verdict."
    return claim["object"] is False, "No row reports detected drift."


def _freshness_signal(_claim: _Record, evidence: _Record) -> _Decision:
    if "content_freshness_date" not in evidence or "freshness_signal_source" not in evidence:
        return None, "The freshness date or signal source field is missing."
    has_signal = (
        evidence["content_freshness_date"] is not None
        and evidence["freshness_signal_source"] not in (None, "none")
    )
    if has_signal:
        return True, "A content freshness date and signal source are recorded."
    return False, "The recorded evidence lacks a dated freshness signal."


def _receipt_bundle(_claim: _Record, evidence: _Record) -> _Decision:
    if "signed" not in evidence or "bundle_http_status" not in evidence:
        return None, "The receipt signature flag or bundle HTTP status field is missing."
    signed = evidence["signed"] is True
    status = evidence["bundle_http_status"]
    retrievable = signed and status == 200
    return retrievable, f"Receipt signature flag is {signed!r} and bundle HTTP status is {status}."


def _content_changed(_claim: _Record, evidence: _Record) -> _Decision:
    verdict = evidence.get("verdict")
    if verdict == "match":
        return False, "Evidence replay matched."
    if verdict != "mismatch":
        return None, f"Evidence replay did not provide a comparable result ({verdict!r})."
    content_matches = (
        evidence.get("content_date_match"),
        evidence.get("record_count_match"),
        evidence.get("first_row_hash_match"),
    )
    if any(match is False for match in content_matches):
        return True, "Evidence replay found a content field mismatch."
    if any(match is not True for match in content_matches):
        return None, "Evidence replay lacks a decisive content match result."
    return False, "Evidence replay matched all decisive content fields."

PREDICATES: dict[str, Callable[[_Record, _Record], _Decision]] = {
    "COUNT": _count,
    "STATUS": _status,
    "LICENCE": _licence,
    "CONTENT_AGE": _content_age,
    "ATTESTATION_L1": _attestation_l1,
    "DRIFT_EXISTS": _drift_exists,
    "FRESHNESS_SIGNAL": _freshness_signal,
    "RECEIPT_BUNDLE": _receipt_bundle,
    "CONTENT_CHANGED": _content_changed,
}


def resolve(claim: _Record, evidence: _Record) -> Resolution:
    """Return a verdict, its reason, and the recorded evidence route."""
    predicate = claim.get("predicate")
    handler = PREDICATES.get(predicate) if isinstance(predicate, str) else None
    if handler is None:
        return {"verdict": "unknown", "reason": "Claim predicate is unsupported.", "evidence_ref": None}

    decision, reason = handler(claim, evidence)
    route = claim.get("route")
    evidence_ref = None
    if isinstance(route, Mapping) and route.get("tool") and route.get("field"):
        evidence_ref = f"{route['tool']}:{route['field']}"
    verdict: _Verdict = "unknown" if decision is None else "true" if decision else "false"
    return {"verdict": verdict, "reason": reason, "evidence_ref": evidence_ref}
