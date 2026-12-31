# OPEN-MY-004 — evidence integrity hardening / RC2

Public launch HOLD; no human trials yet. Baseline RC1: 2ae36197103b78e998be386ea810a69fe494eb6b.

## Read-only evidence audit
OPEN-MY-003-20261231-110746.zip, 214,662 bytes, SHA-256 ef4df64a26338f621409abd26ad12c9844063b4a4724c52aaac45b8e2a2e9b2c, passed ZIP integrity and all 227 listed SHA-256 checks with exact member coverage. Original archive unchanged. Hermes's previous archive recovery is documented in this archive; original OPEN-MY-001 ZIP itself was not supplied here. No historical evidence was reconstructed.

Replayed all 53 archived inputs/tamper fixtures independently against files retrieved from exact baseline commit on Python 3.12.16: 42/53 expectations met, 52/53 exact prior behavior reproduced. The deep nesting input already rejected cleanly on this interpreter; Hermes reported a traceback on Python 3.11.15. RC2 explicitly limits JSON nesting to 32 and size to 64 KiB. Both malformed offsets reproduced; all nine tamper failure cases reproduced.

## RC2 controls
- Strict ISO timestamp subset: full date, T, seconds, optional 1–6 fractional digits, Z or signed HH:MM (00–23 hours and 00–59 minutes); calendar validity checked. No offset seconds, spaces or malformed suffixes.
- JSON parser rejects duplicates at every depth, non-finite numbers, invalid encoding, non-object roots, oversize payloads and excessive nesting. Controlled CLI error exit 2.
- Collector/verifier share CSV parsing and fixed/derived metadata contract; exact types, required fields, UTC and MYT clock equivalence, and report consistency checked. Unknown or missing fields reject. Report LF and CRLF treated as equivalent for local consistency, not byte equality.
- Verifier now returns explicit local_bundle_consistency scope, source_authenticity not_established and recorded metadata claims not independently verified. Digest covers the exact bytes of source.csv, evidence.json and REPORT.md, in a fixed length-framed order, with domain separation.
- Optional --expected-bundle-sha256 checks against a separately retained digest. No external trust anchor is created by collecting or verifying alone. Consistent replacement of both timestamps and report can pass local consistency, but fails comparison with the original independently retained digest. A matched digest proves equality to the supplied reference, not publisher authorship, HTTP status at capture or clock truth. No cryptographic signature or trusted timestamp service is provided.

## Local results (offline)
20/20 named unittest methods (9 existing + 11 hardening; subcases) passed; all 53/53 historical expected outcomes passed. Valid archived first capture accepted. No RC2 live retrieval attempted here. Test on original archive independently on Hermes.

From community/open-malaysia:
```sh
python3 -m unittest -v test_open_malaysia test_evidence_hardening
python3 replay_acceptance.py /path/to/verified/extracted/OPEN-MY-003-20261231-110746
```
The replay script uses the archived fixture data, not archived executable code; run only on the verified archive. Recheck live RC2 capture and independent digest before advancing. Human usability, formally undocumented field definitions/exclusion, attribution review and owner approval remain open.
