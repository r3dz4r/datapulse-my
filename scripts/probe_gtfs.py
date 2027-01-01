#!/usr/bin/env python3
"""Probe GTFS static ZIPs and realtime vehicle-position protobuf feeds."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO, TypeVar

try:
    from scripts.shape_fingerprint import fingerprint_archive_member_headers
except ModuleNotFoundError:  # Direct script execution places scripts/ on sys.path.
    from shape_fingerprint import fingerprint_archive_member_headers


REQUIRED_STATIC_FILES = (
    "agency.txt",
    "stops.txt",
    "routes.txt",
    "trips.txt",
    "stop_times.txt",
    "calendar.txt",
)
MAX_UNCOMPRESSED_BYTES = 250_000_000
TEXT_ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")
TextResult = TypeVar("TextResult")


class GTFSTextEncodingError(ValueError):
    """A ZIP member could not be read with any supported text encoding."""


def _curl(args: list[str], timeout: int) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["curl", "--location", "--silent", "--show-error", "--max-time", str(timeout), *args],
        capture_output=True,
        check=False,
    )


def _header_value(headers: str, field: str) -> str | None:
    value = None
    prefix = f"{field}:".casefold()
    for line in headers.splitlines():
        if line.casefold().startswith(prefix):
            value = line.split(":", 1)[1].strip()
    return value


def _http_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = datetime.strptime(value, "%a, %d %b %Y %H:%M:%S %Z")
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def _base(dataset_id: str, url: str) -> dict[str, Any]:
    return {
        "dataset_id": dataset_id,
        "url": url,
        "request_url": url,
        "access_method": "direct curl",
    }


def _head(dataset_id: str, url: str, timeout: int) -> tuple[dict[str, Any], int]:
    result = _curl(
        [
            "--head",
            "--dump-header",
            "-",
            "--output",
            "/dev/null",
            "--write-out",
            "\n%{http_code}",
            "--",
            url,
        ],
        timeout,
    )
    output = result.stdout.decode("latin-1", errors="replace")
    header_text, _, status_text = output.rpartition("\n")
    try:
        status = int(status_text)
    except ValueError:
        status = 0
    content_length = _header_value(header_text, "content-length")
    details = _base(dataset_id, url) | {
        "http_status": status,
        "content_length": (
            int(content_length)
            if content_length and content_length.isdigit()
            else None
        ),
        "last_modified": _http_date(_header_value(header_text, "last-modified")),
    }
    return details, status


def _save_first_sample(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(payload)


def _read_text_member(
    archive: zipfile.ZipFile, member: str | zipfile.ZipInfo, read: Callable[[TextIO], TextResult]
) -> TextResult:
    # Reopen to discard the decoder and any partial result from the prior attempt.
    for encoding in TEXT_ENCODINGS:
        with archive.open(member) as raw, io.TextIOWrapper(raw, encoding=encoding, newline="") as text:
            try:
                return read(text)
            except UnicodeDecodeError:
                continue
    name = member.filename if isinstance(member, zipfile.ZipInfo) else member
    raise GTFSTextEncodingError(f"{name} could not be decoded as {', '.join(TEXT_ENCODINGS)}")


def _calendar_dates(text: TextIO) -> list[tuple[str, str]]:
    return [
        (row["start_date"], row["end_date"])
        for row in csv.DictReader(text)
        if row.get("start_date") and row.get("end_date")
    ]


def _archive_member_headers(archive: zipfile.ZipFile) -> list[tuple[str, str]]:
    """Read only CSV header lines; archive metadata and row values are ignored."""
    members = []
    for info in archive.infolist():
        if info.is_dir():
            continue
        header = _read_text_member(archive, info, lambda text: text.readline())
        members.append((info.filename, header))
    return members


def select_realtime_candidate(
    header_timestamp: int,
    vehicle_timestamps: list[int],
    response_timestamp: int,
) -> tuple[int, str | None, int]:
    """Return (timestamp, source, rejected_count) for the newest valid candidate.

    A candidate is valid when 0 < candidate <= response_timestamp. Header wins
    only ties; a newer valid vehicle timestamp overrides it.
    """
    candidates = []
    if header_timestamp:
        candidates.append((header_timestamp, "header"))
    candidates.extend((timestamp, "vehicle") for timestamp in vehicle_timestamps if timestamp)
    valid = [c for c in candidates if 0 < c[0] <= response_timestamp]
    rejected = len(candidates) - len(valid)
    if not valid:
        return 0, None, rejected
    best = max(c[0] for c in valid)
    source = "header" if (best, "header") in valid else "vehicle"
    return best, source, rejected


def select_realtime_timestamp(
    header_timestamp: int,
    vehicle_timestamps: list[int],
    *,
    now: datetime | None = None,
    response_timestamp: int | None = None,
) -> int:
    """Newest header/vehicle timestamp that is positive and not after the response clock."""
    if response_timestamp is None:
        response_timestamp = int((now or datetime.now(timezone.utc)).timestamp())
    return select_realtime_candidate(header_timestamp, vehicle_timestamps, response_timestamp)[0]


def check_gtfs_static_dataset(
    dataset_id: str, url: str, sample_path: Path, timeout: int
) -> dict[str, Any]:
    details, status = _head(dataset_id, url, timeout)
    if status < 200 or status >= 300:
        return details | {
            "status": "unreachable",
            "message": f"HTTP {status}" if status else "curl HEAD request failed",
        }

    response = _curl(["--fail", "--max-filesize", str(MAX_UNCOMPRESSED_BYTES), "--output", "-", "--write-out", "", "--", url], timeout)
    if response.returncode != 0:
        return details | {"status": "unreachable", "message": f"curl GET request failed (exit {response.returncode})"}
    payload = response.stdout
    _save_first_sample(sample_path, payload)
    details["content_length"] = len(payload)

    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            uncompressed_size = sum(item.file_size for item in archive.infolist())
            if uncompressed_size > MAX_UNCOMPRESSED_BYTES:
                raise ValueError(
                    f"uncompressed content exceeds {MAX_UNCOMPRESSED_BYTES} bytes"
                )
            names = set(archive.namelist())
            missing = [name for name in REQUIRED_STATIC_FILES if name not in names]
            if missing:
                raise ValueError(f"missing required files: {', '.join(missing)}")
            counts = {
                name.removesuffix(".txt"): _read_text_member(
                    archive, name, lambda text: max(0, sum(1 for _ in text) - 1)
                )
                for name in REQUIRED_STATIC_FILES
            }
            shape_fingerprint = fingerprint_archive_member_headers(
                _archive_member_headers(archive)
            )
            dates = _read_text_member(archive, "calendar.txt", _calendar_dates)
    except zipfile.BadZipFile as exc:
        return details | {"status": "degraded", "message": f"Invalid GTFS ZIP: {exc}"}
    except GTFSTextEncodingError as exc:
        return details | {"status": "degraded", "message": f"GTFS text encoding limitation: {exc}"}
    except (ValueError, KeyError, csv.Error) as exc:
        return details | {"status": "degraded", "message": f"Invalid GTFS content: {exc}"}

    if not dates:
        return details | {
            "status": "degraded",
            "message": "Invalid GTFS calendar: calendar.txt has no service dates",
            **counts,
            "record_count": max(counts.values(), default=0),
        }

    start_date = max(start for start, _ in dates)
    end_date = max(end for _, end in dates)
    try:
        content_date = datetime.strptime(end_date, "%Y%m%d").date().isoformat()
        start_iso = datetime.strptime(start_date, "%Y%m%d").date().isoformat()
    except ValueError as exc:
        return details | {
            "status": "degraded",
            "message": f"Invalid GTFS calendar date: {exc}",
            **counts,
        }

    return details | {
        "status": "fresh",
        "message": "HTTP 200; valid GTFS static ZIP",
        **counts,
        "record_count": max(counts["stops"], counts["trips"], counts["stop_times"]),
        "first_row_hash": shape_fingerprint,
        "shape_basis": "archive-member-headers",
        "date_range": {"start": start_iso, "end": content_date},
        "content_freshness_date": content_date,
    }


def check_gtfs_realtime_dataset(
    dataset_id: str, url: str, sample_path: Path, timeout: int
) -> dict[str, Any]:
    details = _base(dataset_id, url)
    response = _curl(
        ["--max-filesize", str(MAX_UNCOMPRESSED_BYTES), "--output", "-", "--write-out", "%{http_code}", "--", url], timeout
    )
    # Feed clock: captured when the payload is fully received, before parsing.
    response_timestamp = int(datetime.now(timezone.utc).timestamp())
    if response.returncode != 0:
        return details | {
            "http_status": 0,
            "status": "unreachable",
            "message": f"curl GET request failed (exit {response.returncode})",
        }

    try:
        status = int(response.stdout[-3:].decode("ascii"))
    except (UnicodeDecodeError, ValueError):
        status = 0
    payload = response.stdout[:-3]
    details |= {"http_status": status, "content_length": len(payload)}
    if status < 200 or status >= 300:
        return details | {"status": "unreachable", "message": f"HTTP {status}"}

    details["shape_basis"] = "untyped"
    _save_first_sample(sample_path, payload)
    try:
        from google.transit import gtfs_realtime_pb2

        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(payload)
        if not feed.IsInitialized():
            raise ValueError("protobuf is missing its required feed header")
    except Exception as exc:
        return details | {"status": "degraded", "message": f"Invalid GTFS realtime protobuf: {exc}"}

    vehicle_timestamps = [
        entity.vehicle.timestamp
        for entity in feed.entity
        if entity.HasField("vehicle") and entity.vehicle.timestamp
    ]
    vehicle_count = sum(entity.HasField("vehicle") for entity in feed.entity)
    header_timestamp = feed.header.timestamp if feed.header.HasField("timestamp") else 0
    newest_vehicle_timestamp = max(vehicle_timestamps, default=0)
    newest_timestamp, timestamp_source, rejected_count = select_realtime_candidate(
        header_timestamp, vehicle_timestamps, response_timestamp
    )
    content_date = (
        datetime.fromtimestamp(newest_timestamp, tz=timezone.utc).date().isoformat()
        if newest_timestamp
        else None
    )
    return details | {
        "status": "fresh",
        "message": f"HTTP 200; valid GTFS realtime protobuf ({vehicle_count} vehicles)",
        "vehicle_count": vehicle_count,
        "record_count": vehicle_count,
        "header_timestamp": header_timestamp or None,
        "newest_vehicle_timestamp": newest_vehicle_timestamp or None,
        "response_timestamp": response_timestamp,
        "realtime_timestamp": newest_timestamp or None,
        "realtime_timestamp_source": timestamp_source,
        "rejected_timestamp_count": rejected_count,
        "content_freshness_date": content_date,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_id")
    parser.add_argument("url")
    parser.add_argument("--sample", required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()
    if not re.fullmatch(r"gtfs_(?:static|realtime)_[a-z0-9_]+", args.dataset_id):
        parser.error("dataset_id contains unsupported characters")
    if args.dataset_id.startswith("gtfs_static_"):
        result = check_gtfs_static_dataset(args.dataset_id, args.url, args.sample, args.timeout)
    elif args.dataset_id.startswith("gtfs_realtime_"):
        result = check_gtfs_realtime_dataset(args.dataset_id, args.url, args.sample, args.timeout)
    else:
        parser.error("dataset_id must start with gtfs_static_ or gtfs_realtime_")
    json.dump(result, sys.stdout, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
