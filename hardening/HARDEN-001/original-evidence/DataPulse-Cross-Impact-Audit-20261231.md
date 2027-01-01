# DataPulse Cross-Impact Audit — 31 December 2026

**Verdict:** confirmed analogous defects in main source; no demonstrated production integrity incident attributable to OPEN-MY. Open Malaysia RC2 stays on HOLD. Production remediation requires a separately approved change. This is not a blanket health certification.

## Scope and method

Repository r3dz4r/datapulse-my, frozen main 543c3a696b4fa5cbcbffda28363828a6ba0c0019. Draft RC2 892420d7bfe9a5a6687948927db7a56edadf6795. Branch comparison: 35 draft-only commits, 15 main-only commits at audit time; all 19 draft-introduced files under community/open-malaysia. No merge or change to main, draft, deployment or production storage. Detached local checkout clean. Reviewed OPEN-MY-001–005 findings and OPEN-MY-005 historical evidence; these are independent implementations, not automatic propagation of draft changes. Public GETs only for health, publication identity, MCP advertisement and version; synthetic fault injections local only. No paid Pro calls. 

28 Python probe observations and five jq cases in this bundle. Python 3.12.16, jq 1.7, curl 8.14.1. Exact selected MCP function bodies executed using AST with explicit synthetic dependency injection; this does NOT test the FastMCP server lifecycle, deployed middleware, authorization, quotas or network. No dependency installs; FastMCP, pytest, requests and cosign not available. Full CI and cryptographic Sigstore end-to-end verification not rerun. Source review covers the release workflow requiring cosign. External verifier self-test passed. Python edge results may differ on 3.11.

## Findings and cross-impact

Severity here is suggested priority, not proof of exploitation or present outage. C = demonstrated on pinned source in controlled fixtures; L = source/contract limitation; O = live observation; U = not verified.

| ID | Pilot antecedent | Current main analogue and observation | Classification / priority |
|---|---|---|---|
| X01 | 001 future timestamp unknown | Exact jq classifier in scripts/check.sh accepts Last-Modified 2027-01-01 at 2026-12-31 as fresh, age 0. Future content date refused; malformed content offset refused. No future headers found in frozen or repeated served snapshot. | C / high |
| X02 | 003 D4 invalid timestamp | scripts/health_policy.py classifies +00:99 and Z:30 as fresh; scripts/observation_receipt.py parses +00:99, rejects Z:30; MCP _evidence_refusal accepts invalid +00:99 snapshot time. Python helper not primary jq classifier. | C / medium |
| X03 | 005 D3 floating boundaries; 001 boolean threshold | publication_freshness_gate.deployment_age_verdict returns fresh for year 1 to year 9999 plus 1 microsecond at exact threshold 87649392h. Ordinary 39.6s at .011h fresh, ordinary 24h +1us stale. Boolean True accepted by direct function; CLI parses strings as floats. | C extreme edge / low |
| X04 | 005 D1 short Content-Length | Curl direct-path flags reject short and broken chunk transfer with exit 18 despite HTTP 200; check.sh checks curl exit. Observation pilot unbounded read and external fetch also reject incomplete transfers, not silently seal them. Capture module rejects truncated flag and over-limit raw body. No confirmed analogous silent truncated bundle. | Negative control |
| X05 | 005 D2 uncaught interrupted transfer | observation_pilot._fetch and verify_external.fetch_json both let IncompleteRead escape on both short and interrupted chunked response. Outer pilot isolates exception, so no successful capture; external verifier's expected controlled error path incomplete. | C / medium |
| X06 | 003 D2 duplicate key | Signed receipt envelope duplicate receipt_id (first conflicting, second valid) accepted exit 0; actual Ed25519 payload mutation and health mutation correctly rejected. No signature forgery shown. Fuel JSON normalizer accepts conflicting date keys, computes same normalized projection digest as clean input; raw bytes/digest differ. | C / high |
| X07 | 003 D3/D5 malformed JSON/nesting | observation_verify.py rejects array and 1500 nested arrays without traceback on this Python; invalid UTF8 exits 1 with traceback. No explicit uniform bounded parsing contract established. MCP _health_by_id last-wins for duplicate dataset IDs (malformed snapshot prerequisite); live and main rows unique. | C diagnostic / medium; nesting U |
| X08 | 003 D1 evidence scope/authenticity | Per-dataset verifier without --cosign accepts synthetic matching DSSE statement + fake signature, exit 0 'Verified 1 per-dataset receipt(s)'. Structural mode is intentional and release workflow passes --cosign. Public MCP signature helper checks cosign, digest, canonical statement; actual runtime untested. Clarify wording; not signature bypass. | C labeling / medium |
| X09 | 003 D1 evidence scope | Pro bulk helper marks unprobed unknown-freshness row with last_checked null as verified_count=1; builds digest/reference without retrieval of bundle. requested_count=3 includes duplicate, verified_count=1/error_count=1 deduped. Export report digest independently matched; note explicitly disclaims new signature and semantic truth. | C semantics / medium |
| X10 | 005 D4 oversized metadata | Main architecture separate; observation capture has raw cap, but no reproduced emitter/verifier manifestation for exact pilot oversized-column case. Bounds on received JSON, receipt metadata, manifest keys deserve dedicated tests. | U / follow-up |
| X11 | 005 D5 replay false pass | Pilot replay_acceptance.py absent from main. Main failure-corpus checker checks required fields but uses set membership for failure IDs, not duplicate-count detection, and iterates affected_datasets; empty array potentially vacuous. Source-only, no end-to-end corpus mutation run. CI has acceptance diagnostic tests. | L theoretical / follow-up |
| X12 | 001–005 undocumented fuel fields | fuelprice_json_v1 includes diesel_skds and diesel_budi. Pilot interpretations remain tentative; no official definitions verified in this audit; do not make policy/economic claims from these columns. | U semantic / follow-up |

