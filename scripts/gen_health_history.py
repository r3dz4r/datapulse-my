#!/usr/bin/env python3
"""Upsert per-dataset health observations and compact expired raw history."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

try:  # imported as scripts.gen_health_history (tests)
    from scripts.artifact_modes import FILE_MODE, ensure_directory, replace_file
except ImportError:  # executed directly: scripts/ is on sys.path
    from artifact_modes import FILE_MODE, ensure_directory, replace_file

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SNAPSHOT = ROOT / "health/latest.json"
DEFAULT_MANIFEST = ROOT / "datapulse.json"
DEFAULT_HISTORY = ROOT / "health/history.jsonl"
DEFAULT_DAILY = ROOT / "health/history_daily.json"
DEFAULT_ARCHIVES_DIR = Path.home() / "runtime/datapulse-history"
ARCHIVES_ENVIRONMENT_VARIABLE: Final[str] = "DATAPULSE_ARCHIVES_DIR"
DEFAULT_RETENTION_DAYS = 7
DAILY_DETAIL_DAYS = 30
DAILY_RETENTION_DAYS = 180
DAILY_SCHEMA = "datapulse/v1/health-history-daily"
PROBE_COUNTS_SCHEMA = "datapulse/v1/probe-counts"
PROBE_COUNTS_WINDOW_DAYS = 14
# The newest observation the ledger proves must be this recent, or a window is
# not complete: a stale or truncated snapshot proves nothing about the present.
PROBE_COUNTS_MAX_OBSERVATION_LAG = timedelta(hours=36)
STATUSES = (
    "fresh",
    "aging",
    "stale",
    "discontinued",
    "degraded",
    "browser-dependent",
    "unreachable",
    "unknown",
    "unknown-freshness",
    "reference",
)
PROBE_OUTCOMES = ("success", "error", "timeout")
HISTORY_FIELDS = (
    "dataset_id",
    "observed_at",
    "cycle",
    "status",
    "freshness_signal",
    "last_modified",
    "content_date",
    "record_count",
    "record_count_estimated",
    "http_status",
    "latency_ms",
    "probe_outcome",
    "message",
)
TIMEOUT_PATTERN = re.compile(r"timed?\s*out|timeout", re.IGNORECASE)
CYCLE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


def resolve_archives_dir(explicit: Path | str | None = None) -> Path:
    """Resolve the archive root: explicit argument, then env var, then today's default.

    The observer runs under a different HOME from the operator, so a
    ``Path.home()``-only default silently points the monthly archive at an empty
    directory. ``DATAPULSE_ARCHIVES_DIR`` is the same override ``generate.sh``
    already handles; when it is unset the result is byte-identical to the
    previous default.
    """
    if explicit is not None:
        return Path(explicit)
    from_environment = os.environ.get(ARCHIVES_ENVIRONMENT_VARIABLE)
    if from_environment:
        return Path(from_environment)
    return DEFAULT_ARCHIVES_DIR


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def parse_datetime(value: str, *, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO 8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} is not a valid ISO 8601 timestamp: {value}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a UTC offset")
    return parsed


def read_snapshot(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read valid health snapshot {path}: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("datasets"), list):
        raise ValueError("health snapshot must contain a datasets array")
    parse_datetime(payload.get("checked_at"), field="checked_at")
    return payload


def infer_probe_outcome(row: dict[str, Any]) -> str:
    explicit = row.get("probe_outcome")
    if explicit in PROBE_OUTCOMES:
        return explicit
    message = row.get("message")
    if isinstance(message, str) and TIMEOUT_PATTERN.search(message):
        return "timeout"
    http_status = row.get("http_status")
    if (
        isinstance(http_status, int)
        and not isinstance(http_status, bool)
        and 200 <= http_status < 300
    ):
        return "success"
    return "error"


def probed_at(row: dict[str, Any]) -> str | None:
    """Return when this dataset was itself last probed, in UTC, or None.

    A health snapshot carries every catalogued dataset on every cycle, but only
    the datasets that were due were probed in that cycle; the rest are carried
    forward with their own ``last_checked``. ``observed_at`` is the snapshot's
    time, so it cannot tell a fresh probe from a carried-forward row. This field
    can, and probe counts are built from it.
    """
    value = row.get("last_checked")
    if not isinstance(value, str):
        return None
    try:
        parsed = parse_datetime(value, field="last_checked")
    except ValueError:
        return None
    return parsed.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def observation(
    row: dict[str, Any],
    *,
    observed_at: str,
    cycle: str,
    catalog_entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    dataset_id = row.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id:
        raise ValueError("every health row must have a non-empty dataset_id")
    status = row.get("status", "unknown")
    if status not in STATUSES:
        raise ValueError(f"{dataset_id}: unsupported status {status!r}")

    record_count = row.get("record_count")
    if not isinstance(record_count, (int, float)) or isinstance(record_count, bool):
        record_count = None
    http_status = row.get("http_status")
    if not isinstance(http_status, int) or isinstance(http_status, bool):
        http_status = None
    latency_ms = row.get("latency_ms")
    if not isinstance(latency_ms, (int, float)) or isinstance(latency_ms, bool):
        latency_ms = None
    message = row.get("message")
    if not isinstance(message, str) or not message:
        message = None

    values = {
        "dataset_id": dataset_id,
        "observed_at": observed_at,
        "cycle": cycle,
        "status": status,
        "freshness_signal": row.get("freshness_signal"),
        "last_modified": row.get("last_modified"),
        "content_date": row.get("content_freshness_date"),
        "record_count": record_count,
        "record_count_estimated": row.get("record_count_estimated") is True,
        "http_status": http_status,
        "latency_ms": latency_ms,
        "probe_outcome": infer_probe_outcome(row),
        "message": message,
    }
    result = {field: values[field] for field in HISTORY_FIELDS}
    entry = catalog_entry or {}
    optional = {
        "probed_at": probed_at(row),
        "name": entry.get("name") or row.get("name"),
        "url": entry.get("url") or row.get("url"),
        "shape_hash": row.get("first_row_hash"),
        "column_count": (
            row.get("column_count") if is_number(row.get("column_count")) else None
        ),
    }
    if "anomaly_detected" in row:
        optional["anomaly_detected"] = row.get("anomaly_detected") is True
    result.update({key: value for key, value in optional.items() if value is not None})
    return result


def snapshot_observations(
    snapshot: dict[str, Any],
    cycle: str,
    catalog_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if not CYCLE_PATTERN.fullmatch(cycle):
        raise ValueError("cycle must use YYYY-MM-DDTHH:MM")
    observed_at = snapshot["checked_at"]
    rows = [
        observation(
            row,
            observed_at=observed_at,
            cycle=cycle,
            catalog_entry=(catalog_by_id or {}).get(row.get("dataset_id")),
        )
        for row in snapshot["datasets"]
        if isinstance(row, dict)
    ]
    keys = [(row["dataset_id"], row["cycle"]) for row in rows]
    if len(rows) != len(snapshot["datasets"]):
        raise ValueError("every datasets entry must be an object")
    if len(set(keys)) != len(keys):
        raise ValueError("health snapshot contains duplicate dataset IDs")
    return rows


def read_history(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    line_number = 0
    try:
        with path.open(encoding="utf-8") as history_file:
            for line_number, line in enumerate(history_file, start=1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("line is not a JSON object")
                if not isinstance(row.get("dataset_id"), str) or not isinstance(
                    row.get("cycle"), str
                ):
                    raise ValueError("line has no dataset_id/cycle key")
                parse_datetime(row.get("observed_at"), field="observed_at")
                rows.append(row)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"invalid history {path} at line {line_number}: {exc}") from exc
    return rows


def upsert_history(
    prior: list[dict[str, Any]], current: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    by_key = {(row["dataset_id"], row["cycle"]): row for row in prior}
    by_key.update({(row["dataset_id"], row["cycle"]): row for row in current})
    return sorted(
        by_key.values(),
        key=lambda row: (
            parse_datetime(row["observed_at"], field="observed_at").astimezone(UTC),
            row["cycle"],
            row["dataset_id"],
        ),
    )


def write_upserted_history(path: Path, current: list[dict[str, Any]]) -> int:
    """Upsert and globally sort history with a disk-backed index.

    The output is still ordered by UTC observation, cycle, and dataset ID; only
    the intermediate key map and sort run moved off the process heap.
    """
    with tempfile.TemporaryDirectory(prefix="datapulse-history-") as temporary:
        database = sqlite3.connect(Path(temporary) / "history.sqlite3")
        try:
            database.execute(
                "CREATE TABLE rows (dataset_id TEXT, cycle TEXT, observed_utc TEXT, "
                "payload TEXT, PRIMARY KEY (dataset_id, cycle))"
            )

            def insert(row: dict[str, Any]) -> None:
                observed = parse_datetime(row["observed_at"], field="observed_at").astimezone(UTC)
                database.execute(
                    "INSERT OR REPLACE INTO rows VALUES (?, ?, ?, ?)",
                    (
                        row["dataset_id"],
                        row["cycle"],
                        observed.isoformat(),
                        json.dumps(row, ensure_ascii=False, separators=(",", ":")),
                    ),
                )

            line_number = 0
            if path.exists():
                try:
                    with path.open(encoding="utf-8") as history_file:
                        for line_number, line in enumerate(history_file, start=1):
                            if not line.strip():
                                continue
                            row = json.loads(line)
                            if not isinstance(row, dict):
                                raise ValueError("line is not a JSON object")
                            if not isinstance(row.get("dataset_id"), str) or not isinstance(row.get("cycle"), str):
                                raise ValueError("line has no dataset_id/cycle key")
                            insert(row)
                except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    raise ValueError(f"invalid history {path} at line {line_number}: {exc}") from exc
            for row in current:
                insert(row)
            database.commit()

            ensure_directory(path.parent)
            descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
            try:
                os.fchmod(descriptor, FILE_MODE)
                with os.fdopen(descriptor, "w", encoding="utf-8") as output:
                    count = 0
                    for (payload,) in database.execute("SELECT payload FROM rows ORDER BY observed_utc, cycle, dataset_id"):
                        output.write(payload + "\n")
                        count += 1
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary_name, path)
            except BaseException:
                try:
                    os.unlink(temporary_name)
                except OSError:
                    pass
                raise
            return count
        finally:
            database.close()


def _utc_iso(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return parse_datetime(value, field="probed_at").astimezone(UTC).isoformat()
    except ValueError:
        return None


def read_probe_ledger(path: Path | None) -> dict[str, Any] | None:
    """Read the retained ledger from a prior probe-count artifact, or None.

    A missing, unreadable or pre-ledger artifact proves no coverage, so it is
    treated as absent rather than as an empty-but-complete ledger.
    """
    if path is None or not path.exists():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        ledger = document["ledger"]
        covers_from = _utc_iso(ledger["covers_from"])
        generated = _utc_iso(document["generated_at"])
        if covers_from is None or generated is None:
            return None
        parsed: dict[str, dict[str, set[str]]] = {"probes": {}, "unattributed": {}}
        for key in parsed:
            for dataset_id, values in ledger.get(key, {}).items():
                parsed[key][dataset_id] = {
                    iso for iso in (_utc_iso(value) for value in values) if iso is not None
                }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    covers_to = _utc_iso(ledger.get("covers_to"))  # absent in pre-covers_to ledgers
    return {
        "covers_from": covers_from,
        "covers_to": covers_to,
        "generated_at": generated,
        **parsed,
    }


def probe_counts_document(
    database: sqlite3.Connection,
    *,
    now: datetime,
    prior: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Count each dataset's own probes for the windows the attestation signs.

    A probe is one distinct ``probed_at`` (the dataset's ``last_checked``) whose
    time falls inside the window. Counting history rows instead would count
    snapshot cycles, which every dataset shares, so a dataset that has not been
    probed for months would sign the same counts as one probed every cycle.

    The distinct probe times of the 14-day window are kept in a ledger written
    with the counts. Each run merges the prior ledger with the rows it can see,
    deduplicates, and prunes entries older than the cutoff, so compaction
    dropping raw rows (retention is shorter than the window) loses nothing and
    repeated or overlapping runs cannot double-count.

    A window is only counted when the ledger proves coverage back to its
    cutoff: ``ledger.covers_from`` is the earliest instant the evidence is
    known complete from. Without a prior ledger that is the oldest row seen; a
    prior ledger is extended only when the rows overlap its generation time.
    An unproven window is null for every dataset rather than a partial count.
    ``ledger.covers_to`` is the newest observation proven; a window is complete
    only if it is also within ``PROBE_COUNTS_MAX_OBSERVATION_LAG`` of now, so a
    stale or empty snapshot never reads as complete zero counts.
    Null is also kept for a dataset whose window holds a row with no
    ``probed_at`` (history written before the field existed, or a snapshot row
    without ``last_checked``); that also marks the whole window incomplete.
    """
    now_utc = now.astimezone(UTC)
    windows = {
        "d1": now_utc - timedelta(days=1),
        "d14": now_utc - timedelta(days=PROBE_COUNTS_WINDOW_DAYS),
    }
    cutoff_14 = windows["d14"]
    probes: dict[str, set[str]] = {}
    unattributed: dict[str, set[str]] = {}
    oldest_row: datetime | None = None
    newest_row: datetime | None = None
    if prior is not None:
        for target, key in ((probes, "probes"), (unattributed, "unattributed")):
            for dataset_id, values in prior[key].items():
                target[dataset_id] = {
                    iso for iso in values if datetime.fromisoformat(iso) >= cutoff_14
                }
    for dataset_id, observed_utc, payload in database.execute(
        "SELECT dataset_id, observed_utc, payload FROM rows ORDER BY dataset_id, observed_utc"
    ):
        seen = probes.setdefault(dataset_id, set())
        unseen = unattributed.setdefault(dataset_id, set())
        observed = datetime.fromisoformat(observed_utc)
        if oldest_row is None or observed < oldest_row:
            oldest_row = observed
        if newest_row is None or observed > newest_row:
            newest_row = observed
        probed_iso = _utc_iso(json.loads(payload).get("probed_at"))
        if probed_iso is None:
            if observed >= cutoff_14:
                unseen.add(observed.isoformat())
        elif datetime.fromisoformat(probed_iso) >= cutoff_14:
            seen.add(probed_iso)
    # Coverage: bridge the prior ledger only when this run's rows overlap it.
    covers_from = oldest_row
    covers_to = newest_row
    if prior is not None:
        prior_from = datetime.fromisoformat(prior["covers_from"])
        prior_to = datetime.fromisoformat(prior["covers_to"]) if prior.get("covers_to") else None
        prior_generated = datetime.fromisoformat(prior["generated_at"])
        if oldest_row is None:
            covers_from = prior_from
            covers_to = prior_to
        elif oldest_row <= prior_generated:
            covers_from = min(prior_from, oldest_row)
            if prior_to is not None and (covers_to is None or prior_to > covers_to):
                covers_to = prior_to
    if covers_from is not None and covers_from < cutoff_14:
        covers_from = cutoff_14  # older proof is equivalent; keep the field bounded
    fresh_enough = covers_to is not None and covers_to >= now_utc - PROBE_COUNTS_MAX_OBSERVATION_LAG
    coverage = {
        name: fresh_enough and covers_from is not None and covers_from <= cutoff
        for name, cutoff in windows.items()
    }
    dataset_gaps: dict[str, set[str]] = {
        dataset_id: {
            name
            for name, cutoff in windows.items()
            if any(datetime.fromisoformat(iso) >= cutoff for iso in unattributed.get(dataset_id, ()))
        }
        for dataset_id in probes
    }
    # The flag must agree with the per-dataset nulls: any unattributed gap in a
    # window makes that window incomplete, not just that dataset's count.
    complete = {
        name: coverage[name] and not any(name in gaps for gaps in dataset_gaps.values())
        for name in windows
    }
    counts: dict[str, dict[str, int | None]] = {}
    ledger_unattributed: dict[str, list[str]] = {}
    for dataset_id in sorted(probes):
        gaps = dataset_gaps[dataset_id]
        counts[dataset_id] = {
            name: None
            if name in gaps or not coverage[name]
            else sum(1 for iso in probes[dataset_id] if datetime.fromisoformat(iso) >= windows[name])
            for name in ("d1", "d14")
        }
        if unattributed.get(dataset_id):
            ledger_unattributed[dataset_id] = sorted(unattributed[dataset_id])
    return {
        "schema": PROBE_COUNTS_SCHEMA,
        "generated_at": now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "window_days": PROBE_COUNTS_WINDOW_DAYS,
        "counts": counts,
        "window_complete": complete,
        "ledger": {
            "covers_from": covers_from.isoformat() if covers_from is not None else None,
            "covers_to": covers_to.isoformat() if covers_to is not None else None,
            "complete": complete,
            "probes": {
                dataset_id: sorted(values) for dataset_id, values in sorted(probes.items()) if values
            },
            "unattributed": ledger_unattributed,
        },
    }


