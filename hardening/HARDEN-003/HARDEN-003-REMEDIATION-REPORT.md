# HARDEN-003 remediation report

2027-01-01 UTC · Board `t_3aa91e3e` · `DATAPULSE-HARDEN-003-HARDEN-002-ITEMS-1-4`

**Local result — Blocked by two out-of-scope OKF fixtures.** This covers items 1–4 of the HARDEN-002 recommendation for rejected candidate `99b3a3277298fc89919ea969e532b83d06675303`. The base was `4ecb744bf41bf60ccbdaebf1bc5af0e3cfb1f826` on `session/dp-harden-003`, which contains the PR #6334 squash `ede90cf19f79c461e6e937132b5cb25d24cf305a`. The independent release decision remains open.

## Reproductions and changes

| Case | Before | After |
| --- | --- | --- |
| Ambiguous claims | The [producer emitted fresh evidence](runs/receipt-before.stdout) for stale then fresh `status` members and a 4,097-byte name. The structural verifier rejected both. | [Both rejected](runs/receipt-after.stdout) each malformed document before selection. Ordinary input and a 4,096-byte name round-tripped with identical evidence and statement bytes. |
| Execution accounting | The [historical checker accepted](runs/accounting-before.stdout) a contradictory failure count, an error before a success marker and a false final percentage. | [Validator regressions](runs/validator-tests.stdout) exercise the same mutations on the preserved historical stream and a new positive control, plus missing output, moved skips, missing tests, other diagnostics, bad time intervals and command drift. |
| Transfer encoding | [Both readers accepted](runs/transfer-before.stdout) repeated `identity` then `gzip` and repeated `identity` then `identity`. | [Both rejected](runs/transfer-after.stdout) repeated fields in either order and comma lists. Absent encoding and one identity encoding still work. |
| False timestamp | [Both fixtures](runs/timestamp-before.stdout) lost `false` and reported `fresh` at age one day. | [Both retained false](runs/timestamp-after.stdout), gave `unknown-freshness` and `invalid-last-modified`, and withheld the age. |
| Pro contracts | The [HARDEN-002 client replay](runs/pro-before.stdout) showed v1 returning a string and count 1 in the earlier build, then null and count 0 under the same schema. | [Bulk v2](runs/pro-after.stdout) and [report v2](runs/pro-client-sdk.stdout) expose the corrected model. The public and Pro tool input schemas compared equal to the two archived versions. |

### 1. Receipt inputs

`scripts/gen_per_dataset_receipt.py` now uses `health_policy.read_json` for both health and manifest inputs. That bounded UTF-8 reader rejects duplicate decoded member names at every level and names over 4,096 UTF-8 bytes, including fields omitted by projection. `scripts/verify_per_dataset_receipt.py` uses the same input path and reader for bundle JSON. It no longer needs a temporary copy followed by a second parser.

The raw health bytes, projected public evidence and DSSE statement remain distinct. In the replay, the ordinary and at-limit raw digests differed. Both yielded evidence SHA-256 `3ffdbc61ccaa8a6bc5eb1fc7a1da63d310bf6bae210823e1603214f3f128fe67` and the same statement. The verifier compared the statement with the preserved bundle payload. That structural check did not authenticate a signature. No normalization or signing format changed. [Two quick generations](runs/offline-smoke.stdout) also produced byte-identical files.

The regressions in `scripts/tests/test_gen_per_dataset_receipt.py` and `scripts/tests/test_verify_per_dataset_receipt.py` cover health, manifest, escaped names, multibyte limits, no output on rejection and a previously matching DSSE payload.

### 2. Acceptance accounting

[validate_acceptance.py](validate_acceptance.py) checks the exact command, ordered node IDs, status, epoch bounds and stderr. It counts progress marks, checks every cumulative percentage, matches the exact summary and duration, and consumes the entire shell suffix against the [standalone chain](runs/shell.stdout). The only allowed stderr is the [one expected browser fixture retry](runs/shell.stderr). It never executes recorded commands.

