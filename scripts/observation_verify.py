#!/usr/bin/env python3
"""Offline verifier for host-side observation receipts.

Verification is deliberately local: the payload hash, the Ed25519 signature,
the registry validity window, and the receipt identity are all recomputed from
files on disk. No network call is made in any mode and no private key is needed
or read.

A receipt lives either standalone or inside a dated day file. With
``--day-file`` (and ``--receipt-id`` when the file holds more than one entry)
the verifier selects the entry by ``receipt_id`` and additionally walks the
within-day chain: every entry's ``previous_receipt_id`` must equal the prior
entry's ``receipt_id``. A chain head supplied with ``--chain-head`` (or found
next to the input) anchors the walk: when the head belongs to the same day the
day's last receipt must equal its ``last_receipt_id``; when the head is an
earlier day's, the file's first entry must link to that head's last receipt.
Linkage is reported ``checked`` only when a walk actually happened, otherwise
``unchecked`` and primary checks still gate a 0 exit. The artifact binding is
reproduced only when ``--health`` supplies the served file, and the same
artifact is then counted to bind ``dataset_count`` and
``freshness_status_counts``; a claim that disagrees is a ``claim_mismatch``, an
uncountable row list a ``claim_unverifiable``. Without ``--health`` the report
states that artifact claims are NOT verified; ``--require-health-binding``
makes that condition a verification failure. The signed artifact pointer, when
complete, is echoed as ``artifact_binding: <commit>@<path>`` and resolved to a
raw GitHub URL with explicit ``--repo owner/name`` input. It remains a locator,
not a trust assertion: the caller-supplied ``--health`` digest is the binding
proof. A null or incomplete pointer is reported ``artifact_binding: absent``.
When ``--health`` supplies the bound artifact, ``observation_age`` states the
exact ``observed_at`` minus artifact ``checked_at`` duration; without it the
age is reported ``unchecked`` rather than manufactured from the date-only
``cycle_date``. The age is a reported fact, never a gate: a large age still
exits 0. Every failure names its exact reason; the CLI exits 0 on success and 1 on
failure with each reason on stderr.
"""

from __future__ import annotations

import argparse
import base64
import logging
import re
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

if __package__:
    from scripts.hardening_common import read_json
else:
    from hardening_common import read_json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

if __package__:
    from scripts.observation_receipt import (
        DAY_SCHEMA,
        RECEIPT_SCHEMA,
        ObservationReceiptError,
        canonical_bytes,
        normalized_health_digest,
        parse_time,
        sha256_hex,
    )
else:
    from observation_receipt import (  # type: ignore[no-redef]
        DAY_SCHEMA,
        RECEIPT_SCHEMA,
        ObservationReceiptError,
        canonical_bytes,
        normalized_health_digest,
        parse_time,
        sha256_hex,
    )

LOGGER = logging.getLogger(__name__)

CHAIN_HEAD_FILENAME: str = "chain_head.json"
REPOSITORY_PATTERN: re.Pattern[str] = re.compile(r"\A[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")

REQUIRED_PAYLOAD_FIELDS: tuple[str, ...] = (
    "schema",
    "observed_at",
    "cycle_date",
    "health_artifact_sha256",
    "dataset_count",
    "freshness_status_counts",
    "verification_profile_version",
    "policy_version",
    "key_id",
    "sequence_number",
    "previous_receipt_id",
    "valid_until",
    "limitations",
)


class ObservationVerificationError(Exception):
    """Raised when a verification input cannot be read at all."""


