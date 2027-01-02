# HARDEN-001 acceptance environment

Run the complete invocation from `hardening/HARDEN-001/scripts/acceptance.sh`
against a disposable, full checkout of the frozen candidate. Preserve the
ordered pytest selection and the eleven shell steps in the original `&&`
chain. Start with `PYTHONPATH` unset and
`/home/redza/datapulse-dev/.venv/bin` first on `PATH`. Use the approved local
Node toolchain for the absolute Node path in the archived invocation. HARDEN-004
recorded the toolchain in `runs/environment.stdout` and preserved the path
adaptation and executed selection in `runs/acceptance.sh` and
`runs/selection.json`.

Keep the checkout and its Git origin local to the test environment, including
the full tracked attestation archive and the candidate's default origin ref.
Use private HOME, XDG cache and runtime directories, local Git transport and
loopback access for test fixtures. Run with operator credentials, live endpoints
and production service access excluded.

## Measured boundaries

The `runs/` paths below are relative to the HARDEN-004 evidence directory at
`/home/redza/.worktrees/wt-dp-harden-004-acceptance/hardening/HARDEN-004/`.

| Boundary | HARDEN-004 evidence | Acceptance environment | Disposition |
| --- | --- | --- | --- |
| Writable private scratch | `runs/local-sync-final.stdout` recovered 23 sync cases. `runs/local-cli.stdout` recovered two historical CLI cases. `runs/local-sync.stderr` showed that a filtered child environment can drop `TMPDIR`. | Create a private writable scratch directory and export its absolute path as `TMPDIR`. Pass a writable `TMPDIR` explicitly to subprocesses with an allowlisted environment. Place historical fixture files in their pytest `tmp_path`. | Fixture and staging changes in HARDEN-006. The runner supplies the scratch directory. |
| Short AF_UNIX paths | `runs/short-socket.stdout` passed 62 cases, including all nine that failed under the deep scratch path. | Keep `TMPDIR` near the filesystem root, for example the `tmp` subdirectory of an approved private directory allocated with `mktemp -d /tmp/harden.XXXXXX`. Allow a bind to a representative path with the pytest and fixture suffixes. On Linux the full pathname must fit in 107 bytes before the terminator. | Environment requirement. |
| Isolated pytest discovery | `runs/discovery-local.stdout` passed the five nested pytest cases with local configuration. `runs/shell11-local.stdout` recovered the linked-worktree import checks after the parent config denial in `runs/shell11.stderr`. | Place a readable copy of the candidate's `pytest.ini` at the private scratch ancestor shared by nested repositories and worktrees, or give them the same config locally. Check that discovery picks it up before any unreadable outer checkout config. Keep the candidate config contents and the acceptance arguments. | Environment requirement. |
| Local schema discovery | `runs/runtime-cause.stdout` identified which outer schemas caused the read denials. `runs/runtime-local.stdout` recovered both validator cases within seven passes. | Put the candidate's `datapulse.schema.json` and `health.schema.json` at a readable scratch ancestor of the temporary input files, reachable before any unreadable checkout. Copies or links to the readable candidate files preserve schema identity. | Environment requirement. |
| Offline dashboard metrics | `runs/release-inputs.stdout` confirmed the cache was absent and that sampled metadata and attestation files lacked the cache fields. `runs/acceptance.stdout` recorded both release-invariant cases failing at derivation. | Stage an approved `metrics_dataset_cumul` input at `.cache/datapulse/metrics_dataset_cumul.json` wherever `derive-estate.sh` runs, including the detached worktree and shadow checkout created by the two tests. The cache contains an ISO 8601 `fetched_at` and a `datasets` array of metric row objects. The loader uses a fresh cache directly and can fall back to a valid stale cache when refresh fails offline. An approved equivalent must supply the same data to the loader. Record the input's origin and digest. | Environment requirement. HARDEN-004 stopped at derivation in these cases. |
| Process semaphores | `runs/pool-lock.stdout` showed a working pipe and `runs/pool-lock.stderr` showed `SemLock` denied. Twelve pool-dependent cases failed in `runs/acceptance.stdout`. | Under the same sandbox restrictions and interpreter as pytest, verify that a multiprocessing lock can be acquired and that a worker pool can start and return a result. Use an authorised runner that permits those primitives. If they remain unavailable, record the affected IDs and their disposition as blocked. | Environment requirement. A blocked case does not count as passing. |
| External dotfiles equivalents | `runs/inrepo-contract.command` identified the three cases and `runs/inrepo-contract.stdout` passed them against frozen repository counterparts. | Set `DOTFILES_DIR` to a private fixture tree. Expose the candidate's `deploy/systemd/datapulse-health.service` as `system/datapulse-health.service` and `scripts/datapulse-pipeline.sh` as `scripts/datapulse-pipeline.sh` under it. Use approved read-only copies or links. The tests read these files and check shell syntax. | Environment requirement. This measures the repository counterparts. |
| MCP interpreter | `runs/runtime-detail.stdout` recorded the denial executing `/home/redza/.local/share/datapulse-mcp/venv/bin/python`. `runs/runtime-cause.stdout` recorded the same ASGI body passing in the development venv. | Run where the installed MCP interpreter is absent from the test filesystem so the existing test fallback selects `sys.executable`. Confirm that the development venv supplies the candidate's MCP dependencies. An installed path that appears executable but is denied at launch will still be selected. | Environment requirement. The check measures startup in the development venv. |

Provision the private scratch root before launching the restricted test
processes. Place the pytest config and two schemas above the exported `TMPDIR`,
so pytest's temporary checkouts and input paths share a readable ancestor. Use
the short scratch path for both pytest and the shell tail. Verify the semaphore
and socket primitives in the runner that will execute the gate.

## Acceptance record

Capture the frozen revision, effective command, ordered collection, offline
input identity, both output streams, start and end times, and exit status.
Keep the original assertions, provenance checks and failure thresholds. Report
skips and separately executed diagnostics with their own outcomes. HARDEN-004's
`runs/acceptance.stdout` and `runs/acceptance.exit` record 59 failures, 2,787
passes, nine skips and exit 1. Its shell tail never started in that invocation.
The stand-alone linked-worktree diagnostic also found a source-stamp mismatch
after the pytest config issue was resolved, as recorded in
`runs/shell11-local.stderr`. The environment recipe and the scoped HARDEN-006
tests do not establish a fresh result for the complete invocation.