[test_validate_acceptance.py](test_validate_acceptance.py) uses the original HARDEN-001 stream solely as a parser fixture with the nine historical skip positions. The full command allows no skips. The original checker ran on temporary copies. The HARDEN-001 tree remains `7b7dbc2b25ab0d706f5ea612b5477c80382140da`. The HARDEN-002 reports, client script and sample data were read from `/home/redza/.worktrees/wt-dp-harden-002-acceptance/hardening/HARDEN-002`. These checks do not establish the provenance of an old terminal capture.

### 3. Transfer and freshness

`scripts/observation_pilot.py` and the standalone `scripts/verify_external.py` check all Content-Encoding fields before reading bytes. `scripts/tests/test_observation_pilot.py` covers absent, case-insensitive identity, empty, unsupported, combined, repeated and contradictory encodings. The separate HTTP replay used loopback only.

`scripts/check.sh` reads `$probe.last_modified` directly. jq already returns null for an absent field. The previous `// null` also discarded the boolean false. `scripts/tests/test_check_adapters.sh` exercises the actual snapshot function at `2026-03-01T00:00:00Z` with local `ckan` and `kpdnkk` fixtures. A valid content date cannot override a malformed or future timestamp. Missing signals alone yield unknown freshness. Null plus a valid content date still permits classification.

### 4. Pro client migration

`mcp/server.py` now returns `datapulse/pro/bulk-verification/v2` from `bulk_verify_datasets` and `datapulse/pro/evidence-report/v2` from `export_evidence_report`. Both tools advertise the change. The boundary applies to every response, including fully observed batches. There is no v1 fallback. `mcp/tests/test_server.py` checks both contracts through the in-memory client.

1. Gate on `schema`. Read `results` for bulk or `datasets` for reports. Handle `receipt_digest` as nullable. A null `last_checked` denotes an unprobed row with no digest. A projected `sha256:…` digest alone does not prove that a receipt exists.
2. Use `requested_count` for raw requests and `unique_requested_count` for deduplicated IDs. The latter equals `published_row_count + error_count`. The published row count equals `published_observation_count + unprobed_count`. Use `verified_count` only for published observations with projectable evidence. The examined versions use these names. Neither `observed_count` nor `unprobed_source_truncated` appears in the supplied comparison or implementation.
3. Treat URLs as expected references only. `receipts_retrieved_count`, `evidence_structurally_validated_count`, `receipt_content_matched_count` and `cryptographically_authenticated_count` are all zero. No semantic truth is asserted. Recompute `report_sha256` over sorted compact UTF-8 JSON with that field removed for report integrity only.

The [mixed client check](runs/pro-client-sdk.stdout) sent four IDs, including a repeat and one unknown. It reconciled three unique IDs to two published rows, one observation, one unprobed row and one error. The observed digest matched the separately generated receipt. No receipt fetch occurred. The unsigned report checksum reproduced. The initial [SDK accessor warnings](runs/pro-client.stderr) cleared with current accessor names and stdout was identical.

## How the tests ran

The [workspace check](runs/workspace.stdout) records the sparse checkout and the matching source bytes. The supplied tree excludes `attestations/`. The server and passport tests open `attestations/latest/index.json` directly. For the full runs I used a disposable local Git clone at `hardening/HARDEN-003/.test-tree` under the workdir. It had the same detached base and the tracked index blob `0019c5e2c1cdaca5ca24f1158d980909cd327305`. I did not change the supplied sparse patterns, fabricate attestation data or skip tests.

The [before snapshot](runs/sources-before.stdout) had the new regressions and original implementation. The [after snapshot](runs/sources-after.stdout) records the six implementation files and five test files. I changed the external verifier test import to an absolute import after the first run. The same 14 tests [failed again](runs/focused-final-before.stdout.gz) against the original implementation. Both independent collections contained the same 1,319 distinct node IDs in the same order. The supplied command lists 89 Python paths, including the helper `generator_harness.py`, then seven shell scripts.