def compact_upserted_history(
    path: Path,
    current: list[dict[str, Any]],
    daily_path: Path,
    *,
    retention_days: int,
    archives_dir: Path,
    now: datetime,
    probe_counts_path: Path | None = None,
) -> tuple[dict[str, Any], int, int, int, dict[str, Any]]:
    """Compact an upserted history without retaining its raw rows in memory."""
    cutoff = now - timedelta(days=retention_days)
    daily, compacted_cycles = read_daily(daily_path)
    with tempfile.TemporaryDirectory(prefix="datapulse-history-") as temporary:
        database = sqlite3.connect(Path(temporary) / "history.sqlite3")
        try:
            database.execute(
                "CREATE TABLE rows (dataset_id TEXT, cycle TEXT, observed_utc TEXT, "
                "observed_date TEXT, payload TEXT, PRIMARY KEY (dataset_id, cycle))"
            )

            def insert(row: dict[str, Any]) -> None:
                observed = parse_datetime(row["observed_at"], field="observed_at").astimezone(UTC)
                database.execute(
                    "INSERT OR REPLACE INTO rows VALUES (?, ?, ?, ?, ?)",
                    (
                        row["dataset_id"], row["cycle"], observed.isoformat(),
                        observed.date().isoformat(),
                        json.dumps(row, ensure_ascii=False, separators=(",", ":")),
                    ),
                )

            line_number = 0
            if path.exists():
                try:
                    with path.open(encoding="utf-8") as history_file:
                        for line_number, line in enumerate(history_file, start=1):
                            if not line.strip():
                                continue
                            row = json.loads(line)
                            if not isinstance(row, dict):
                                raise ValueError("line is not a JSON object")
                            if not isinstance(row.get("dataset_id"), str) or not isinstance(row.get("cycle"), str):
                                raise ValueError("line has no dataset_id/cycle key")
                            insert(row)
                except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    raise ValueError(f"invalid history {path} at line {line_number}: {exc}") from exc
            for row in current:
                insert(row)
            database.commit()

            expired = "observed_utc < ?"
            expired_count = database.execute(
                f"SELECT COUNT(*) FROM rows WHERE {expired}", (cutoff.isoformat(),)
            ).fetchone()[0]
            newly_expired_cycles: set[str] = set()
            archived_count = 0
            archives: dict[str, tuple[Any, gzip.GzipFile]] = {}
            try:
                for cycle, observed_date, payload in database.execute(
                    f"SELECT cycle, observed_date, payload FROM rows WHERE {expired} "
                    "ORDER BY observed_utc, cycle, dataset_id", (cutoff.isoformat(),)
                ):
                    if cycle in compacted_cycles:
                        continue
                    newly_expired_cycles.add(cycle)
                    archived_count += 1
                    month = observed_date[:7]
                    archive = archives.get(month)
                    if archive is None:
                        ensure_directory(archives_dir)
                        stream = (archives_dir / f"health-{month}.jsonl.gz").open("ab")
                        archive = (stream, gzip.GzipFile(fileobj=stream, mode="ab"))
                        archives[month] = archive
                    archive[1].write((payload + "\n").encode("utf-8"))
            finally:
                for stream, archive in archives.values():
                    archive.close()
                    stream.close()
            for month in archives:
                os.chmod(archives_dir / f"health-{month}.jsonl.gz", FILE_MODE)

            expired_groups = database.execute(
                f"SELECT dataset_id, observed_date FROM rows WHERE {expired} "
                "GROUP BY dataset_id, observed_date ORDER BY dataset_id, observed_date",
                (cutoff.isoformat(),),
            ).fetchall()
            for dataset_id, observed_date in expired_groups:
                group = []
                for cycle, payload in database.execute(
                    f"SELECT cycle, payload FROM rows WHERE {expired} AND dataset_id=? "
                    "AND observed_date=? ORDER BY observed_utc, cycle, dataset_id",
                    (cutoff.isoformat(), dataset_id, observed_date),
                ):
                    if cycle not in compacted_cycles:
                        group.append(json.loads(payload))
                if not group:
                    continue
                key = (dataset_id, observed_date)
                aggregate = aggregate_rows(group)
                daily[key] = merge_aggregates(daily[key], aggregate) if key in daily else aggregate
            compacted_cycles.update(newly_expired_cycles)
            recent_cutoff = (now.date() - timedelta(days=DAILY_DETAIL_DAYS)).isoformat()
            retention_cutoff = (now.date() - timedelta(days=DAILY_RETENTION_DAYS)).isoformat()
            newest_older: dict[str, str] = {}
            for dataset_id, day in daily:
                if retention_cutoff <= day < recent_cutoff:
                    newest_older[dataset_id] = max(day, newest_older.get(dataset_id, day))
            aggregates = []
            for (dataset_id, day), row in sorted(daily.items()):
                if day < retention_cutoff:
                    continue
                if day < recent_cutoff:
                    row = row.copy()
                    row.pop("latest_successful_observation", None)
                    if day != newest_older[dataset_id]:
                        row.pop("latest_observation", None)
                        row.pop("latest_successful_evaluable_observation", None)
                aggregates.append(row)
            document = {
                "schema": DAILY_SCHEMA,
                "retention_days": retention_days,
                "compacted_cycles": sorted(cycle for cycle in compacted_cycles if cycle[:10] >= retention_cutoff),
                "aggregates": aggregates,
            }

            ensure_directory(path.parent)
            descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
            try:
                os.fchmod(descriptor, FILE_MODE)
                with os.fdopen(descriptor, "w", encoding="utf-8") as output:
                    retained = 0
                    for (payload,) in database.execute(
                        "SELECT payload FROM rows WHERE observed_utc >= ? "
                        "ORDER BY observed_utc, cycle, dataset_id", (cutoff.isoformat(),)
                    ):
                        output.write(payload + "\n")
                        retained += 1
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary_name, path)
            except BaseException:
                try:
                    os.unlink(temporary_name)
                except OSError:
                    pass
                raise
            probe_counts = probe_counts_document(
                database, now=now, prior=read_probe_ledger(probe_counts_path)
            )
            return document, retained, expired_count, archived_count, probe_counts
        finally:
            database.close()