Additional scope: primary ArcGIS requests streaming/byte cap and GTFS curl/ZIP checks inspected only; no full collector runtime simulation. MCP live transport receipts are deliberately header observations and label unverified body/content fields; HTTP 200 is not content proof. No inferred completeness guarantee from that header mode. Main external verifier self-test passes; full independent service trust chain not tested.

## Live observations and provenance

Public https://www.data-pulse.my/health/latest.json: first checked_at 11:26:07 UTC, second 11:46:54 UTC; main checked_at 12:39:03 UTC, second served snapshot 52m09s behind pinned main. Both 448 unique rows; no future Last-Modified found. Main: 142 fresh, 129 aging, 118 stale, 43 reference, 9 unknown-freshness, 3 degraded, 2 unreachable, 2 discontinued. Served repeat: 142 fresh, 132 aging, 115 stale, 43 reference, 9 unknown-freshness, 3 degraded, 2 unreachable, 2 discontinued. Dataset statuses describe source observations, not health of the verification platform. The served digest matches publication-identity.json exactly: 0d3cc66ace9376ca4dae6ae880e3a8dddf7613cf2d6a7c31507cd933777ca471. Identity compares against pinned accepted revision, not newest main. No evidence of misbinding; age/lag deserves operations follow-up, not attribution to pilot defects. Root cause unknown.

Fuelprice in pinned and served repeat is fresh, 987 rows, latest effective date 2026-12-31, reported byte length 214423 (JSON catalogue API, not pilot 56965-byte CSV). This is observation evidence, not an independent raw upstream refetch.

Public https://mcp.data-pulse.my/version reports source commit 9665a55873771dc219beb8191eedd155e0682e36, v4.0.0b3+9665a55, SHA-256 982aa11a5740c223aa86db6990c071516842de21fc65649e5292603865bf3998, 165609 bytes. Source file at that commit equals pinned main source file. Reproduced two source-marker substitutions in scripts/sync_mcp_deployment.sh; digest matches live exactly. Main and retrieved MCP advertisements agree on 19 tools. This is evidence of source identity as reported, not independent server attestation or proof of runtime availability of every tool. Pro mode code reviewed; authenticated Pro runtime and deployment target not accessible, no paid calls.