def load_json(path: Path, label: str) -> dict[str, Any]:
    """Read a JSON object for verification, naming unreadable inputs exactly."""
    try:
        document = read_json(path)
    except OSError as error:
        raise ObservationVerificationError(f"{label}_unreadable: {path}: {error}") from error
    except ValueError as error:
        raise ObservationVerificationError(f"{label}_malformed: {path} is not valid JSON: {error}") from error
    if not isinstance(document, dict):
        raise ObservationVerificationError(f"{label}_malformed: {path} must contain a JSON object")
    return document


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _structure_failures(receipt: dict[str, Any]) -> tuple[list[str], dict[str, Any] | None]:
    """Check the receipt envelope and required payload fields."""
    failures: list[str] = []
    payload = receipt.get("payload")
    if not isinstance(payload, dict):
        return ["receipt_malformed: receipt.payload must be a JSON object"], None
    if not isinstance(receipt.get("receipt_id"), str) or not receipt["receipt_id"]:
        failures.append("receipt_malformed: receipt.receipt_id must be a non-empty string")
    if not isinstance(receipt.get("signature_base64"), str) or not receipt["signature_base64"]:
        failures.append("receipt_malformed: receipt.signature_base64 must be a non-empty string")
    for name in REQUIRED_PAYLOAD_FIELDS:
        if name not in payload:
            failures.append(f"payload_missing_field: {name}")
    if payload.get("schema") != RECEIPT_SCHEMA:
        failures.append(f"payload_schema_mismatch: expected {RECEIPT_SCHEMA!r}, got {payload.get('schema')!r}")
    if not _is_int(payload.get("dataset_count")):
        failures.append("payload_field_type_invalid: dataset_count must be an integer")
    if not _is_int(payload.get("sequence_number")) or payload.get("sequence_number", 0) < 1:
        failures.append("payload_field_type_invalid: sequence_number must be a positive integer")
    if not isinstance(payload.get("freshness_status_counts"), dict):
        failures.append("payload_field_type_invalid: freshness_status_counts must be an object")
    elif any(not _is_int(count) or count < 0 for count in payload["freshness_status_counts"].values()):
        failures.append("payload_field_type_invalid: status counts must be non-negative integers")
    try:
        parse_time(payload.get("valid_until"), label="valid_until")
    except ObservationReceiptError as error:
        failures.append(f"payload_field_type_invalid: {error}")
    if not isinstance(payload.get("limitations"), list):
        failures.append("payload_field_type_invalid: limitations must be an array")
    if payload.get("key_id") is not None and not isinstance(payload.get("key_id"), str):
        failures.append("payload_field_type_invalid: key_id must be a string")
    if payload.get("previous_receipt_id") is not None and not isinstance(payload.get("previous_receipt_id"), str):
        failures.append("payload_field_type_invalid: previous_receipt_id must be a string or null")
    if payload.get("artifact_commit") is not None and not isinstance(payload.get("artifact_commit"), str):
        failures.append("payload_field_type_invalid: artifact_commit must be a string or null")
    if payload.get("artifact_path") is not None and not isinstance(payload.get("artifact_path"), str):
        failures.append("payload_field_type_invalid: artifact_path must be a string or null")
    return failures, payload


def _registry_failures(payload: dict[str, Any], registry: dict[str, Any]) -> tuple[list[str], dict[str, Any] | None]:
    """Find the key row and enforce status active plus the validity window."""
    failures: list[str] = []
    key_id = payload.get("key_id")
    rows = registry.get("keys")
    if not isinstance(rows, list):
        return ["registry_malformed: registry keys must be an array"], None
    matches = [row for row in rows if isinstance(row, dict) and row.get("key_id") == key_id]
    if len(matches) != 1:
        return [f"key_id_not_in_registry: expected exactly one row for {key_id!r}, found {len(matches)}"], None
    row = matches[0]
    if row.get("status") != "active":
        failures.append(f"key_not_active: registry status is {row.get('status')!r}")
    try:
        observed_at = parse_time(payload.get("observed_at"), label="observed_at")
        not_before = parse_time(row.get("not_before"), label="key_not_before")
        not_after = parse_time(row.get("not_after"), label="key_not_after")
    except ObservationReceiptError as error:
        failures.append(f"validity_window_unreadable: {error}")
        return failures, row
    if observed_at < not_before:
        failures.append(f"key_not_yet_valid: observed_at {payload.get('observed_at')} precedes not_before {row.get('not_before')}")
    if observed_at > not_after:
        failures.append(f"key_expired: observed_at {payload.get('observed_at')} follows not_after {row.get('not_after')}")
    return failures, row


