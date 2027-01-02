# HARDEN-007 acceptance skip disposition

Board card `t_8a699c7a`. Run on 2027-01-02 from
`/home/redza/.worktrees/wt-dp-harden-007` on `session/dp-harden-007` at
`2fa941e32843cf9327012119529d24d9a44b0f2d`.

All nine history-dependent cases from HARDEN-004 ran with production history.
Eight passed, one failed, and none skipped. The separate Wrangler runtime
rehearsal and the OpenWiki policy case remain excluded. This was a local run
with no production probe.

## History provenance

Copied `/srv/datapulse-my/health/history.jsonl` to the worktree's
`health/history.jsonl`. The copy contains 104,187,827 bytes and 168,000 lines.
The source and copy matched byte for byte at staging. Their SHA-256 was
`321070c43295d38546c8e7014bbe8019d06c390acff3d5716fd929f5f20f23c8`.
The post-test copy had the same digest. These are the measured snapshot values.
The brief cited 110,704,824 bytes and 178,304 lines.

Commands ran from the worktree with this environment.

```bash
unset PYTHONPATH
export PATH="/home/redza/datapulse-dev/.venv/bin:$PATH"
```

| Command | Exit status |
| --- | --- |
| `bash -c 'test -f /home/redza/.worktrees/wt-dp-harden-007/notes/2027-01-01-hardening-skip-disposition.md'` | 1 before the note was written |
| `test -e health/history.jsonl` | 1 before staging |
| `cp -- /srv/datapulse-my/health/history.jsonl health/history.jsonl` | 0 |
| `stat -c '%s bytes %n' -- /srv/datapulse-my/health/history.jsonl health/history.jsonl` | 0 |
| `wc -l -- health/history.jsonl` | 0 |
| `sha256sum -- /srv/datapulse-my/health/history.jsonl health/history.jsonl` | 0 |
| `cmp -s -- /srv/datapulse-my/health/history.jsonl health/history.jsonl` | 0 |
| `git check-ignore -v health/history.jsonl health/as_of/example.json health/staging-tooling/node_modules/.bin/wrangler` | 0 |
| `sha256sum -- health/history.jsonl` | 0 after pytest |

The history copy and the two families of receipts generated under
`health/as_of/` are ignored local files.

## History-dependent cases

```bash
/home/redza/datapulse-dev/.venv/bin/python3 -m pytest -v -ra --tb=short \
  scripts/tests/test_failure_corpus_format.py::test_cross_family_corpus_baseline \
  scripts/tests/test_gen_as_of.py::test_real_bnm_open_api_2026_09_01_has_eight_datasets \
  scripts/tests/test_gen_as_of.py::test_real_gtfs_api_2026_09_01_has_thirty_datasets \
  scripts/tests/test_verify_source_cards.py
```

Exit status 1

| Test ID | Outcome with real history |
| --- | --- |
| `scripts/tests/test_failure_corpus_format.py::test_cross_family_corpus_baseline` | Failed |
| `scripts/tests/test_gen_as_of.py::test_real_bnm_open_api_2026_09_01_has_eight_datasets` | Passed |
| `scripts/tests/test_gen_as_of.py::test_real_gtfs_api_2026_09_01_has_thirty_datasets` | Passed |
| `scripts/tests/test_verify_source_cards.py::test_clean_state_passes` | Passed |
| `scripts/tests/test_verify_source_cards.py::test_bnm_card_lying_about_status_fails` | Passed |
| `scripts/tests/test_verify_source_cards.py::test_gtfs_card_missing_offpeak_quirk_fails` | Passed |
| `scripts/tests/test_verify_source_cards.py::test_bnm_card_wrong_dataset_count_fails` | Passed |
| `scripts/tests/test_verify_source_cards.py::test_hansard_card_wrong_dataset_count_fails` | Passed |
| `scripts/tests/test_verify_source_cards.py::test_hansard_card_wrong_recess_claim_fails` | Passed |

The baseline assertion at `scripts/tests/test_failure_corpus_format.py:90`
failed with `assert 12.214285714285715 <= 5`. In the latest observation group
(`2027-01-02T04:54:31Z`), 120 of 448 rows were stale with HTTP 200. The
measured `26.785714285714285` percent differs from the `39.0` percent stored
in `notes/failure-corpus/_cross-family/http-200-stale-content-broad.json` by
`12.214285714285715` percentage points. The test allows five percentage
points.

## Remaining exclusions

### Wrangler runtime rehearsal

`test -f health/staging-tooling/node_modules/.bin/wrangler` exited 1.
`node --version` and `npm --version` each exited 0 and reported `v24.24.0`
and `11.21.3`. `npm cache ls wrangler` and `npm cache ls workerd` each
exited 0 with no matching entries. Provisioning the expected binary requires
a compatible Wrangler package and its platform dependencies, including
workerd, under the ignored `health/staging-tooling/` prefix. The earlier
rehearsal scope recorded Wrangler 4.145.0. With no local install or matching
cache entries found, provisioning needs a complete offline package source or
network access. No packages were installed.

```bash
/home/redza/datapulse-dev/.venv/bin/python3 -m pytest -v -ra --tb=short \
  scripts/tests/test_signed_health_integration.py::test_runtime_rehearsal_serves_real_pages_with_positive_and_negative_cases
```

Exit status 0

Pytest reported one skip with reason
`local Wrangler tooling absent at health/staging-tooling/node_modules/.bin/wrangler`.
The rehearsal body remains unexecuted.

### OpenWiki snapshot

HARDEN-004 explicitly excluded `scripts/tests/test_openwiki_snapshot.sh`
with the recorded marker
`echo repo-suite-policy-skip scripts/tests/test_openwiki_snapshot.sh`.
The current pytest wrapper carries the OpenWiki provider-credit policy skip.

```bash
/home/redza/datapulse-dev/.venv/bin/python3 -m pytest -v -ra --tb=short \
  'scripts/tests/test_shell_suite.py::test_shell_suite[test_openwiki_snapshot.sh]'
```

Exit status 0

Pytest reported one policy skip. The shell body remains unexecuted.

## Deliverable checks

| Command | Exit status |
| --- | --- |
| `test -s notes/2027-01-01-hardening-skip-disposition.md` | 0 |
| `git diff --check` | 0 |
