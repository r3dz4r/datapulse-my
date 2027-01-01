"""Read-only FastMCP server for the published DataPulse catalogue."""

from __future__ import annotations

import os
import sys
import re
import json
import time
import base64
import hashlib
import ipaddress
import asyncio
import contextvars
import logging
import shutil
import subprocess
import tempfile
from copy import deepcopy
from asyncio import gather
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import monotonic
from typing import Any
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import mcp.types as mcp_types
from fastmcp import FastMCP
from fastmcp.exceptions import DisabledError as FastMCPDisabledError
from fastmcp.exceptions import NotFoundError as FastMCPNotFoundError
from fastmcp.exceptions import ToolError as FastMCPToolError
from fastmcp.exceptions import ValidationError as FastMCPValidationError
from fastmcp.server.middleware import Middleware
from mcp.types import Icon, Implementation as MCPImplementation, ToolAnnotations
from pydantic import Field
from pydantic import ValidationError as PydanticValidationError
from starlette.middleware import Middleware as StarletteMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from fastmcp.tools import FunctionTool
from typing_extensions import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.gen_per_dataset_receipt import (
    PREDICATE_TYPE as PER_DATASET_RECEIPT_PREDICATE_TYPE,
    canonical_evidence_row,
    generate_statement as generate_per_dataset_statement,
    statement_bytes as receipt_statement_bytes,
)
from scripts.health_policy import MAX_JSON_BYTES, parse_instant, read_bounded, read_json, strict_json
from scripts.verify_per_dataset_receipt import BundleError, _decode_payload


# T29 (2026-08-09): source version marker. Set by `scripts/bump_mcp_source_version.py`
# at the start of each release build. The deployed service exposes this via the
# JSON-RPC `initialize` response's `serverInfo.version` field, alongside (or
# replacing) the legacy stable FastMCP version. The verify script
# reads this field and compares to the current repo HEAD to detect drift.
FASTMCP_VERSION = "4.0.0b3"
SOURCE_COMMIT_SHA = os.getenv("DATAPULSE_MCP_SOURCE_SHA", "400a6b121d03a40fb1d83c0353ae328b3927ea39")
SOURCE_COMMIT_DATE = os.getenv("DATAPULSE_MCP_SOURCE_DATE", "2026-09-30")
SOURCE_VERSION_STRING = (
    f"v{FASTMCP_VERSION}+{SOURCE_COMMIT_SHA[:7]}"
    if SOURCE_COMMIT_SHA != "dev"
    else f"v{FASTMCP_VERSION}-dev"
)

# Freeze the executing file's identity at import: a deployment may replace the
# file before restarting this process, so request-time reads would misidentify it.
ARTIFACT_FILE = Path(__file__).name
try:
    _executing_file_bytes = Path(__file__).read_bytes()
    ARTIFACT_SHA256: str | None = hashlib.sha256(_executing_file_bytes).hexdigest()
    ARTIFACT_BYTES: int | None = len(_executing_file_bytes)
    del _executing_file_bytes
except OSError:
    # An unavailable file must not hide the loaded commit identity or stop import.
    ARTIFACT_SHA256 = None
    ARTIFACT_BYTES = None
ARTIFACT_DIGEST_TAKEN_AT = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

DATA_BASE = os.getenv("DATA_BASE", "https://www.data-pulse.my").rstrip("/")
MCP_HOST = os.getenv("MCP_HOST") or ("0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT") or os.getenv("PORT") or "8788")

# Latency budget (2026-09-27). The previous single 30s timeout let a hanging
# upstream own the client connection, and a handler that chains upstream calls
# (trust_verdict, verify_attestation L2, get_data_passport) could hold the
# client for a multiple of it -- measured 40.1s locally and 39.4s in the 08:00
# usage ledger. Every upstream call now shares a tight per-call budget and every
# tool handler has a total wall-clock budget, so a verification that cannot
# finish inside its budget returns an explicit "unverified within budget"
# result instead of hanging or silently reusing stale data.
UPSTREAM_CONNECT_TIMEOUT_SECONDS = 2.0
UPSTREAM_READ_TIMEOUT_SECONDS = 3.0
UPSTREAM_WRITE_TIMEOUT_SECONDS = 3.0
UPSTREAM_POOL_TIMEOUT_SECONDS = 1.0
UPSTREAM_TIMEOUT = httpx.Timeout(
    connect=UPSTREAM_CONNECT_TIMEOUT_SECONDS,
    read=UPSTREAM_READ_TIMEOUT_SECONDS,
    write=UPSTREAM_WRITE_TIMEOUT_SECONDS,
    pool=UPSTREAM_POOL_TIMEOUT_SECONDS,
)
TOOL_HANDLER_BUDGET_SECONDS = 5.0
COSIGN_TIMEOUT_SECONDS = 5.0
# Legacy alias for the import-time manifest probe and verifier subprocess.
REQUEST_TIMEOUT_SECONDS = UPSTREAM_READ_TIMEOUT_SECONDS
VERIFY_CACHE_SECONDS = 600.0
VERIFY_MAX_REDIRECTS = 5
SIGSTORE_CERTIFICATE_IDENTITY = (
    "https://github.com/r3dz4r/datapulse-my/.github/workflows/"
    "deploy-cloudflare-pages.yml@refs/heads/main"
)
SIGSTORE_CERTIFICATE_OIDC_ISSUER = "https://token.actions.githubusercontent.com"
ZERO = "0" * 64
ALLOWED_SOURCE_HOSTS = frozenset(
    {
        "api.bnm.gov.my",
        "api.data.gov.my",
        "eqms.doe.gov.my",
        "hansard.parlimen.gov.my",
        "idengue.mysa.gov.my",
        "storage.data.gov.my",
        "storage.dosm.gov.my",
        "www.eperolehan.gov.my",
    }
)
EVIDENCE_FIELDS = (
    "last_checked", "http_status", "request_url", "access_dependency",
    "access_method", "freshness_signal", "freshness_signal_source",
    "last_modified", "content_freshness_date", "record_count",
    "record_count_estimated", "first_row_hash", "content_shape_changed",
    "column_count", "expected_record_count", "record_count_within_tolerance",
    "staleness_days", "status", "anomaly_detected", "anomaly_detection", "message",
)
COMPACT_EVIDENCE_FIELDS = (
    "last_checked", "http_status", "request_url", "access_dependency",
    "freshness_signal_source", "content_freshness_date", "record_count",
    "first_row_hash", "anomaly_detected", "status",
)
_VERIFY_CACHE: dict[tuple[str, str, str | None], tuple[float, dict[str, Any]]] = {}
_VERIFY_IN_FLIGHT: dict[tuple[str, str, str | None], asyncio.Task[dict[str, Any]]] = {}
CC_BY_4 = "Creative Commons Attribution 4.0"
OGL_MY = "Open Government Licence (Malaysia)"
LICENCE_ALIASES = {
    "cc by 4.0": CC_BY_4,
    "creative commons attribution 4.0": CC_BY_4,
    "ogl": OGL_MY,
    "open government licence (malaysia)": OGL_MY,
}
LICENCE_URLS = {
    CC_BY_4: "https://creativecommons.org/licenses/by/4.0/",
    OGL_MY: "https://www.data.gov.my/pages/terms-of-use",
}
RELIABILITY_GRADES = ("A", "B", "C", "D", "F")
RELIABILITY_GRADE_RANK = {
    grade: index for index, grade in enumerate(RELIABILITY_GRADES)
}

logger = logging.getLogger("uvicorn.error")
logger.setLevel(logging.INFO)

# Random at process start so operators can reconcile records without retaining caller identity.
PROCESS_INSTANCE_ID = uuid4().hex
HTTP_REQUEST_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "datapulse_http_request_id", default=None
)

# Per-handler wall-clock deadline, set by the usage middleware at tool-call
# entry and propagated into gather()/to_thread() child contexts. Upstream
# primitives consult it so a handler that chains calls cannot exceed the total
# budget even though each individual call is under its own per-call timeout.
_TOOL_DEADLINE: contextvars.ContextVar[float | None] = contextvars.ContextVar(
    "datapulse_tool_deadline", default=None
)


class _ToolBudgetExceeded(RuntimeError):
    """Raised when a tool handler's total upstream budget is spent."""


def _remaining_tool_budget() -> float:
    """Seconds left in the current tool handler's budget, or the full budget."""
    deadline = _TOOL_DEADLINE.get()
    if deadline is None:
        return TOOL_HANDLER_BUDGET_SECONDS
    return deadline - monotonic()


def _upstream_timeout() -> httpx.Timeout:
    """Per-call timeout, capped by whatever remains of the handler budget."""
    remaining = _remaining_tool_budget()
    if remaining <= 0:
        raise _ToolBudgetExceeded(
            f"tool handler exceeded its {TOOL_HANDLER_BUDGET_SECONDS:g}s upstream budget"
        )
    if remaining >= UPSTREAM_READ_TIMEOUT_SECONDS:
        return UPSTREAM_TIMEOUT
    return httpx.Timeout(
        connect=min(UPSTREAM_CONNECT_TIMEOUT_SECONDS, remaining),
        read=min(UPSTREAM_READ_TIMEOUT_SECONDS, remaining),
        write=min(UPSTREAM_WRITE_TIMEOUT_SECONDS, remaining),
        pool=min(UPSTREAM_POOL_TIMEOUT_SECONDS, remaining),
    )


def _sanitise_tool_arg(value: Any, *, key: str | None = None) -> Any:
    """Bound tool-call values and redact common credential-shaped fields."""
    if key and ("api_key" in key.casefold() or "token" in key.casefold()):
        return "[REDACTED]"
    if isinstance(value, str):
        return value[:200]
    if isinstance(value, dict):
        return {
            str(item_key): _sanitise_tool_arg(item_value, key=str(item_key))
            for item_key, item_value in value.items()
        }
    if isinstance(value, list):
        return [_sanitise_tool_arg(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitise_tool_arg(item) for item in value]
    return value


def _published_receipt_digest(
    health_row: dict[str, Any], manifest_entry: dict[str, Any]
) -> str:
    """Return the digest binding one published health row to its receipt bytes."""
    canonical_evidence = canonical_evidence_row(health_row, manifest_entry)
    return f"sha256:{hashlib.sha256(receipt_statement_bytes(canonical_evidence)).hexdigest()}"


def _usage_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    """Return only bounded public dimensions; never retain caller input text."""
    safe: dict[str, Any] = {}
    for name in ("dataset_id", "source", "licence", "status", "mode", "at_or_below_grade"):
        value = arguments.get(name)
        if isinstance(value, str):
            safe[name] = value[:200]
    dataset_ids = arguments.get("dataset_ids")
    if isinstance(dataset_ids, list) and all(isinstance(item, str) for item in dataset_ids):
        safe["dataset_ids"] = [item[:200] for item in dataset_ids[:50]]
    for name in ("limit", "max_age_hours", "min_change_count"):
        value = arguments.get(name)
        if isinstance(value, int) and not isinstance(value, bool):
            safe[name] = value
    for name in ("min_reliability", "min_anomaly_rate"):
        value = arguments.get(name)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            safe[name] = value
    for name in ("include_proof_steps", "replay_chain"):
        value = arguments.get(name)
        if isinstance(value, bool):
            safe[name] = value
    if "query" in arguments:
        safe["query_present"] = bool(arguments["query"])
    return safe


# get_provenance declares the plural `dataset_ids` while every sibling tool uses
# the singular `dataset_id`; natural caller spelling must resolve to the same
# argument. Map tool name -> declared plural so the alias stays opt-in per tool.
PLURAL_DATASET_ARGUMENT_TOOLS: dict[str, str] = {"get_provenance": "dataset_ids"}
SINGULAR_DATASET_ARGUMENT_ALIAS = "dataset_id"


def _apply_dataset_argument_aliases(
    tool_name: str, arguments: dict[str, Any] | None
) -> None:
    """Rewrite supported `dataset_id` aliases to declared argument names.

    Invalid alias values and calls that also supply the declared name reach
    schema validation unchanged.
    """
    if tool_name == "check_reconciliation" and arguments is not None:
        if "dataset_name" not in arguments and isinstance(arguments.get("dataset_id"), str):
            arguments["dataset_name"] = arguments.pop("dataset_id")
    plural_name = PLURAL_DATASET_ARGUMENT_TOOLS.get(tool_name)
    if plural_name is None or arguments is None or plural_name in arguments:
        return
    alias_value = arguments.get(SINGULAR_DATASET_ARGUMENT_ALIAS)
    if isinstance(alias_value, str):
        arguments[plural_name] = [alias_value]
        del arguments[SINGULAR_DATASET_ARGUMENT_ALIAS]
    elif isinstance(alias_value, list) and all(
        isinstance(item, str) for item in alias_value
    ):
        arguments[plural_name] = list(alias_value)
        del arguments[SINGULAR_DATASET_ARGUMENT_ALIAS]


# Closed vocabulary: actionable runtime faults (upstream/network reads) must be
# distinguishable from consumer input and from unexpected internal failures,
# without ever storing exception text.
USAGE_ERROR_CLASSIFICATIONS = frozenset(
    {"validation_error", "upstream_read_error", "internal_error"}
)
# Declares the aggregate-safe correlated record shape without retaining caller identity.
USAGE_LEDGER_SCHEMA_ERA = "anonymous-correlated"


# FastMCP catches any non-FastMCP exception a handler raises and re-raises it as
# `ToolError` with the original attached as `__cause__` (the masking branch in
# `fastmcp.server.server.FastMCP.call_tool`). Classifying the wrapper directly
# would hide every handler-raised upstream failure behind the `internal_error`
# fallback. Peel only FastMCP's own wrapper: a handler's `raise ... from ...`
# chain must still classify by the exception the handler actually raised.
MAX_ERROR_CAUSE_DEPTH = 8


def _resolve_error(error: BaseException) -> BaseException:
    """Return the handler exception hidden behind FastMCP's ToolError wrapper.

    ``__cause__`` may be absent (``raise ... from None``) or None, so the walk
    falls back to the error it was given. Traversal follows the chain only while
    it stays inside FastMCP's wrapper type and is bounded and cycle-guarded, so a
    missing, deeply nested, or cyclic cause chain cannot loop forever.
    """
    resolved = error
    seen = {id(error)}
    for _ in range(MAX_ERROR_CAUSE_DEPTH):
        if not isinstance(resolved, FastMCPToolError):
            break
        cause = resolved.__cause__
        if cause is None or id(cause) in seen:
            break
        seen.add(id(cause))
        resolved = cause
    return resolved


def _error_record(error: BaseException) -> dict[str, str]:
    """Classify failures without recording potentially caller-supplied text."""
    error = _resolve_error(error)
    # FastMCP raises its own ValidationError (a sibling exception, not a
    # ValueError) when a caller omits or mis-types a declared argument, and
    # raises NotFoundError when a call names a tool the server does not expose;
    # DisabledError is its sibling for a named-but-disabled component. FastMCP's
    # own `to_mcp_error` maps all three to INVALID_PARAMS (-32602), so all three
    # are caller mistakes. Without these branches a malformed or unknown-tool
    # request is indistinguishable from an internal fault.
    if isinstance(
        error,
        (ValueError, FastMCPValidationError, FastMCPNotFoundError, FastMCPDisabledError),
    ):
        classification = "validation_error"
    elif isinstance(error, (httpx.HTTPError, OSError, asyncio.TimeoutError)):
        classification = "upstream_read_error"
    else:
        classification = "internal_error"
    return {"classification": classification, "message": "tool call failed"}


def _tool_error_envelope(tool: str, error: BaseException) -> str:
    """Describe a failed call without exposing framework or upstream details."""
    resolved = _resolve_error(error)
    code = "internal"
    argument: str | None = None
    message = f"Tool {tool} could not complete the call."
    hint = "Try the call again later."

    if isinstance(resolved, FastMCPValidationError):
        code = "invalid_argument"
        message = f"Tool {tool} received an invalid argument."
        hint = "Check the tool's declared input schema and correct the argument."
        cause = resolved.__cause__
        if isinstance(cause, PydanticValidationError):
            issues = cause.errors(include_url=False, include_input=False)
            issue = next((item for item in issues if item["type"] == "missing_argument"), None)
            if issue is None:
                issue = next((item for item in issues if item["type"] == "unexpected_keyword_argument"), None)
            if issue is None and issues:
                issue = issues[0]
            if issue is not None:
                location = issue.get("loc", ())
                if location and isinstance(location[0], str):
                    argument = location[0]
                if issue["type"] == "missing_argument":
                    code = "missing_argument"
                    message = f"Tool {tool} requires the {argument} argument."
                    hint = f"Call {tool} with {argument}."
                    if tool == "verify_attestation" and argument == "reference":
                        hint = "Pass reference using the attestation_ref returned by get_dataset."
                elif issue["type"] == "unexpected_keyword_argument":
                    code = "unknown_argument"
                    message = f"Tool {tool} does not accept the {argument} argument."
                    hint = "Check the tool's declared input schema for accepted argument names."
                else:
                    message = f"Tool {tool} received an invalid {argument} argument."
                    hint = f"Correct {argument} using the tool's declared input schema."
    elif isinstance(resolved, ValueError):
        detail = str(resolved)
        if detail.startswith(("Unknown dataset id:", "Unknown dataset id(s):", "Unknown dataset name or id:")):
            code = "unknown_dataset"
            argument = {
                "check_reconciliation": "dataset_name",
                "get_provenance": "dataset_ids",
            }.get(tool, "dataset_id")
            message = detail.rstrip(".") + "."
            hint = "Use search_datasets to find a valid dataset id."
        elif tool == "check_reconciliation" and detail.startswith("Ambiguous dataset name"):
            code, argument = "invalid_argument", "dataset_name"
            message = "The dataset_name matches more than one dataset."
            hint = "Use search_datasets and pass an exact dataset id as dataset_name."
        elif tool == "verify_attestation" and detail == "Unknown dataset id or unsafe attestation reference":
            code, argument = "invalid_argument", "reference"
            message = "The reference does not identify a published attestation."
            hint = "Pass reference using the attestation_ref returned by get_dataset."
        elif tool == "usage_summary" and detail.startswith(("since and until", "since must")):
            code, argument = "invalid_argument", "since"
            message = "The since and until arguments do not form a valid date range."
            hint = "Pass ISO dates in YYYY-MM-DD format with since on or before until."
        elif tool == "find_stale" and detail.startswith("Invalid cursor"):
            code, argument = "invalid_argument", "cursor"
            message = "Tool find_stale received an invalid cursor argument."
            hint = "Use a cursor from the same filter and snapshot, without an offset."
        elif tool in {"find_anomalies", "find_unreliable"} and detail.startswith("Unknown"):
            code = "invalid_argument"
            if detail.startswith("Unknown anomaly mode"):
                argument = "mode"
            elif detail.startswith("Unknown minimum reliability"):
                argument = "min_reliability"
            else:
                argument = "at_or_below_grade"
            message = f"Tool {tool} received an invalid {argument} argument."
            hint = f"Correct {argument} using the tool's declared input schema."
        elif detail.startswith("Dataset has no published health row:"):
            code = "unavailable"
            message = f"Tool {tool} could not read published health data."
            hint = "Try the call again after the health snapshot is published."
    elif isinstance(resolved, (httpx.HTTPError, OSError, asyncio.TimeoutError)) or (
        isinstance(resolved, RuntimeError) and "unavailable" in str(resolved).lower()
    ):
        code = "unavailable"
        message = f"Tool {tool} could not read published data."
        hint = "Try the call again after the published data is available."
    elif isinstance(resolved, (FastMCPNotFoundError, FastMCPDisabledError)):
        code = "invalid_argument"
        message = f"Tool {tool} is not available."
        hint = "List the available tools and call one of their names."

    choices = {
        ("find_anomalies", "mode"): ["cadence_fallback", "not_evaluated", "rolling_14d"],
        ("find_anomalies", "min_reliability"): list(RELIABILITY_GRADES),
        ("find_unreliable", "at_or_below_grade"): ["B", "C", "D", "F"],
    }
    allowed = choices.get((tool, argument)) if code == "invalid_argument" else None
    retryable = code == "unavailable"
    return json.dumps({"error": {
        "code": code, "argument": argument, "tool": tool, "message": message,
        "hint": hint, "retryable": retryable,
        "retry_after_seconds": 30 if retryable else None,
        "details": {"allowed": allowed} if allowed is not None else None,
    }})


def _usage_dir() -> Path:
    return Path(os.environ.get("DATAPULSE_USAGE_DIR", "/var/lib/datapulse/usage"))


def _unwrap_tool_result(result: Any) -> Any:
    """Unwrap FastMCP's ToolResult envelope so summaries see the tool payload.

    Middleware hooks receive the wrapped result, not the tool's returned dict:
    prefer structured content, else the first text content item parsed as JSON.
    Duck-typed so direct calls with raw dict/list values keep working.
    """
    if isinstance(result, (dict, list)):
        return result
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        return structured
    for item in getattr(result, "content", None) or ():
        text = getattr(item, "text", None)
        if isinstance(text, str):
            try:
                return json.loads(text)
            except ValueError:
                return result
    return result


def _result_summary(tool: str, result: Any) -> dict[str, Any]:
    """Keep the audit ledger useful without copying full tool responses."""
    result = _unwrap_tool_result(result)
    if isinstance(result, list):
        return {"count": len(result)}
    if tool == "trust_verdict" and isinstance(result, dict):
        score = result.get("score", {})
        if isinstance(score, dict):
            return {key: score[key] for key in ("score", "methodology_version") if key in score}
    if isinstance(result, dict):
        return {key: result[key] for key in ("count", "dataset_id", "status") if key in result}
    return {}


def _append_usage_record(record: dict[str, Any]) -> None:
    try:
        usage_dir = _usage_dir()
        usage_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = usage_dir / f"{datetime.now(timezone.utc).date().isoformat()}.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    except Exception:
        logger.exception("mcp-tool: unable to persist usage record")


class HTTPRequestCorrelationMiddleware:
    """Add anonymous per-exchange correlation to the HTTP transport only."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        token = HTTP_REQUEST_ID.set(request_id)
        status: int | None = None

        async def send_with_correlation(message: dict[str, Any]) -> None:
            nonlocal status
            if message.get("type") == "http.response.start":
                status = message.get("status")
                headers = list(message.get("headers", []))
                headers.append((b"x-datapulse-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_correlation)
        except BaseException:
            if status is None:
                status = 500
            raise
        finally:
            if scope.get("path") == "/mcp":
                try:
                    client = scope.get("client")
                    client_host = client[0] if isinstance(client, (list, tuple)) and client else None
                    client_class = "absent"
                    if isinstance(client_host, str):
                        try:
                            client_address = ipaddress.ip_address(client_host)
                        except ValueError:
                            client_host = None
                        else:
                            if client_address.is_loopback:
                                client_class = "loopback"
                            elif client_address.is_link_local:
                                client_class = "private/link-local"
                            elif client_address.is_private:
                                client_class = "private/link-local"
                            else:
                                client_class = "routable"
                    journal = {
                        "event": "mcp_http",
                        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                        "http_request_id": request_id,
                        "client_host": client_host,
                        "client_class": client_class,
                        "method": scope.get("method", ""),
                        "path": "/mcp",
                        "status": status if status is not None else 500,
                    }
                    logger.info(
                        "mcp-http: %s",
                        json.dumps(journal, ensure_ascii=False, separators=(",", ":")),
                    )
                except Exception:
                    # Telemetry must never change the public anonymous HTTP contract.
                    try:
                        logger.exception("mcp-http: unable to emit HTTP record")
                    except Exception:
                        pass
            HTTP_REQUEST_ID.reset(token)


class MCPAcceptHeaderNormalisationMiddleware:
    """Make JSON-only health probes acceptable to the streamable MCP transport."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if (
            scope.get("type") != "http"
            or scope.get("method") != "POST"
            or scope.get("path") != "/mcp"
        ):
            await self.app(scope, receive, send)
            return

        headers = list(scope.get("headers", []))
        accept_indexes = [
            index for index, (name, _) in enumerate(headers) if name.lower() == b"accept"
        ]
        accepts_event_stream = any(
            b"text/event-stream" in headers[index][1].lower()
            for index in accept_indexes
        )
        if accept_indexes and not accepts_event_stream:
            index = accept_indexes[0]
            name, value = headers[index]
            headers[index] = (name, value + b", text/event-stream")
            scope = {**scope, "headers": headers}

        await self.app(scope, receive, send)


