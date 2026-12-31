#!/usr/bin/env python3
"""Verify per-dataset DSSE evidence receipts against canonical public inputs."""

from __future__ import annotations

import argparse
import base64
import hashlib
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

if __package__:
    from scripts.hardening_common import read_bounded, strict_json
    from scripts.gen_per_dataset_receipt import (
        PREDICATE_TYPE, QUICK_TEST_IDS, StatementError, _validated_inputs,
        canonical_evidence_row, generate_statement, statement_bytes,
    )
else:
    from hardening_common import read_bounded, strict_json
    from gen_per_dataset_receipt import (  # type: ignore[no-redef]
        PREDICATE_TYPE, QUICK_TEST_IDS, StatementError, _validated_inputs,
        canonical_evidence_row, generate_statement, statement_bytes,
    )


LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
BUNDLE_MEDIA_TYPE = "application/vnd.dev.sigstore.bundle.v0.3+json"
DSSE_PAYLOAD_TYPE = "application/vnd.in-toto+json"


class BundleError(ValueError):
    """Raised when a receipt cannot prove its expected per-dataset claim."""


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = strict_json(read_bounded(path))
    except (OSError, ValueError) as exc:
        raise BundleError(f"{label} is not readable JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise BundleError(f"{label} must be a JSON object: {path}")
    return value


def _decode_payload(bundle: dict[str, Any]) -> bytes:
    if bundle.get("mediaType") != BUNDLE_MEDIA_TYPE:
        raise BundleError(f"bundle mediaType must be {BUNDLE_MEDIA_TYPE}")
    envelope = bundle.get("dsseEnvelope")
    if not isinstance(envelope, dict) or envelope.get("payloadType") != DSSE_PAYLOAD_TYPE:
        raise BundleError(f"bundle DSSE payloadType must be {DSSE_PAYLOAD_TYPE}")
    signatures = envelope.get("signatures")
    if not isinstance(signatures, list) or len(signatures) != 1 or not isinstance(signatures[0], dict):
        raise BundleError("bundle DSSE envelope must contain exactly one signature")
    payload = envelope.get("payload")
    if not isinstance(payload, str) or not isinstance(signatures[0].get("sig"), str):
        raise BundleError("bundle DSSE payload or signature is missing")
    try:
        if not base64.b64decode(signatures[0]["sig"], validate=True):
            raise ValueError("empty signature")
        return base64.b64decode(payload, validate=True)
    except (ValueError, TypeError) as exc:
        raise BundleError("bundle DSSE payload or signature is not valid base64") from exc


def _inputs(health: Path, manifest: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    # The canonical generator accepts paths. Give it exactly the bytes that
    # passed strict parsing, once for the entire batch.
    with tempfile.TemporaryDirectory() as directory:
        paths = []
        for label, source in (("health", health), ("manifest", manifest)):
            raw = read_bounded(source)
            strict_json(raw)
            path = Path(directory) / label
            path.write_bytes(raw)
            paths.append(path)
        return _validated_inputs(*paths)


def verify_receipt(*, dataset_id: str, health: Path, manifest: Path, data_dir: Path, identity: str, issuer: str, cosign: Path | None = None) -> str:
    """Verify one receipt's deterministic DSSE payload and optional Sigstore proof."""
    rows, manifest_by_id = _inputs(health, manifest)
    return _verify(dataset_id, rows, manifest_by_id, data_dir, identity, issuer, cosign)


def _verify(dataset_id: str, rows: list[dict[str, Any]], manifest_by_id: dict[str, dict[str, Any]],
            data_dir: Path, identity: str, issuer: str, cosign: Path | None) -> str:
    if not identity.startswith("https://") or not issuer.startswith("https://"):
        raise BundleError("certificate identity and OIDC issuer must be explicit HTTPS values")
    health_row = next((row for row in rows if row["dataset_id"] == dataset_id), None)
    if health_row is None:
        raise BundleError(f"dataset is absent from health snapshot: {dataset_id}")
    expected_evidence = canonical_evidence_row(health_row, manifest_by_id[dataset_id])
    evidence_path = data_dir / f"{dataset_id}.receipt.evidence.json"
    statement_path = data_dir / f"{dataset_id}.receipt.statement.json"
    bundle_path = data_dir / f"{dataset_id}.receipt.sigstore.json"
    expected_statement = generate_statement(dataset_id, expected_evidence)
    if evidence_path.is_file() and read_bounded(evidence_path) != statement_bytes(expected_evidence):
        raise BundleError("persisted evidence row differs from canonical health evidence")
    if statement_path.is_file() and read_bounded(statement_path) != statement_bytes(expected_statement):
        raise BundleError("persisted statement differs from canonical per-dataset statement")
    payload = _decode_payload(_load_json(bundle_path, "bundle"))
    if payload != statement_bytes(expected_statement):
        raise BundleError("bundle DSSE payload differs from canonical per-dataset statement")
    subject = expected_statement["subject"][0]
    if subject["digest"]["sha256"] != hashlib.sha256(statement_bytes(expected_evidence)).hexdigest():
        raise BundleError("statement subject digest does not match canonical evidence row")
    if cosign is not None:
        if not evidence_path.is_file():
            raise BundleError("cosign verification requires the evidence file")
        completed = subprocess.run([
            str(cosign), "verify-blob-attestation", "--bundle", str(bundle_path),
            "--certificate-identity", identity, "--certificate-oidc-issuer", issuer,
            "--type", PREDICATE_TYPE, str(evidence_path),
        ], check=False, capture_output=True, timeout=60)
        if completed.returncode != 0:
            raise BundleError("cosign verification failed for the expected identity and issuer")
    return subject["digest"]["sha256"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--health", type=Path, default=ROOT / "health/latest.json")
    parser.add_argument("--manifest", type=Path, default=ROOT / "datapulse.json")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--dataset-id", action="append")
    parser.add_argument("--quick-test", action="store_true")
    parser.add_argument("--certificate-identity", required=True)
    parser.add_argument("--certificate-oidc-issuer", required=True)
    parser.add_argument("--cosign", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        rows, manifest = _inputs(args.health, args.manifest)
        identifiers = args.dataset_id or [row["dataset_id"] for row in rows]
        if args.quick_test:
            identifiers = sorted(QUICK_TEST_IDS)
        if not identifiers or len(set(identifiers)) != len(identifiers):
            raise BundleError("expected a nonempty set of unique receipt identifiers")
        for identifier in identifiers:
            _verify(identifier, rows, manifest, args.data_dir, args.certificate_identity,
                    args.certificate_oidc_issuer, args.cosign)
    except (OSError, subprocess.SubprocessError, StatementError, BundleError, ValueError) as exc:
        raise SystemExit(f"Per-dataset receipt verification failed: {exc}") from exc
    LOGGER.info("Validated %d receipt structure(s), subject digests and canonical artifact bindings. "
                "Signature, signing identity, issuer and trust chain: %s", len(identifiers),
                "verified by cosign" if args.cosign is not None else "NOT verified (structural checks only)")


if __name__ == "__main__":
    main()