`acceptance-before` exited 1 with 14 failures and 1,305 passes. The failures cover three Pro cases, five receipt cases and six transfer cases. The chained scripts did not run on that exit. The [separate adapter run](runs/adapters-before.stderr) failed on both false timestamps with exit 5. The [focused rerun](runs/focused-final-after.stdout) passed all 29 selected cases, the [broader checks](runs/boundaries.stdout) passed 231, and the [standalone shell chain](runs/shell.stdout) exited 0.

**The requested command exited 1.** The [post-fix transcript](runs/acceptance.stdout.gz) records 1,318 passes, one failure and zero skips. The [node-by-node comparison](runs/comparison.stdout) confirms that all 14 pre-fix failures cleared. The only failure is `scripts/tests/test_gen_okf_bundle.py::test_matches_golden_fixture`. The nonzero pytest exit stopped the shell suffix again. The [strict validator](runs/validation-stale-pins.stderr) rejected this capture. The shell tests passed separately.

The [byte comparison](runs/okf-comparison.stdout) identified exactly two changed files among 12 OKF outputs. Both pin the SHA-256 of `scripts/gen_per_dataset_receipt.py` and `scripts/verify_per_dataset_receipt.py` on lines 12–13. Only those digests differ. The [quick generator](runs/okf-derivation.stdout) reproduced the test rendering and confirmed every source hash. The two expected files below are outside the authorized paths. They remain untouched.

- `scripts/tests/fixtures/okf/expected/computations/data-gov-my.md`
- `scripts/tests/fixtures/okf/expected/computations/data-gov-my-openapi.md`

The smallest next step requires permission to refresh those two test fixtures from the generator, rerun the exact command and validate the new capture. The branch remains uncommitted because the brief conditions a commit on acceptance.

[All 34 validator tests](runs/validator-tests.stdout) passed. This includes correctly refusing the failed capture. The independent [parser control](runs/parser-control.stdout) ran the four affected Python test modules (202 passes) and seven shell checks. It supplies a complete, successful stream for mutation tests. The validator rejects its command if substituted for full acceptance. A [negative check](runs/red-accounting.stdout) also rejected the failed pre-fix run after falsifying its exit and supplying the expected warning in temporary copies.

[All 352 MCP tests](runs/mcp.stdout) passed after [local discovery regeneration and checking](runs/discovery.stdout) in the disposable checkout. All required tool hints were present. The [discovery diff](runs/discovery-diff.stdout) contained only source hashes, source dates and the corresponding `agent.json` update date. No generated changes were copied to the supplied worktree. The report control moved from exit 1 to 0. [Final checks](runs/final-checks.stdout) confirmed the tested source bytes and a clean `git diff --check`.

### Reproduction environment

The following setup applies to the recorded commands. The usage directory was temporary. The proxy settings keep normal external HTTP clients offline while allowing loopback fixtures. No production probe, external signing, deployment, push or publication was performed.

```bash
cd /home/redza/.worktrees/wt-dp-harden-003
unset PYTHONPATH
export PATH=/home/redza/datapulse-dev/.venv/bin:/home/redza/.hermes/node.backup-v22.23.1/bin:$PATH
export DATAPULSE_USAGE_DIR="/home/redza/.worktrees/wt-dp-harden-003/hardening/HARDEN-003/.test-usage"
export HTTP_PROXY=http://127.0.0.1:1 HTTPS_PROXY=http://127.0.0.1:1 ALL_PROXY=http://127.0.0.1:1
export NO_PROXY=localhost,127.0.0.1,::1
export http_proxy="$HTTP_PROXY" https_proxy="$HTTPS_PROXY" all_proxy="$ALL_PROXY" no_proxy="$NO_PROXY"
```

For the full runs, I created the disposable checkout locally and pointed only its default remote branch reference at `origin/main`. The `sources-*.stdout` files identify the inputs copied into each checkout state.