def _signature_failures(receipt: dict[str, Any], payload: dict[str, Any], row: dict[str, Any]) -> list[str]:
    """Recompute the payload hash and verify the Ed25519 signature."""
    failures: list[str] = []
    canonical = canonical_bytes(payload)
    expected_receipt_id = sha256_hex(canonical)
    declared_receipt_id = receipt.get("receipt_id")
    if declared_receipt_id != expected_receipt_id:
        failures.append(
            f"receipt_id_mismatch: declared {declared_receipt_id!r} does not match canonical payload hash {expected_receipt_id}"
        )
    public_b64 = row.get("public_key_base64")
    signature_b64 = receipt.get("signature_base64")
    try:
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_b64 or "", validate=True))
        signature = base64.b64decode(signature_b64 or "", validate=True)
    except (ValueError, TypeError) as error:
        failures.append(f"signature_malformed: public key or signature is not valid base64 Ed25519: {error}")
        return failures
    try:
        public_key.verify(signature, canonical)
    except InvalidSignature:
        failures.append("signature_invalid: Ed25519 signature does not verify over the canonical payload")
    return failures


def _derived_health_claims(health: dict[str, Any]) -> tuple[int, dict[str, int]] | None:
    """Re-derive ``(dataset_count, status_counts)`` from an artifact, or ``None``.

    Mirrors the observer's own counting rule (``observation_receipt.py``,
    ``health_binding``) exactly: ``datasets`` must be a non-empty array, every
    row must be an object with a unique non-empty string ``dataset_id`` and a
    non-empty string ``status``, counts accumulate per status string, and
    ``dataset_count`` is ``len(datasets)``. A ``None`` return means the rows
    cannot be counted honestly, so the caller must report the claim as
    unverifiable rather than inventing a count or calling it a mismatch.
    """
    datasets = health.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        return None
    status_counts: dict[str, int] = {}
    identifiers: list[str] = []
    for row in datasets:
        if not isinstance(row, dict):
            return None
        dataset_id = row.get("dataset_id")
        if not isinstance(dataset_id, str) or not dataset_id:
            return None
        status = row.get("status")
        if not isinstance(status, str) or not status:
            return None
        identifiers.append(dataset_id)
        status_counts[status] = status_counts.get(status, 0) + 1
    if len(set(identifiers)) != len(identifiers):
        return None
    return len(datasets), status_counts


def _health_binding_failures(
    payload: dict[str, Any],
    health: dict[str, Any],
    health_path: Path | None,
) -> list[str]:
    """Reproduce the artifact digest, then bind the payload's derived claims.

    The digest is reproduced exactly as the signer computed it: the volatile
    ``_trust_summary.pipeline_heartbeat_at`` field is excluded first. A mismatch
    names both digests so a reader can see which artifact was supplied; the
    claim check only runs once the supplied artifact is the one the payload
    names.

    ``dataset_count`` and ``freshness_status_counts`` are then re-derived from
    the same artifact and required to equal the payload's values. A countable
    artifact whose numbers disagree is a ``claim_mismatch`` naming the field and
    both values (``repr``, so a wrong type stays legible). Rows that cannot be
    counted honestly are ``claim_unverifiable``: unreadable is reported
    separately from wrong. The status map is compared as a mapping, so extra,
    missing, or renamed keys fail while key order and whitespace cannot.
    """
    declared = payload.get("health_artifact_sha256")
    reproduced = normalized_health_digest(health)
    if declared != reproduced:
        source = health_path if health_path is not None else "<supplied artifact>"
        return [
            f"health_artifact_mismatch: artifact {source} yields {reproduced} "
            f"but payload declares health_artifact_sha256={declared}"
        ]

    derived = _derived_health_claims(health)
    if derived is None:
        return [
            "claim_unverifiable: health datasets cannot be counted "
            "(every row must be an object with a unique non-empty dataset_id and a non-empty string status)"
        ]

    failures: list[str] = []
    derived_count, derived_statuses = derived
    claimed_count = payload.get("dataset_count")
    if not _is_int(claimed_count) or claimed_count != derived_count:
        failures.append(
            f"claim_mismatch: field=dataset_count claimed={claimed_count!r} derived={derived_count!r}"
        )
    claimed_statuses = payload.get("freshness_status_counts")
    if claimed_statuses != derived_statuses:
        failures.append(
            f"claim_mismatch: field=freshness_status_counts claimed={claimed_statuses!r} derived={derived_statuses!r}"
        )
    return failures