# FastMCP passes HTTP middleware through to Starlette, whose application
# builder requires wrapper entries rather than bare ASGI middleware classes.
HTTP_MIDDLEWARE = [
    StarletteMiddleware(MCPAcceptHeaderNormalisationMiddleware),
    StarletteMiddleware(HTTPRequestCorrelationMiddleware),
]


class ToolErrorContractMiddleware(Middleware):
    """Return one JSON error envelope for each failed tool call."""

    async def on_call_tool(self, context: Any, call_next: Any) -> Any:
        try:
            return await call_next(context)
        except Exception as error:
            raise FastMCPToolError(_tool_error_envelope(context.message.name, error)) from None


class ToolUsageLoggingMiddleware(Middleware):
    """Emit one anonymous aggregate-safe terminal record per MCP tool call."""

    async def on_call_tool(self, context: Any, call_next: Any) -> Any:
        message = context.message
        # Normalise the singular alias onto the declared plural before telemetry
        # and call_next so validation, dispatch, and the usage ledger all see
        # the canonical spelling.
        _apply_dataset_argument_aliases(message.name, message.arguments)
        args = _usage_arguments(message.arguments or {})
        started = monotonic()
        budget_token = _TOOL_DEADLINE.set(started + TOOL_HANDLER_BUDGET_SECONDS)
        record: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "schema_era": USAGE_LEDGER_SCHEMA_ERA,
            "tool": message.name,
            "args": args,
            "call_id": uuid4().hex,
            "process_instance_id": PROCESS_INSTANCE_ID,
        }
        try:
            result = await call_next(context)
        except BaseException as error:
            record.update({"result_summary": {}, "outcome": "error", "error": _error_record(error)})
            raise
        else:
            record.update({"result_summary": _result_summary(message.name, result), "outcome": "success"})
            return result
        finally:
            record["latency_ms"] = round((monotonic() - started) * 1000)
            _TOOL_DEADLINE.reset(budget_token)
            http_request_id = HTTP_REQUEST_ID.get()
            if http_request_id is not None:
                record["http_request_id"] = http_request_id
            try:
                _append_usage_record(record)
                journal = {
                    "event": "mcp_tool_terminal",
                    "ts": record["ts"],
                    "tool": record["tool"],
                    "outcome": record["outcome"],
                    "latency_ms": record["latency_ms"],
                    "call_id": record["call_id"],
                    "process_instance_id": record["process_instance_id"],
                }
                if http_request_id is not None:
                    journal["http_request_id"] = http_request_id
                if "error" in record:
                    journal["error_classification"] = record["error"]["classification"]
                logger.info(
                    "mcp-tool: %s",
                    json.dumps(journal, ensure_ascii=False, separators=(",", ":")),
                )
            except Exception:
                # A telemetry sink failure must not reject an otherwise valid tool call.
                try:
                    logger.exception("mcp-tool: unable to emit terminal record")
                except Exception:
                    pass


DATASET_COUNT_CACHE_TTL_SECONDS = 60
_dataset_count_cache_value: int | None = None
_dataset_count_cache_expires_at = 0.0
_dataset_count_cache_file_signature: tuple[int, int] | None = None


def _manifest_dataset_count(manifest_path: Path | None = None) -> int:
    """Read the published dataset total for use in agent-facing metadata."""
    if manifest_path is None:
        manifest_path = Path(__file__).resolve().parents[1] / "datapulse.json"

    if manifest_path.is_file():
        manifest = read_json(manifest_path)
    else:
        response = httpx.get(
            f"{DATA_BASE}/datapulse.json",
            timeout=UPSTREAM_TIMEOUT,
            follow_redirects=True,
        )
        response.raise_for_status()
        manifest = strict_json(response.content)

    if not isinstance(manifest, dict):
        raise ValueError("datapulse.json must be a JSON object")
    return len(_dataset_index(manifest, "id"))


def current_dataset_count() -> int:
    """Return the manifest count, cached briefly and invalidated on local edits."""
    global _dataset_count_cache_value, _dataset_count_cache_expires_at
    global _dataset_count_cache_file_signature
    manifest_path = Path(__file__).resolve().parents[1] / "datapulse.json"
    signature = None
    if manifest_path.is_file():
        stat = manifest_path.stat()
        signature = (stat.st_mtime_ns, stat.st_size)
    now = time.monotonic()
    # A stale count is the defect; parsing a 535 KB manifest or fetching it on
    # every request would be worse, so cache for 60 seconds and invalidate local edits.
    if (
        _dataset_count_cache_value is None
        or now >= _dataset_count_cache_expires_at
        or signature != _dataset_count_cache_file_signature
    ):
        _dataset_count_cache_value = _manifest_dataset_count()
        _dataset_count_cache_file_signature = signature
        _dataset_count_cache_expires_at = now + DATASET_COUNT_CACHE_TTL_SECONDS
    return _dataset_count_cache_value


