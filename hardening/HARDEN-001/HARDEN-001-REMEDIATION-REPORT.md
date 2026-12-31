# HARDEN-001 remediation report

**Board t_bd7ab51e · DataPulse MY · branch hardening/datapulse-evidence-integrity-001**

This candidate is for independent review. **Production deployment is NOT AUTHORISED.** The source and regression fixture revision is **f512b47d4687d7c8f7ff1bb2a203cbf41c44ed41**. The subsequent evidence-only commit is identified in the handover. Its own identifier cannot be embedded in the archive it commits.

## Scope and lineage

| Reference | Git commit |
| --- | --- |
| Audited main | 543c3a696b4fa5cbcbffda28363828a6ba0c0019 |
| OPEN-MY RC2, reference only | 892420d7bfe9a5a6687948927db7a56edadf6795 |
| Mission main | d2302029140a9965d76cf4ab29b79e0d368f6b33 |
| Preserved inputs | bdfd11bae1778510cd836234e44547f5ea570e55 |
| Main merge base | d0f9781a8bfa9d8fd588b372b0b4d55a57a67556 |
| Initial isolated branch | 7ff22fcba2c4e60254a1c015e6c91dbb747d0dd8 |
| Implementation | aa5783486a10c6cc6a3b02604c95928c778939c0 |
| Failure reporting and standalone signer import | eaf804b04a3203e9d96d366b75860d7628ac9bdd |
| Regenerated OKF fixtures | f13b1bc23acf80300e851e46e8821ad607a8a401 |
| Preview verifier fixture | e949ea5ec0ef44d368ed48741c95e3ff9570dcca |
| Final candidate with shared input policy | f512b47d4687d7c8f7ff1bb2a203cbf41c44ed41 |

The supplied pinned main is the immediate child of audited main. The requested stat comparison showed 307 changed paths, 3,619 insertions and 3,663 deletions. There was no scripts/ or mcp/ delta. The separately sampled moving local main is recorded in [production readiness](HARDEN-001-PRODUCTION-READINESS.md). The complete [candidate file list](runs/candidate-files.txt) contains 25 application, test and generated fixture files. [All branch changes made by this mission](runs/changed-files.txt) include package files. The preserved evidence predated this work.

## Results by finding

| ID | Finding and action | Independent check |
| --- | --- | --- |
| HARD-001 | Zero forward tolerance for HTTP freshness, preserved source clocks and explicit rejection reasons on new and carried rows | J01–J05, loopback check.sh, boundary tests |
| HARD-002 | Strict UTF-8 and key-pair parsing, separate raw and projected identity, unique dataset indices | P16–P17, P26, P28, nested and signed mutation tests |
| HARD-003 | Zoned calendar validation and microsecond deployment comparisons | P01–P08, P27, T01–T06, FastMCP refusal |
| HARD-004 | Typed incomplete-transfer failures, bounded body reads, retained curl behavior | P09–P15, fault server, GTFS and ArcGIS controls |
| HARD-005 | Controlled malformed input and producer/consumer bounds | P18–P20, B01, boundary tests and measured dimensions |
| HARD-006 | Published jq policy remains authoritative. All 133 differences attributed, with hourly precision flagged | 448-row ledger, lag ablation and byte-identical comparator output |
| HARD-007 | Explicit structural mode and independent signature, identity and binding diagnostics | P21–P23, historical Git artifacts, synthetic signed chain, missing cosign |
| HARD-008 | Scoped Pro counters, expected references and nullable unprobed digest | P24–P25 and in-process public and Pro clients |
| HARD-009 | Failure ID uniqueness, typed records, required evidence and independent accounting | C01–C02, nine corpus mutation tests and 16 result mutations |

The [matrix](HARDEN-001-CROSS-IMPACT-MATRIX.csv) maps archived observations to outcomes and reachability. The [analysis](HARDEN-001-ROOT-CAUSE-ANALYSIS.md) explains clocks, transport, input limits, signature scope and the two undocumented fuel fields. The [policy ledger](HARDEN-001-FRESHNESS-POLICY-RECONCILIATION.csv) preserves the original and alternative classifications. See [API compatibility](HARDEN-001-API-COMPATIBILITY.md) and the [rollback plan](HARDEN-001-ROLLBACK-PLAN.md).