```bash
git clone --quiet --local --no-checkout . hardening/HARDEN-003/.test-tree
git -C hardening/HARDEN-003/.test-tree checkout --quiet --detach 4ecb744bf41bf60ccbdaebf1bc5af0e3cfb1f826
git -C hardening/HARDEN-003/.test-tree remote set-head origin main
```

Exact acceptance command, run from the populated clone

```bash
env -u PYTHONPATH PATH=/home/redza/datapulse-dev/.venv/bin:$PATH python3 -m pytest -q mcp/tests/test_bounded_listing.py mcp/tests/test_dynamic_dataset_count.py mcp/tests/test_error_contract.py mcp/tests/test_harden_contract.py mcp/tests/test_mcp_accept_header.py mcp/tests/test_mcp_answerability_benchmark.py mcp/tests/test_mcp_citation_resource.py mcp/tests/test_mcp_data_passport.py mcp/tests/test_mcp_freshness_summary.py mcp/tests/test_mcp_latency_budget.py mcp/tests/test_mcp_three_call_path.py mcp/tests/test_mcp_verify_dataset.py mcp/tests/test_mcp_version_endpoint.py mcp/tests/test_refusal_taxonomy.py mcp/tests/test_search_vocabulary.py mcp/tests/test_server.py mcp/tests/test_verify_dataset_contract.py scripts/tests/generator_harness.py scripts/tests/test_artifact_path_overrides.py scripts/tests/test_cadence_classification.py scripts/tests/test_canary_thresholds.py scripts/tests/test_check_due.py scripts/tests/test_ci_regenerates_before_validation.py scripts/tests/test_compact_path_memory_bound.py scripts/tests/test_daily_history_retention.py scripts/tests/test_derive_expectations.py scripts/tests/test_discontinued_status.py scripts/tests/test_discovery_artifact_change_gate.py scripts/tests/test_dosm_boundaries_onboarding.py scripts/tests/test_extract_content_freshness.py scripts/tests/test_extract_parquet_freshness.py scripts/tests/test_extract_pdf_freshness.py scripts/tests/test_gen_ai_catalog.py scripts/tests/test_gen_dataset_passports.py scripts/tests/test_gen_mcp_reference.py scripts/tests/test_gen_okf_bundle.py scripts/tests/test_gen_per_dataset_receipt.py scripts/tests/test_generate_profiles.py scripts/tests/test_harden_evidence.py scripts/tests/test_health_canary.py scripts/tests/test_health_history.py scripts/tests/test_health_policy.py scripts/tests/test_history_memory_bound.py scripts/tests/test_lookup_classification.py scripts/tests/test_mcp_default_branch_derivation.py scripts/tests/test_mcp_provenance_hardening.py scripts/tests/test_mcp_session_readiness.py scripts/tests/test_mcp_source_marker_parser.py scripts/tests/test_mcp_source_sync.py scripts/tests/test_mcp_sync_circuit_breaker.py scripts/tests/test_mcp_sync_verification_contract.py scripts/tests/test_meco_results_onboarding.py scripts/tests/test_metadata_page_freshness.py scripts/tests/test_observation_pilot.py scripts/tests/test_odin_onboarding.py scripts/tests/test_okf_unprobed_tolerance.py scripts/tests/test_passport_missing_quality_profile.py scripts/tests/test_passports_byte_identity.py scripts/tests/test_pipeline_entrypoint_sync.py scripts/tests/test_pipeline_history_daily_hold.py scripts/tests/test_pipeline_main_selfheal.py scripts/tests/test_pipeline_mcp_sync_args.py scripts/tests/test_pipeline_mcp_sync_contract.py scripts/tests/test_pipeline_orphan_pending.py scripts/tests/test_pipeline_script_home.py scripts/tests/test_pipeline_squash_recovery.py scripts/tests/test_preview_credential_free.py scripts/tests/test_preview_served_verification.py scripts/tests/test_probe_arcgis.py scripts/tests/test_probe_facts.py scripts/tests/test_probe_request_headers.py scripts/tests/test_publication_stall.py scripts/tests/test_publish_pipeline_split.py scripts/tests/test_python_generators.py scripts/tests/test_robots_compliance.py scripts/tests/test_same_day_correction.py scripts/tests/test_sg_datagov_freshness.py scripts/tests/test_shape_basis_schema_agreement.py scripts/tests/test_source_stamp_agreement.py scripts/tests/test_trends.py scripts/tests/test_trust_gate_bundle.py scripts/tests/test_validate_at_runtime.py scripts/tests/test_verify_ai_catalog.py scripts/tests/test_verify_documentation.py scripts/tests/test_verify_mcp_deployment.py scripts/tests/test_verify_per_dataset_receipt.py scripts/tests/test_verify_series_registry.py scripts/tests/test_website_publisher_retirement.py scripts/tests/test_workflow_rewire.py  && bash scripts/tests/test_browser_shape_basis.sh && bash scripts/tests/test_check_adapters.sh && bash scripts/tests/test_check_comparison.sh && bash scripts/tests/test_check_parquet_shape.sh && bash scripts/tests/test_npra_registration_formats.sh && bash scripts/tests/test_pipeline_checkout_restore.sh && bash scripts/tests/test_pipeline_spool_stuck_quarantine.sh
```