# FastMCP accepts only a string for instructions, so keep static descriptions
# count-free; the count belongs in a dynamic tool response.
MCP_INSTRUCTIONS = (
    "DataPulse is a read-only evidence and freshness layer for official Malaysian "
    "public datasets. Use it for Malaysian data questions about currentness, freshness, "
    "licence, provenance, reachability, schema or record drift, reliability, signed "
    "evidence, or citation verification. For a currentness/provenance claim use "
    "search_datasets → verify_dataset → get_evidence or get_provenance. verify_dataset "
    "verifies published evidence and signed receipts; get_evidence returns observation fields "
    "and receipt/evidence references; get_provenance returns citation metadata and source/licence "
    "context. verify_evidence is a rate-limited live transport comparison and can be not_verifiable; "
    "offline signed-attestation verification is distinct from live transport verification. Cite "
    "dataset identity, source/evidence URL, observed-at or last-checked time, DataPulse "
    "status/verdict, licence/attribution, and receipt/evidence digest when available. Stale, "
    "discontinued, unreachable, degraded, and unknown-freshness evidence cannot support a "
    "currentness claim; unknown-freshness requires abstention or an explicitly qualified answer. "
    "DataPulse verifies observations about a source, not semantic truth of every upstream value."
)
SEARCH_DESCRIPTION = (
    "Use for discovery only: find DataPulse's Malaysian public datasets "
    "by topic, source, or licence—for example, 'Malaysian public data inflation', "
    "licence and attribution, or a government dataset source. Returns ranked matches "
    "with id, title, source, licence, published status, and score. This is not trust "
    "verification: a status is published pipeline context, not proof that a dataset is "
    "current or reliable. For pre-trust use search_datasets → verify_dataset → get_provenance. "
    "Use it to discover candidates; do not use it for a trust decision—use verify_dataset instead. "
    "It reads published catalogue data, so no match means the published "
    "catalogue has no matching entry; DataPulse is read-only, requires no API key, and the edge "
    "limits clients to roughly one request per second with a small burst, so pace or retry."
)
GET_DATASET_DESCRIPTION = (
    "Return full detail for one dataset id, including its latest health status and "
    "last-verified timestamp, content_freshness_date, and freshness_signal_source "
    "(last_modified, content_parse, or none). Use to fetch the provenance/citation "
    "metadata for a dataset found via search_datasets and distinguish "
    "unknown-freshness from proven stale data. Use it for one dataset's current published detail; "
    "do not use it for citation context or a Passport—use get_provenance or get_data_passport instead. "
    "It reads published data, so an absent health row is reported as unknown rather than probed live; "
    "DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
GET_DATA_PASSPORT_DESCRIPTION = (
    "Return one bounded, machine-readable Dataset Passport v1 for a canonical dataset ID. "
    "It reads the published Passport artifact only; it does not fetch an upstream source or "
    "create evidence. The Passport describes observed metadata and evidence availability, not "
    "semantic truth, completeness, certification, legal permission, safety, or AI admission. Use it for the bounded Passport artifact; "
    "do not use it for current health detail or citation context—use get_dataset or get_provenance instead. "
    "It reads precomputed published data, and evidence_available=false identifies an unavailable or unsupported Passport; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_STALE_DESCRIPTION = (
    "Return datasets whose status is aging, stale, or degraded, plus datasets missing "
    "from the latest health snapshot. Use when an agent needs to know which data has "
    "a freshness or schema-validity risk. Use it to enumerate freshness or schema-risk candidates; do not use it for anomalies, trends, reliability, or drift—use find_anomalies, find_deteriorating, find_unreliable, or find_schema_drift instead. "
    "Returns a bounded page with snapshot identity, totals, status counts, and counts not returned; follow next_cursor for more results. "
    "It reads the published health snapshot; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_ANOMALIES_DESCRIPTION = (
    "Return datasets flagged by the latest published anomaly detection (anomalies), ranked by "
    "how far the observed update interval exceeds its threshold. Optionally require "
    "a minimum publish-reliability grade; includes pipeline-computed anomaly and "
    "reliability evidence so agents do not recompute it. Use it for unusual update intervals; do not use it for worsening freshness, recovery, reliability grades, or structural drift—use find_deteriorating, find_recovering, find_unreliable, or find_schema_drift instead. "
    "It reads precomputed anomaly data, so an empty result means no published row survives the selected filters; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_DETERIORATING_DESCRIPTION = (
    "Return datasets whose published freshness trend is deteriorating, ranked by "
    "staleness slope. Optionally require a minimum historical anomaly rate; includes "
    "pipeline-computed trend and reliability evidence so agents do not recompute it. Use it for worsening freshness trends; do not use it for anomalies, recovery, reliability grades, or structural drift—use find_anomalies, find_recovering, find_unreliable, or find_schema_drift instead. "
    "It reads precomputed trend data, so an empty result means no published deteriorating row survives the selected filters; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_RECOVERING_DESCRIPTION = (
    "Return datasets whose published freshness trend is recovering, with the fastest "
    "staleness reductions first. Includes pipeline-computed trend and publish-reliability "
    "evidence. Use it for improving freshness trends; do not use it for deterioration, anomalies, reliability grades, or structural drift—use find_deteriorating, find_anomalies, find_unreliable, or find_schema_drift instead. "
    "It reads precomputed trend data, so an empty result means no published recovering row exists; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_UNRELIABLE_DESCRIPTION = (
    "Return datasets whose evaluated publish-reliability grade is at or below a "
    "threshold (the unreliable ones), with the worst grades and lowest on-time percentages first. "
    "Reliability measures timeliness of successful freshness observations, not uptime; "
    "sample days are included so agents can judge evidence depth. Use it for timeliness reliability grades; do not use it for individual anomalies, trends, or structural drift—use find_anomalies, find_deteriorating, find_recovering, or find_schema_drift instead. "
    "It reads precomputed reliability data, so an empty result means no published grade meets the threshold; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_SCHEMA_DRIFT_DESCRIPTION = (
    "Return datasets with published structural or record-count drift evidence, "
    "ranked with structural changes first. Optionally require a minimum number "
    "of structural transitions; includes pipeline-computed evidence so agents "
    "do not infer drift from freshness alone. Use it for structural or record-count changes; do not use it for freshness risk, anomalies, trends, or reliability—use find_stale, find_anomalies, find_deteriorating, or find_unreliable instead. "
    "It reads precomputed drift data, so an empty result means no published drift row survives the selected filters; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
CHECK_RECONCILIATION_DESCRIPTION = (
    "Return the published cross-source reconciliation group for a dataset name or id, "
    "including per-member counts, dates, statuses, tolerances, and contextual deltas. "
    "A discrepancy requires human review and does not prove either source is wrong. Use it to compare a dataset with its published cross-source group; do not use it for provenance or evidence receipts—use get_provenance or get_evidence instead. "
    "It reads precomputed reconciliation data, and single_source means no group contains the resolved dataset; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
GET_PROVENANCE_DESCRIPTION = (
    "Use when asked 'can I cite this source?', for licence and attribution, or for "
    "citation-ready provenance. Returns source, steward, licence/attribution context, canonical URL, and "
    "compact published evidence context: probe time, transport, access dependency, "
    "freshness signal, schema drift / record-count drift context, anomaly flag, and "
    "status. Bind a citation to dataset identity, source/evidence URL, observed-at or "
    "last-checked time, DataPulse status/verdict, licence/attribution, and a receipt/evidence "
    "digest when available. You may cite the returned provenance and describe its published evidence; "
    "it is not a freshness guarantee and does not itself verify the source is current. "
    "For pre-trust use search_datasets → verify_dataset → get_provenance. Use it for citation-ready provenance; do not use it for full evidence or a live comparison—use get_evidence or verify_evidence instead. "
    "It reads published evidence context, so absent fields mean the pipeline did not publish that value; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
GET_EVIDENCE_DESCRIPTION = (
    "Use for a deep evidence audit or to inspect a provenance and evidence receipt. "
    "Returns the complete published evidence receipt for one dataset: probe time, "
    "transport, access dependency, freshness, schema drift / record-count drift, "
    "tolerance, status, anomaly fields, and receipt/evidence references. It reads published pipeline evidence, not "
    "a live source fetch: you may report what the pipeline observed, but must not infer "
    "the source is currently reachable or semantically true. Use it for a deep audit before "
    "or alongside verification. "
    "search_datasets → get_evidence → verify_evidence → verify_attestation. Use it for a complete published receipt; do not use it for a live transport check or signature verification—use verify_evidence or verify_attestation instead. "
    "It reads precomputed evidence, so evidence_available=false means no published health row; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
VERIFY_EVIDENCE_DESCRIPTION = (
    "Use when a fresh, rate-limited live-vs-published comparison is needed for a "
    "direct-access dataset, for example after asking whether a government dataset is "
    "reachable now. Performs a rate-limited live GET and returns comparable transport "
    "receipts plus a match, mismatch, unreachable, or not_verifiable verdict. This live check is an "
    "observation, not semantic truth: it does not recompute content dates, record counts, "
    "or shape fingerprints. Results are ephemeral and do not update published health artifacts. "
    "For a deep audit use "
    "search_datasets → get_evidence → verify_evidence → verify_attestation. Use it for a live transport comparison; do not use it for published receipt integrity or signed-attestation verification—use verify_dataset or verify_attestation instead. "
    "An unreachable or not_verifiable verdict reports that this live comparison could not establish a match, while cached results are still ephemeral; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
VERIFY_DATASET_DESCRIPTION = (
    "This is the preferred single-call pre-trust check for 'is this dataset current?', stale, "
    "unknown-freshness, degraded, or browser-dependent questions, and whenever an "
    "agent must verify before relying on data. Returns dataset metadata, published "
    "evidence and fail-closed signed receipt verification with artifact "
    "references. It verifies published artifacts, not a live source check: you may infer "
    "whether their receipt verifies, but must not infer current upstream availability or "
    "semantic truth. Use search_datasets → verify_dataset → get_provenance. Use it for one published pre-trust check; do not use it for a live transport comparison or attestation-chain verification—use verify_evidence or verify_attestation instead. "
    "It verifies precomputed published artifacts, so a failed check does not identify current upstream availability; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FRESHNESS_SUMMARY_DESCRIPTION = (
    "Return a freshness-at-a-glance summary of the published catalogue: fresh, "
    "aging, stale, and reference counts plus the latest health check time. Use it for catalogue-level freshness context; do not use it to enumerate affected datasets—use find_stale instead. "
    "It reads the latest published snapshot, so missing counts or check time mean the artifact omitted them; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
FIND_BY_LICENCE_DESCRIPTION = (
    "Return all datasets with the given licence, summarised. Use to enumerate what's "
    "available under a specific licence for compliance/reuse scoping. Use it to enumerate one licence; do not use it to discover by topic or inspect a dataset's citation context—use search_datasets or get_provenance instead. "
    "It reads published manifest data, so an empty list means no published dataset has the resolved licence; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
TRUST_VERDICT_DESCRIPTION = (
    "Return published attestation facts, the unsigned methodology-versioned trust score, "
    "numeric components, and component_availability reasons, plus existing "
    "health/trend/drift/reconciliation evidence for one canonical dataset id, e.g. 'fuelprice'. "
    "This tool does not re-probe or verify the signature; call verify_attestation separately. Use it to assemble the published trust view; do not use it for receipt verification, live comparison, or signature verification—use verify_dataset, verify_evidence, or verify_attestation instead. "
    "It reads precomputed artifacts, so missing component availability explains omitted evidence rather than a live probe; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)
VERIFY_ATTESTATION_DESCRIPTION = (
    "Use to verify a signed published probe attestation after an evidence audit. Returns "
    "L1 signature, key, time, and chain-link checks; optional L2 replay of daily heads "
    "to a Git-tag anchor; and L3 scope, which requires verify_evidence for live transport. "
    "A valid signature proves attestation integrity and scope, not upstream semantic truth "
    "or currentness. For a deep audit use search_datasets → get_evidence → "
    "verify_evidence → verify_attestation. Use it for signed-attestation integrity; do not use it for published receipt verification, a live transport comparison, or an aggregate verdict—use verify_dataset, verify_evidence, or trust_verdict instead. "
    "L2 is not run unless replay_chain is set, and a failed level reports an unsatisfied check rather than upstream semantic truth; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry."
)

class SourceImplementation(MCPImplementation):
    """Factory type for protocol server information with source markers."""

    def __new__(cls, **values: Any) -> MCPImplementation:
        return MCPImplementation(
            source_commit_sha=SOURCE_COMMIT_SHA,
            source_commit_date=SOURCE_COMMIT_DATE,
            **values,
        )


# The MCP SDK constructs serverInfo internally, so extend the protocol model it uses.
mcp_types.Implementation = SourceImplementation


mcp = FastMCP(
    "DataPulse",
    version=SOURCE_VERSION_STRING,
    instructions=MCP_INSTRUCTIONS,
    middleware=[ToolErrorContractMiddleware(), ToolUsageLoggingMiddleware()],
    # The catalogue is identical for unauthenticated callers. FastMCP 4 applies
    # these documented cache hints to modern cacheable discovery/resource results.
    cache_ttl=300,
    cache_scope="public",
)


pro_mcp = FastMCP(
    "DataPulse Pro",
    version=SOURCE_VERSION_STRING,
    instructions=(MCP_INSTRUCTIONS + " Pro adds bulk_verify_datasets and export_evidence_report, which read published observations only, do not fetch upstream sources, and do not assert semantic truth."),
    middleware=[ToolErrorContractMiddleware(), ToolUsageLoggingMiddleware()],
)


def _pro_mode_enabled() -> bool:
    return os.getenv("DATAPULSE_PRO_MODE", "").strip().lower() in {"1", "true", "yes", "on"}


@mcp.custom_route("/version", methods=["GET"])
async def version_endpoint(request: Request) -> JSONResponse:
    """Report loaded source and executing-file identity without request-time I/O."""
    return JSONResponse({
        "schema": "datapulse/mcp-version/v1",
        "server": "DataPulse",
        "version": SOURCE_VERSION_STRING,
        "source": {
            "commit": SOURCE_COMMIT_SHA,
            "commit_date": SOURCE_COMMIT_DATE,
            "path": "mcp/server.py",
        },
        "artifact": {
            "file": ARTIFACT_FILE,
            "sha256": ARTIFACT_SHA256,
            "bytes": ARTIFACT_BYTES,
            "digest_taken_at": ARTIFACT_DIGEST_TAKEN_AT,
        },
        "process": {"loaded_at": PROCESS_LOADED_AT},
    })


READ_ONLY_TOOL_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)

TOOL_ICONS = [
    Icon(
        src="https://www.data-pulse.my/badges/status-fresh.svg",
        mimeType="image/svg+xml",
        sizes=["110x20"],
    )
]
TOOL_META = {
    "publisher": "DataPulse",
    "publisher_url": "https://www.data-pulse.my/",
    "version": SOURCE_VERSION_STRING,
    "repository_url": "https://github.com/r3dz4r/datapulse-my",
}


def _local_artifact_roots() -> tuple[Path, ...]:
    """Roots the server may read published artefacts from, most specific first.

    Set ``DATAPULSE_DISABLE_LOCAL_ARTIFACTS=1`` to force the network path (used
    by the measurement harness and the redirect test). ``DATAPULSE_ARTIFACT_ROOT``
    overrides the roots entirely for a colocated deployment.
    """
    if os.getenv("DATAPULSE_DISABLE_LOCAL_ARTIFACTS", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        return ()
    candidates: list[Path] = []
    configured = os.getenv("DATAPULSE_ARTIFACT_ROOT")
    if configured:
        candidates.append(Path(configured))
    # The deployed unit puts the published checkout on PYTHONPATH (it is also
    # where scripts/ is imported from), so that root holds the freshest
    # artefacts. The systemd WorkingDirectory and the module-relative root cover
    # a colocated deployment and a checkout/test layout.
    for entry in os.getenv("PYTHONPATH", "").split(os.pathsep):
        if entry:
            candidates.append(Path(entry))
    candidates.append(Path.cwd())
    candidates.append(Path(__file__).resolve().parents[1])
    roots: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if str(resolved) not in seen:
            seen.add(str(resolved))
            roots.append(resolved)
    return tuple(roots)


def _local_artifact_path(path: str) -> Path | None:
    """Resolve a published artefact inside a configured root, or ``None``.

    Callers pass fixed published paths or manifest-validated dataset ids, but
    containment is enforced anyway so a caller-controlled segment can never
    escape the artefact root.
    """
    relative = path.lstrip("/")
    parts = Path(relative).parts
    if not relative or any(part in {"", ".", ".."} for part in parts):
        return None
    for root in _local_artifact_roots():
        candidate = (root / relative).resolve()
        if candidate.is_relative_to(root) and candidate.is_file():
            return candidate
    return None


def _load_local_json(path: str) -> dict[str, Any] | None:
    local = _local_artifact_path(path)
    if local is None:
        return None
    try:
        return _artifact_object(read_bounded(local))
    except OSError:
        # A colocated artefact we cannot read (for example an ACL-denied
        # health snapshot) must fall back to the bounded upstream fetch rather
        # than fail the tool outright.
        logger.warning("mcp-artifact: local %s is unreadable; using upstream", path)
        return None


def _load_local_bytes(path: str) -> bytes | None:
    local = _local_artifact_path(path)
    if local is None:
        return None
    try:
        return read_bounded(local)
    except OSError:
        logger.warning("mcp-artifact: local %s is unreadable; using upstream", path)
        return None


def _artifact_object(raw: bytes) -> dict[str, Any]:
    value = strict_json(raw)
    if not isinstance(value, dict):
        raise ValueError("published JSON artifact must be an object")
    return value


async def _fetch_remote_json(path: str) -> dict[str, Any]:
    """Fetch one JSON document from the published DataPulse site."""
    return _artifact_object(await _fetch_remote_bytes(path))


async def _fetch_remote_bytes(path: str) -> bytes:
    """Bound the decoded bytes even when the upstream streams compressed data."""
    async with httpx.AsyncClient(timeout=_upstream_timeout()) as client:
        async with client.stream("GET", f"{DATA_BASE}/{path.lstrip('/')}", follow_redirects=True) as response:
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.aiter_bytes():
                if len(body) + len(chunk) > MAX_JSON_BYTES:
                    raise ValueError("published artifact exceeds byte limit")
                body.extend(chunk)
            return bytes(body)


async def _fetch_json(path: str) -> dict[str, Any]:
    """Resolve one published document, preferring the colocated artefact.

    Reading the published artefacts from disk removes the network from every
    read-only tool's response path; only a genuinely live check (or a
    deployment without the artefacts) pays the bounded upstream budget.
    """
    local = _load_local_json(path)
    if local is not None:
        return local
    return await _fetch_remote_json(path)


async def _fetch_bytes(path: str) -> bytes:
    """Resolve one published immutable artifact, preferring the local copy."""
    local = _load_local_bytes(path)
    if local is not None:
        return local
    return await _fetch_remote_bytes(path)


async def _load_manifest() -> dict[str, Any]:
    manifest = await _fetch_json("datapulse.json")
    _dataset_index(manifest, "id")
    return manifest


async def _load_health() -> dict[str, Any]:
    health = await _fetch_json("health/latest.json")
    _health_by_id(health)
    return health


async def _load_trends() -> dict[str, Any]:
    try:
        trends = await _fetch_json("health/trends.json")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise RuntimeError(
                "Published trend artifact is unavailable; retry after the Pages deployment completes"
            ) from exc
        raise
    if trends.get("schema") != "datapulse/v1/dataset-trends" or not isinstance(
        trends.get("datasets"), list
    ):
        raise ValueError("health/trends.json has an unsupported schema")
    return trends


async def _load_drift() -> dict[str, Any]:
    try:
        drift = await _fetch_json("health/drift.json")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise RuntimeError(
                "Published drift artifact is unavailable; retry after the Pages deployment completes"
            ) from exc
        raise
    if drift.get("schema") != "datapulse/v1/dataset-drift" or not isinstance(drift.get("datasets"), list):
        raise ValueError("health/drift.json has an unsupported schema")
    return drift


async def _load_reconciliation() -> dict[str, Any]:
    try:
        reconciliation = await _fetch_json("health/reconciliation.json")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise RuntimeError(
                "Published reconciliation artifact is unavailable; retry after the Pages deployment completes"
            ) from exc
        raise
    if reconciliation.get("schema") != "datapulse/v1/dataset-reconciliation" or not isinstance(
        reconciliation.get("groups"), list
    ):
        raise ValueError("health/reconciliation.json has an unsupported schema")
    return reconciliation


async def _load_attestation_index() -> dict[str, Any]:
    index = await _fetch_json("attestations/latest/index.json")
    if index.get("schema") != "datapulse/v1/attestation-index" or not isinstance(index.get("attestations"), dict):
        raise ValueError("attestation index has an unsupported schema")
    return index


async def _load_attestations() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    try:
        index, head, scores = await gather(
            _load_attestation_index(),
            _fetch_json("attestations/latest/chain_head.json"),
            _fetch_json("attestations/latest/scores.json"),
        )
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise RuntimeError("Published attestation artifacts are unavailable; retry after Pages deployment completes") from exc
        raise
    if head.get("schema") != "datapulse/v1/daily-chain-head-envelope":
        raise ValueError("chain head has an unsupported schema")
    if scores.get("schema") != "datapulse/v1/trust-scores" or not isinstance(scores.get("datasets"), list):
        raise ValueError("trust scores have an unsupported schema")
    return index, head, scores


async def _load_catalogue() -> tuple[dict[str, Any], dict[str, Any]]:
    manifest, health = await gather(_load_manifest(), _load_health())
    return manifest, health


def _dataset_index(document: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
    rows = document.get("datasets")
    if not isinstance(rows, list):
        raise ValueError("expected a datasets array")
    index: dict[str, dict[str, Any]] = {}
    for row in rows:
        identifier = row.get(key) if isinstance(row, dict) else None
        if not isinstance(identifier, str) or not identifier or identifier in index:
            raise ValueError(f"invalid or duplicate dataset {key}")
        index[identifier] = row
    return index


def _health_by_id(health: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return _dataset_index(health, "dataset_id")


class _LiveVerificationBlocked(ValueError):
    """Raised when a source URL is outside the safe live-verification policy."""


def _project_evidence(
    health_record: dict[str, Any], fields: tuple[str, ...]
) -> dict[str, Any]:
    """Project published evidence fields without deriving new claims."""
    return {field: health_record.get(field) for field in fields}


def _is_browser_dependent(
    entry: dict[str, Any], health_record: dict[str, Any]
) -> bool:
    return (
        health_record.get("access_dependency") == "browser"
        or str(health_record.get("access_method", "")).strip().casefold() == "camofox"
        or "camofox-rendered" in str(entry.get("source", "")).casefold()
    )


def _evidence_refusal(
    dataset_id: str, entry: dict[str, Any], health: dict[str, Any], health_row: dict[str, Any]
) -> dict[str, Any] | None:
    checked_at = health.get("checked_at")
    try:
        if not isinstance(checked_at, str):
            raise ValueError("missing timestamp")
        parse_instant(checked_at)
    except ValueError:
        code = "snapshot_stale"
        message = "The published health snapshot has no usable checked_at."
    else:
        if _is_browser_dependent(entry, health_row):
            code = "browser_dependent"
            message = "This dataset is browser-dependent."
        elif health_row.get("status") == "unknown-freshness":
            code = "unknown_freshness"
            message = "This dataset has unknown freshness."
        else:
            return None
    reasons = [
        value for value in (health_row.get("status"), health_row.get("status_reason"))
        if isinstance(value, str) and value
    ]
    if not reasons:
        reasons = [code]
    return {
        "outcome": "refusal", "code": code, "dataset_id": dataset_id,
        "reason_codes": reasons,
        "snapshot_checked_at": checked_at if isinstance(checked_at, str) else None,
        "message": message,
    }


def _validated_live_url(value: str) -> str:
    """Allow only reviewed HTTPS source origins and reject embedded credentials."""
    parsed = urlsplit(value)
    host = (parsed.hostname or "").casefold()
    if parsed.scheme.casefold() != "https":
        raise _LiveVerificationBlocked("live verification requires an HTTPS source URL")
    if parsed.username is not None or parsed.password is not None:
        raise _LiveVerificationBlocked("source URL credentials are not allowed")
    try:
        port = parsed.port
    except ValueError as exc:
        raise _LiveVerificationBlocked("source URL has an invalid port") from exc
    if port not in (None, 443):
        raise _LiveVerificationBlocked("source URL must use the default HTTPS port")
    if host not in ALLOWED_SOURCE_HOSTS:
        raise _LiveVerificationBlocked(
            f"source host is not approved for live verification: {host or 'missing'}"
        )
    return value


def _normalise_http_date(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


async def _fetch_live_receipts(source_url: str) -> dict[str, Any]:
    """Stream a safe GET and return headers without downloading the response body."""
    current_url = _validated_live_url(source_url)
    async with httpx.AsyncClient(
        timeout=_upstream_timeout(),
        headers={
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "User-Agent": "DataPulseMY/1.0 (+https://www.data-pulse.my/about)",
        },
    ) as client:
        for redirect_count in range(VERIFY_MAX_REDIRECTS + 1):
            request = client.build_request("GET", current_url)
            response = await client.send(request, stream=True)
            try:
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location:
                        break
                    if redirect_count >= VERIFY_MAX_REDIRECTS:
                        raise _LiveVerificationBlocked(
                            f"source exceeded {VERIFY_MAX_REDIRECTS} redirects"
                        )
                    current_url = _validated_live_url(urljoin(current_url, location))
                    continue
                content_length_value = response.headers.get("content-length")
                try:
                    content_length = int(content_length_value) if content_length_value is not None else None
                except ValueError:
                    content_length = None
                last_modified_raw = response.headers.get("last-modified")
                return {
                    "request_url": source_url,
                    "final_url": str(response.url),
                    "http_status": response.status_code,
                    "last_modified": _normalise_http_date(last_modified_raw),
                    "content_length": content_length,
                }
            finally:
                await response.aclose()
    raise _LiveVerificationBlocked("redirect response did not include a destination")


def _verification_result_base(
    dataset_id: str, source_url: str | None, health_record: dict[str, Any]
) -> dict[str, Any]:
    return {
        "dataset_id": dataset_id,
        "verified_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "verification_scope": "transport_receipts",
        "ephemeral": True, "cached": False, "cache_age_seconds": 0.0,
        "source_url": source_url,
        "recorded_last_checked": health_record.get("last_checked"),
        "recorded_status": health_record.get("status"),
        "recorded_staleness_days": health_record.get("staleness_days"),
        "recorded_request_url": health_record.get("request_url"),
        "live_request_url": None, "live_final_url": None, "request_url_match": None,
        "recorded_http_status": health_record.get("http_status"), "live_http_status": None,
        "http_status_match": None, "recorded_last_modified": health_record.get("last_modified"),
        "live_last_modified": None, "last_modified_match": None,
        "recorded_content_length": health_record.get("content_length"),
        "live_content_length": None, "content_length_match": None,
        "recorded_content_date": health_record.get("content_freshness_date"),
        "live_content_date": None, "content_date_match": None,
        "recorded_record_count": health_record.get("record_count"),
        "live_record_count": None, "record_count_match": None,
        "recorded_first_row_hash": health_record.get("first_row_hash"),
        "live_first_row_hash": None, "first_row_hash_match": None,
        "unverified_fields": ["content_freshness_date", "record_count", "first_row_hash"],
        "verdict": "not_verifiable", "details": [],
    }


def _cached_verification_result(
    key: tuple[str, str, str | None], now: float
) -> dict[str, Any] | None:
    cached = _VERIFY_CACHE.get(key)
    if cached is None:
        return None
    cached_at, payload = cached
    age = now - cached_at
    if age >= VERIFY_CACHE_SECONDS:
        _VERIFY_CACHE.pop(key, None)
        return None
    result = deepcopy(payload)
    result["cached"] = True
    result["cache_age_seconds"] = round(max(age, 0.0), 3)
    return result


def _canonical_licence(licence: str) -> str:
    value = licence.strip()
    return LICENCE_ALIASES.get(value.casefold(), value)


def _search_score(entry: dict[str, Any], query: str) -> int:
    """Score query terms in names, aliases and descriptions, with title bonuses."""
    title = entry.get("name", "").casefold()
    description = entry.get("description", "").casefold()
    normalised_query = " ".join(query.casefold().split())
    terms = re.findall(r"[a-z0-9]+", normalised_query)
    aliases = [alias["term"].casefold() for alias in entry.get("aliases", [])]
    score = sum(5 * title.count(term) + 4 * sum(alias.count(term) for alias in aliases)
                + description.count(term) for term in terms)
    if normalised_query == " ".join(title.split()):
        score += 100
    elif normalised_query and normalised_query in title:
        score += 15
    return score


@mcp.tool(
    title="Find Malaysian Public Data",
    description=SEARCH_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def search_datasets(
    query: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Topic or task phrasing used to rank discovery candidates, e.g. "
                "'Malaysian public data inflation'; use a returned id with get_dataset."
            ),
            examples=["Malaysian public data inflation"],
        ),
    ],
    licence: Annotated[
        str | None,
        Field(
            description=(
                "Optional exact licence name or supported alias applied before ranking, e.g. "
                "'CC BY 4.0'; omit it to search every licence."
            ),
            examples=["CC BY 4.0", "Open Government Licence (Malaysia)"],
        ),
    ] = None,
    source: Annotated[
        str | None,
        Field(
            description=(
                "Optional publisher/source substring filter applied before ranking, e.g. 'OpenDOSM'; omit it to search every source."
            ),
            examples=["OpenDOSM", "data.gov.my", "MET Malaysia"],
        ),
    ] = None,
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=50,
            description="Maximum highest-ranked discovery matches to return, e.g. 10; omitted defaults to 10 and does not change ranking.",
        ),
    ] = 10,
) -> dict[str, Any]:
    """Rank manifest matches and report their matching terms and catalogue coverage."""
    manifest, health = await _load_catalogue()
    health_records = _health_by_id(health)
    requested_licence = _canonical_licence(licence) if licence else None
    requested_source = source.casefold().strip() if source else None
    matches: list[dict[str, Any]] = []
    datasets = manifest.get("datasets", [])
    namespaces: dict[str, int] = {}
    for entry in datasets:
        namespace = entry["namespace"]
        namespaces[namespace] = namespaces.get(namespace, 0) + 1
    terms = sorted(set(re.findall(r"[a-z0-9]+", " ".join(query.casefold().split()))))

    for entry in datasets:
        if requested_licence and entry.get("licence", "").casefold() != requested_licence.casefold():
            continue
        if requested_source and requested_source not in entry.get("source", "").casefold():
            continue
        score = _search_score(entry, query)
        if score == 0:
            continue
        health_record = health_records.get(entry["id"], {})
        fields = (("name", [entry.get("name", "")]),
                  ("alias", [alias["term"] for alias in entry.get("aliases", [])]),
                  ("description", [entry.get("description", "")]))
        matched_on = [{"field": field, "term": term}
                      for field, values in fields for term in terms
                      if any(term in value.casefold() for value in values)]
        matches.append(
            {
                "id": entry["id"],
                "title": entry["name"],
                "source": entry["source"],
                "licence": entry["licence"],
                "status": health_record.get("status", "unknown"),
                "score": score,
                "matched_on": matched_on,
            }
        )

    matches.sort(
        key=lambda item: (
            -item["score"],
            0 if item["id"].startswith("gtfs_static_") else 1,
            item["title"],
            item["id"],
        )
    )
    results = matches[:limit]
    return {"results": results, "returned": len(results), "matched": len(matches),
            "snapshot_checked_at": health.get("checked_at"),
            "coverage": {"datasets_total": len(datasets), "namespaces": namespaces}}


@mcp.tool(
    title="Inspect Dataset Health and Details",
    description=GET_DATASET_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def get_dataset(
    dataset_id: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Stable dataset slug returned by search_datasets, e.g. 'dosm_cpi_state'; this tool requires the slug, not a display name."
            ),
            examples=["dosm_cpi_state"],
        ),
    ],
) -> dict[str, Any]:
    """Merge one exact manifest entry with its current health record."""
    manifest, health = await _load_catalogue()
    entry = next(
        (item for item in manifest.get("datasets", []) if item.get("id") == dataset_id),
        None,
    )
    if entry is None:
        raise ValueError(f"Unknown dataset id: {dataset_id}")

    index = await _load_attestation_index()
    health_record = _health_by_id(health).get(
        dataset_id,
        {
            "dataset_id": dataset_id,
            "status": "unknown",
            "message": "Missing from latest health snapshot",
            "staleness_days": None,
            "access_dependency": "direct",
            "expected_record_count": entry.get("expected_record_count"),
            "content_freshness_date": None,
            "freshness_signal_source": "none",
        },
    )
    content_freshness_date = health_record.get("content_freshness_date")
    freshness_signal_source = health_record.get("freshness_signal_source")
    source_aliases = {
        "last_modified": "last_modified_header",
        "content_parse": "content_date_parse",
    }
    freshness_signal_source = source_aliases.get(
        freshness_signal_source, freshness_signal_source
    )
    if freshness_signal_source not in {
        "last_modified_header",
        "content_date_parse",
        "none",
    }:
        if health_record.get("last_modified"):
            freshness_signal_source = "last_modified_header"
        elif content_freshness_date:
            freshness_signal_source = "content_date_parse"
        else:
            freshness_signal_source = "none"
    return {
        **entry,
        "status": "unknown",
        "staleness_days": None,
        "access_dependency": (
            "browser" if health_record.get("access_method") == "Camofox" else "direct"
        ),
        "expected_record_count": entry.get("expected_record_count"),
        **health_record,
        "attestation_ref": index["attestations"].get(dataset_id),
        "content_freshness_date": content_freshness_date,
        "freshness_signal_source": freshness_signal_source,
        "last_verified": health.get("checked_at"),
        "schema_version": health.get("schema"),
    }


@mcp.tool(
    title="Read Dataset Evidence Passport",
    description=GET_DATA_PASSPORT_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def get_data_passport(
    dataset_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Stable dataset slug returned by search_datasets, e.g. 'fuelprice'; this tool requires the slug, not a display name.",
            examples=["fuelprice"],
        ),
    ],
) -> dict[str, Any]:
    """Read one bounded published Passport artifact without network access to an upstream."""
    manifest = await _load_manifest()
    entry = next((item for item in manifest.get("datasets", []) if isinstance(item, dict) and item.get("id") == dataset_id), None)
    if entry is None:
        return {"dataset_id": dataset_id, "evidence_available": False, "error": "unknown_dataset_id"}
    health = await _load_health()
    health_record = _health_by_id(health).get(dataset_id)
    if health_record is None:
        return {"dataset_id": dataset_id, "evidence_available": False, "error": "current_health_evidence_unavailable"}
    passport = await _fetch_json(f"data/passports/{dataset_id}.json")
    if passport.get("schema") != "datapulse/v1/dataset-passport":
        return {"dataset_id": dataset_id, "evidence_available": False, "error": "passport_unavailable_or_unsupported"}
    if len(json.dumps(passport, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > 262_144:
        return {"dataset_id": dataset_id, "evidence_available": False, "error": "passport_exceeds_response_bound"}
    expected_record_count = health_record.get("expected_record_count", entry.get("expected_record_count"))
    passport["identity"]["observed_verified_at"] = health_record.get("last_checked")
    passport["health_evidence"] = {
        "status": health_record.get("status"), "last_checked": health_record.get("last_checked"),
        "freshness_signal": health_record.get("freshness_signal"), "freshness_signal_source": health_record.get("freshness_signal_source"),
        "record_count": health_record.get("record_count"), "expected_record_count": expected_record_count,
        "record_count_within_tolerance": health_record.get("record_count_within_tolerance") if type(expected_record_count) is int else None,
        "record_count_estimated": health_record.get("record_count_estimated"), "incomplete": health_record.get("incomplete"),
        "http_status": health_record.get("http_status"), "access_method": health_record.get("access_method"), "access_dependency": health_record.get("access_dependency"),
        "schema_shape": {"column_count": health_record.get("column_count"), "first_row_hash": health_record.get("first_row_hash"), "content_shape_changed": health_record.get("content_shape_changed")},
        "anomaly_reliability": {"anomaly_detected": health_record.get("anomaly_detected"), "anomaly_detection": health_record.get("anomaly_detection")},
    }
    return {"dataset_id": dataset_id, "evidence_available": True, "passport": passport}


def _snapshot_age_seconds(checked_at: str | None) -> int | None:
    if not checked_at:
        return None
    try:
        age = datetime.now(timezone.utc) - parse_instant(checked_at)
    except ValueError:
        return None
    return int(age.total_seconds()) if age.days >= 0 else None


async def find_stale(
    max_age_hours: Annotated[
        int,
        Field(
            ge=0,
            description=(
                "Maximum published-snapshot age before otherwise healthy rows are included, e.g. 72; omit it to use 24 hours."
            ),
            examples=[24, 72],
        ),
    ] = 24,
    limit: Annotated[int, Field(ge=1, description="Maximum rows per page; defaults to 50 and is capped at 200, e.g. 25.")] = 50,
    offset: Annotated[int, Field(ge=0, description="Number of matched rows to skip; defaults to 0, e.g. 50 to start the second page.")] = 0,
    cursor: Annotated[str | None, Field(description="Next cursor from the same filter and snapshot; omit offset when using it, e.g. the next_cursor from the previous page.")] = None,
) -> dict[str, Any]:
    """Return datasets with explicit freshness or schema-validity risks."""
    manifest, health = await _load_catalogue()
    health_records = _health_by_id(health)
    datasets = manifest.get("datasets", [])
    checked_at = health.get("checked_at")
    fingerprint = hashlib.sha256(json.dumps(
        [max_age_hours, checked_at, len(datasets)], separators=(",", ":")
    ).encode()).hexdigest()
    if cursor is not None:
        if offset or len(cursor) > 1024:
            raise ValueError("Invalid cursor or offset")
        try:
            payload = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
            if (not isinstance(payload, dict) or payload.get("fingerprint") != fingerprint
                    or type(payload.get("offset")) is not int or payload["offset"] < 0):
                raise ValueError("Invalid cursor")
            offset = payload["offset"]
        except (ValueError, TypeError, UnicodeDecodeError) as exc:
            raise ValueError("Invalid cursor") from exc
    limit = min(limit, 200)
    age_seconds = _snapshot_age_seconds(health.get("checked_at"))
    snapshot_is_old = age_seconds is None or age_seconds > max_age_hours * 3600
    stale: list[dict[str, Any]] = []

    status_counts: dict[str, int] = {}
    for entry in datasets:
        record = health_records.get(entry["id"])
        status = (record.get("status") or "unknown") if record is not None else "unknown"
        status_counts[status] = status_counts.get(status, 0) + 1
        if record is None:
            stale.append(
                {
                    "id": entry["id"],
                    "status": "unknown",
                    "message": "Missing from latest health snapshot",
                    "age_seconds": age_seconds,
                    "staleness_days": None,
                    "access_dependency": "direct",
                    "expected_record_count": entry.get("expected_record_count"),
                }
            )
        elif record.get("status") != "reference" and (
            record.get("status") in {"aging", "stale", "degraded"} or snapshot_is_old
        ):
            message = record.get("message", "No health message")
            if snapshot_is_old and record.get("status") not in {"aging", "stale", "degraded"}:
                message = "Latest health snapshot is older than the requested maximum age"
            stale.append(
                {
                    "id": entry["id"],
                    "status": record.get("status", "unknown"),
                    "message": message,
                    "age_seconds": age_seconds,
                    "staleness_days": record.get("staleness_days"),
                    "access_dependency": record.get("access_dependency", "direct"),
                    "expected_record_count": record.get(
                        "expected_record_count", entry.get("expected_record_count")
                    ),
                }
            )
    results = stale[offset:offset + limit]
    not_returned = status_counts.copy()
    for row in results:
        status = row.get("status") or "unknown"
        not_returned[status] -= 1
    not_returned = {status: count for status, count in not_returned.items() if count}
    has_more = offset + len(results) < len(stale)
    next_cursor = None
    if has_more:
        next_cursor = base64.urlsafe_b64encode(json.dumps(
            {"fingerprint": fingerprint, "offset": offset + len(results)}, separators=(",", ":")
        ).encode()).decode()
    return {
        "results": results, "total": len(stale), "returned": len(results),
        "offset": offset, "limit": limit, "has_more": has_more, "next_cursor": next_cursor,
        "snapshot_checked_at": checked_at, "dataset_total": len(datasets),
        "status_counts": status_counts, "not_returned": not_returned,
    }


_find_stale_tool = FunctionTool.from_function(
    find_stale,
    title="Identify Freshness and Schema Risks",
    description=FIND_STALE_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_find_stale_tool.parameters.setdefault("required", [])
mcp.add_tool(_find_stale_tool)


def _anomaly_results(
    manifest: dict[str, Any],
    health: dict[str, Any],
    trends: dict[str, Any],
    *,
    mode: str | None = None,
    min_reliability: str | None = None,
) -> list[dict[str, Any]]:
    """Join pipeline-computed anomaly and reliability evidence and rank it."""
    health_records = _health_by_id(health)
    reliability_records = {
        row["dataset_id"]: row
        for row in trends.get("datasets", [])
        if isinstance(row, dict) and isinstance(row.get("dataset_id"), str)
    }
    anomalies: list[dict[str, Any]] = []

    for entry in manifest.get("datasets", []):
        record = health_records.get(entry["id"], {})
        if record.get("anomaly_detected") is not True:
            continue
        evidence = record.get("anomaly_detection") or {}
        if mode is not None and evidence.get("mode") != mode:
            continue
        reliability = reliability_records.get(entry["id"], {})
        grade = reliability.get("reliability_grade")
        if min_reliability is not None and (
            grade not in RELIABILITY_GRADE_RANK
            or RELIABILITY_GRADE_RANK[grade]
            > RELIABILITY_GRADE_RANK[min_reliability]
        ):
            continue
        latest_days = evidence.get("latest_days")
        threshold_days = evidence.get("threshold_days")
        severity_ratio = (
            latest_days / threshold_days
            if isinstance(latest_days, (int, float))
            and isinstance(threshold_days, (int, float))
            and threshold_days > 0
            else 0.0
        )
        anomalies.append(
            {
                "id": entry["id"],
                "title": entry["name"],
                "status": record.get("status", "unknown"),
                "staleness_days": record.get("staleness_days"),
                "mode": evidence.get("mode"),
                "latest_days": latest_days,
                "threshold_days": threshold_days,
                "severity_ratio": severity_ratio,
                "anomaly_detection": evidence,
                "publish_on_time_pct": reliability.get("publish_on_time_pct"),
                "reliability_grade": grade,
                "reliability_sample_days": reliability.get("reliability_sample_days"),
            }
        )

    anomalies.sort(
        key=lambda item: (
            -item["severity_ratio"],
            -(
                item["staleness_days"]
                if item["staleness_days"] is not None
                else -1
            ),
            item["id"],
        )
    )
    return anomalies


async def find_anomalies(
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=200,
            description=(
                "Maximum highest-ranked anomalies to return, e.g. 50; omit it to use 50 without changing the ranking."
            ),
            examples=[10, 50],
        ),
    ] = 50,
    mode: Annotated[
        str | None,
        Field(
            description=(
                "Optional exact published detection mode filter, e.g. 'rolling_14d' or "
                "'cadence_fallback'; omit it to include every mode."
            ),
            examples=["rolling_14d", "cadence_fallback"],
        ),
    ] = None,
    min_reliability: Annotated[
        str | None,
        Field(
            description=(
                "Optional inclusive published reliability floor, e.g. 'C' keeps A, B, "
                "and C; omit it to retain rows regardless of grade."
            ),
            examples=["A", "C"],
        ),
    ] = None,
) -> list[dict[str, Any]]:
    """Expose anomaly decisions already computed by the health pipeline."""
    valid_modes = {"rolling_14d", "cadence_fallback", "not_evaluated"}
    if mode is not None and mode not in valid_modes:
        raise ValueError(
            "Unknown anomaly mode: "
            f"{mode}. Expected one of: {', '.join(sorted(valid_modes))}"
        )
    if min_reliability is not None:
        min_reliability = min_reliability.strip().upper()
        if min_reliability not in RELIABILITY_GRADE_RANK:
            raise ValueError(
                "Unknown minimum reliability grade: "
                f"{min_reliability}. Expected one of: {', '.join(RELIABILITY_GRADES)}"
            )

    catalogue, trends = await gather(_load_catalogue(), _load_trends())
    manifest, health = catalogue
    return _anomaly_results(
        manifest,
        health,
        trends,
        mode=mode,
        min_reliability=min_reliability,
    )[:limit]


_find_anomalies_tool = FunctionTool.from_function(
    find_anomalies,
    title="Identify Dataset Update Anomalies",
    description=FIND_ANOMALIES_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_find_anomalies_tool.parameters.setdefault("required", [])
mcp.add_tool(_find_anomalies_tool)


def _trend_results(
    manifest: dict[str, Any],
    trends: dict[str, Any],
    *,
    trend: str,
    min_anomaly_rate: float | None = None,
) -> list[dict[str, Any]]:
    manifest_by_id = {entry["id"]: entry for entry in manifest.get("datasets", [])}
    results: list[dict[str, Any]] = []
    for row in trends.get("datasets", []):
        entry = manifest_by_id.get(row.get("dataset_id"))
        if entry is None or row.get("trend") != trend:
            continue
        anomaly_rate = row.get("anomaly_rate_pct")
        if min_anomaly_rate is not None and (
            not isinstance(anomaly_rate, (int, float))
            or isinstance(anomaly_rate, bool)
            or anomaly_rate < min_anomaly_rate
        ):
            continue
        results.append(
            {
                "id": entry["id"],
                "title": entry["name"],
                "trend": row["trend"],
                "latest_status": row.get("latest_status"),
                "cadence_days": row.get("cadence_days"),
                "latest_staleness_days": row.get("latest_staleness_days"),
                "slope_days_per_week": row.get("slope_days_per_week"),
                "trend_sample_days": row.get("trend_sample_days"),
                "history_span_days": row.get("history_span_days"),
                "publish_on_time_pct": row.get("publish_on_time_pct"),
                "reliability_grade": row.get("reliability_grade"),
                "reliability_sample_days": row.get("reliability_sample_days"),
                "anomaly_rate_pct": anomaly_rate,
                "anomaly_sample_days": row.get("anomaly_sample_days"),
                "reason": row.get("reason"),
            }
        )
    if trend == "deteriorating":
        results.sort(
            key=lambda item: (
                -item["slope_days_per_week"]
                if isinstance(item["slope_days_per_week"], (int, float))
                else float("inf"),
                -(item["anomaly_rate_pct"] if isinstance(item["anomaly_rate_pct"], (int, float)) else -1),
                item["publish_on_time_pct"] if isinstance(item["publish_on_time_pct"], (int, float)) else 101,
                item["id"],
            )
        )
    else:
        results.sort(
            key=lambda item: (
                item["slope_days_per_week"] if isinstance(item["slope_days_per_week"], (int, float)) else float("inf"),
                item["id"],
            )
        )
    return results


async def find_deteriorating(
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=200,
            description="Maximum highest-ranked deteriorating datasets to return, e.g. 50; omit it to use 50 without changing ranking.",
            examples=[10, 50],
        ),
    ] = 50,
    min_anomaly_rate: Annotated[
        float | None,
        Field(
            ge=0,
            le=100,
            description="Optional inclusive anomaly-rate filter on published history, e.g. 25.0; omit it to retain every deteriorating row.",
            examples=[25.0, 50.0],
        ),
    ] = None,
) -> list[dict[str, Any]]:
    """Expose pipeline-computed deteriorating trend decisions."""
    manifest, trends = await gather(_load_manifest(), _load_trends())
    return _trend_results(
        manifest, trends, trend="deteriorating", min_anomaly_rate=min_anomaly_rate
    )[:limit]


_find_deteriorating_tool = FunctionTool.from_function(
    find_deteriorating,
    title="Identify Deteriorating Dataset Trends",
    description=FIND_DETERIORATING_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_find_deteriorating_tool.parameters.setdefault("required", [])
mcp.add_tool(_find_deteriorating_tool)


async def find_recovering(
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=200,
            description="Maximum fastest-recovering datasets to return, e.g. 50; omit it to use 50 without changing ranking.",
            examples=[10, 50],
        ),
    ] = 50,
) -> list[dict[str, Any]]:
    """Expose pipeline-computed recovering trend decisions."""
    manifest, trends = await gather(_load_manifest(), _load_trends())
    return _trend_results(manifest, trends, trend="recovering")[:limit]


_find_recovering_tool = FunctionTool.from_function(
    find_recovering,
    title="Identify Recovering Dataset Trends",
    description=FIND_RECOVERING_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_find_recovering_tool.parameters.setdefault("required", [])
mcp.add_tool(_find_recovering_tool)


def _unreliable_results(
    manifest: dict[str, Any],
    trends: dict[str, Any],
    *,
    at_or_below_grade: str,
) -> list[dict[str, Any]]:
    """Join evaluated reliability evidence to manifest titles and rank it."""
    manifest_by_id = {entry["id"]: entry for entry in manifest.get("datasets", [])}
    threshold_rank = RELIABILITY_GRADE_RANK[at_or_below_grade]
    results: list[dict[str, Any]] = []
    for row in trends.get("datasets", []):
        entry = manifest_by_id.get(row.get("dataset_id"))
        grade = row.get("reliability_grade")
        if (
            entry is None
            or grade not in RELIABILITY_GRADE_RANK
            or RELIABILITY_GRADE_RANK[grade] < threshold_rank
        ):
            continue
        results.append(
            {
                "id": entry["id"],
                "title": entry["name"],
                "reliability_grade": grade,
                "publish_on_time_pct": row.get("publish_on_time_pct"),
                "reliability_sample_days": row.get("reliability_sample_days"),
                "latest_status": row.get("latest_status"),
                "trend": row.get("trend"),
                "reason": row.get("reason"),
            }
        )
    results.sort(
        key=lambda item: (
            -RELIABILITY_GRADE_RANK[item["reliability_grade"]],
            item["publish_on_time_pct"]
            if isinstance(item["publish_on_time_pct"], (int, float))
            else 101,
            item["id"],
        )
    )
    return results


async def find_unreliable(
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=200,
            description=(
                "Maximum worst-ranked unreliable datasets to return, e.g. 50; omit it to use 50 without changing ranking."
            ),
            examples=[10, 50],
        ),
    ] = 50,
    at_or_below_grade: Annotated[
        str,
        Field(
            description=(
                "Inclusive published reliability threshold; e.g. 'C' returns grades C, D, "
                "and F; omit it to use C."
            ),
            examples=["C", "F"],
        ),
    ] = "C",
) -> list[dict[str, Any]]:
    """Expose pipeline-computed publish-reliability decisions."""
    at_or_below_grade = at_or_below_grade.strip().upper()
    valid_thresholds = {"B", "C", "D", "F"}
    if at_or_below_grade not in valid_thresholds:
        raise ValueError(
            "Unknown unreliable grade threshold: "
            f"{at_or_below_grade}. Expected one of: B, C, D, F"
        )
    manifest, trends = await gather(_load_manifest(), _load_trends())
    return _unreliable_results(
        manifest,
        trends,
        at_or_below_grade=at_or_below_grade,
    )[:limit]


_find_unreliable_tool = FunctionTool.from_function(
    find_unreliable,
    title="Identify Unreliable Dataset Publishing",
    description=FIND_UNRELIABLE_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_find_unreliable_tool.parameters.setdefault("required", [])
mcp.add_tool(_find_unreliable_tool)


def _drift_results(manifest: dict[str, Any], drift: dict[str, Any], *, min_change_count: int) -> list[dict[str, Any]]:
    manifest_by_id = {entry["id"]: entry for entry in manifest.get("datasets", [])}
    results: list[dict[str, Any]] = []
    for row in drift.get("datasets", []):
        entry = manifest_by_id.get(row.get("dataset_id"))
        if entry is None or row.get("verdict") not in {"drift_detected", "record_count_drift"}:
            continue
        shape_changes = row.get("shape_change_count") if isinstance(row.get("shape_change_count"), int) else 0
        column_changes = row.get("column_change_count") if isinstance(row.get("column_change_count"), int) else 0
        if max(shape_changes, column_changes) < min_change_count:
            continue
        results.append({
            "id": entry["id"], "title": entry["name"], "verdict": row["verdict"],
            "shape_changed_recently": row.get("shape_changed_recently"), "shape_change_count": shape_changes,
            "last_shape_change_at": row.get("last_shape_change_at"), "column_count_changed": row.get("column_count_changed"),
            "column_change_count": column_changes, "record_trend": row.get("record_trend"), "record_change_pct": row.get("record_change_pct"),
            "record_count": row.get("record_count"), "column_count": row.get("column_count"), "expected_record_count": row.get("expected_record_count"),
            "record_count_within_tolerance": row.get("record_count_within_tolerance"), "reason": row.get("reason"),
        })
    results.sort(key=lambda item: (0 if item["verdict"] == "drift_detected" else 1, -max(item["shape_change_count"], item["column_change_count"]), item["id"]))
    return results


async def find_schema_drift(
    limit: Annotated[int, Field(ge=1, le=200, description="Maximum structural-first ranked drift results to return, e.g. 50; omit it to use 50 without changing ranking.", examples=[10, 50])] = 50,
    min_change_count: Annotated[int, Field(ge=0, le=100, description="Inclusive filter on the larger published shape or column transition count, e.g. 1; omit it to include every drift row.", examples=[0, 1])] = 0,
) -> list[dict[str, Any]]:
    """Expose pipeline-computed schema and record-count drift decisions."""
    manifest, drift = await gather(_load_manifest(), _load_drift())
    return _drift_results(manifest, drift, min_change_count=min_change_count)[:limit]


_find_schema_drift_tool = FunctionTool.from_function(
    find_schema_drift,
    title="Identify Schema and Content Drift",
    description=FIND_SCHEMA_DRIFT_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_find_schema_drift_tool.parameters.setdefault("required", [])
mcp.add_tool(_find_schema_drift_tool)


def _resolve_reconciliation_dataset(manifest: dict[str, Any], dataset_name: str) -> dict[str, Any]:
    query = dataset_name.strip()
    datasets = [row for row in manifest.get("datasets", []) if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("name"), str)]
    matches = [row for row in datasets if row["id"] == query]
    if not matches:
        matches = [row for row in datasets if row["name"].casefold() == query.casefold()]
    if not matches:
        matches = [row for row in datasets if query.casefold() in row["name"].casefold()]
    if not matches:
        raise ValueError(f"Unknown dataset name or id: {dataset_name}")
    if len(matches) > 1:
        ids = ", ".join(sorted(row["id"] for row in matches))
        raise ValueError(f"Ambiguous dataset name {dataset_name!r}; matching ids: {ids}")
    return matches[0]


def _reconciliation_result(manifest: dict[str, Any], reconciliation: dict[str, Any], dataset_name: str) -> dict[str, Any]:
    entry = _resolve_reconciliation_dataset(manifest, dataset_name)
    group = next((row for row in reconciliation.get("groups", []) if any(member.get("id") == entry["id"] for member in row.get("members", []))), None)
    if group is None:
        return {"matched_dataset_id": entry["id"], "dataset_name": entry["name"], "verdict": "single_source", "group": None, "reason": "No reviewed or conservatively inferred reconciliation group contains this dataset."}
    return {"matched_dataset_id": entry["id"], "group": group}


async def check_reconciliation(
    dataset_name: Annotated[
        str,
        Field(min_length=1, description="Stable dataset slug or exact display name to resolve, e.g. 'interestrates' or 'Monthly Interest Rates'; use search_datasets to discover valid values.", examples=["interestrates", "Monthly Interest Rates"]),
    ],
) -> dict[str, Any]:
    """Return published reconciliation evidence for one resolved dataset."""
    manifest, reconciliation = await gather(_load_manifest(), _load_reconciliation())
    return _reconciliation_result(manifest, reconciliation, dataset_name)


_check_reconciliation_tool = FunctionTool.from_function(
    check_reconciliation,
    title="Check Cross-Source Reconciliation",
    description=CHECK_RECONCILIATION_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_check_reconciliation_tool.parameters.setdefault("required", [])
mcp.add_tool(_check_reconciliation_tool)


@mcp.tool(
    title="Cite Dataset Provenance",
    description=GET_PROVENANCE_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def get_provenance(
    dataset_ids: Annotated[
        list[str],
        Field(
            min_length=1,
            max_length=50,
            description=(
                "Dataset slugs returned by search_datasets for a batched citation lookup, "
                "e.g. ['fuelprice', 'pricecatcher']; preserve order and use get_dataset for display-name resolution."
            ),
            examples=[["fuelprice", "pricecatcher"]],
        ),
    ],
) -> list[dict[str, Any]]:
    """Build provenance and compact published receipts without inference."""
    manifest, health = await _load_catalogue()
    manifest_by_id = {item["id"]: item for item in manifest.get("datasets", [])}
    health_records = _health_by_id(health)
    unknown_ids = [dataset_id for dataset_id in dataset_ids if dataset_id not in manifest_by_id]
    if unknown_ids:
        raise ValueError(f"Unknown dataset id(s): {', '.join(unknown_ids)}")

    provenance = []
    for dataset_id in dataset_ids:
        entry = manifest_by_id[dataset_id]
        health_record = health_records.get(dataset_id, {})
        item = {
            "id": dataset_id,
            "steward": entry.get("steward"),
            "source": entry.get("source"),
            "licence": entry.get("licence"),
            "licence_url": LICENCE_URLS.get(entry.get("licence")),
            "url": entry.get("url"),
            "access_method": health_record.get("access_method", "unknown"),
            "last_verified": health_record.get("last_checked"),
            "schema_version": health.get("schema"),
            "evidence": {
                **_project_evidence(health_record, COMPACT_EVIDENCE_FIELDS),
                "available": bool(health_record),
                "snapshot_checked_at": health.get("checked_at"),
            },
        }
        if health_record:
            item["receipt_digest"] = _published_receipt_digest(health_record, entry)
        provenance.append(item)
    return provenance


async def get_evidence(
    dataset_id: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Stable dataset slug returned by search_datasets for its complete receipt, "
                "e.g. 'fuelprice'; this tool requires the slug, not a display name."
            ),
            examples=["fuelprice"],
        ),
    ],
) -> dict[str, Any]:
    """Return all selected evidence fields exactly as published by the pipeline."""
    manifest, health = await _load_catalogue()
    manifest_by_id = {item["id"]: item for item in manifest.get("datasets", [])}
    if dataset_id not in manifest_by_id:
        raise ValueError(f"Unknown dataset id: {dataset_id}")
    health_record = _health_by_id(health).get(dataset_id, {})
    result = {
        "dataset_id": dataset_id,
        "schema_version": health.get("schema"),
        "snapshot_checked_at": health.get("checked_at"),
        "evidence_available": bool(health_record),
        "evidence_url": f"{DATA_BASE}/data/{dataset_id}.receipt.evidence.json",
        "receipt_bundle_url": f"{DATA_BASE}/data/{dataset_id}.receipt.sigstore.json",
        "evidence": _project_evidence(health_record, EVIDENCE_FIELDS),
    }
    if health_record:
        result["receipt_digest"] = _published_receipt_digest(
            health_record, manifest_by_id[dataset_id]
        )
    return result


_get_evidence_tool = FunctionTool.from_function(
    get_evidence,
    title="Audit Published Evidence Receipt",
    description=GET_EVIDENCE_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_get_evidence_tool.parameters.setdefault("required", [])
mcp.add_tool(_get_evidence_tool)


def _bounded_verifier_output(completed: subprocess.CompletedProcess[str]) -> str:
    """Return bounded verifier diagnostics without exposing arbitrary process output."""
    output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)
    return output[:4096]


_COSIGN_UNAVAILABLE_OUTPUT = "cosign verifier is unavailable; verification fails closed"
RECEIPT_COVERAGE_PATH = "data/receipts-manifest.json"
RECEIPT_COVERAGE_SCHEMA = "datapulse/v1/receipt-coverage"
# Machine-readable verify_dataset outcomes.
RECEIPT_VERIFIED = "verified"
RECEIPT_STATEMENT_SUPERSEDED = "receipt_statement_superseded"
RECEIPT_STATEMENT_EQUAL_TIME = "receipt_statement_equal_time"
RECEIPT_STATEMENT_REVERSED = "receipt_statement_reversed"
RECEIPT_STATEMENT_IDENTITY_MISMATCH = "receipt_statement_identity_mismatch"
RECEIPT_STATEMENT_CHRONOLOGY_UNAVAILABLE = "receipt_statement_chronology_unavailable"
RECEIPT_VERIFICATION_FAILED = "verification_failed"
RECEIPT_NOT_PUBLISHED = "receipt_not_published"
RECEIPT_COVERAGE_UNAVAILABLE = "coverage_manifest_unavailable"
RECEIPT_VERIFIER_UNAVAILABLE = "verifier_unavailable"


async def _load_receipt_coverage() -> dict[str, Any] | None:
    """Return the validated per-dataset receipt coverage manifest, or ``None``.

    The manifest is read like every other published artefact (colocated copy
    first, then the published site). Anything unreadable or malformed counts
    as unavailable rather than as a statement about any dataset.
    """
    try:
        document = await _fetch_json(RECEIPT_COVERAGE_PATH)
    except (httpx.HTTPError, json.JSONDecodeError, ValueError, OSError, _ToolBudgetExceeded):
        return None
    if not isinstance(document, dict) or document.get("schema") != RECEIPT_COVERAGE_SCHEMA:
        return None
    signed = document.get("signed")
    unsigned = document.get("unsigned")
    if not isinstance(signed, list) or not all(isinstance(item, str) for item in signed):
        return None
    if not isinstance(unsigned, list) or not all(
        isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("reason"), str)
        for item in unsigned
    ):
        return None
    generated_at = document.get("generated_at")
    return {
        "generated_at": generated_at if isinstance(generated_at, str) else None,
        "signed": frozenset(signed),
        # Reasons are a closed vocabulary upstream; bound them anyway.
        "unsigned": {item["id"]: item["reason"][:64] for item in unsigned},
    }

# Closed vocabulary for verify_dataset's observation_relation field.
OBSERVATION_EXACT_MATCH = "exact_match"
OBSERVATION_CURRENT_LATER = "current_later"
OBSERVATION_EQUAL_TIME_CHANGE = "equal_time_change"
OBSERVATION_REVERSED_TIMESTAMPS = "reversed_timestamps"
OBSERVATION_DIFFERENT_DATASET = "different_dataset"
OBSERVATION_UNAVAILABLE = "unavailable"


def _parse_observation_time(value: Any) -> datetime | None:
    """Parse a timezone-aware ISO-8601 observation timestamp, else ``None``."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return parse_instant(value)
    except ValueError:
        return None


def _signed_statement_identity_matches(
    dataset_id: str, published: dict[str, Any], published_evidence: dict[str, Any]
) -> bool:
    """True when the signed statement names the requested dataset everywhere it names one."""
    if published_evidence.get("dataset_id") != dataset_id:
        return False
    if "subject" in published:
        subjects = published["subject"]
        if not isinstance(subjects, list) or not subjects:
            return False
        expected = f"data/{dataset_id}.receipt.evidence.json"
        for subject in subjects:
            if not isinstance(subject, dict):
                return False
            if "name" in subject and subject["name"] != expected:
                return False
    return True


def _classify_observation_relation(
    dataset_id: str,
    published: dict[str, Any],
    published_evidence: dict[str, Any],
    current_evidence: dict[str, Any],
    *,
    statement_bytes_match: bool,
) -> str:
    """Relate a readable signed statement to the current generated one.

    Pure content comparison; it says nothing about the signature. Only
    ``current_later`` licenses a "superseded" claim.
    """
    if not _signed_statement_identity_matches(dataset_id, published, published_evidence):
        return OBSERVATION_DIFFERENT_DATASET
    if statement_bytes_match and receipt_statement_bytes(published_evidence) == receipt_statement_bytes(
        current_evidence
    ):
        return OBSERVATION_EXACT_MATCH
    signed_time = _parse_observation_time(published_evidence.get("last_checked"))
    current_time = _parse_observation_time(current_evidence.get("last_checked"))
    if signed_time is None or current_time is None:
        return OBSERVATION_UNAVAILABLE
    if current_time == signed_time:
        return OBSERVATION_EQUAL_TIME_CHANGE
    if current_time < signed_time:
        return OBSERVATION_REVERSED_TIMESTAMPS
    return OBSERVATION_CURRENT_LATER


def _verify_sigstore_receipt(
    *, evidence: dict[str, Any], bundle: bytes
) -> tuple[bool, str]:
    """Run the Phase 3 Cosign verification flow in an isolated temporary directory."""
    cosign = shutil.which("cosign")
    if cosign is None:
        return False, _COSIGN_UNAVAILABLE_OUTPUT
    with tempfile.TemporaryDirectory(prefix="datapulse-receipt-") as directory:
        root = Path(directory)
        evidence_path = root / "receipt.evidence.json"
        bundle_path = root / "receipt.sigstore.json"
        evidence_path.write_bytes(receipt_statement_bytes(evidence))
        bundle_path.write_bytes(bundle)
        completed = subprocess.run(
            [
                cosign,
                "verify-blob-attestation",
                "--bundle",
                str(bundle_path),
                "--certificate-identity",
                SIGSTORE_CERTIFICATE_IDENTITY,
                "--certificate-oidc-issuer",
                SIGSTORE_CERTIFICATE_OIDC_ISSUER,
                "--type",
                PER_DATASET_RECEIPT_PREDICATE_TYPE,
                str(evidence_path),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=min(COSIGN_TIMEOUT_SECONDS, max(0.1, _remaining_tool_budget())),
        )
    output = _bounded_verifier_output(completed)
    if completed.returncode != 0:
        return False, output or "cosign verification failed"
    return True, output or "cosign verification succeeded"


async def verify_dataset(
    dataset_id: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Stable dataset slug returned by search_datasets for the published receipt check, "
                "e.g. 'fuelprice'; this tool requires the slug, not a display name."
            ),
            examples=["fuelprice"],
        ),
    ],
    include_proof_steps: Annotated[
        bool,
        Field(
            description=(
                "Set true to include bounded verifier diagnostics for an audit, e.g. false; omit it to suppress diagnostics without changing verification."
            ),
            examples=[False, True],
        ),
    ] = False,
) -> dict[str, Any]:
    """Verify a published per-dataset Sigstore receipt without changing any artifacts."""
    manifest, health = await _load_catalogue()
    entry = {item["id"]: item for item in manifest.get("datasets", [])}.get(dataset_id)
    if entry is None:
        raise ValueError(f"Unknown dataset id: {dataset_id}")
    health_row = _health_by_id(health).get(dataset_id)
    if health_row is None:
        raise ValueError(f"Dataset has no published health row: {dataset_id}")

    index = await _load_attestation_index()
    canonical_evidence = canonical_evidence_row(health_row, entry)
    receipt_digest = _published_receipt_digest(health_row, entry)
    statement = generate_per_dataset_statement(dataset_id, canonical_evidence)
    bundle_ref: str | None = f"{DATA_BASE}/data/{dataset_id}.receipt.sigstore.json"
    statement_ref: str | None = f"{DATA_BASE}/data/{dataset_id}.receipt.statement.json"
    provenance_artifact_url: str | None = f"{DATA_BASE}/data/{dataset_id}.receipt.evidence.json"
    verifier_output = ""
    signed = False
    signed_digest: str | None = None
    observation_relation = OBSERVATION_UNAVAILABLE
    statement_bytes_match = False

    # The coverage manifest says which receipts this publication carries, so an
    # absent receipt is reported as absent instead of as a failed signature.
    coverage = await _load_receipt_coverage()
    if coverage is None:
        coverage_view: dict[str, Any] = {"state": "unavailable", "generated_at": None, "unsigned_reason": None}
    elif dataset_id in coverage["signed"]:
        coverage_view = {"state": "listed_signed", "generated_at": coverage["generated_at"], "unsigned_reason": None}
    else:
        coverage_view = {
            "state": "listed_unsigned" if dataset_id in coverage["unsigned"] else "not_listed",
            "generated_at": coverage["generated_at"],
            "unsigned_reason": coverage["unsigned"].get(dataset_id),
        }
    coverage_view["manifest_ref"] = f"{DATA_BASE}/{RECEIPT_COVERAGE_PATH}"

    if coverage is not None and dataset_id not in coverage["signed"]:
        unsigned_reason = coverage["unsigned"].get(dataset_id)
        code = RECEIPT_NOT_PUBLISHED
        message = (
            "No signed receipt is published for this dataset: the coverage manifest records it "
            f"as unsigned ({unsigned_reason}). This reflects the publisher's signing run, "
            "not a failed signature, and says nothing about the data itself."
            if unsigned_reason
            else "No signed receipt is published for this dataset: the coverage manifest does not list it."
        )
        verifier_output = message
        bundle_ref = statement_ref = provenance_artifact_url = None
    else:
        code, message = RECEIPT_VERIFICATION_FAILED, ""
        bundle: bytes | None = None
        try:
            bundle = await _fetch_bytes(f"data/{dataset_id}.receipt.sigstore.json")
        except _ToolBudgetExceeded:
            verifier_output = (
                "receipt verification failed closed: unverified within the "
                f"{TOOL_HANDLER_BUDGET_SECONDS:g}s per-tool budget"
            )
            code = RECEIPT_VERIFIER_UNAVAILABLE
            message = "The receipt could not be checked within the per-tool time budget; verification fails closed."
        except (httpx.HTTPError, OSError, ValueError) as exc:
            if isinstance(exc, httpx.TimeoutException):
                verifier_output = (
                    "receipt verification failed closed: unverified within the "
                    f"{UPSTREAM_READ_TIMEOUT_SECONDS:g}s read per-call budget ({exc.__class__.__name__})"
                )
            else:
                verifier_output = f"receipt verification failed closed: {exc.__class__.__name__}"
            if coverage is None:
                code = RECEIPT_COVERAGE_UNAVAILABLE
                message = (
                    "The receipt coverage manifest is unavailable and the receipt bundle could not be "
                    f"fetched ({exc.__class__.__name__}); whether a receipt is published for this dataset "
                    "is unknown, so verification fails closed."
                )
            else:
                message = (
                    "The coverage manifest lists a signed receipt for this dataset but its bundle could "
                    f"not be fetched ({exc.__class__.__name__}); verification fails closed."
                )
        if bundle is not None:
            try:
                try:
                    published_statement = await _fetch_bytes(f"data/{dataset_id}.receipt.statement.json")
                except (httpx.HTTPError, OSError, ValueError, _ToolBudgetExceeded) as exc:
                    raise BundleError("published statement could not be fetched") from exc
                decoded_bundle = strict_json(bundle)
                if not isinstance(decoded_bundle, dict):
                    raise BundleError("bundle must be a JSON object")
                if _decode_payload(decoded_bundle) != published_statement:
                    raise BundleError("bundle DSSE payload differs from canonical per-dataset statement")
                published = strict_json(published_statement)
                if not isinstance(published, dict) or not isinstance(published.get("predicate"), dict):
                    raise BundleError("published statement lacks a predicate")
                published_evidence = published["predicate"].get("health")
                if not isinstance(published_evidence, dict):
                    raise BundleError("published statement lacks evidence")
                signed_digest = f"sha256:{hashlib.sha256(receipt_statement_bytes(published_evidence)).hexdigest()}"
                statement_bytes_match = receipt_statement_bytes(statement) == published_statement
                observation_relation = _classify_observation_relation(
                    dataset_id,
                    published,
                    published_evidence,
                    canonical_evidence,
                    statement_bytes_match=statement_bytes_match,
                )
            except ValueError as exc:
                verifier_output = f"receipt verification failed closed: {exc.__class__.__name__}"
                message = (
                    "The published receipt bundle does not bind the canonical per-dataset statement "
                    f"({exc.__class__.__name__}); it is not trusted."
                )
            else:
                try:
                    signed, verifier_output = await asyncio.to_thread(
                        _verify_sigstore_receipt, evidence=published_evidence, bundle=bundle
                    )
                except _ToolBudgetExceeded:
                    verifier_output = (
                        "receipt verification failed closed: unverified within the "
                        f"{TOOL_HANDLER_BUDGET_SECONDS:g}s per-tool budget"
                    )
                    code = RECEIPT_VERIFIER_UNAVAILABLE
                    message = "The receipt could not be checked within the per-tool time budget; verification fails closed."
                except (OSError, subprocess.SubprocessError) as exc:
                    verifier_output = f"receipt verification failed closed: {exc.__class__.__name__}"
                    code = RECEIPT_VERIFIER_UNAVAILABLE
                    message = (
                        f"The signature verifier could not complete ({exc.__class__.__name__}); "
                        "verification fails closed and says nothing about the receipt itself."
                    )
                else:
                    signed = signed is True
                    if signed:
                        if observation_relation == OBSERVATION_EXACT_MATCH:
                            code = RECEIPT_VERIFIED
                            message = (
                                "The published receipt binds the canonical per-dataset statement and its "
                                "Sigstore signature verified for the expected identity and issuer."
                            )
                        elif observation_relation == OBSERVATION_CURRENT_LATER:
                            code = RECEIPT_STATEMENT_SUPERSEDED
                            message = (
                                "The signature is valid over a statement that has since been "
                                "superseded by a strictly later observation of the same dataset."
                            )
                        elif observation_relation == OBSERVATION_EQUAL_TIME_CHANGE:
                            code = RECEIPT_STATEMENT_EQUAL_TIME
                            message = (
                                "The signature is valid, but the current evidence differs from the signed "
                                "statement at the same observation time; this is not a newer observation."
                            )
                        elif observation_relation == OBSERVATION_REVERSED_TIMESTAMPS:
                            code = RECEIPT_STATEMENT_REVERSED
                            message = (
                                "The signature is valid, but the current observation is earlier than the "
                                "signed one; the signed statement is not superseded."
                            )
                        elif observation_relation == OBSERVATION_DIFFERENT_DATASET:
                            code = RECEIPT_STATEMENT_IDENTITY_MISMATCH
                            message = (
                                "The signature is valid, but the signed statement names a different "
                                "dataset than the one requested; it is not a receipt for this dataset."
                            )
                        else:
                            code = RECEIPT_STATEMENT_CHRONOLOGY_UNAVAILABLE
                            message = (
                                "The signature is valid, but the current and signed observation times "
                                "cannot both be read, so no chronology between them is claimed."
                            )
                    elif verifier_output == _COSIGN_UNAVAILABLE_OUTPUT:
                        code = RECEIPT_VERIFIER_UNAVAILABLE
                        message = (
                            "The receipt is published but this server has no cosign verifier; "
                            "verification fails closed and says nothing about the receipt itself."
                        )
                    else:
                        message = (
                            "The published receipt's Sigstore signature did not verify for the expected "
                            "identity and issuer; it is not trusted."
                        )

    verification_hint = None
    if bundle_ref is not None:
        verification_hint = (
            "(\n"
            "  tmpdir=$(mktemp -d) || exit 1\n"
            "  trap 'rm -rf \"$tmpdir\"' EXIT\n"
            "  curl --fail --location --proto '=https' --proto-redir '=https' --silent --show-error "
            f"--output \"$tmpdir/receipt.sigstore.json\" {bundle_ref} && \\\n"
            "  curl --fail --location --proto '=https' --proto-redir '=https' --silent --show-error "
            f"--output \"$tmpdir/receipt.evidence.json\" {provenance_artifact_url} && \\\n"
            "  cosign verify-blob-attestation --bundle \"$tmpdir/receipt.sigstore.json\" "
            f"--certificate-identity {SIGSTORE_CERTIFICATE_IDENTITY} "
            f"--certificate-oidc-issuer {SIGSTORE_CERTIFICATE_OIDC_ISSUER} "
            f"--type {PER_DATASET_RECEIPT_PREDICATE_TYPE} \"$tmpdir/receipt.evidence.json\"\n"
            ")"
        )

    return {
        "dataset_id": dataset_id,
        "dataset": {**entry, "attestation_ref": index["attestations"].get(dataset_id)},
        "health": health_row,
        "evidence": _project_evidence(health_row, EVIDENCE_FIELDS),
        "receipt_digest": receipt_digest,
        "signed": signed,
        "signature_valid": signed,
        "current_row_match": bool(
            signed
            and statement_bytes_match
            and observation_relation == OBSERVATION_EXACT_MATCH
            and signed_digest == receipt_digest
        ),
        "signed_digest": signed_digest,
        "current_digest": receipt_digest,
        "observation_relation": observation_relation,
        # Always present, independent of include_proof_steps, which governs
        # only the verbose verifier_output diagnostics below.
        "reason": {"code": code, "message": message},
        "receipt_coverage": coverage_view,
        "verifier_output": verifier_output[:4096] if include_proof_steps else None,
        "bundle_ref": bundle_ref,
        "statement_ref": statement_ref,
        "certificate_identity": SIGSTORE_CERTIFICATE_IDENTITY,
        "certificate_oidc_issuer": SIGSTORE_CERTIFICATE_OIDC_ISSUER,
        "verification_hint": verification_hint,
        "provenance_artifact_url": provenance_artifact_url,
    }


_verify_dataset_tool = FunctionTool.from_function(
    verify_dataset,
    title="Verify Dataset Before Relying",
    description=VERIFY_DATASET_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_verify_dataset_tool.parameters.setdefault("required", [])
mcp.add_tool(_verify_dataset_tool)


async def get_freshness_summary() -> dict[str, Any]:
    """Return agent-facing freshness counts from the published health snapshot."""
    import math
    import statistics

    health = await _load_health()
    records = health.get("datasets", [])
    if not isinstance(records, list):
        raise ValueError("health snapshot datasets must be an array")
    counts = {status: 0 for status in ("fresh", "aging", "stale", "reference")}
    for record in records:
        status = (record.get("status") or "unknown") if isinstance(record, dict) else "unknown"
        counts[status] = counts.get(status, 0) + 1
    trust = health.get("_trust_summary")
    checked = trust.get("checked_at", health.get("checked_at")) if isinstance(trust, dict) else health.get("checked_at")

    def parse_utc(value: Any) -> datetime:
        if not isinstance(value, str):
            raise ValueError("timestamp must be a string")
        parsed = parse_instant(value)
        if not value.endswith(("Z", "+00:00")):
            raise ValueError("timestamp must be UTC")
        return parsed

    reference = parse_utc(checked)
    ages = []
    for record in records:
        try:
            last_checked = parse_utc(record.get("last_checked") if isinstance(record, dict) else None)
        except (ValueError, OverflowError):
            continue
        if last_checked <= reference:
            ages.append((reference - last_checked).total_seconds() / 3600)
    if not ages:
        raise ValueError("health snapshot has no parseable last_checked timestamps")
    ages.sort()
    age_summary = {
        "datasets_measured": len(ages),
        "datasets_missing_last_checked": len(records) - len(ages),
        "median_hours": round(statistics.median(ages), 2),
        "p75_hours": round(ages[math.ceil(0.75 * len(ages)) - 1], 2),
        "max_hours": round(ages[-1], 2),
        "within_24h_datasets": sum(age <= 24 for age in ages),
        "older_than_7d_datasets": sum(age > 168 for age in ages),
    }
    return {
        "observation_age": age_summary,
        "summary": "Freshness summary for the latest published DataPulse health snapshot.",
        "counts": counts,
        "dataset_total": len(records),
        "catalogue_dataset_count": current_dataset_count(),
        "checked_at": health.get("checked_at"),
    }


_get_freshness_summary_tool = FunctionTool.from_function(
    get_freshness_summary,
    title="Summarize Catalogue Freshness",
    description=FRESHNESS_SUMMARY_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_get_freshness_summary_tool.parameters.setdefault("required", [])
mcp.add_tool(_get_freshness_summary_tool)


async def _run_live_verification(
    key: tuple[str, str, str | None], source_url: str, result: dict[str, Any]
) -> dict[str, Any]:
    """Perform one live receipt check and remove its coalescing entry on completion."""
    try:
        try:
            live = await _fetch_live_receipts(source_url)
        except _ToolBudgetExceeded:
            result["verdict"] = "not_verifiable"
            result["unverified_within_budget"] = True
            result["budget_seconds"] = TOOL_HANDLER_BUDGET_SECONDS
            result["details"].append(
                "live verification did not complete within the "
                f"{TOOL_HANDLER_BUDGET_SECONDS:g}s per-tool budget; unverified within budget"
            )
            return result
        except httpx.TimeoutException as exc:
            result["verdict"] = "not_verifiable"
            result["unverified_within_budget"] = True
            result["budget_seconds"] = UPSTREAM_READ_TIMEOUT_SECONDS
            result["details"].append(
                "live verification did not complete within the "
                f"{UPSTREAM_CONNECT_TIMEOUT_SECONDS:g}s connect / "
                f"{UPSTREAM_READ_TIMEOUT_SECONDS:g}s read per-call budget "
                f"({exc.__class__.__name__}); unverified within budget"
            )
            return result
        except _LiveVerificationBlocked as exc:
            result["details"].append(str(exc))
            return result
        except httpx.RequestError as exc:
            result["verdict"] = "unreachable"
            result["details"].append(f"live request failed: {exc.__class__.__name__}")
            _VERIFY_CACHE[key] = (monotonic(), deepcopy(result))
            return result

        result.update({
            "live_request_url": live["request_url"],
            "live_final_url": live["final_url"],
            "live_http_status": live["http_status"],
            "live_last_modified": live["last_modified"],
            "live_content_length": live["content_length"],
        })
        recorded_request_url = result["recorded_request_url"]
        result["request_url_match"] = source_url == recorded_request_url if isinstance(recorded_request_url, str) else None
        recorded_http_status = result["recorded_http_status"]
        result["http_status_match"] = live["http_status"] == recorded_http_status if isinstance(recorded_http_status, int) else None
        recorded_last_modified = result["recorded_last_modified"]
        if recorded_last_modified is not None or live["last_modified"] is not None:
            result["last_modified_match"] = recorded_last_modified == live["last_modified"]
        recorded_content_length = result["recorded_content_length"]
        if isinstance(recorded_content_length, int) and isinstance(live["content_length"], int):
            result["content_length_match"] = recorded_content_length == live["content_length"]

        if not 200 <= live["http_status"] < 300:
            result["verdict"] = "unreachable"
            result["details"].append(f"live source returned HTTP {live['http_status']}")
        else:
            mismatches = [field for field in ("request_url_match", "http_status_match", "last_modified_match", "content_length_match") if result[field] is False]
            result["verdict"] = "mismatch" if mismatches else "match"
            result["details"].append(
                ("transport receipt mismatch: " + ", ".join(mismatches))
                if mismatches else "all comparable transport receipts match recorded evidence"
            )
        result["details"].append(
            "content date, record count, and shape fingerprint require the canonical probe pipeline and were not recomputed"
        )
        _VERIFY_CACHE[key] = (monotonic(), deepcopy(result))
        return result
    finally:
        _VERIFY_IN_FLIGHT.pop(key, None)


async def verify_evidence(
    dataset_id: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Stable direct-access dataset slug returned by search_datasets for a live transport "
                "observation, e.g. 'fuelprice'; browser-dependent sources return not_verifiable."
            ),
            examples=["fuelprice"],
        ),
    ],
) -> dict[str, Any]:
    """Compare safe live transport receipts without mutating published evidence."""
    manifest, health = await _load_catalogue()
    entry = {item["id"]: item for item in manifest.get("datasets", [])}.get(dataset_id)
    if entry is None:
        raise ValueError(f"Unknown dataset id: {dataset_id}")
    health_record = _health_by_id(health).get(dataset_id, {})
    refusal = _evidence_refusal(dataset_id, entry, health, health_record)
    if refusal is not None:
        return refusal
    source_url = entry.get("url")
    result = _verification_result_base(dataset_id, source_url, health_record)
    if not isinstance(source_url, str) or not source_url:
        result["details"].append("dataset has no source URL")
        return result

    key = (dataset_id, source_url, health_record.get("last_checked"))
    now = monotonic()
    cached = _cached_verification_result(key, now)
    if cached is not None:
        return cached

    task = _VERIFY_IN_FLIGHT.get(key)
    coalesced = task is not None
    if task is None:
        task = asyncio.create_task(_run_live_verification(key, source_url, result))
        _VERIFY_IN_FLIGHT[key] = task
    verified = await asyncio.shield(task)
    if coalesced:
        verified = deepcopy(verified)
        verified["cached"] = True
        verified["cache_age_seconds"] = 0.0
    return verified


_verify_evidence_tool = FunctionTool.from_function(
    verify_evidence,
    title="Live-check Published Transport Evidence",
    description=VERIFY_EVIDENCE_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
_verify_evidence_tool.parameters.setdefault("required", [])
mcp.add_tool(_verify_evidence_tool)


def _canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _latest_live_verification(dataset_id: str) -> str | None:
    rows = [payload.get("verified_at") for (key, (_, payload)) in _VERIFY_CACHE.items() if key[0] == dataset_id]
    return max((value for value in rows if isinstance(value, str)), default=None)


def _reconciliation_for(dataset_id: str, artifact: dict[str, Any]) -> dict[str, Any] | None:
    return next((group for group in artifact.get("groups", []) if any(member.get("id") == dataset_id for member in group.get("members", []))), None)


async def trust_verdict(
    dataset_id: Annotated[str, Field(min_length=1, description="Stable dataset slug returned by search_datasets to aggregate, e.g. 'fuelprice'; display names are not resolved here.", examples=["fuelprice"])]
) -> dict[str, Any]:
    manifest, health = await _load_catalogue()
    entry = next((row for row in manifest.get("datasets", []) if row.get("id") == dataset_id), None)
    if entry is None:
        raise ValueError(f"Unknown dataset id: {dataset_id}")
    health_row = _health_by_id(health).get(dataset_id, {})
    refusal = _evidence_refusal(dataset_id, entry, health, health_row)
    if refusal is not None:
        return refusal
    trends, drift, reconciliation, attestation_bundle = await gather(
        _load_trends(), _load_drift(), _load_reconciliation(), _load_attestations()
    )
    index, _, scores = attestation_bundle
    ref = index["attestations"].get(dataset_id)
    if not isinstance(ref, str):
        raise RuntimeError(f"No published attestation for dataset id: {dataset_id}")
    envelope = await _fetch_json(ref)
    health_row = _health_by_id(health).get(dataset_id, {})
    trend = next((r for r in trends["datasets"] if r.get("dataset_id") == dataset_id), None)
    drift_row = next((r for r in drift["datasets"] if r.get("dataset_id") == dataset_id), None)
    score = next((r for r in scores["datasets"] if r.get("dataset_id") == dataset_id), None)
    return {
        "dataset_id": dataset_id,
        "facts": envelope["payload"],
        "evidence": {"health": _project_evidence(health_row, EVIDENCE_FIELDS), "trend": trend, "drift": drift_row, "reconciliation": _reconciliation_for(dataset_id, reconciliation)},
        "score": score,
        "signature_ref": ref,
        "citation_text": f"{entry['name']} — {entry['source']}; observed {envelope['payload']['observed_at']}; DataPulse attestation {ref}.",
        "observed_at": envelope["payload"]["observed_at"],
        "verified_live_at": _latest_live_verification(dataset_id),
        "validity_notice": "Attestation publication is not signature verification or source-truth verification; call verify_attestation and verify_evidence for production use.",
    }


_trust_verdict_tool = FunctionTool.from_function(trust_verdict, title="Aggregate a Published Trust Verdict", description=TRUST_VERDICT_DESCRIPTION, icons=TOOL_ICONS, annotations=READ_ONLY_TOOL_ANNOTATIONS, meta=TOOL_META)
_trust_verdict_tool.parameters.setdefault("required", [])
mcp.add_tool(_trust_verdict_tool)


def _safe_attestation_ref(reference: str, index: dict[str, Any]) -> str:
    ref = index["attestations"].get(reference, reference)
    if not isinstance(ref, str) or not re.fullmatch(r"attestations/[0-9]{4}-[0-9]{2}-[0-9]{2}/(?:revisions/[0-9a-f]{64}/)?[A-Za-z0-9_-]+\.json", ref):
        raise ValueError("Unknown dataset id or unsafe attestation reference")
    return ref


def _iso_datetime(value: str) -> datetime:
    return parse_instant(value)


def _daily_head_valid(head: dict[str, Any], registry: dict[str, Any]) -> bool:
    payload = head.get("payload", {}); previous = payload.get("previous_chain_head", "")
    key = next((r for r in registry.get("keys", []) if r.get("key_id") == payload.get("key_id")), None)
    if not key or not re.fullmatch(r"[0-9a-f]{64}", previous): return False
    if hashlib.sha256(_canonical_json(head.get("dataset_links", []))).hexdigest() != payload.get("dataset_links_sha256"): return False
    if hashlib.sha256(bytes.fromhex(previous) + _canonical_json(payload)).hexdigest() != head.get("chain_head"): return False
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(key["public_key_base64"])).verify(base64.b64decode(head["signature_base64"]), _canonical_json(payload))
    except (InvalidSignature, ValueError, TypeError, KeyError): return False
    return True


async def _verify_git_anchor(anchor: dict[str, Any], expected_head: str) -> bool:
    tag, declared_commit = anchor.get("tag"), anchor.get("commit")
    if not isinstance(tag, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag): return False
    async with httpx.AsyncClient(timeout=_upstream_timeout(), follow_redirects=True) as client:
        response = await client.get(f"https://api.github.com/repos/r3dz4r/datapulse-my/git/ref/tags/{tag}"); response.raise_for_status(); target = _artifact_object(response.content)["object"]
        if target["type"] == "tag":
            response = await client.get(f"https://api.github.com/repos/r3dz4r/datapulse-my/git/tags/{target['sha']}"); response.raise_for_status(); target = _artifact_object(response.content)["object"]
        if target["type"] != "commit" or target["sha"] != declared_commit: return False
        response = await client.get(f"https://raw.githubusercontent.com/r3dz4r/datapulse-my/{target['sha']}/.attestations/chain_head.json"); response.raise_for_status(); committed = _artifact_object(response.content)
    return committed.get("chain_head") == expected_head


async def verify_attestation(
    reference: Annotated[str, Field(min_length=1, description="Dataset slug returned by search_datasets or an exact published digest reference, e.g. 'fuelprice'; the slug resolves through the attestation index.", examples=["fuelprice", "attestations/2026-08-15/fuelprice.json"])],
    replay_chain: Annotated[bool, Field(description="Set true to perform the slower L2 daily-head replay to a Git tag, e.g. true; omit it to run L1 only.", examples=[False, True])] = False,
) -> dict[str, Any]:
    index, latest_head, _ = await _load_attestations()
    ref = _safe_attestation_ref(reference, index)
    envelope, registry = await gather(_fetch_json(ref), _fetch_json(".well-known/datapulse-probe-keys.json"))
    payload = envelope.get("payload", {}); key = next((r for r in registry.get("keys", []) if r.get("key_id") == payload.get("key_id")), None)
    key_match = bool(key and key.get("public_key_base64") == payload.get("signer_pubkey_base64")); signature_valid = False
    if key_match:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(key["public_key_base64"])).verify(base64.b64decode(envelope["signature_base64"]), _canonical_json(payload)); signature_valid = True
        except (InvalidSignature, ValueError, TypeError): pass
    previous = payload.get("previous_chain_head", "")
    expected_link = hashlib.sha256(bytes.fromhex(previous) + _canonical_json(payload)).hexdigest() if re.fullmatch(r"[0-9a-f]{64}", previous) else None
    link_valid = expected_link == envelope.get("chain_link")
    observed = _iso_datetime(payload["observed_at"]) if isinstance(payload.get("observed_at"), str) else None
    key_time_valid = bool(key and observed and _iso_datetime(key["not_before"]) <= observed <= _iso_datetime(key["not_after"]))
    l1 = bool(signature_valid and key_match and link_valid and key_time_valid and key.get("algorithm", "Ed25519") == "Ed25519" and key.get("status") != "compromised" and not key.get("compromised_at")) if key else False
    l2 = {"covered": replay_chain, "satisfied": False, "anchor_tag": None, "anchor_commit": None, "reason": "set replay_chain=true"}
    if replay_chain:
        try:
            chain_index = await _fetch_json("attestations/chain-index.json")
            containing_ref = ref.rsplit("/", 1)[0] + "/chain_head.json"
            containing_hashes = [h for h, p in chain_index.get("heads", {}).items() if p == containing_ref]
            if len(containing_hashes) != 1:
                raise ValueError("containing head is missing or ambiguous")
            current = await _fetch_json(containing_ref)
            if current.get("chain_head") != containing_hashes[0]:
                raise ValueError("containing head mapping disagrees with signed evidence")
            seen = set()
            member = any(row.get("dataset_id") == payload.get("dataset_id") and row.get("chain_link") == envelope.get("chain_link") for row in current.get("dataset_links", []))
            while current["chain_head"] not in seen:
                if not member or not _daily_head_valid(current, registry): l2["reason"] = "daily head, membership, or signature is invalid"; break
                seen.add(current["chain_head"]); anchor = chain_index.get("anchors", {}).get(current["chain_head"])
                if anchor and await _verify_git_anchor(anchor, current["chain_head"]): l2 = {"covered": True, "satisfied": True, "anchor_tag": anchor["tag"], "anchor_commit": anchor["commit"], "reason": "signed daily heads replay to a Git-verified tag anchor"}; break
                previous = current["payload"]["previous_chain_head"]
                if previous == ZERO: l2["reason"] = "chain reached genesis without tag anchor"; break
                prior_ref = chain_index.get("heads", {}).get(previous)
                if not prior_ref: l2["reason"] = "previous daily head is not discoverable"; break
                prior = await _fetch_json(prior_ref)
                if prior.get("chain_head") != previous: l2["reason"] = "chain index points to the wrong prior head"; break
                current = prior; member = True
        except _ToolBudgetExceeded:
            l2 = {
                "covered": True,
                "satisfied": False,
                "anchor_tag": None,
                "anchor_commit": None,
                "reason": (
                    "L2 replay did not complete within the "
                    f"{TOOL_HANDLER_BUDGET_SECONDS:g}s per-tool budget; unverified within budget"
                ),
            }
        except httpx.TimeoutException as exc:
            l2 = {
                "covered": True,
                "satisfied": False,
                "anchor_tag": None,
                "anchor_commit": None,
                "reason": (
                    "L2 replay did not complete within the "
                    f"{UPSTREAM_READ_TIMEOUT_SECONDS:g}s read per-call budget "
                    f"({exc.__class__.__name__}); unverified within budget"
                ),
            }
    return {"reference": reference, "digest_ref": ref, "dataset_id": payload.get("dataset_id"), "digest": envelope, "linked_chain_head": payload.get("previous_chain_head"), "latest_chain_head": latest_head.get("chain_head"), "levels": {"L1": {"covered": True, "satisfied": l1, "signature_valid": signature_valid, "key_registry_match": key_match, "key_time_valid": key_time_valid, "chain_link_valid": link_valid}, "L2": l2, "L3": {"covered": False, "satisfied": False, "reason": "call verify_evidence(dataset_id)"}}}


_verify_attestation_tool = FunctionTool.from_function(verify_attestation, title="Verify Signed Attestation Chain", description=VERIFY_ATTESTATION_DESCRIPTION, icons=TOOL_ICONS, annotations=READ_ONLY_TOOL_ANNOTATIONS, meta=TOOL_META)
_verify_attestation_tool.parameters.setdefault("required", [])
mcp.add_tool(_verify_attestation_tool)


@mcp.tool(
    title="Scope Reusable Data by Licence",
    description=FIND_BY_LICENCE_DESCRIPTION,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def find_by_licence(
    licence: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Exact published licence name or supported alias, e.g. "
                "'Creative Commons Attribution 4.0'; use search_datasets to discover licence values."
            ),
            examples=[
                "Creative Commons Attribution 4.0",
                "CC BY 4.0",
                "OGL",
            ],
        ),
    ],
) -> dict[str, Any]:
    """Return a canonical licence label, count, and dataset summaries."""
    manifest, health = await _load_catalogue()
    canonical_licence = _canonical_licence(licence)
    health_records = _health_by_id(health)
    datasets = [
        {
            "id": entry["id"],
            "title": entry["name"],
            "source": entry["source"],
            "status": health_records.get(entry["id"], {}).get("status", "unknown"),
        }
        for entry in manifest.get("datasets", [])
        if entry.get("licence", "").casefold() == canonical_licence.casefold()
    ]
    return {
        "licence": canonical_licence,
        "count": len(datasets),
        "datasets": datasets,
    }


@mcp.tool(
    title="Summarize Aggregate Tool Usage",
    description="Aggregate anonymous tool usage for an inclusive ISO date range, e.g. 2026-08-01 to 2026-08-07. Returns `total_calls`, `by_outcome`, `by_tool`, `by_dataset`, `trust_verdict_calls` (the count of trust_verdict records regardless of outcome or result shape), and `trust_distribution` (counts of returned trust verdicts by published score band: 90-100, 75-89, 50-74, 25-49, 0-24) for the inclusive range. Use it for aggregate tool activity; do not use it to find data-quality risks—use find_stale, find_anomalies, find_deteriorating, find_recovering, find_unreliable, or find_schema_drift instead. It reads persisted usage records, so zero totals mean no retained records in that range; DataPulse is read-only, requires no API key, and the edge limits clients to roughly one request per second with a small burst, so pace or retry.",
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def usage_summary(
    since: Annotated[str, Field(description="Inclusive first day of the persisted-record window, e.g. '2026-08-01'; it must not be after until.", examples=["2026-08-01"])],
    until: Annotated[str, Field(description="Inclusive last day of the persisted-record window, e.g. '2026-08-07'; it must not be before since.", examples=["2026-08-07"])],
) -> dict[str, Any]:
    """Aggregate persisted records without filtering or exposing caller identity."""
    try:
        start, end = date.fromisoformat(since), date.fromisoformat(until)
    except ValueError as exc:
        raise ValueError("since and until must be ISO dates (YYYY-MM-DD)") from exc
    if start > end:
        raise ValueError("since must be on or before until")
    manifest, _ = await _load_catalogue()
    catalogue_ids = {
        entry["id"]
        for entry in manifest.get("datasets", [])
        if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    }
    summary: dict[str, Any] = {"total_calls": 0, "by_outcome": {}, "by_tool": {}, "by_dataset": {}, "trust_verdict_calls": 0, "trust_distribution": {}}
    current = start
    while current <= end:
        path = _usage_dir() / f"{current.isoformat()}.jsonl"
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(record, dict):
                    continue
                summary["total_calls"] += 1
                outcome = record.get("outcome", "unknown")
                if not isinstance(outcome, str) or outcome not in {"success", "error"}:
                    outcome = "unknown"
                summary["by_outcome"][outcome] = summary["by_outcome"].get(outcome, 0) + 1
                tool = record.get("tool", "unknown")
                summary["by_tool"][tool] = summary["by_tool"].get(tool, 0) + 1
                if tool == "trust_verdict":
                    summary["trust_verdict_calls"] += 1
                args = record.get("args")
                dataset_id = args.get("dataset_id") if isinstance(args, dict) else None
                dataset_bucket = dataset_id if isinstance(dataset_id, str) and dataset_id in catalogue_ids else "(unrecognised)"
                summary["by_dataset"][dataset_bucket] = summary["by_dataset"].get(dataset_bucket, 0) + 1
                score = record.get("result_summary", {}).get("score") if tool == "trust_verdict" else None
                if isinstance(score, (int, float)):
                    bucket = "90-100" if score >= 90 else "75-89" if score >= 75 else "50-74" if score >= 50 else "25-49" if score >= 25 else "0-24"
                    summary["trust_distribution"][bucket] = summary["trust_distribution"].get(bucket, 0) + 1
        current += timedelta(days=1)
    return summary


async def _pro_verification_payload(dataset_ids: list[str]) -> dict[str, Any]:
    manifest, health = await _load_catalogue()
    entries = _dataset_index(manifest, "id")
    health_rows = _health_by_id(health)
    snapshot = _parse_observation_time(health.get("checked_at"))
    observed = classified = unprobed = unknown = 0
    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for dataset_id in dict.fromkeys(dataset_ids):
        entry = entries.get(dataset_id)
        if entry is None:
            errors.append({"dataset_id": dataset_id, "error": "unknown_dataset_id"})
            continue
        row = health_rows.get(dataset_id)
        if row is None:
            errors.append({"dataset_id": dataset_id, "error": "no_published_health_row"})
            continue
        status = row.get("status") or "unknown"
        if not isinstance(status, str):
            errors.append({"dataset_id": dataset_id, "error": "invalid_evidence_row"})
            continue
        checked = _parse_observation_time(row.get("last_checked"))
        if row.get("last_checked") is not None and (checked is None or snapshot is None or checked > snapshot):
            errors.append({"dataset_id": dataset_id, "error": "invalid_observation_time"})
            continue
        try:
            digest = _published_receipt_digest(row, entry) if checked else None
        except (KeyError, TypeError, ValueError):
            errors.append({"dataset_id": dataset_id, "error": "invalid_evidence_row"})
            continue
        observed += checked is not None
        unprobed += checked is None
        classified += checked is not None and status in ("fresh", "aging", "stale")
        unknown += status in ("unknown", "unknown-freshness")
        record = {
            "dataset_id": dataset_id,
            "name": entry.get("name"),
            "source": entry.get("source"),
            "steward": entry.get("steward"),
            "custodian": entry.get("custodian"),
            "licence": entry.get("licence"),
            "licence_url": LICENCE_URLS.get(_canonical_licence(entry.get("licence") or "")),
            "source_url": entry.get("url"),
            "status": status,
            **{key: row.get(key) for key in (
                "status_reason", "last_checked", "content_freshness_date",
                "freshness_signal_source", "staleness_days", "record_count",
                "expected_record_count", "content_shape_changed", "anomaly_detected", "message",
            )},
            "citation_text": f"{entry.get('name', dataset_id)} — {entry.get('source', 'unknown source')}; last observed {row.get('last_checked') or 'unknown'}; published status {status}.",
            "receipt_digest": digest,
            "evidence_url": f"{DATA_BASE}/data/{dataset_id}.receipt.evidence.json",
            "receipt_bundle_url": f"{DATA_BASE}/data/{dataset_id}.receipt.sigstore.json",
            "health_report": entry.get("health_report"),
        }
        results.append(record)
    counts: dict[str, int] = {}
    for record in results:
        status = record["status"]
        counts[status] = counts.get(status, 0) + 1
    return {
        "schema": "datapulse/pro/bulk-verification/v2",
        "scope": "published_observations",
        "semantic_truth_claimed": False,
        "snapshot_checked_at": health.get("checked_at"),
        "health_schema": health.get("schema"),
        "requested_count": len(dataset_ids),
        "unique_requested_count": len(dict.fromkeys(dataset_ids)),
        "published_row_count": len(results),
        "published_observation_count": observed,
        "freshness_classified_count": classified,
        "unprobed_count": unprobed,
        "unknown_freshness_count": unknown,
        "verified_count": observed,
        "verified_count_scope": "published_observations_with_projectable_evidence",
        "receipt_scope": "expected_references_only",
        "receipts_retrieved_count": 0,
        "evidence_structurally_validated_count": 0,
        "receipt_content_matched_count": 0,
        "cryptographically_authenticated_count": 0,
        "error_count": len(errors),
        "summary": {"by_status": dict(sorted(counts.items())), "with_receipt_digest": sum(bool(record["receipt_digest"]) for record in results)},
        "errors": errors,
        "results": results,
    }


PRO_V2_SCOPE = (
    "Read-only v2 uses published DataPulse observations. Unprobed rows have a null receipt_digest "
    "and count toward published_row_count but are excluded from verified_count. "
    "Receipt URLs are expected references only. No upstream fetch, receipt retrieval, "
    "content comparison or authentication occurs. No semantic truth is asserted."
)


@pro_mcp.tool(
    title="Bulk Verify Datasets",
    description=PRO_V2_SCOPE,
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def bulk_verify_datasets(
    dataset_ids: Annotated[list[str], Field(min_length=1, max_length=50, description="Dataset IDs to verify.")],
) -> dict[str, Any]:
    return await _pro_verification_payload(dataset_ids)


@pro_mcp.tool(
    title="Export Evidence Report",
    description=PRO_V2_SCOPE + " report_sha256 checks report integrity only.",
    icons=TOOL_ICONS,
    annotations=READ_ONLY_TOOL_ANNOTATIONS,
    meta=TOOL_META,
)
async def export_evidence_report(
    dataset_ids: Annotated[list[str], Field(min_length=1, max_length=50, description="Dataset IDs to include.")],
    title: Annotated[str, Field(max_length=120, description="Optional short report title, e.g. 'Q4 CPI source audit'.")] | None = None,
) -> dict[str, Any]:
    payload = await _pro_verification_payload(dataset_ids)
    report = {
        "schema": "datapulse/pro/evidence-report/v2",
        "title": (title or "").strip() or "DataPulse evidence report",
        **{key: value for key, value in payload.items() if key not in {"schema", "results"}},
        "datasets": payload["results"],
        "note": "Aggregates published DataPulse observations and per-dataset receipt references; it is not a new signature and does not assert that a publisher's data is semantically true or fit for purpose. Recompute report_sha256 over the canonical JSON of this report with report_sha256 omitted.",
    }
    report["report_sha256"] = "sha256:" + hashlib.sha256(_canonical_json(report)).hexdigest()
    return report


@mcp.resource(
    "datapulse://index",
    description=(
        "Read first; lightweight list of all DataPulse dataset ids with current "
        "status, title, source, licence, and namespace."
    ),
    mime_type="application/json",
)
async def dataset_index() -> str:
    """Return the lightweight live catalogue index as JSON."""
    manifest, health = await _load_catalogue()
    health_records = _health_by_id(health)
    index = [
        {
            "id": entry["id"],
            "status": health_records.get(entry["id"], {}).get("status", "unknown"),
            "title": entry["name"],
            "source": entry["source"],
            "licence": entry["licence"],
            "namespace": entry.get("namespace", "other"),
        }
        for entry in manifest.get("datasets", [])
    ]
    return json.dumps(index, ensure_ascii=False)


@mcp.resource(
    "datapulse://anomalies",
    description=(
        "Datasets flagged by the latest published anomaly detection, ranked by "
        "severity with pipeline-computed evidence."
    ),
    mime_type="application/json",
)
async def anomaly_resource() -> str:
    """Return all current anomaly results as a JSON array."""
    catalogue, trends = await gather(_load_catalogue(), _load_trends())
    manifest, health = catalogue
    return json.dumps(
        _anomaly_results(manifest, health, trends),
        ensure_ascii=False,
    )


@mcp.resource(
    "datapulse://trends",
    description=(
        "Published per-dataset freshness trends and publish-reliability evidence, "
        "including methodology and aggregate counts."
    ),
    mime_type="application/json",
)
async def trend_resource() -> str:
    """Return the complete published trend artifact as JSON."""
    return json.dumps(await _load_trends(), ensure_ascii=False)


@mcp.resource(
    "datapulse://reliability",
    description=(
        "Live count of DataPulse datasets by evaluated publish-reliability grade; "
        "reliability is timeliness, not uptime."
    ),
    mime_type="application/json",
)
async def reliability_summary() -> str:
    """Return the published reliability-grade count object."""
    trends = await _load_trends()
    return json.dumps(
        trends["summary"]["by_reliability_grade"],
        ensure_ascii=False,
    )


@mcp.resource(
    "datapulse://drift",
    description=(
        "Published per-dataset schema and record-count drift evidence, including "
        "methodology and aggregate verdict counts."
    ),
    mime_type="application/json",
)
async def drift_resource() -> str:
    """Return the complete published drift artifact as JSON."""
    return json.dumps(await _load_drift(), ensure_ascii=False)


@mcp.resource(
    "datapulse://reconciliation",
    description="Published cross-source reconciliation groups with pairwise count, date, status, tolerance, and verdict evidence.",
    mime_type="application/json",
)
async def reconciliation_resource() -> str:
    """Return the complete published reconciliation artifact as JSON."""
    return json.dumps(await _load_reconciliation(), ensure_ascii=False)


@mcp.resource(
    "datapulse://attestations",
    description="Latest signed probe attestation index and daily chain head.",
    mime_type="application/json",
)
async def attestation_resource() -> str:
    index, head, _ = await _load_attestations()
    return json.dumps({"index": index, "chain_head": head}, ensure_ascii=False)


@mcp.resource(
    "datapulse://licences",
    description="Live count of DataPulse datasets grouped by licence.",
    mime_type="application/json",
)
async def licence_summary() -> str:
    """Return a licence-to-dataset-count JSON object."""
    manifest = await _load_manifest()
    summary: dict[str, int] = {}
    for entry in manifest.get("datasets", []):
        licence = entry["licence"]
        summary[licence] = summary.get(licence, 0) + 1
    return json.dumps(summary, ensure_ascii=False, sort_keys=True)


@mcp.resource(
    "datapulse://citation/{dataset_id}",
    description=(
        "Canonical evidence-bound citation for one exact DataPulse dataset id. Cite identity, "
        "source/evidence URL, observed-at, DataPulse status/verdict, licence/attribution, and "
        "receipt/evidence digest when available. Stale, discontinued, unreachable, degraded, and "
        "unknown-freshness cannot support a currentness claim; unknown-freshness needs abstention "
        "or an explicitly qualified answer."
    ),
    mime_type="application/json",
)
async def citation_resource(dataset_id: str) -> str:
    """Return one citation object derived only from the published catalogue and health row."""
    manifest, health = await _load_catalogue()
    entry = next(
        (item for item in manifest.get("datasets", []) if item.get("id") == dataset_id),
        None,
    )
    if entry is None:
        raise ValueError(f"Unknown dataset id: {dataset_id}")

    health_record = _health_by_id(health).get(dataset_id)
    if health_record is None:
        raise ValueError(f"Dataset has no published health row: {dataset_id}")
    canonical_evidence = canonical_evidence_row(health_record, entry)
    receipt_digest = _published_receipt_digest(health_record, entry)
    status = health_record.get("status")
    verdict = {
        "fresh": "USE",
        "aging": "WARN",
        "unknown-freshness": "WARN",
        "reference": "REFERENCE-USE",
    }.get(status, "STOP")
    return json.dumps(
        {
            "schema": "datapulse/v1/citation",
            "dataset_id": dataset_id,
            "evidence_url": f"https://www.data-pulse.my/data/{dataset_id}.md",
            "receipt_evidence_url": f"{DATA_BASE}/data/{dataset_id}.receipt.evidence.json",
            "receipt_digest": receipt_digest,
            "observed_at": health_record.get("last_checked"),
            "source_url": entry.get("url"),
            "status": status,
            "methodology_version": health.get("methodology_version"),
            "licence": entry.get("licence"),
            "fingerprint": health_record.get("first_row_hash") or health_record.get("schema_fingerprint"),
            "datapulse_verdict": verdict,
            "limitations": (
                "DataPulse observes source conditions; it does not certify substantive truth, "
                "legal compliance, or regulatory outcomes."
            ),
            "citation_guidance": (
                "Cite dataset_id, source_url or evidence_url, observed_at, status or "
                "datapulse_verdict, licence/attribution, and a receipt/evidence digest when available."
            ),
        },
        ensure_ascii=False,
    )


@mcp.resource(
    "datapulse://{dataset_id}",
    description="Full published manifest entry for one exact DataPulse dataset id.",
    mime_type="application/json",
)
async def dataset_resource(dataset_id: str) -> str:
    """Return one on-demand manifest entry without adding inferred fields."""
    manifest = await _load_manifest()
    entry = next(
        (item for item in manifest.get("datasets", []) if item.get("id") == dataset_id),
        None,
    )
    if entry is None:
        raise ValueError(f"Unknown dataset id: {dataset_id}")
    return json.dumps(entry, ensure_ascii=False)


# Capture completion after every route, tool and resource has been registered,
# including when this module is executed directly and mcp.run() never returns.
PROCESS_LOADED_AT = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


if __name__ == "__main__":
    # Stateless: this read-only server holds nothing per client, yet the SDK kept
    # a session table capped at 10 000 that crawlers filled and never drained
    # (they never send DELETE). It first hit the cap on 2026-10-30 and refused
    # every new client with 503 "Too many open sessions" — 11 308 refusals in
    # three days. A restart is a repair, not a fix; do not raise the cap instead.
    if _pro_mode_enabled():
        pro_mcp.run(
            transport="http",
            host=MCP_HOST,
            port=MCP_PORT,
            middleware=HTTP_MIDDLEWARE,
            stateless_http=True,
        )
    else:
        mcp.run(
            transport="http",
            host=MCP_HOST,
            port=MCP_PORT,
            middleware=HTTP_MIDDLEWARE,
            stateless_http=True,
        )