def empty_distribution(names: tuple[str, ...]) -> dict[str, int]:
    return dict.fromkeys(names, 0)


def read_daily(
    path: Path,
) -> tuple[dict[tuple[str, str], dict[str, Any]], set[str]]:
    if not path.exists():
        return {}, set()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read valid daily history {path}: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("schema") != DAILY_SCHEMA:
        raise ValueError(f"daily history {path} has an unsupported schema")
    aggregates = payload.get("aggregates")
    if not isinstance(aggregates, list):
        raise ValueError(f"daily history {path} must contain an aggregates array")
    compacted_cycles = payload.get("compacted_cycles", [])
    if not isinstance(compacted_cycles, list) or not all(
        isinstance(cycle, str) for cycle in compacted_cycles
    ):
        raise ValueError(f"daily history {path} has an invalid compacted_cycles index")
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    for aggregate in aggregates:
        if not isinstance(aggregate, dict):
            raise ValueError("daily aggregate must be an object")
        dataset_id, day = aggregate.get("dataset_id"), aggregate.get("date")
        if not isinstance(dataset_id, str) or not isinstance(day, str):
            raise ValueError("daily aggregate must have dataset_id and date")
        indexed[(dataset_id, day)] = aggregate
    return indexed, set(compacted_cycles)


def _numeric_summary(values: list[int | float]) -> dict[str, Any]:
    if not values:
        return {"min": None, "mean": None, "max": None, "samples": 0, "sum": 0}
    total = sum(values)
    return {
        "min": min(values),
        "mean": round(total / len(values), 3),
        "max": max(values),
        "samples": len(values),
        "sum": total,
    }


