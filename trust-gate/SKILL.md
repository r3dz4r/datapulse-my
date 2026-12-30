---
name: datapulse-trust-gate
description: Verify Malaysian public datasets before citing figures with DataPulse.
---

Call `verify_dataset(dataset_id)` before quoting any figure from a Malaysian dataset, then call `trust_verdict(dataset_id)`, and only then cite. Quote no figure before both calls. If verification fails, is unavailable, or the verdict is missing, do not quote the figure as verified.

This trust gate is read-only and never fetches or mirrors source data; DataPulse verifies evidence about the dataset, while the publisher remains the source of the figures. Use `search_datasets` and `get_dataset` to find and inspect a dataset where needed, and `get_provenance` for citation evidence.

- **USE**: The dataset is fresh under the current policy; cite with its evidence and limitations.
- **WARN**: Freshness is aging or unknown; explain the limitation before deciding whether to cite.
- **REFERENCE-USE**: A reference dataset is suitable for reference use; do not imply it is a current time series.
- **STOP**: The evidence or status does not support use; do not quote the figure as verified.

For WARN or STOP, include the verdict and a human-readable reason in the citation block; do not invent provenance. Include the source, observation time, status, policy, licence and limitations when available. For every verdict, a pass does not prove the upstream figure is true.

## Server identity

After the MCP initialize response, read `serverInfo.version`, of the form `v<ver>+<sha7>`. Compare its `+<sha7>` suffix with the first seven characters of `source_commit_sha` in https://www.data-pulse.my/mcp.json. On a mismatch, say the MCP deployment is stale and do not present the answer as current. If either identity is missing or cannot be checked, state that the deployment identity is unverified; do not claim it is current. This comparison checks version parity, not server security or dataset truth.

## Independent verification

For offline verification of a previously obtained health snapshot and Sigstore bundle, use `cosign verify-blob-attestation` with the cosign identity pin `https://github.com/r3dz4r/datapulse-my/.github/workflows/deploy-cloudflare-pages.yml@refs/heads/main`, issuer `https://token.actions.githubusercontent.com`, and predicate type `https://www.data-pulse.my/predicates/health-snapshot/v1`, as in [the four-call recipe](../docs/agent-workflow-malaysia-public-data.md). For independent evidence checks, use `scripts/verify_external.py` and follow [docs/verify-datapulse-externally.md](../docs/verify-datapulse-externally.md); its normal run retrieves public evidence, while `--self-test` exercises an offline fixture. Neither check establishes the truth of an upstream value.
