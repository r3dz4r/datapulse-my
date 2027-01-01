# HARDEN-003 orchestrator addendum — the OKF golden refresh

2027-01-01 · board card t_3aa91e3e

The worker stopped at closure (uncommitted) on one failing golden fixture test. This note records
what the orchestrator did after that, and the acceptance result that followed.

## What was blocked

`scripts/tests/test_gen_okf_bundle.py::test_matches_golden_fixture` failed because two OKF golden
files pin the SHA-256 of the two receipt scripts the fix changed:

- `scripts/tests/fixtures/okf/expected/computations/data-gov-my.md`
- `scripts/tests/fixtures/okf/expected/computations/data-gov-my-openapi.md`

They were not in the brief's Authorised paths, so the worker refused to touch them.

## What the orchestrator changed

Ran the bundle generator (`scripts.gen_okf_bundle.generate`) over the fixture inputs
(`scripts/tests/fixtures/okf/{manifest,health,changelog}.json`) into a temporary output and compared
it byte-for-byte with the committed expected tree. Exactly those two files differed; both were
copied from the generator output into `scripts/tests/fixtures/okf/expected/computations/`.

`python3 -m pytest -q scripts/tests/test_gen_okf_bundle.py` → 22 passed.

## Acceptance

The sparse worktree excludes `attestations/`, and three modules read
`attestations/latest/index.json` directly (test_gen_dataset_passports.py, mcp/tests/test_server.py,
test_verify_series_registry.py) — 23 failures from that alone. A disposable checkout was rebuilt the
way the worker used one: `git clone --local --no-checkout .` at 4ecb744, the 13 changed files copied
in, then the acceptance run there.

- pytest: `1319 passed in 961.79s (0:16:01)` — exit 0
- 7 shell modules (test_browser_shape_basis, test_check_adapters, test_check_comparison,
  test_check_parquet_shape, test_npra_registration_formats, test_pipeline_checkout_restore,
  test_pipeline_spool_stuck_quarantine): all pass

Committed as `2d1ceba44b0` on `session/dp-harden-003`.
