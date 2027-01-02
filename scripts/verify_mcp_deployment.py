#!/usr/bin/env python3
"""Compare a deployed MCP server's source marker with default-branch history."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen


DEFAULT_ENDPOINT = "https://mcp.data-pulse.my/mcp"
ACCEPT = "application/json, text/event-stream"
PROTOCOL_VERSION = "2025-03-26"
VERSION_SHA_RE = re.compile(r"\+([0-9a-f]{7,40})$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# An injected identity names the revision being published and wins over any
# history derivation, in every generator that stamps a discovery artefact.
SOURCE_COMMIT_SHA_ENV = "DATAPULSE_SOURCE_COMMIT_SHA"
SOURCE_COMMIT_DATE_ENV = "DATAPULSE_SOURCE_COMMIT_DATE"
LOGGER = logging.getLogger(__name__)
# Keep the entrypoint and its transitive scripts.* imports explicit so only
# changes to deployed runtime code move the source identity.
DEPLOYED_MCP_PATHS = (
    "mcp/server.py",
    "scripts/gen_per_dataset_receipt.py",
    "scripts/verify_per_dataset_receipt.py",
    "scripts/health_policy.py",
    "scripts/gen_sigstore_bundle.py",
)
EXIT_MISMATCH = 1
EXIT_UNREACHABLE = 2
EXIT_UNRESOLVED = 3


class DeploymentMismatch(Exception):
    """The endpoint serves a different application or inventory."""


class RepositoryHistoryError(ValueError):
    """The checkout cannot provide an authoritative default-branch revision."""


def extract_deployed_sha(server_info: dict[str, Any]) -> str:
    sha = server_info.get("source_commit_sha")
    if isinstance(sha, str) and sha:
        return sha
    version = server_info.get("version", "")
    m = VERSION_SHA_RE.search(version)
    if m:
        return m.group(1)
    return "<missing>"


def _git(repo_path: Path, *args: str) -> str:
    """Run a read-only Git query and return its stripped standard output."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_path), *args],
            capture_output=True,
            check=False,
            text=True,
        )
    except OSError as error:
        raise RepositoryHistoryError(f"unable to run git: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "git command failed"
        raise RepositoryHistoryError(detail)
    return result.stdout.strip()


def default_branch_ref(repo_path: Path, default_branch: str | None = None) -> str:
    """Return the default branch ref without guessing from the current HEAD."""
    if default_branch is not None:
        ref = f"refs/remotes/origin/{default_branch}"
        try:
            _git(repo_path, "rev-parse", "--verify", f"{ref}^{{commit}}")
        except RepositoryHistoryError:
            return _remote_default_branch_revision(repo_path, expected_ref=ref)
        return ref
    try:
        ref = _git(repo_path, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    except RepositoryHistoryError:
        return _remote_default_branch_revision(repo_path)
    if not ref.startswith("refs/remotes/origin/"):
        raise RepositoryHistoryError(f"origin default branch has unexpected ref {ref!r}")
    try:
        _git(repo_path, "rev-parse", "--verify", f"{ref}^{{commit}}")
    except RepositoryHistoryError:
        return _remote_default_branch_revision(repo_path, expected_ref=ref)
    return ref


def _has_origin(repo_path: Path) -> bool:
    try:
        _git(repo_path, "remote", "get-url", "origin")
    except RepositoryHistoryError:
        return False
    return True


def _parse_ls_remote(output: str) -> tuple[dict[str, str], dict[str, str]]:
    """Split ``ls-remote`` output into symref targets and object names by ref name."""
    symrefs: dict[str, str] = {}
    revisions: dict[str, str] = {}
    for line in output.splitlines():
        value, tab, name = line.partition("\t")
        if not tab or not value or not name:
            raise RepositoryHistoryError("origin default branch advertisement is malformed")
        if value.startswith("ref: "):
            symrefs[name] = value.removeprefix("ref: ")
        else:
            revisions[name] = value
    return symrefs, revisions


def _remote_default_branch_revision(
    repo_path: Path, *, expected_ref: str | None = None,
) -> str:
    """Resolve the remote's advertised default branch when its local symref is absent.

    The pattern ``HEAD`` also matches refs such as ``refs/remotes/origin/HEAD``
    on the remote, and a remote whose HEAD is detached (a CI checkout of a pull
    request merge commit) sends no ``ref:`` line at all, so lines are matched by
    name rather than by position.
    """
    symrefs, revisions = _parse_ls_remote(
        _git(repo_path, "ls-remote", "--symref", "origin", "HEAD")
    )
    advertised_sha = revisions.get("HEAD")
    if advertised_sha is None:
        raise RepositoryHistoryError("origin did not advertise a default branch")
    advertised_ref = symrefs.get("HEAD")
    if advertised_ref is None:
        # A detached CI checkout advertises its checked-out tip without a
        # branch symref. That object ID is the origin's stated HEAD, not a
        # branch inferred from local refs. Validate it as a commit before use;
        # The former "Zero branches (a detached CI checkout)" refusal was
        # incorrect: this advertised object ID is the usable search tip.
        if not SHA_RE.fullmatch(advertised_sha):
            raise RepositoryHistoryError("origin HEAD advertisement is malformed")
        _git(repo_path, "rev-parse", "--verify", f"{advertised_sha}^{{commit}}")
        return advertised_sha
    if not advertised_ref.startswith("refs/heads/"):
        raise RepositoryHistoryError("origin default branch advertisement is malformed")
    branch = advertised_ref.removeprefix("refs/heads/")
    ref = f"refs/remotes/origin/{branch}"
    if expected_ref is not None and ref != expected_ref:
        raise RepositoryHistoryError(
            f"origin default branch {ref!r} differs from requested {expected_ref!r}"
        )
    try:
        _git(repo_path, "rev-parse", "--verify", f"{ref}^{{commit}}")
        return ref
    except RepositoryHistoryError:
        _git(repo_path, "rev-parse", "--verify", f"{advertised_sha}^{{commit}}")
        return advertised_sha


def newest_mcp_sha(repo_path: Path, default_branch: str | None = None) -> str:
    """Return the newest origin-tip commit changing deployed MCP code.

    A shallow checkout can omit an older ``mcp/`` commit and would therefore
    manufacture a false match. This guard is what prevents that false match;
    an advertised detached HEAD commit remains a usable search tip.
    """
    if _git(repo_path, "rev-parse", "--is-shallow-repository") == "true":
        raise RepositoryHistoryError(
            "repository history is shallow; cannot derive deployed MCP code revision"
        )
    try:
        ref = default_branch_ref(repo_path, default_branch)
    except RepositoryHistoryError:
        # Only a checkout with no origin at all (a tarball-style build) may
        # answer from its checked-out history. A requested branch, or a
        # configured origin whose default branch cannot be resolved, is refused:
        # HEAD is then an unrelated guess, often a detached health commit.
        if default_branch is not None or _has_origin(repo_path):
            raise
        ref = "HEAD"
    # ":(top)" anchors each pathspec at the work-tree root. Without it git
    # resolves them against --repo-path (default: the caller's cwd), so a run
    # from scripts/ or mcp/ asked for scripts/mcp/server.py and found nothing.
    sha = _git(
        repo_path,
        "log",
        "-1",
        "--format=%H",
        ref,
        "--",
        *(f":(top){path}" for path in DEPLOYED_MCP_PATHS),
    )
    if not SHA_RE.fullmatch(sha):
        raise RepositoryHistoryError(
            f"default branch {ref} has no resolvable commit changing deployed MCP code"
        )
    return sha


def source_commit_date(repo_path: Path, sha: str) -> str:
    """Return the repository-recorded calendar date for a source revision."""
    try:
        resolved_date = _git(repo_path, "show", "-s", "--format=%cs", sha)
    except RepositoryHistoryError as error:
        raise RepositoryHistoryError(
            f"cannot derive source commit date for {sha}: {error}"
        ) from error
    if not DATE_RE.fullmatch(resolved_date):
        raise RepositoryHistoryError(
            f"cannot derive source commit date for {sha}: {resolved_date or 'empty output'}"
        )
    return resolved_date


def _ambient_default_ref(repo_path: Path) -> str:
    """Describe the local origin default-branch symref for diagnostics only."""
    try:
        return _git(repo_path, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    except RepositoryHistoryError:
        return "<unset>"


def resolve_source_identity(
    repo_path: Path,
    sha: str | None = None,
    date: str | None = None,
    *,
    branch: str | None = None,
) -> tuple[str, str]:
    """Return the ``(sha, date)`` source stamp every MCP discovery generator publishes.

    This is the only derivation of the published stamp. Precedence is the
    explicit argument, then the injected environment identity, then MCP
    history. An isolated release build resolves its injected publication SHA
    to the MCP runtime revision at that commit. History is searched on ``branch`` when the caller names what it is
    publishing from; otherwise it falls back to whatever origin's default ref
    resolves to on this machine, and that fallback is logged because two
    checkouts with differently pointed ``origin/HEAD`` derive different stamps
    for the same tree.
    """
    resolved_sha = sha or os.environ.get(SOURCE_COMMIT_SHA_ENV)
    resolved_date = date or os.environ.get(SOURCE_COMMIT_DATE_ENV)
    # Isolated release verification injects the publication commit for its
    # proof. Discovery still describes the runtime inputs at that commit.
    if (sha is None and os.environ.get("DATAPULSE_ISOLATED_REPRODUCIBILITY_BUILD") == "1"
            and resolved_sha is not None):
        publication_sha = resolved_sha
        if not SHA_RE.fullmatch(publication_sha):
            raise RepositoryHistoryError("publication commit SHA must be 40 lowercase hex characters")
        resolved_sha = _git(
            repo_path, "log", "-1", "--format=%H", publication_sha, "--",
            *(f":(top){path}" for path in DEPLOYED_MCP_PATHS),
        )
        if not SHA_RE.fullmatch(resolved_sha):
            raise RepositoryHistoryError("cannot derive MCP runtime revision for publication")
        resolved_date = source_commit_date(repo_path, resolved_sha)
    if resolved_sha is None:
        try:
            resolved_sha = newest_mcp_sha(repo_path, branch)
        except RepositoryHistoryError as error:
            raise RepositoryHistoryError(
                f"cannot derive deployed MCP code source revision: {error}"
            ) from error
        if branch is None:
            LOGGER.warning(
                "no injected source revision (%s) or source branch; derived %s "
                "from the ambient origin default ref %s",
                SOURCE_COMMIT_SHA_ENV,
                resolved_sha,
                _ambient_default_ref(repo_path),
            )
    if not SHA_RE.fullmatch(resolved_sha):
        raise RepositoryHistoryError("source commit SHA must be 40 lowercase hex characters")
    if resolved_date is None:
        resolved_date = source_commit_date(repo_path, resolved_sha)
    if not DATE_RE.fullmatch(resolved_date):
        raise RepositoryHistoryError("source commit date must be YYYY-MM-DD")
    return resolved_sha, resolved_date


def _decode_response(payload: bytes) -> dict[str, Any]:
    text = payload.decode("utf-8")
    if not text.strip():
        return {}
    if text.lstrip().startswith("{"):
        return json.loads(text)
    for line in text.splitlines():
        if line.startswith("data: "):
            message = json.loads(line.removeprefix("data: "))
            if isinstance(message, dict):
                return message
    raise ValueError("MCP endpoint returned neither JSON nor a JSON SSE event")


def _post(
    endpoint: str,
    message: dict[str, Any],
    *,
    session_id: str | None = None,
) -> tuple[dict[str, Any], str | None]:
    headers = {
        "Accept": ACCEPT,
        "Content-Type": "application/json",
        "User-Agent": "DataPulse-MCP-Deployment-Verify/1.0",
    }
    if session_id is not None:
        headers["Mcp-Session-Id"] = session_id
    request = Request(
        endpoint,
        data=json.dumps(message, separators=(",", ":")).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urlopen(request, timeout=15) as response:
        return _decode_response(response.read()), response.headers.get("Mcp-Session-Id")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _version_source_sha(endpoint: str) -> str | None:
    try:
        parts = urlsplit(endpoint)
        url = urlunsplit((parts.scheme, parts.netloc, "/version", "", ""))
        request = Request(url, headers={"User-Agent": "DataPulse-MCP-Deployment-Verify/1.0"})
        with build_opener(_NoRedirect()).open(request, timeout=5) as response:
            if response.status != 200:
                return None
            payload = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, UnicodeError):
        return None
    if not isinstance(payload, dict) or payload.get("schema") != "datapulse/mcp-version/v1":
        return None
    source = payload.get("source")
    commit = source.get("commit") if isinstance(source, dict) else None
    return commit if isinstance(commit, str) and SHA_RE.fullmatch(commit) else None


def deployed_source_sha(endpoint: str) -> str:
    initialized, session_id = _post(
        endpoint,
        {
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "verify-mcp-deployment", "version": "1"},
            },
            "id": 1,
        },
    )
    server_info = initialized.get("result", {}).get("serverInfo", {})
    if not isinstance(server_info, dict) or not server_info:
        raise ValueError("initialize response omitted serverInfo")

    root = Path(__file__).resolve().parents[1]
    try:
        config = json.loads((root / "config/public-surfaces.json").read_text(encoding="utf-8"))
        catalog = json.loads((root / "mcp.json").read_text(encoding="utf-8"))
        expected_name = config["product_name"]
        expected_tools = [tool["name"] for tool in catalog["tools"]]
        if (not isinstance(expected_name, str) or not expected_name or not expected_tools
                or any(not isinstance(name, str) or not name for name in expected_tools)
                or len(set(expected_tools)) != len(expected_tools)):
            raise ValueError("invalid product name or canonical tool inventory")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RepositoryHistoryError(f"cannot read canonical MCP identity: {error}") from error
    if server_info.get("name") != expected_name:
        raise DeploymentMismatch(
            f"application name={server_info.get('name')!r} expected={expected_name!r}"
        )
    marker = extract_deployed_sha(server_info)
    if server_info.get("source_commit_sha") and not SHA_RE.fullmatch(marker):
        raise DeploymentMismatch(f"invalid full source_commit_sha={marker!r}")

    # A stateless transport issues no Mcp-Session-Id and needs no initialized
    # notification; tools/list must still answer, so serving is still proven.
    if session_id:
        _post(
            endpoint,
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            session_id=session_id,
        )
    tools, _ = _post(
        endpoint,
        {"jsonrpc": "2.0", "method": "tools/list", "id": 2},
        session_id=session_id,
    )
    if not isinstance(tools.get("result", {}).get("tools"), list):
        raise ValueError("tools/list response omitted the tools array")
    live_tools = tools["result"]["tools"]
    names = [tool.get("name") if isinstance(tool, dict) else None for tool in live_tools]
    if (any(not isinstance(name, str) or not name for name in names)
            or len(names) != len(set(names)) or set(names) != set(expected_tools)):
        raise DeploymentMismatch(
            f"tool inventory differs: served={names!r} expected={expected_tools!r}"
        )
    version_sha = _version_source_sha(endpoint)
    if version_sha is not None:
        version = server_info.get("version")
        suffix = re.search(r"\+([0-9a-fA-F]+)$", version) if isinstance(version, str) else None
        if suffix and not version_sha.startswith(suffix.group(1)):
            raise DeploymentMismatch(
                f"serverInfo version suffix={suffix.group(1)} differs from /version commit={version_sha}"
            )
        full_marker = server_info.get("source_commit_sha")
        if full_marker and full_marker != version_sha:
            raise DeploymentMismatch(
                f"serverInfo source_commit_sha={full_marker} differs from /version commit={version_sha}"
            )
        return version_sha
    return marker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--repo-path", type=Path, default=Path.cwd())
    parser.add_argument(
        "--default-branch",
        help="Default branch checked out by the caller; avoids inferring from detached HEAD.",
    )
    parser.add_argument(
        "--deployed-path",
        type=Path,
        help="Accepted for deployment-tool compatibility; endpoint introspection is authoritative.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        expected_sha = newest_mcp_sha(args.repo_path, args.default_branch)
        deployed_sha = deployed_source_sha(args.endpoint)
    except DeploymentMismatch as error:
        print(f"MISMATCH: {error}")
        return EXIT_MISMATCH
    except RepositoryHistoryError as error:
        # Not an outage and not drift: the checkout cannot name what should be
        # served, so no comparison happened. Its own exit code keeps it from
        # being read as either, or waved through as a transient unreachable.
        print(f"UNRESOLVED: cannot establish expected deployed MCP code revision: {error}")
        return EXIT_UNRESOLVED
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as error:
        print(f"UNREACHABLE: {error}")
        return EXIT_UNREACHABLE

    full_match = bool(SHA_RE.fullmatch(deployed_sha)) and deployed_sha == expected_sha
    prefix_match = (
        bool(re.fullmatch(r"[0-9a-f]{7}", deployed_sha))
        and deployed_sha == expected_sha[:7]
    )
    if full_match or prefix_match:
        comparison = "full SHA" if full_match else "seven-character version prefix"
        print(
            f"OK: deployed {deployed_sha} matches deployed MCP code revision "
            f"{expected_sha} on default branch ({comparison} comparison), rather than matches recorded stamp "
            "in mcp.json"
        )
        return 0
    print(
        f"MISMATCH: deployed={deployed_sha} expected deployed MCP code revision={expected_sha} "
        "on default branch"
    )
    return EXIT_MISMATCH


if __name__ == "__main__":
    sys.exit(main())