def _mean_summary(values: list[int | float]) -> dict[str, Any]:
    summary = _numeric_summary(values)
    return {key: summary[key] for key in ("mean", "samples", "sum")}


EVIDENCE_FIELDS = (
    "observed_at", "cycle", "status", "freshness_signal", "last_modified",
    "content_date", "record_count", "latency_ms", "probe_outcome", "message",
    "shape_hash", "column_count", "anomaly_detected", "probed_at",
)


def evidence_row(row: dict[str, Any]) -> dict[str, Any]:
    """Keep one real observation; omitted fields remain absent evidence."""
    return {field: row[field] for field in EVIDENCE_FIELDS if field in row}


def _observed_key(row: dict[str, Any]) -> datetime:
    return parse_datetime(row["observed_at"], field="observed_at").astimezone(UTC)


def _freshness_evaluable(row: dict[str, Any]) -> bool:
    if row.get("probe_outcome") != "success":
        return False
    observed = _observed_key(row)
    for field in ("last_modified", "content_date"):
        value = row.get(field)
        if isinstance(value, str):
            try:
                timestamp = (
                    parse_datetime(f"{value}T00:00:00+00:00", field=field)
                    if len(value) == 10
                    else parse_datetime(value, field=field)
                )
                if timestamp.astimezone(UTC) <= observed:
                    return True
            except ValueError:
                continue
    return False