Real signed observation: from pinned main's observation-receipts/days/2026-12-31.json, receipt c2722d0781e006972cf0a1d48bd7d4b1e7c7813e853843f1f633b7c01d93c47c, observed 13:00:53 UTC, pins 154738367aac8d46e8fa02f1f0d9cc7f0fc0774c health/latest.json checked 12:14:38 UTC; reconstructed digest 347e01378d225f4f6f128678baae96d03ccab124913ba441decffe5e82435654, public key registry verification and health binding zero failures. No chain traversal or independent key trust anchor tested. The newest main health is a different artifact and no receipt with matching digest was located in that pinned day's file; do not conflate signing cadence with latest unsigned health. 

Comparator drift: compare_health.py against all 448 main rows and manifest found 133 status differences (58 fresh→aging, 39 aging→stale, 19 fresh→unknown, 11 fresh→stale, 2 discontinued→unreachable, 2 reference→unknown, 2 aging→unknown). The primary jq rules have additional domain/lag overrides; this is disagreement, not proof 133 main rows are wrong. If helper is used as oracle, align policy or explicitly document intentional differences.

## Reproduce offline

Use pinned detached checkout. Run from extracted evidence directory:
```
python3 audit_probes.py /path/to/pinned/repo > replay-python.json
python3 jq_probes.py /path/to/pinned/repo > replay-jq.json
sha256sum -c SHA256SUMS
```
Dependencies Python 3.12, cryptography and normal repo dependencies needed by imports, curl and jq. Local loopback only; private ephemeral signing key never saved. Fresh test keys and temp paths vary, so compare outcomes rather than byte-identical replay output. jq script extracts actual classifier, does not invoke full pipeline. MCP uses isolated function-body tests. A reproduction on Hermes should add actual Python 3.11 and full CI, including full FastMCP local fixture integration and cosign positive/negative controls; obtain distinct approval for any new production/paid access.

Source links (pinned):
- https://github.com/r3dz4r/datapulse-my/blob/543c3a696b4fa5cbcbffda28363828a6ba0c0019/scripts/check.sh#L1794
- https://github.com/r3dz4r/datapulse-my/blob/543c3a696b4fa5cbcbffda28363828a6ba0c0019/scripts/health_policy.py#L348
- https://github.com/r3dz4r/datapulse-my/blob/543c3a696b4fa5cbcbffda28363828a6ba0c0019/scripts/observation_verify.py#L103
- https://github.com/r3dz4r/datapulse-my/blob/543c3a696b4fa5cbcbffda28363828a6ba0c0019/scripts/observation_normalize.py#L570
- https://github.com/r3dz4r/datapulse-my/blob/543c3a696b4fa5cbcbffda28363828a6ba0c0019/mcp/server.py#L3191
- https://github.com/r3dz4r/datapulse-my/blob/543c3a696b4fa5cbcbffda28363828a6ba0c0019/scripts/sync_mcp_deployment.sh#L92

## Decision and remediation proposal (not executed)

1. High priority: refuse materially future transport dates; preserve original signal and explicit unknown reason. Strict duplicate-member rejection for raw data and receipt envelopes; retain byte and projection digests separately. Add signed/tampered, duplicate-key parser and normalizer tests.
2. Medium: strict timestamp syntax, shared policy/parity matrix, typed incomplete-transfer and malformed UTF8 errors, explicit JSON size/depth contracts. Use fixed-point/microsecond comparisons where contract requires precision. Separate published row, freshness classification, structural consistency and cryptographic verification in MCP/Pro response semantics; explicit unique requested count.
3. Acceptance: test all five pilot defect families and new cases independently on local pinned main candidate, including collector transport and metadata boundaries, full CI, actual Sigstore validation, Pro and public local integration, no false passing negative controls. Compare live and pinned accepted revision in a read-only observation; separately investigate publication lag.
4. Keep main unchanged until approval; no rollback or incident declaration from these fixture results alone. Maintain OPEN-MY hold independently.

Authenticity boundary: cryptographic verification binds signed claims to matching artifacts and trusted key material, not correctness of the original publisher's data, true wall clock, or fitness for economic decisions. Self-reported source identity and unkeyed digests are consistency signals, not independent authentication. No archive for this audit is a replacement for OPEN-MY historical evidence; original files untouched.
