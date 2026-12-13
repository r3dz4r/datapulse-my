#!/bin/sh
""":"
exec python3 "$0" "$@"
":"""
# Fail closed when daily and Pages Sigstore workflow contracts drift.

from __future__ import annotations

import argparse
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
COSIGN_INSTALLER = "sigstore/cosign-installer@faadad0cce49287aee09b3a48701e75088a2c6ad"
COSIGN_RELEASE = "cosign-release: v3.1.3"
OIDC_ISSUER = "https://token.actions.githubusercontent.com"
CANONICAL_CHAIN_HEAD = "--legacy-chain-head .attestations/chain_head.json"
# The daily workflow signs the accepted report directly in its checkout.
DAILY_SIGNING_INPUTS = (
    "--health health/latest.json",
    "--manifest datapulse.json",
    CANONICAL_CHAIN_HEAD,
)
# Pages keeps pinned publication data separate from the selected signing evidence.
PAGES_SIGNING_INPUTS = (
    "--health health/accepted/latest.json",
    '--manifest "$RUNNER_TEMP/sigstore-publication/datapulse.json"',
    CANONICAL_CHAIN_HEAD,
)


class ContractError(Exception):
    """Raised when a workflow no longer satisfies the attestation contract."""


def _read_workflow(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise ContractError(f"could not read workflow {path}: {error}") from error


def _require(workflow: str, label: str, fragment: str) -> None:
    if fragment not in workflow:
        raise ContractError(f"{label}: missing required {fragment!r}")


def _concurrency_block(workflow: str, label: str) -> str:
    match = re.search(
        r"^concurrency:\n(?P<block>(?:^[ \t]+.*(?:\n|$))*)",
        workflow,
        re.MULTILINE,
    )
    if match is None:
        raise ContractError(f"{label}: missing concurrency configuration")
    return match.group("block")


def _concurrency_group(block: str, label: str) -> str:
    match = re.search(r"^  group:\s*(?P<group>[^\s#]+)", block, re.MULTILINE)
    if match is None:
        raise ContractError(f"{label}: missing concurrency group")
    return match.group("group")


def _command_block(workflow: str, command: str, ending: str, label: str) -> str:
    match = re.search(
        rf"{re.escape(command)}(?P<block>(?:[^\n]*\n)*?\s+{re.escape(ending)})",
        workflow,
    )
    if match is None:
        raise ContractError(f"{label}: could not find complete {command!r} command")
    return match.group("block")


def _require_command_arguments(block: str, label: str, command: str, arguments: tuple[str, ...]) -> None:
    for argument in arguments:
        if argument not in block:
            raise ContractError(f"{label}: {command} missing required {argument!r}")


def _require_dsse_flow(
    workflow: str, label: str, identity: str, source_variable: str,
    signing_inputs: tuple[str, ...],
) -> None:
    canonical_inputs = (*signing_inputs, f'--source-commit "${source_variable}"')
    for fragment in (
        "python3 scripts/gen_sigstore_bundle.py",
        *canonical_inputs,
        "python3 scripts/verify_sigstore_bundle.py",
        "--certificate-identity \"$SIGSTORE_IDENTITY\"",
        "--certificate-oidc-issuer \"$SIGSTORE_ISSUER\"",
        COSIGN_INSTALLER,
        COSIGN_RELEASE,
        identity,
        OIDC_ISSUER,
    ):
        _require(workflow, label, fragment)

    if re.search(r"cosign\s+sign-blob\b", workflow) is not None:
        raise ContractError(f"{label}: must not use cosign sign-blob")
    if re.search(r"cosign\s+attest-blob\b[\s\\]*--yes[\s\\]*--statement\b", workflow) is None:
        raise ContractError(
            f"{label}: must use cosign attest-blob --statement for the canonical in-toto predicate"
        )

    _require_command_arguments(
        _command_block(workflow, "python3 scripts/gen_sigstore_bundle.py", "--out", label),
        label,
        "python3 scripts/gen_sigstore_bundle.py",
        canonical_inputs,
    )
    _require_command_arguments(
        _command_block(workflow, "python3 scripts/verify_sigstore_bundle.py", "--cosign", label),
        label,
        "python3 scripts/verify_sigstore_bundle.py",
        canonical_inputs,
    )


def _require_daily_guards(workflow: str) -> None:
    for fragment in (
        "id: rekor_guard",
        "id: produce_rekor_witness",
        "DATAPULSE_REKOR_REFERENCE",
        "bash scripts/submit_attestation_append.sh",
        "--force-append",
        "python3 scripts/bind_candidate_witness.py",
        "statement_digest=",
    ):
        _require(workflow, "daily workflow", fragment)


def _require_pages_boundaries(workflow: str) -> None:
    for fragment in (
        "signer_down",
        "Require signed attestation for full release",
        "health_only",
        "python3 scripts/verify_sigstore_bundle.py",
    ):
        _require(workflow, "Pages workflow", fragment)
    for job in ("sign_health", "deploy"):
        match = re.search(rf"^  {job}:\n(.*?)(?=^  [a-z_]+:|\Z)", workflow, re.MULTILINE | re.DOTALL)
        if match is None:
            raise ContractError(f"Pages workflow: missing {job} job")
        source_job = "classify" if job == "sign_health" else "sign_health"
        for fragment in (
            f"PROMOTION_SOURCE_SHA: ${{{{ needs.{source_job}.outputs.settled_sha }}}}",
            f"ref: ${{{{ needs.{source_job}.outputs.settled_sha }}}}",
        ):
            _require(match.group(1), f"Pages workflow {job}", fragment)
        if job == "sign_health":
            for fragment in (
                "settled_sha: ${{ steps.settled_main.outputs.settled_sha }}",
                'echo "settled_sha=$PROMOTION_SOURCE_SHA" >> "$GITHUB_OUTPUT"',
                '[[ "$(git rev-parse HEAD)" == "$PROMOTION_SOURCE_SHA" ]]',
            ):
                _require(match.group(1), "Pages workflow sign_health", fragment)
            signing = match.group(1)
            _require(signing, "Pages workflow sign_health", "if ! cosign attest-blob")
            before_cosign = signing.split("if ! cosign attest-blob", 1)[0]
            for fragment in (
                'accepted = accepted_discovery(root, revision)',
                'revision = os.environ["PROMOTION_SOURCE_SHA"]',
                'head = accepted.get("current_head")',
                'if not head or head not in accepted["heads"]:',
                'if statement != expected or statement["predicate"]["legacyEd25519"]["chainHead"] != head:',
                'binding_ref = accepted["envelopes"][head]["binding_ref"]',
                'binding = json.loads(subprocess.check_output(["git", "show", f"{revision}:{binding_ref}"]))["payload"]',
                'if (binding["ed25519"]["chain_head"] != head',
                'or statement["subject"][0]["digest"]["sha256"] != binding["health"]["artifact_sha256"]):',
                'raise SystemExit("Main has no accepted chain head")',
                'raise SystemExit("Signing statement differs from main\'s accepted chain head or inputs")',
                'raise SystemExit("Health binding differs from main\'s accepted chain head")',
            ):
                _require(before_cosign, "Pages workflow pre-sign acceptance guard", fragment)


def verify_workflows(daily_path: Path, pages_path: Path) -> None:
    """Verify each workflow preserves its Sigstore signing input contract."""
    daily = _read_workflow(daily_path)
    pages = _read_workflow(pages_path)

    _require_dsse_flow(
        daily,
        "daily workflow",
        "https://github.com/r3dz4r/datapulse-my/.github/workflows/datapulse-attest-daily.yml@refs/heads/main",
        "GITHUB_SHA",
        DAILY_SIGNING_INPUTS,
    )
    _require_dsse_flow(
        pages,
        "Pages workflow",
        "https://github.com/r3dz4r/datapulse-my/.github/workflows/deploy-cloudflare-pages.yml@refs/heads/main",
        "PROMOTION_SOURCE_SHA",
        PAGES_SIGNING_INPUTS,
    )
    _require_daily_guards(daily)
    _require_pages_boundaries(pages)
    daily_concurrency = _concurrency_block(daily, "daily workflow")
    pages_concurrency = _concurrency_block(pages, "Pages workflow")
    _require(daily_concurrency, "daily workflow", "queue: max")
    _require(daily_concurrency, "daily workflow", "cancel-in-progress: false")
    _require(pages_concurrency, "Pages workflow", "queue: single")
    _require(pages_concurrency, "Pages workflow", "cancel-in-progress: false")
    daily_group = _concurrency_group(daily_concurrency, "daily workflow")
    pages_group = _concurrency_group(pages_concurrency, "Pages workflow")
    if daily_group.casefold() == pages_group.casefold():
        raise ContractError("daily and Pages workflows must use separate concurrency groups")
    for forbidden in (
        "existing_append", "append_submission", "append_acceptance", "APPEND_",
        "submit_attestation_append.sh", "refresh_chain_head.sh", "bind_candidate_witness.py",
        "produce_rekor_witness", "create-github-app-token", "gh pr", "refresh_deadline",
        "scripts/generate.sh release-build", "scripts/gen_attestations.py", "--wait-for-acceptance",
    ):
        if forbidden in pages:
            raise ContractError(f"Pages workflow: forbidden acceptance machinery {forbidden!r}")
    for required in (
        "id: select_accepted_health",
        'echo "SELECT_ACCEPTED_HEALTH=$selector" >> "$GITHUB_ENV"',
        '"$SELECT_ACCEPTED_HEALTH" --root .',
        'cp "$publication/health/latest.json" health/accepted/latest.json',
        'cmp health/accepted/latest.json "$publication/health/latest.json"',
        '--revision "$PROMOTION_SOURCE_SHA" --out "$publication"',
        "needs.sign_health.outputs.report_state == 'accepted'",
        "Verify accepted report identity and disclose observation time",
        "publication-identity.json", "ACCEPTED_OBSERVED_AT",
        "Measure canonical production report age", "--measure-age",
        "Measure canonical production deployment age", "--max-age-hours 24",
    ):
        _require(pages, "Pages workflow", required)
    if pages.index('id: select_accepted_health') > pages.index('python3 scripts/gen_sigstore_bundle.py'):
        raise ContractError("Pages workflow: accepted report must precede DSSE")
    if daily.index("bash scripts/refresh_chain_head.sh") > daily.index("python3 scripts/gen_sigstore_bundle.py"):
        raise ContractError("daily workflow: candidate head must precede DSSE")
    if 'rm -rf -- "$rekor_dir"' in daily:
        raise ContractError("daily workflow: witness evidence cannot be deleted")
    _require(daily, "daily workflow", "health.$statement_digest.sigstore.bundle.json")
    _require(daily, "daily workflow", "verify_attestation_binding.py --root . --require-rekor")



def parse_args() -> argparse.Namespace:
    """Parse optional workflow paths for local contract testing."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--daily-workflow",
        type=Path,
        default=ROOT / ".github/workflows/datapulse-attest-daily.yml",
    )
    parser.add_argument(
        "--pages-workflow",
        type=Path,
        default=ROOT / ".github/workflows/deploy-cloudflare-pages.yml",
    )
    return parser.parse_args()


def main() -> None:
    """Run the workflow contract verifier as a command-line program."""
    args = parse_args()
    try:
        verify_workflows(args.daily_workflow, args.pages_workflow)
    except ContractError as error:
        raise SystemExit(f"attestation workflow contract: {error}") from error


if __name__ == "__main__":
    main()