def _latest_evidence(rows: list[dict[str, Any]], predicate: Any) -> dict[str, Any] | None:
    eligible = [row for row in rows if predicate(row)]
    return evidence_row(max(eligible, key=_observed_key)) if eligible else None


def aggregate_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    first = min(rows, key=_observed_key)
    last = max(rows, key=_observed_key)
    statuses = Counter(row["status"] for row in rows)
    outcomes = Counter(row["probe_outcome"] for row in rows)
    counts = [
        row["record_count"]
        for row in rows
        if isinstance(row.get("record_count"), (int, float))
        and not isinstance(row.get("record_count"), bool)
    ]
    latencies = [
        row["latency_ms"]
        for row in rows
        if isinstance(row.get("latency_ms"), (int, float))
        and not isinstance(row.get("latency_ms"), bool)
    ]
    aggregate = {
        "dataset_id": first["dataset_id"],
        "date": parse_datetime(first["observed_at"], field="observed_at").date().isoformat(),
        "first_observed_at": first["observed_at"],
        "last_observed_at": last["observed_at"],
        "observations": len(rows),
        "status_distribution": {name: statuses[name] for name in STATUSES},
        "probe_outcome_distribution": {
            name: outcomes[name] for name in PROBE_OUTCOMES
        },
        "availability_percent": round(100 * outcomes["success"] / len(rows), 3),
        "record_count": _numeric_summary(counts),
        "latency_ms": _mean_summary(latencies),
    }
    aggregate["latest_observation"] = evidence_row(last)
    aggregate["latest_successful_observation"] = _latest_evidence(
        rows, lambda row: row.get("probe_outcome") == "success"
    )
    aggregate["latest_successful_evaluable_observation"] = _latest_evidence(
        rows, _freshness_evaluable
    )
    return aggregate


