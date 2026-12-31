"""Verify local evidence consistency, optionally against an independently held digest."""
import argparse
import csv
import hmac
import json
from pathlib import Path

from evidence_core import (MAX_BYTES, MAX_JSON, MAX_REPORT, HEX, bundle_digest,
                           manifest, read_bounded, render_report, strict_object)


def verify(folder, expected_digest=None):
    blobs = {name: read_bounded(folder / name, limit) for name, limit in
             (("source.csv", MAX_BYTES), ("evidence.json", MAX_JSON), ("REPORT.md", MAX_REPORT))}
    evidence = strict_object(blobs["evidence.json"])
    expected = manifest(blobs["source.csv"], evidence["retrieved_utc"], evidence["retrieved_myt"])
    if evidence.keys() != expected.keys():
        raise ValueError("Evidence fields missing or unexpected")
    for key, value in expected.items():
        if type(evidence[key]) is not type(value) or evidence[key] != value:
            raise ValueError(f"Mismatch: {key}")
    # Accept historical Windows CRLF reports only as equivalent text;
    # the optional bundle digest still binds exact bytes.
    if blobs["REPORT.md"].replace(b"\r\n", b"\n") != render_report(expected):
        raise ValueError("REPORT.md does not match the validated evidence manifest")
    digest = bundle_digest(blobs)
    if expected_digest is not None:
        if not HEX.fullmatch(expected_digest):
            raise ValueError("Expected bundle digest must be 64 lowercase hex characters")
        if not hmac.compare_digest(digest, expected_digest):
            raise ValueError("Bundle digest mismatch")
    return {"verified": True, "verification_scope": "local_bundle_consistency",
            "bundle_sha256": digest,
            "external_digest_match": True if expected_digest is not None else None,
            "source_authenticity": "not_established",
            "metadata_provenance": "recorded_claims_not_independently_verified",
            **expected}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--expected-bundle-sha256", help="Digest obtained separately from a trusted prior record")
    args = p.parse_args()
    try:
        print(json.dumps(verify(args.folder, args.expected_bundle_sha256), indent=2))
    except (OSError, ValueError, KeyError, TypeError, csv.Error, OverflowError, RecursionError) as exc:
        p.exit(2, f"Verification failed: {exc}\n")


if __name__ == "__main__":
    main()
