# DataPulse HARDEN-001 · Executive summary

**Candidate f512b47d4687d7c8f7ff1bb2a203cbf41c44ed41** is a local branch revision. It changes evidence processing, verification output and associated tests. It leaves production, public history, signing keys, release workflows and the health taxonomy unchanged.

| Decision | Verdict |
| --- | --- |
| Remediation | **PASS** |
| Independent acceptance readiness | **READY** |
| Production deployment authorisation | **NOT AUTHORISED** |

## Findings

* A future HTTP timestamp could produce a zero-day fresh result. The classifier now retains the timestamp, gives a machine-readable reason and withholds an age. Conflicting JSON claims and duplicate dataset IDs are rejected before selecting or signing evidence.
* Malformed offsets, incomplete transfers, invalid UTF-8 and over-limit JSON now have explicit failure paths. The corrected extreme-date tests demonstrate and cover real microsecond precision loss. The audit's original January endpoint used a December bound.
* Per-dataset structural checks no longer imply authentication. A bad Ed25519 signature fails with accurate output. All 28 archived signatures and their separately pinned artifacts verified against the supplied registry. There is no evidence of signature forgery.
* Pro counts now separate requests, observations and classification. Unprobed rows carry no receipt digest. An expected reference or unsigned report digest supplies no authentication.
* All 133 policy differences are accounted for. The primary classifier retained all 448 statuses under historical replay. The diagnostic comparator is unsuitable as a publication oracle.
* The failure corpus rejects duplicate and vacuous records. Deliberately corrupted result expectations fail the package's own checks.

## Decision record

| Gate | Evidence and disposition |
| --- | --- |
| Historical reproduction | PASS — 28 Python and five jq observations on both pins. P06 expectation corrected |
| High priority | PASS — future clocks and contradictory inputs rejected, policy differences accounted for |
| Medium priority | PASS — timestamp, transfer, bounds, signature scope, Pro and corpus tests |
| Regression | PASS — 2,826 passed, 9 skipped, 11 shell scripts passed |
| Adversarial controls | PASS — 90 focused tests, no skips |
| Harness controls | PASS — 16 result mutations rejected, plus independent corpus failures |
| Historical compatibility | PASS — 28 registry signatures and pinned health bindings |
| Authenticity semantics | PASS — Ed25519 positive and negative controls. Release trust chain untested |
| Freshness reconciliation | PASS — 448 rows and 133 differences explained |
| Public MCP | PASS locally — in-process calls and regenerated advertisement |
| Pro | PASS locally — unique requests, measured and unprobed counts, unsigned export |
| Production architecture | Unchanged — branch-only changes |
| Original evidence | PASS — both outer digests and 19 inner records verified |
| Candidate reproducibility | PASS — pinned commands, committed sources and independently checked package |

## Remaining limits

The repeated public response matched its accepted revision, which trailed sampled local main by 45 minutes 47 seconds. The time spent in each deployment stage remains unknown. This sample provides no runtime attestation. A first-ever interrupted transfer with no previous measurement fails schema validation on both revisions. Review the onboarding policy, hourly date precision, undocumented fuel fields, package inclusion of scripts/health_policy.py and authentic release trust material before any deployment decision.

Independent review should start with [the report](HARDEN-001-REMEDIATION-REPORT.md), check the external digest, rerun all three local trees and the exact test selection, and challenge the [policy ledger](HARDEN-001-FRESHNESS-POLICY-RECONCILIATION.csv) and [Pro counting contract](HARDEN-001-API-COMPATIBILITY.md). The candidate is separate from OPEN-MY. No remote publication or launch is part of this work.