def _standalone_chain_failures(
    receipt: dict[str, Any],
    payload: dict[str, Any],
    chain_head: dict[str, Any],
) -> list[str]:
    """Anchor a standalone receipt to a chain head.

    A head that records ``last_receipt_id`` (the accumulated model) can only
    identify its newest receipt, so a standalone receipt is anchored by
    requiring it to *be* that receipt. A legacy head that records
    ``previous_receipt_id`` keeps the original prior-link comparison.
    """
    if "last_receipt_id" in chain_head:
        if receipt.get("receipt_id") != chain_head.get("last_receipt_id"):
            return [
                "chain_head_mismatch: receipt declares receipt_id="
                f"{receipt.get('receipt_id')!r} but chain head records last_receipt_id="
                f"{chain_head.get('last_receipt_id')!r}"
            ]
        return []
    if "previous_receipt_id" in chain_head:
        head_previous = chain_head.get("previous_receipt_id")
        if payload.get("previous_receipt_id") != head_previous:
            return [
                "previous_receipt_mismatch: receipt declares previous_receipt_id="
                f"{payload.get('previous_receipt_id')!r} but chain head records {head_previous!r}"
            ]
        return []
    return ["chain_head_malformed: chain head records neither last_receipt_id nor previous_receipt_id"]


def _day_receipts(document: dict[str, Any], label: str) -> list[dict[str, Any]]:
    """Return a day file's non-empty receipts array, or raise a named error."""
    receipts = document.get("receipts")
    if not isinstance(receipts, list) or not receipts:
        raise ObservationVerificationError(f"day_file_malformed: {label} receipts must be a non-empty array")
    for index, entry in enumerate(receipts):
        if not isinstance(entry, dict):
            raise ObservationVerificationError(f"day_file_malformed: {label} receipt {index} must be a JSON object")
    return receipts


def select_day_receipt(
    document: dict[str, Any],
    receipt_id: str | None,
    *,
    label: str = "day_file",
) -> tuple[list[dict[str, Any]], int]:
    """Locate one receipt inside a day file and return ``(receipts, index)``.

    ``receipt_id`` is required when the file holds more than one entry; a
    single-entry file needs no disambiguation.
    """
    schema = document.get("schema")
    if schema is not None and schema != DAY_SCHEMA:
        raise ObservationVerificationError(f"day_file_schema_mismatch: expected {DAY_SCHEMA!r}, got {schema!r}")
    receipts = _day_receipts(document, label)
    if receipt_id is None:
        if len(receipts) != 1:
            raise ObservationVerificationError(
                f"receipt_id_required: {label} holds {len(receipts)} receipts; pass --receipt-id to select one"
            )
        return receipts, 0
    matches = [index for index, entry in enumerate(receipts) if entry.get("receipt_id") == receipt_id]
    if not matches:
        raise ObservationVerificationError(f"receipt_id_not_in_day: no receipt with receipt_id {receipt_id!r} in {label}")
    if len(matches) > 1:
        raise ObservationVerificationError(
            f"receipt_id_ambiguous: {len(matches)} receipts in {label} share receipt_id {receipt_id!r}"
        )
    return receipts, matches[0]


def day_linkage_failures(receipts: list[dict[str, Any]], selected_index: int) -> list[str]:
    """Walk the within-day chain up to the selected entry.

    Every link is checked, so tampering with an entry reports a break for that
    entry and for each later entry whose chain passes through it.
    """
    failures: list[str] = []
    for index in range(1, selected_index + 1):
        previous = receipts[index - 1]
        current = receipts[index]
        payload = current.get("payload")
        declared = payload.get("previous_receipt_id") if isinstance(payload, dict) else None
        expected = previous.get("receipt_id")
        if declared != expected:
            failures.append(
                f"linkage_broken: entry {index} (receipt_id {current.get('receipt_id')!r}) declares "
                f"previous_receipt_id={declared!r} but entry {index - 1} has receipt_id {expected!r}"
            )
    return failures