## Evidence provenance

Before extraction, the two outer hashes matched original-evidence/SHA256SUMS, unzip tested all 20 ZIP members and the inner manifest matched the 19 other members. The original ZIP was 1,333,903 bytes with SHA-256 `915c225a307e92bd4da4bcb5ebb637fc6db3c27c3d030b1aa975dacd6bde405c`. The audit report SHA-256 was `093261631a25a6109c46c5823af4aee6be9fe898cf27a25f7f774c24cf80c726`. The scripts verify these values before reading or extracting, and compare existing scratch originals without overwriting them.

The baseline Python and jq programs exited zero with empty stderr on both Git archives. Each returned 28 and five observations respectively. The historic jq results matched. Python comparison checks the behavior of each case, including exits and traceback presence, allowing volatile temporary names, synthetic identifiers and curl diagnostic wording. No baseline finding was fixed by the intervening health commits.

On the candidate the original Python AST harness exited 1 before serializing results because it omitted the new _dataset_index dependency. See `runs/candidate-raw.stderr`. Its empty stdout is intentional. The adapter injects the new dependencies and uses the original exception recorder for duplicate-ID and fuel normalization failures. It changes neither inputs nor expected values. The adapted run completed all 28 observations. The original jq program ran unchanged. Public and Pro components were also called via actual in-process FastMCP clients with fixture catalogues. No unexecuted probe is treated as passing.

P06 reproduces the historic verdict while contradicting its archived expectation. The original endpoint falls 364 days short of the stated bound before adding one microsecond. Independent exact duration checks demonstrate the genuine floating point problem at both matching boundaries. The retained raw files contain the original harness's labels. The independent check uses actual outcomes.

The historical day file was identical to the audited Git object. All 28 Ed25519 signatures and health claims were verified against the supplied public registry and each receipt's pinned artifact. There were 27 within-day predecessor checks. An independent initial anchor and signing identity were outside the supplied evidence. Structural-only DSSE success makes no cryptographic claim. The live-release Sigstore identity and production trust root were not exercised.

## Acceptance record

**BLOCKED pending completion of the exact command.** Started 2026-12-31T18:01:50Z. At 2026-12-31T18:17:00.459232+00:00 the final process had no exit code. Its last observed partial stdout and stderr are embedded in the regression JSON. The stream showed 1338 of 2835 progress marks, including 1335 dots, 3 skips and 0 failure or error marks. This does not establish suite totals or a passing verdict. All 11 shell scripts passed separately. The wrapper timeout and the declared policy exclusion are recorded below. Independently collected pytest inventory contains 2835 cases. Collection is distinct from execution.

The worker’s dispatch limit was 5,400 seconds. The exact selection restarted on the final revision after the documentation gate correction. Do not infer its final exit from separate checks. The complete verification command intentionally cannot issue a passing verdict until the exact acceptance streams, including a zero exit and the terminal marker, are available. Archive integrity can be verified with `--archive-only`.

The browser test deliberately simulates a missing tab. Its one expected retry diagnostic is pinned in the checker. Other diagnostics fail the check. The [separate shell captures](runs/shell-individual.json) include commands, stdout, stderr, clocks and individual exit codes. The individual runs overlap the chained selection.

The additional 90-case command includes 58 new evidence cases, seven new MCP cases, 16 corpus and nine receipt cases. It passed with zero skips. The 16 deliberate result corruptions are additional checker exercises. The separate MCP run passed 351 tests. The verifier and generation boundary run passed 114 tests. The focused preview run passed 15 with 41 deselected. All three used the final candidate. These groups overlap. They must not be added to the full-suite count.

The known-red test_shell_suite.py wrapper was excluded by the supplied command. The brief reports a host-specific 60-second wrapper timeout. That timeout was untouched. The final echo of test_openwiki_snapshot.sh records the policy skip. The script was not executed. The exact command and node collection digest are in [regression results](HARDEN-001-REGRESSION-RESULTS.json). [Adversarial results](HARDEN-001-ADVERSARIAL-RESULTS.json) give explicit case IDs, expectations, outcomes and mutation diagnostics.