def merge_aggregates(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    observations = old["observations"] + new["observations"]
    outcomes = {
        name: old["probe_outcome_distribution"].get(name, 0)
        + new["probe_outcome_distribution"].get(name, 0)
        for name in PROBE_OUTCOMES
    }
    statuses = {
        name: old["status_distribution"].get(name, 0)
        + new["status_distribution"].get(name, 0)
        for name in STATUSES
    }

    old_count, new_count = old["record_count"], new["record_count"]
    count_samples = old_count["samples"] + new_count["samples"]
    count_sum = old_count["sum"] + new_count["sum"]
    count_min_values = [
        value for value in (old_count["min"], new_count["min"]) if value is not None
    ]
    count_max_values = [
        value for value in (old_count["max"], new_count["max"]) if value is not None
    ]
    old_latency, new_latency = old["latency_ms"], new["latency_ms"]
    latency_samples = old_latency["samples"] + new_latency["samples"]
    latency_sum = old_latency["sum"] + new_latency["sum"]

    merged = {
        "dataset_id": old["dataset_id"],
        "date": old["date"],
        "first_observed_at": min(old["first_observed_at"], new["first_observed_at"]),
        "last_observed_at": max(old["last_observed_at"], new["last_observed_at"]),
        "observations": observations,
        "status_distribution": statuses,
        "probe_outcome_distribution": outcomes,
        "availability_percent": round(100 * outcomes["success"] / observations, 3),
        "record_count": {
            "min": min(count_min_values) if count_min_values else None,
            "mean": round(count_sum / count_samples, 3) if count_samples else None,
            "max": max(count_max_values) if count_max_values else None,
            "samples": count_samples,
            "sum": count_sum,
        },
        "latency_ms": {
            "mean": round(latency_sum / latency_samples, 3) if latency_samples else None,
            "samples": latency_samples,
            "sum": latency_sum,
        },
    }
    for field, predicate in (
        ("latest_observation", lambda row: True),
        ("latest_successful_observation", lambda row: row.get("probe_outcome") == "success"),
        ("latest_successful_evaluable_observation", _freshness_evaluable),
    ):
        candidates = [candidate for candidate in (old.get(field), new.get(field)) if isinstance(candidate, dict) and isinstance(candidate.get("observed_at"), str)]
        merged[field] = _latest_evidence(candidates, predicate)
    return merged


def compact_history(
    rows: list[dict[str, Any]],
    daily_path: Path,
    *,
    retention_days: int,
    archives_dir: Path,
    now: datetime,
) -> tuple[list[dict[str, Any]], dict[str, Any], int, int]:
    cutoff = now - timedelta(days=retention_days)
    retained: list[dict[str, Any]] = []
    expired: list[dict[str, Any]] = []
    for row in rows:
        observed = parse_datetime(row["observed_at"], field="observed_at")
        (expired if observed < cutoff else retained).append(row)

    daily, compacted_cycles = read_daily(daily_path)
    newly_expired = [row for row in expired if row["cycle"] not in compacted_cycles]
    archived_count = archive_rows(newly_expired, archives_dir)
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in newly_expired:
        day = parse_datetime(row["observed_at"], field="observed_at").date().isoformat()
        grouped.setdefault((row["dataset_id"], day), []).append(row)
    for key, group in grouped.items():
        aggregate = aggregate_rows(group)
        daily[key] = merge_aggregates(daily[key], aggregate) if key in daily else aggregate
    compacted_cycles.update(row["cycle"] for row in expired)

    document = {
        "schema": DAILY_SCHEMA,
        "retention_days": retention_days,
        "compacted_cycles": sorted(compacted_cycles),
        "aggregates": [daily[key] for key in sorted(daily)],
    }
    return retained, document, len(expired), archived_count


def archive_rows(rows: list[dict[str, Any]], archives_dir: Path) -> int:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        month = parse_datetime(row["observed_at"], field="observed_at").strftime("%Y-%m")
        grouped.setdefault(month, []).append(row)
    for month, month_rows in grouped.items():
        archive_path = archives_dir / f"health-{month}.jsonl.gz"
        ensure_directory(archives_dir)
        with gzip.open(archive_path, "ab") as archive:
            for row in month_rows:
                archive.write(
                    (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode(
                        "utf-8"
                    )
                )
        os.chmod(archive_path, FILE_MODE)
    return len(rows)


def atomic_write(path: Path, content: str) -> None:
    """Replace ``path`` atomically at mode 0644 so cross-identity readers can read it."""
    replace_file(path, content.encode("utf-8"))


def write_history(path: Path, rows: list[dict[str, Any]]) -> None:
    content = "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows
    )
    atomic_write(path, content)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=DEFAULT_SNAPSHOT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    parser.add_argument("--daily", type=Path, default=DEFAULT_DAILY)
    parser.add_argument(
        "--probe-counts",
        type=Path,
        default=None,
        help="probe-count artifact path (default: sibling of --history)",
    )
    parser.add_argument(
        "--archives-dir",
        type=Path,
        default=None,
        help=f"archive root (default: {ARCHIVES_ENVIRONMENT_VARIABLE} or {DEFAULT_ARCHIVES_DIR})",
    )
    parser.add_argument("--cycle", help="probe-cycle start as YYYY-MM-DDTHH:MM")
    parser.add_argument("--retention-days", type=int, default=DEFAULT_RETENTION_DAYS)
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--now", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.archives_dir = resolve_archives_dir(args.archives_dir)
    # A sibling of the history root keeps an overridden --history (as every test
    # uses) from writing the artifact into the repository tree.
    args.probe_counts = args.probe_counts or args.history.parent / "probe_counts.json"
    if args.retention_days < 1:
        raise SystemExit("--retention-days must be at least 1")
    try:
        snapshot = read_snapshot(args.snapshot)
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        catalog_by_id = {
            row["id"]: row
            for row in manifest.get("datasets", [])
            if isinstance(row, dict) and isinstance(row.get("id"), str)
        }
        cycle = args.cycle or snapshot["checked_at"][:16]
        current = snapshot_observations(snapshot, cycle, catalog_by_id)
        expired_count = 0
        archived_count = 0
        if args.compact:
            now = (
                parse_datetime(args.now, field="now")
                if args.now
                else datetime.now(UTC)
            )
            daily, raw_retained, expired_count, archived_count, probe_counts = compact_upserted_history(
                args.history,
                current,
                args.daily,
                retention_days=args.retention_days,
                archives_dir=args.archives_dir,
                now=now,
                probe_counts_path=args.probe_counts,
            )
            atomic_write(
                args.daily,
                json.dumps(daily, ensure_ascii=False, separators=(",", ":")) + "\n",
            )
            atomic_write(
                args.probe_counts,
                json.dumps(probe_counts, ensure_ascii=False, indent=2) + "\n",
            )
        else:
            raw_retained = write_upserted_history(args.history, current)
    except ValueError as exc:
        raise SystemExit(f"health history generation failed: {exc}") from exc

    print(
        f"Health history upserted {len(current)} observations for {cycle}; "
        f"{raw_retained} raw retained, {expired_count} compacted"
    )
    if archived_count:
        print(f"archived {archived_count} rows to {args.archives_dir}")


if __name__ == "__main__":
    main()