def day_anchor_failures(
    receipts: list[dict[str, Any]],
    chain_head: dict[str, Any],
    day_file_path: Path | None,
) -> list[str]:
    """Anchor a day file to a chain head.

    Same-day head: the head's ``last_receipt_id`` must be the file's last
    receipt (and its count must agree). Earlier-day head: the file's first
    entry must link back to the head's last receipt.
    """
    head_day = chain_head.get("day_file")
    same_day = isinstance(head_day, str) and day_file_path is not None and Path(head_day).name == day_file_path.name
    if not same_day:
        same_day = chain_head.get("last_receipt_id") == receipts[-1].get("receipt_id")
    failures: list[str] = []
    if same_day:
        if chain_head.get("last_receipt_id") != receipts[-1].get("receipt_id"):
            failures.append(
                "chain_head_mismatch: chain head last_receipt_id="
                f"{chain_head.get('last_receipt_id')!r} but the day file's last receipt is "
                f"{receipts[-1].get('receipt_id')!r}"
            )
        head_count = chain_head.get("day_receipt_count")
        if isinstance(head_count, int) and not isinstance(head_count, bool) and head_count != len(receipts):
            failures.append(
                f"chain_head_count_mismatch: chain head records day_receipt_count={head_count} "
                f"but the day file holds {len(receipts)} receipts"
            )
        return failures
    first_payload = receipts[0].get("payload")
    declared = first_payload.get("previous_receipt_id") if isinstance(first_payload, dict) else None
    if declared != chain_head.get("last_receipt_id"):
        failures.append(
            "previous_receipt_mismatch: first entry declares previous_receipt_id="
            f"{declared!r} but chain head records last_receipt_id={chain_head.get('last_receipt_id')!r}"
        )
    return failures


def verify_day_receipt(
    document: dict[str, Any],
    *,
    registry: dict[str, Any],
    receipt_id: str | None = None,
    chain_head: dict[str, Any] | None = None,
    day_file_path: Path | None = None,
    health: dict[str, Any] | None = None,
    health_path: Path | None = None,
) -> tuple[list[str], dict[str, Any], bool]:
    """Verify one entry of a day file plus its within-day and head linkage.

    Returns ``(failures, selected_receipt, linkage_checked)``.
    """
    receipts, index = select_day_receipt(document, receipt_id, label=str(day_file_path or "day_file"))
    receipt = receipts[index]
    failures = verify_receipt(receipt, registry=registry, health=health, health_path=health_path)
    failures.extend(day_linkage_failures(receipts, index))
    linkage_checked = chain_head is not None or index > 0
    if chain_head is not None:
        failures.extend(day_anchor_failures(receipts, chain_head, day_file_path))
    return failures, receipt, linkage_checked


def find_adjacent_chain_head(receipt_path: Path) -> Path | None:
    """Return a chain head sitting next to the receipt, or ``None`` when absent.

    Resolution is relative to the input, never to this repository: the input's
    own directory first, then its parent. That finds a signer-produced tree
    (``<root>/days/<date>.json`` plus ``<root>/chain_head.json``) and still
    finds nothing when a third party holds only a standalone receipt.
    """
    candidates = (receipt_path.parent / CHAIN_HEAD_FILENAME, receipt_path.parent.parent / CHAIN_HEAD_FILENAME)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _format_duration(delta: timedelta) -> str:
    """Render a signed duration compactly, largest unit first.

    The value is never clamped: a stale artifact must read as a large number
    rather than being rounded toward zero and hidden.
    """
    total_seconds = int(delta.total_seconds())
    sign = "-" if total_seconds < 0 else ""
    remaining = abs(total_seconds)
    days, remaining = divmod(remaining, 86400)
    hours, remaining = divmod(remaining, 3600)
    minutes, seconds = divmod(remaining, 60)
    if days:
        return f"{sign}{days}d {hours}h {minutes}m {seconds}s"
    if hours:
        return f"{sign}{hours}h {minutes}m {seconds}s"
    if minutes:
        return f"{sign}{minutes}m {seconds}s"
    return f"{sign}{seconds}s"