### Diagnostic history

Earlier focused runs exposed a latency fixture without a usable clock, an invalid-date diagnostic regression, the incorrect January bound in a new test and an import error when loading the committed signer directly. The latency fixture now reaches the timeout being tested, with a separate missing-clock refusal. The original invalid-date diagnostic was restored. The corrected boundary test retains the historical example too. A diff scan found no removed assertion statements.

The first full attempt was stopped after nine passing tests to fix misleading CLI success text. The next attempt exposed stale receipt-verifier digests in two OKF computation fixtures and was stopped after 1,012 passes, three skips and one failure. The real generator produced both files. Only the verifier digest changed from c63435dc0b85117b206c740ecdf63da034fea97e312bbe1d46d30cd59b206d38 to 8dc60307ce181c3774f0c180f1492f313a45911afa843640e928664640296cf6. All 22 OKF tests then passed. A further run on f13b1bc23a exposed a missing helper in the isolated preview receipt fixture. The focused failure showed ModuleNotFoundError for scripts.hardening_common. The fixture now copies the new dependency alongside the original three files. No assertion was removed. Seven focused checks passed, then the expanded selection included all eight damaged-receipt controls. Interrupting that run also produced SystemExit 130 in the release-invariant fixture. The run ended with 1,954 passes, three skips and four failures including the interruption.

The e949ea5ec0 attempt was interrupted after 168 tests passed. A separate shell run found that the new top-level Python file made the live documentation count inaccurate. The unchanged derive-on-merge test correctly rejected three scenarios at that gate. The final code places the common input functions in scripts/health_policy.py, with a validate-inputs command for check.sh. The preview fixture includes that module. The gate and authoritative documents are unchanged. A missed monkeypatch reference during that move failed one focused test and was fixed before commit. The generator produced the two updated OKF fixture digests from the final verifier, SHA-256 ce85c5683fc050f02c87cbf8828f7431a746489df84c10a6246b3a9b314f451d. The policy, OKF and new evidence selections passed all 228 tests together. The result checker independently rejected all three saved nonzero runs (the OKF, preview and script-count iterations). It also exited 1 on the new capture while its terminal status was absent. Earlier attempts do not supply the acceptance verdict.

### Known boundary outside the confirmed defects

A supplementary first-attempt test without prior history exposed the same fail-closed schema conflict on audited and candidate code. The transfer is unreachable and last_checked is null. The schema reserves null for provisional onboarding. This synthetic row fails validation, cannot be accepted as a valid publication and carries no successful capture. For an existing dataset with a prior measurement, the interrupted response preserves the prior clock and the entire four-row test document validates. See `runs/collectors.json`. Defining an initial failed-attempt clock requires a separate onboarding policy decision. This candidate neither invents a measurement nor changes schema or taxonomy.

## Reproduction

Use the specified checkout and shared venv. All measurements here used CPython 3.12.13, pytest 8.4.1, cryptography 50.0.0, FastMCP 4.0.0b3, jsonschema 4.25.0, httpx 0.28.1 and requests 2.34.2, with node v18.19.1, jq 1.7 and curl 8.5.0. See [runtime details](runs/environment.json). The original audit reported another patch level. No result here is attributed to a second interpreter or a deployed process.

```bash
cd /home/redza/.worktrees/wt-dp-hardening-evidence-integrity-001
unset PYTHONPATH
export PATH=/home/redza/datapulse-dev/.venv/bin:/home/redza/.worktrees/wt-dp-hardening-evidence-integrity-001/var/node-bin:$PATH
H=hardening/HARDEN-001
W=$H/work
A=543c3a696b4fa5cbcbffda28363828a6ba0c0019
B=d2302029140a9965d76cf4ab29b79e0d368f6b33
git diff --stat "$A" "$B"
(cd "$H/original-evidence" && sha256sum -c SHA256SUMS && unzip -t DataPulse-Cross-Impact-Evidence-20261231.zip)
python3 "$H/scripts/verify.py"
python3 "$H/scripts/replay.py"
python3 "$H/scripts/reconcile.py"
python3 "$H/scripts/controls.py" --rerun
python3 "$H/scripts/collectors.py"
python3 "$H/scripts/limits.py"
python3 "$H/scripts/history.py"
python3 "$H/scripts/provenance.py"
python3 -m pytest mcp/tests/ -v
python3 scripts/gen_mcp_reference.py --validate-only
bash hardening/HARDEN-001/scripts/acceptance.sh
```

