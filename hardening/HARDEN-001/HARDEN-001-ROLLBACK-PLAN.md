# Rollback plan

## Current isolated candidate

No production rollback is required. Withhold the branch if the independent review rejects the candidate. Retain the original evidence and the generated ZIP with their checksums. Preserve the code and evidence commits for analysis. No reset, shared history rewrite, declaration of a new accepted revision or receipt regeneration is needed.

## If a release is authorized later

An operator should stop promotion if a valid historical receipt stops verifying, a malformed input is accepted, a required authenticity check becomes unavailable, a valid dataset exceeds a cap, a date-control regresses, or an MCP consumer misinterprets the new counts. Capture the relevant source revision, public artifact hashes, failing test and redacted error before intervention.

1. Identify the last independently accepted software revision and its matching helper files and discovery outputs. The merge base of this audit is a comparison point. It is not necessarily a safe production target.
2. Obtain separate authorization. Use the normal reviewed release process to revert the affected source and generated test fixture changes as a unit. The ordered changes are listed in the remediation report. Avoid mixing a new verifier or server with an older helper.
3. Preserve signed artifacts, registry, receipts and archived snapshots. Never rewrite old evidence to match reverted software. Withhold any ambiguous new output and retain the last independently verified publication.
4. Rerun the repository and signature gates against the selected software. Check served health against the selected identity, independently reconstruct MCP markers and confirm Pro behavior separately. Record any intentionally lost hardening protection and keep corresponding input paths quarantined until corrected.

These are contingency instructions only. No rollback action was executed.