def _observation_age(payload: dict[str, Any], health: dict[str, Any] | None) -> str:
    """State ``observed_at`` minus the supplied artifact's ``checked_at``.

    The exact duration is the real answer and is reported as a fact, never used
    to gate success. Without a supplied artifact the timestamp is unavailable,
    so the fact degrades to ``unchecked`` with its reason, the same way
    ``health_binding`` does. ``cycle_date`` is deliberately not consulted: it is
    date-only, so subtracting it from ``observed_at`` would measure distance
    from midnight and fabricate a duration finer than the date can express.
    """
    if health is None:
        return "unchecked (reason: no --health artifact was supplied)"
    try:
        observed_at = parse_time(payload.get("observed_at"), label="observed_at")
        checked_at = parse_time(health.get("checked_at"), label="health_checked_at")
    except ObservationReceiptError as error:
        return f"unchecked (reason: {error})"
    age = _format_duration(observed_at - checked_at)
    return (
        f"{age} (observed_at {payload.get('observed_at')} "
        f"minus artifact checked_at {health.get('checked_at')})"
    )


def checked_facts(
    receipt: dict[str, Any],
    registry: dict[str, Any],
    linkage_checked: bool,
    binding_checked: bool = False,
    claims_verified: bool = False,
    repository: str | None = None,
    health: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the public facts the verifier actually used, for its evidence report.

    Only public material appears here: the declared receipt id, the payload's
    key_id, the registry's public validity window, whether linkage was walked,
    whether the artifact digest was reproduced against a supplied health
    file, the observation's age relative to that artifact's own ``checked_at``,
    and the signed artifact pointer (if the payload carries one). No key
    bytes are read or reported.
    """
    payload = receipt.get("payload")
    if not isinstance(payload, dict):
        payload = {}
    key_id = payload.get("key_id")
    row: dict[str, Any] | None = None
    rows = registry.get("keys")
    if isinstance(rows, list) and isinstance(key_id, str):
        matches = [candidate for candidate in rows if isinstance(candidate, dict) and candidate.get("key_id") == key_id]
        if len(matches) == 1:
            row = matches[0]
    artifact_commit = payload.get("artifact_commit")
    artifact_path = payload.get("artifact_path")
    if isinstance(artifact_commit, str) and artifact_commit and isinstance(artifact_path, str) and artifact_path:
        artifact_binding = f"{artifact_commit}@{artifact_path}"
    else:
        # A null pointer (or a receipt predating the fields) must never read as
        # though a location were bound; the digest check remains the proof.
        artifact_binding = "absent"
    artifact_url = resolve_artifact_url(payload, repository)
    return {
        "receipt_id": receipt.get("receipt_id"),
        "key_id": key_id,
        "key_status": row.get("status") if row is not None else None,
        "key_not_before": row.get("not_before") if row is not None else None,
        "key_not_after": row.get("not_after") if row is not None else None,
        "observed_at": payload.get("observed_at"),
        "observation_age": _observation_age(payload, health),
        "linkage": "checked" if linkage_checked else "unchecked",
        "health_binding": "checked" if binding_checked else "unchecked",
        "artifact_claims": "verified" if claims_verified else "NOT verified",
        "artifact_binding": artifact_binding,
        "artifact_url": artifact_url,
        "artifact_url_source": "supplied --repo" if artifact_url is not None else None,
    }


def resolve_artifact_url(payload: dict[str, Any], repository: str | None) -> str | None:
    """Return the raw GitHub URL for a complete signed locator and a supplied repo.

    The locator tells a verifier where to obtain historical bytes, but it is not
    evidence by itself: only a later local ``--health`` digest reproduction
    binds the claims. Empty fields are treated as absent so an incomplete
    pointer cannot turn into a plausible-looking malformed URL.
    """
    artifact_commit = payload.get("artifact_commit")
    artifact_path = payload.get("artifact_path")
    if (
        not isinstance(repository, str)
        or REPOSITORY_PATTERN.fullmatch(repository) is None
        or not isinstance(artifact_commit, str)
        or not artifact_commit
        or not isinstance(artifact_path, str)
        or not artifact_path
    ):
        return None
    return "https://raw.githubusercontent.com/{}/{}/{}".format(
        repository,
        quote(artifact_commit, safe=""),
        quote(artifact_path, safe="/"),
    )


def print_checked_facts(facts: dict[str, Any], failures: list[str]) -> None:
    """Print the verification evidence lines to stdout."""
    print(f"  receipt_id: {facts['receipt_id']}")
    print(f"  key_id: {facts['key_id']}")
    print(
        f"  key_window: status={facts['key_status']} "
        f"not_before={facts['key_not_before']} not_after={facts['key_not_after']}"
    )
    print(f"  observed_at: {facts['observed_at']}")
    print(f"  observation_age: {facts['observation_age']}")
    print(f"  linkage: {facts['linkage']}")
    print(f"  health_binding: {facts.get('health_binding', 'unchecked')}")
    print(f"  artifact_binding: {facts.get('artifact_binding', 'absent')}")
    def outcome(*prefixes: str) -> str:
        return "NOT verified" if any(error.startswith(prefixes) for error in failures) else "verified"

    # Invalid structure or a missing registry entry short-circuits all
    # signature checks. A failed artifact binding is a separate outcome.
    stopped = ("receipt_malformed:", "payload_", "registry_malformed:", "key_id_not_in_registry:")
    signature = outcome(*stopped, "signature_")
    identity = outcome(*stopped, "receipt_id_mismatch:")
    window = outcome(*stopped, "key_", "validity_window_")
    print(f"  signature: {signature}")
    print(f"  receipt_identity: {identity}")
    print(f"  registry_validity_window: {window}")
    if facts["linkage"] == "checked":
        linkage = outcome(*stopped, "chain_", "linkage_", "previous_receipt_", "receipt_id_mismatch:")
        print(f"  chain_linkage: {linkage}")
    else:
        print("  chain_linkage: NOT verified (reason: no chain linkage walk was performed)")
    if facts["artifact_claims"] == "verified":
        print("  artifact_claims: verified")
    elif facts["health_binding"] == "checked":
        print("  artifact_claims: NOT verified (reason: artifact claim binding failed)")
    else:
        # An unchecked claim binding must be loud: a valid signature authenticates
        # what was signed, not whether the signed counts describe an artifact.
        print("  artifact_claims: NOT verified (reason: no --health artifact was supplied)")
    artifact_url = facts.get("artifact_url")
    if artifact_url is not None:
        print(f"  artifact_url: {artifact_url} (repository: {facts['artifact_url_source']})")
    elif facts.get("artifact_binding") != "absent":
        print("  artifact_url: unavailable (repository not supplied; pass --repo owner/name)")


def _repository_argument(value: str) -> str:
    """Accept a GitHub owner/repository pair without guessing a checkout remote."""
    if REPOSITORY_PATTERN.fullmatch(value) is None:
        raise argparse.ArgumentTypeError("repository must be an owner/name pair")
    return value


def verify_receipt(
    receipt: dict[str, Any],
    *,
    registry: dict[str, Any],
    chain_head: dict[str, Any] | None = None,
    health: dict[str, Any] | None = None,
    health_path: Path | None = None,
) -> list[str]:
    """Return every verification failure; an empty list means the receipt is valid.

    The primary checks always run. Chain linkage runs only when a chain head is
    available; when ``chain_head`` is ``None`` linkage is deliberately left
    unchecked rather than reported as passing. The artifact digest is likewise
    reproduced only when a ``health`` artifact is supplied; otherwise the caller
    must report the binding as unchecked.
    """
    failures, payload = _structure_failures(receipt)
    if payload is None:
        return failures
    if failures:
        # The payload identity cannot be trusted, so stop before comparing it.
        return failures
    registry_problems, row = _registry_failures(payload, registry)
    failures.extend(registry_problems)
    if row is None:
        return failures
    failures.extend(_signature_failures(receipt, payload, row))
    if health is not None:
        failures.extend(_health_binding_failures(payload, health, health_path))
    if chain_head is not None:
        failures.extend(_standalone_chain_failures(receipt, payload, chain_head))
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a host-side observation receipt entirely offline (no network calls).")
    parser.add_argument("--receipt", type=Path, default=None, help="Standalone receipt JSON to verify.")
    parser.add_argument(
        "--day-file",
        type=Path,
        default=None,
        help="Dated day file whose receipts array holds the receipt to verify.",
    )
    parser.add_argument("--receipt-id", default=None, help="receipt_id selecting an entry inside --day-file.")
    parser.add_argument(
        "--registry",
        type=Path,
        required=True,
        help="Key registry with public keys and validity windows (the trust anchor; no default).",
    )
    parser.add_argument(
        "--chain-head",
        type=Path,
        default=None,
        help="Chain head that anchors linkage. Defaults to a chain_head.json next to the input.",
    )
    parser.add_argument(
        "--health",
        type=Path,
        default=None,
        help="Health artifact whose normalized digest must reproduce the payload's health_artifact_sha256.",
    )
    parser.add_argument(
        "--require-health-binding",
        action="store_true",
        help="Fail verification unless --health reproduces and checks the artifact claims.",
    )
    parser.add_argument(
        "--repo",
        type=_repository_argument,
        default=None,
        help="GitHub owner/name used only to resolve a signed artifact locator; never inferred or fetched.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if (args.receipt is None) == (args.day_file is None):
        print(
            "observation receipt verification failed: input_required: pass exactly one of --receipt or --day-file",
            file=sys.stderr,
        )
        return 1

    input_path = args.day_file if args.day_file is not None else args.receipt
    assert input_path is not None
    try:
        registry = load_json(args.registry, "registry")
        if args.day_file is not None:
            day_document = load_json(args.day_file, "day_file")
        else:
            receipt = load_json(args.receipt, "receipt")
    except ObservationVerificationError as error:
        print(f"observation receipt verification failed: {error}", file=sys.stderr)
        return 1

    chain_head_path = args.chain_head if args.chain_head is not None else find_adjacent_chain_head(input_path)
    chain_head: dict[str, Any] | None = None
    if chain_head_path is not None:
        try:
            chain_head = load_json(chain_head_path, "chain_head")
        except ObservationVerificationError as error:
            print(f"observation receipt verification failed: {error}", file=sys.stderr)
            return 1

    health_artifact: dict[str, Any] | None = None
    if args.health is not None:
        try:
            health_artifact = load_json(args.health, "health_artifact")
        except ObservationVerificationError as error:
            print(f"observation receipt verification failed: {error}", file=sys.stderr)
            return 1

    try:
        if args.day_file is not None:
            failures, selected, linkage_checked = verify_day_receipt(
                day_document,
                registry=registry,
                receipt_id=args.receipt_id,
                chain_head=chain_head,
                day_file_path=args.day_file,
                health=health_artifact,
                health_path=args.health,
            )
        else:
            if args.receipt_id is not None and receipt.get("receipt_id") != args.receipt_id:
                print(
                    "observation receipt verification failed: receipt_id_mismatch: standalone receipt is "
                    f"{receipt.get('receipt_id')!r}, not {args.receipt_id!r}",
                    file=sys.stderr,
                )
                return 1
            failures = verify_receipt(
                receipt,
                registry=registry,
                chain_head=chain_head,
                health=health_artifact,
                health_path=args.health,
            )
            selected = receipt
            linkage_checked = chain_head is not None
    except ObservationVerificationError as error:
        print(f"observation receipt verification failed: {error}", file=sys.stderr)
        return 1

    claims_verified = health_artifact is not None and not failures
    facts = checked_facts(
        selected,
        registry,
        linkage_checked,
        binding_checked=health_artifact is not None,
        claims_verified=claims_verified,
        repository=args.repo,
        health=health_artifact,
    )
    artifact_url = facts.get("artifact_url")
    if artifact_url is not None:
        failures = [
            f"{failure}; receipt artifact URL: {artifact_url}"
            if failure.startswith("health_artifact_mismatch:")
            else failure
            for failure in failures
        ]
    if args.require_health_binding and health_artifact is None:
        failures.append(
            "health_binding_required: artifact claim binding was required but not performed "
            "because no --health artifact was supplied"
        )
    if failures:
        print_checked_facts(facts, failures)
        for failure in failures:
            print(f"observation receipt verification failed: {failure}", file=sys.stderr)
        return 1
    print("structure and receipt digest verified; Ed25519 signature verified against supplied registry; "
          "independent signing identity and trust chain not checked")
    if health_artifact is None:
        print(f"observation receipt verification completed: artifact claims NOT verified: {input_path}")
    else:
        print(f"observation receipt verification completed: artifact claims verified: {input_path}")
    print_checked_facts(facts, failures)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