Checks from the workdir

```bash
python3 hardening/HARDEN-003/validate_acceptance.py
python3 -m pytest -v hardening/HARDEN-003/test_validate_acceptance.py
bash -c 'test -s hardening/HARDEN-003/HARDEN-003-REMEDIATION-REPORT.md'
git diff --check
```

## Run ledger

Each run name links to its exact Bash command. Times are UTC Unix seconds from `date +%s`. Under [runs/](runs/), each prefix has `.command`, `.start`, `.end`, `.exit` (a single integer on its own line), `.stdout` and `.stderr`. Empty streams are retained. [SHA256SUMS](runs/SHA256SUMS) covers only this campaign’s run files. Verify it with `(cd hardening/HARDEN-003/runs && sha256sum --check --quiet SHA256SUMS)`. Failed pytest output containing trailing whitespace is stored as `.stdout.gz` with lossless round-trip checks. Use `gzip -dc` to read it. No output lines were trimmed. Short commands can start and finish within one second.

| Command | Start | End | Exit | Streams |
| --- | ---: | ---: | ---: | --- |
| [control-before](runs/control-before.command) | 1798794677 | 1798794677 | [1](runs/control-before.exit) | Empty |
| [sources-before](runs/sources-before.command) | 1798794851 | 1798794852 | [0](runs/sources-before.exit) | [stdout](runs/sources-before.stdout) |
| [focused-before](runs/focused-before.command) | 1798794855 | 1798794863 | [1](runs/focused-before.exit) | [stdout.gz](runs/focused-before.stdout.gz) |
| [adapters-before](runs/adapters-before.command) | 1798794858 | 1798794859 | [5](runs/adapters-before.exit) | [stderr](runs/adapters-before.stderr) |
| [acceptance-before](runs/acceptance-before.command) | 1798794867 | 1798795969 | [1](runs/acceptance-before.exit) | [stdout.gz](runs/acceptance-before.stdout.gz) |
| [accounting-before](runs/accounting-before.command) | 1798794923 | 1798794923 | [1](runs/accounting-before.exit) | [stdout](runs/accounting-before.stdout) |
| [receipt-before](runs/receipt-before.command) | 1798794942 | 1798794942 | [1](runs/receipt-before.exit) | [stdout](runs/receipt-before.stdout) |
| [pro-before](runs/pro-before.command) | 1798794955 | 1798794958 | [1](runs/pro-before.exit) | [stdout](runs/pro-before.stdout) · [stderr](runs/pro-before.stderr) |
| [transfer-before](runs/transfer-before.command) | 1798794973 | 1798794974 | [1](runs/transfer-before.exit) | [stdout](runs/transfer-before.stdout) |
| [focused-after](runs/focused-after.command) | 1798795028 | 1798795040 | [0](runs/focused-after.exit) | [stdout](runs/focused-after.stdout) |
| [adapters-after](runs/adapters-after.command) | 1798795033 | 1798795037 | [0](runs/adapters-after.exit) | [stdout](runs/adapters-after.stdout) |
| [transfer-after](runs/transfer-after.command) | 1798795037 | 1798795038 | [0](runs/transfer-after.exit) | [stdout](runs/transfer-after.stdout) |
| [receipt-after](runs/receipt-after.command) | 1798795039 | 1798795039 | [0](runs/receipt-after.exit) | [stdout](runs/receipt-after.stdout) |
| [pro-after](runs/pro-after.command) | 1798795050 | 1798795053 | [0](runs/pro-after.exit) | [stdout](runs/pro-after.stdout) |
| [collection](runs/collection.command) | 1798795133 | 1798795145 | [0](runs/collection.exit) | [stdout](runs/collection.stdout) |
| [shell](runs/shell.command) | 1798795164 | 1798795221 | [0](runs/shell.exit) | [stdout](runs/shell.stdout) · [stderr](runs/shell.stderr) |
| [accounting-history](runs/accounting-history.command) | 1798795303 | 1798795304 | [0](runs/accounting-history.exit) | [stdout](runs/accounting-history.stdout) |
| [accounting-after](runs/accounting-after.command) | 1798795316 | 1798795316 | [0](runs/accounting-after.exit) | [stdout](runs/accounting-after.stdout) |
| [smoke](runs/smoke.command) | 1798795367 | 1798795367 | [1](runs/smoke.exit) | [stdout](runs/smoke.stdout) · [stderr](runs/smoke.stderr) |
| [pilot-baseline](runs/pilot-baseline.command) | 1798795378 | 1798795379 | [1](runs/pilot-baseline.exit) | [stdout](runs/pilot-baseline.stdout) · [stderr](runs/pilot-baseline.stderr) |
| [offline-smoke](runs/offline-smoke.command) | 1798795379 | 1798795386 | [0](runs/offline-smoke.exit) | [stdout](runs/offline-smoke.stdout) · [stderr](runs/offline-smoke.stderr) |
| [boundaries](runs/boundaries.command) | 1798795477 | 1798795487 | [0](runs/boundaries.exit) | [stdout](runs/boundaries.stdout) |
| [static](runs/static.command) | 1798795918 | 1798795926 | [0](runs/static.exit) | [stdout](runs/static.stdout) |
| [timestamp-before](runs/timestamp-before.command) | 1798795964 | 1798795965 | [1](runs/timestamp-before.exit) | [stdout](runs/timestamp-before.stdout) |
| [timestamp-after](runs/timestamp-after.command) | 1798795965 | 1798795966 | [0](runs/timestamp-after.exit) | [stdout](runs/timestamp-after.stdout) |
| [focused-final-before](runs/focused-final-before.command) | 1798795978 | 1798795986 | [1](runs/focused-final-before.exit) | [stdout.gz](runs/focused-final-before.stdout.gz) |
| [sources-after](runs/sources-after.command) | 1798795991 | 1798795992 | [0](runs/sources-after.exit) | [stdout](runs/sources-after.stdout) |
| [acceptance](runs/acceptance.command) | 1798795996 | 1798796960 | [1](runs/acceptance.exit) | [stdout.gz](runs/acceptance.stdout.gz) |
| [collection-final](runs/collection-final.command) | 1798796001 | 1798796013 | [0](runs/collection-final.exit) | [stdout](runs/collection-final.stdout) |
| [workspace](runs/workspace.command) | 1798796040 | 1798796040 | [0](runs/workspace.exit) | [stdout](runs/workspace.stdout) |
| [pro-client](runs/pro-client.command) | 1798796101 | 1798796104 | [0](runs/pro-client.exit) | [stdout](runs/pro-client.stdout) · [stderr](runs/pro-client.stderr) |
| [pro-client-sdk](runs/pro-client-sdk.command) | 1798796113 | 1798796116 | [0](runs/pro-client-sdk.exit) | [stdout](runs/pro-client-sdk.stdout) |
| [okf-comparison](runs/okf-comparison.command) | 1798796253 | 1798796253 | [1](runs/okf-comparison.exit) | [stdout](runs/okf-comparison.stdout) |
| [red-accounting](runs/red-accounting.command) | 1798796371 | 1798796371 | [0](runs/red-accounting.exit) | [stdout](runs/red-accounting.stdout) |
| [okf-derivation](runs/okf-derivation.command) | 1798796382 | 1798796383 | [0](runs/okf-derivation.exit) | [stdout](runs/okf-derivation.stdout) · [stderr](runs/okf-derivation.stderr) |
| [package-before](runs/package-before.command) | 1798796392 | 1798796392 | [0](runs/package-before.exit) | [stdout](runs/package-before.stdout) |
| [focused-final-after](runs/focused-final-after.command) | 1798796404 | 1798796410 | [0](runs/focused-final-after.exit) | [stdout](runs/focused-final-after.stdout) |
| [control-after](runs/control-after.command) | 1798796463 | 1798796463 | [0](runs/control-after.exit) | Empty |
| [validation-stale-pins](runs/validation-stale-pins.command) | 1798796967 | 1798796967 | [1](runs/validation-stale-pins.exit) | [stderr](runs/validation-stale-pins.stderr) |
| [discovery](runs/discovery.command) | 1798796968 | 1798796972 | [0](runs/discovery.exit) | [stdout](runs/discovery.stdout) · [stderr](runs/discovery.stderr) |
| [mcp](runs/mcp.command) | 1798796977 | 1798797053 | [0](runs/mcp.exit) | [stdout](runs/mcp.stdout) |
| [discovery-diff](runs/discovery-diff.command) | 1798797018 | 1798797018 | [0](runs/discovery-diff.exit) | [stdout](runs/discovery-diff.stdout) |
| [parser-control](runs/parser-control.command) | 1798797066 | 1798797157 | [0](runs/parser-control.exit) | [stdout](runs/parser-control.stdout) · [stderr](runs/parser-control.stderr) |
| [validator-tests](runs/validator-tests.command) | 1798797219 | 1798797220 | [0](runs/validator-tests.exit) | [stdout](runs/validator-tests.stdout) |
| [comparison](runs/comparison.command) | 1798797255 | 1798797255 | [0](runs/comparison.exit) | [stdout](runs/comparison.stdout) |
| [final-checks](runs/final-checks.command) | 1798797287 | 1798797289 | [0](runs/final-checks.exit) | [stdout](runs/final-checks.stdout) |
| [package-failed-output](runs/package-failed-output.command) | 1798797305 | 1798797305 | [0](runs/package-failed-output.exit) | [stdout](runs/package-failed-output.stdout) |

## Remaining work

- An additional `python3 scripts/observation_pilot.py --selftest` failed on `profile-absent` with the [original](runs/pilot-baseline.stdout) and [changed](runs/smoke.stdout) code. It injects a fixed transport and expects `pharmaceutical_products` to be unprofiled. The baseline already registers `pharmaceutical_products_csv_v1` and retains two records. A separate fixture correction should use a genuinely unprofiled case. The rest of that stopped command was run successfully in [offline-smoke](runs/offline-smoke.command).
- [Static checks](runs/static.stdout) passed for shell syntax, ShellCheck errors, Python syntax and fatal errors, and full Ruff checks on the new validator and tests. Comparing the existing Python files against the base by file, rule and message found 54 Ruff findings on each side with no additional findings.
- HARDEN-004 must independently witness acceptance on the next frozen SHA. Historical capture provenance remains unresolved. The present local captures do not authorize release. External Pro client adoption is unknown. No changes were made to HARDEN-001, OPEN-MY, CI, production services or published data.