The final script contains the exact header command, including the absolute paths, the 175 explicit Python paths and all shell clauses. The command was started verbatim. Only the recorded partial streams are included in this checkpoint. The collector test uses loopback. The provenance checker reuses the recorded GET digests, local Git blobs and the supplied original captures. It does not issue further public requests. The independent verifier checks recorded output and reruns the offline invariants. Running the suite afresh is a separate step. Run `python3 hardening/HARDEN-001/scripts/recheck.py` in place of the final bash line to execute that same selection with a fresh capture, validate its streams and print the path of a separate regression JSON. The recorded files and verdict are never overwritten by a recheck. The command `python3 hardening/HARDEN-001/scripts/recheck.py --recorded hardening/HARDEN-001/work/latest` independently checks the dispatch capture on the original worker once that process finishes. Missing exit status, stream drift or a nonzero result blocks that check.

The original reproduction used the following invocations after the hash checks and extraction under work/original. The replay script repeats them in disposable archive directories and saves fresh streams below work/. The code and artifact trees must be available in the local object database.

```bash
set -o pipefail
mkdir -p "$W/audited-main" "$W/current-main"
git archive "$A" | tar -x -C "$W/audited-main"
git archive "$B" | tar -x -C "$W/current-main"
for tree in audited-main current-main; do
  python3 "$W/original/audit_probes.py" "$W/$tree"
  python3 "$W/original/jq_probes.py" "$W/$tree"
  python3 "$H/scripts/components.py" "$W/$tree"
done
python3 "$W/audited-main/scripts/compare_health.py" "$W/original/main-health.json" "$W/audited-main/datapulse.json" > "$W/comparison.json"
cmp "$W/comparison.json" "$W/original/health-policy-comparison.json"
python3 "$H/scripts/adapter.py" .
python3 "$W/original/jq_probes.py" .
python3 "$H/scripts/components.py" .
python3 scripts/observation_verify.py --day-file "$W/original/main-receipts-day.json" --receipt-id c2722d0781e006972cf0a1d48bd7d4b1e7c7813e853843f1f633b7c01d93c47c --registry "$W/original/probe-public-keys.json" --health "$W/original/receipt-bound-health.json" --require-health-binding
python3 scripts/verify_external.py --self-test
```

## Packaging and scope

The changeset is a zero-context Git patch against d0f9781a8bfa9d8fd588b372b0b4d55a57a67556. It covers code, tests, fixtures, reproduction scripts, reports and recorded streams. It excludes original-evidence/, scratch, binary evidence archives, the patch itself and the recursive SHA256SUMS file. The builder uses a temporary index and checks `git apply --cached --unidiff-zero` against the exact base, comparing every resulting blob and mode. No checkout or branch is moved.

The ZIP contains all new files including the patch and an internal SHA256SUMS for its other members. The detached SHA256SUMS additionally covers the ZIP. Its absolute path is `/home/redza/.worktrees/wt-dp-hardening-evidence-integrity-001/hardening/HARDEN-001/HARDEN-001-EVIDENCE.zip`. The external size, SHA-256 and evidence commit are in the handover to avoid self-reference. Use `python3 hardening/HARDEN-001/scripts/verify.py --sha256 DIGEST` with the independently retained value. Retain both original inputs separately. Package regeneration from recorded inputs uses `python3 hardening/HARDEN-001/scripts/package.py --build`.

No workflow, production state or historical artifact was modified. The mission diff from 7ff22fcba2 passes git diff --check. Against d0f9781a8bfa the preserved audit Markdown has two pre-existing trailing spaces reported on lines 7 and 40. The exact original bytes were kept. No push, merge, tag, release, deployment or launch was authorized or performed.
