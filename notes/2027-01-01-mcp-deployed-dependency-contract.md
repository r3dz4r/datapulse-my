# MCP deployed dependency contract

## Runtime import closure

Recursive inspection of the `scripts.*` Python imports reachable from `mcp/server.py` found four modules.

| Importer | `scripts.*` imports |
| --- | --- |
| `mcp/server.py` | `scripts.gen_per_dataset_receipt`, `scripts.health_policy`, `scripts.verify_per_dataset_receipt` |
| `scripts.gen_per_dataset_receipt` | `scripts.gen_sigstore_bundle`, `scripts.health_policy` |
| `scripts.verify_per_dataset_receipt` | `scripts.gen_per_dataset_receipt`, `scripts.health_policy` |
| `scripts.health_policy` | None |
| `scripts.gen_sigstore_bundle` | None |

`DEPLOYED_MCP_PATHS` in `scripts/verify_mcp_deployment.py` now attributes the revision to these paths in order.

1. `mcp/server.py`
2. `scripts/gen_per_dataset_receipt.py`
3. `scripts/verify_per_dataset_receipt.py`
4. `scripts/health_policy.py`
5. `scripts/gen_sigstore_bundle.py`

On the worktree, `newest_mcp_sha` searched `refs/remotes/origin/main` and returned `cde83000084f002da9e864ca173ced50658b69d2` (`2027-01-01`) after the expansion. That commit was also the result before the expansion.

## Packaging and configured module resolution

- The Dockerfile copies `scripts/` to `/app/scripts/` and sets `PYTHONPATH=/app`. The four helper modules are in the image's runtime import path.
- The user unit `datapulse-mcp.service` starts `/srv/datapulse-mcp/server.py`. Its installed drop-in at `~/.config/systemd/user/datapulse-mcp.service.d/override.conf` sets `WorkingDirectory=/srv/datapulse-my` and `Environment=PYTHONPATH=/srv/datapulse-my`. It sorts after `99-source-marker.conf`, which also assigns `PYTHONPATH`. The configured checkout supplies the `scripts.*` modules from `/srv/datapulse-my/scripts/`.
- `scripts/sync_mcp_deployment.sh` stages and stamps only `server.py`. The pipeline's default sync target is `/srv/datapulse-mcp/server.py`. Its source stamp uses the full runtime path list, including the helpers resolved from the checkout.

The deployment findings come from reading configuration and source files. Verification used local Git fixtures.

## Verification

- The note existence control returned exit `1` before the change and exit `0` after the note was added.
- The recursive AST import closure matched all five attribution paths exactly and the comparison exited `0`.
- The focused regression makes a separate single-file commit for each of `scripts/health_policy.py` and `scripts/gen_sigstore_bundle.py` in temporary Git repositories. With the original path list, both cases retained the initial revision and pytest exited `1`. With the expanded list, both `newest_mcp_sha` and the pipeline's captured `--source-sha` selected each helper-only commit. Pytest reported 2 passed and exited `0`.
- The first acceptance run exited `1` with 301 passing cases and one sparse-checkout assertion failure. The provenance workflow checks out `scripts/health_policy.py` for its cadence check. The fixture now verifies file presence against the workflow's sparse paths.
- The five focused sparse-checkout cases passed and exited `0`. The full acceptance rerun reported 302 passing pytest cases and exited `0`.
- `test_generate_failure_aggregate.sh`, `test_pipeline_checkout_restore.sh`, and `test_pipeline_spool_stuck_quarantine.sh` each exited `0`.
