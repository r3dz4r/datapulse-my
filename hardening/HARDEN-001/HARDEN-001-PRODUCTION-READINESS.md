# Production readiness and limits

**Production deployment is NOT AUTHORISED.** This is a branch-local release candidate. There was no service inspection requiring privileged access, deployment script execution, workflow edit, configuration change, key rotation, paid call or authenticated Pro query.

## Publication evidence

All times below are UTC on 31 December 2026. The host's local date crossed into 1 January 2027. Historical and repeated observations are separate samples.

| Measure | Archived comparison | Repeat comparison |
| --- | --- | --- |
| Main revision | 543c3a696b4fa5cbcbffda28363828a6ba0c0019 | e7303b0f4105ae0433f16e6a9debd6c9df47c026 |
| Main checked_at | 12:39:03 | 16:26:14 |
| Served checked_at | 11:46:54 | 15:40:27 |
| Main ahead | 3,129 seconds | 2,747 seconds |
| Accepted revision | 351332ee22ecf21201e724f1d12c3537d4f13d10 | 5dd4a19dc665347597e617b60b855c6ca9596da4 |
| Signed snapshot checked_at | 09:16:21 | 09:16:21 |

The original first served sample was at 11:26:07. The second supplied the archived identity pairing. The mission's pinned main d2302029140a9965d76cf4ab29b79e0d368f6b33 was at 13:06:09. It is distinct from moving local main. Each measured snapshot contained 448 unique IDs. See `runs/dimensions.json` and `runs/provenance.json`.

At 17:23:59–17:24:01 UTC, three unauthenticated GETs returned HTTP 200. The health response matched the accepted revision's health/latest.json and the identity's data_health_sha256, e0588e751a32afb10106410c4db7dcfb912d97a4d43b1911b02a7c46be9e5c3a. The manifest hash also matched. The identity's health_sha256 matched the decompressed signed snapshot named by health_snapshot_ref. Its earlier timestamp belongs to a different artifact. No signature over the latest served bytes is implied.

The Pages workflow checks accepted_main_commit and distinguishes health/accepted/latest.json from health/latest.json. The identity's pinned_source lag of zero is relative to its selected source. Two later local main health commits explain the observed revision gap. Comparing those commits with the accepted revision showed no scripts or MCP changes. The architecture permits this gap. Which scheduling, queueing or deployment step accounted for each minute is unknown. No process or production logs were examined. No current health guarantee follows from this sample.

## MCP and receipts

The version response matched the archived version bytes. Replacing exactly the two source defaults in the Git copy of mcp/server.py at 9665a55873771dc219beb8191eedd155e0682e36 reproduced 165,609 bytes and SHA-256 982aa11a5740c223aa86db6990c071516842de21fc65649e5292603865bf3998. This checks marker transformation and the server's reported digest only. It does not measure loaded dependencies, runtime integrity or the separately configured Pro service.

The public advertisement is outside the three-URL repeat allowlist. Its archived bytes match the audited, pinned and sampled-main Git copies. Local discovery was regenerated and checked in scratch. The public advertisement was not fetched again. The signing registry and receipt history are archived inputs. All day entries were checked against their own pinned health artifacts. No remote key custody, independent trust root or live Sigstore verification was established.

## Before any future rollout

1. Independently check the delivered ZIP digest and run the offline verifier, fresh replays, controls and acceptance command. Review the exact skips and restore history only in an authorized test environment.
2. Confirm the target image includes scripts/health_policy.py and the correct source files for both MCP and the pipeline. Review the marker derivation in scripts/verify_mcp_deployment.py and copying in scripts/sync_mcp_deployment.sh. The current derivation tracks server.py and two receipt scripts. A future helper-only change could leave its stamp unchanged.
3. Resolve the first-attempt onboarding decision described in the remediation report. A truncated first probe with no previous measurement produces a schema-invalid row on both revisions. A failed repeat probe preserves the prior observation and passed schema validation in the loopback test.
4. Exercise real release identity and trust material through the existing operator-controlled checks. Confirm rejected signatures withhold bundles. Validate strict client behavior with nullable digests and extra fields. Test the published health schema and downstream rendering before applying new diagnostic fields to any real observation.
5. Evaluate caps against future dataset growth, inspect date-only hourly measurements and review staged lag allowances against publisher schedules. Observe whether accepted-revision lag persists across cycles under separate authorization.
6. Require separate owner approval for any push, merge or deployment. No operator action is implied by successful local tests.
