#!/usr/bin/env bash
set -u

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
health_file="${1:-$repo_root/health/latest.json}"

python3 - "$repo_root" "$health_file" <<'PY'
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(sys.argv[1])
HEALTH_PATH = Path(sys.argv[2])
DATA_DIR = ROOT / "data"
AUTO_SECTIONS = {"Status", "Last checked", "File size"}


def yaml_scalar(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def freshness_delta(row):
    value = row.get("freshness_delta")
    if value is not None:
        return str(value)
    days = row.get("staleness_days")
    return "unknown" if days is None else f"{days} days"


def health_file_size(row):
    value = row.get("file_size_bytes")
    return row.get("content_length") if value is None else value


def split_frontmatter(text, dataset_id, row):
    match = re.match(r"\A---\n(.*?)\n---\n", text, flags=re.DOTALL)
    if match:
        return match.group(1), text[match.end():]

    # One legacy report predates front matter. Give it the same known field
    # vocabulary as the other reports, without inventing dataset measurements.
    if dataset_id == "eperolehan-diklankan":
        frontmatter = "\n".join(
            [
                f"dataset_id: {dataset_id}",
                "next_expected_update: unknown",
                "file_size_bytes: null",
                "file_count: null",
                "schema_version: unknown",
                "schema_drift: none",
                "known_quirks: []",
                "breaking_changes: []",
                "licence: Open Government Licence (Malaysia)",
                "attribution: MOF ePerolehan",
            ]
        )
        return frontmatter, text

    raise ValueError("missing YAML front matter")


KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$")
# Managed keys are emitted exactly once, in this order, ahead of editorial keys.
MANAGED_ORDER = (
    "dataset_id",
    "last_checked",
    "status",
    "freshness_delta",
    "last_observed",
    "last_modified",
    "record_count",
    "column_count",
    "date_range",
    "file_size_bytes",
    "file_count",
)
# Obsolete managed aliases are dropped, never carried forward.
OBSOLETE_KEYS = {"id", "content_freshness_date"}
# Measurements that stay explicit nulls when the report already carried the key.
NULLABLE_KEYS = {
    "last_observed",
    "last_modified",
    "record_count",
    "column_count",
    "file_size_bytes",
    "file_count",
}
CADENCE_DAYS = {"daily": 1, "weekly": 7, "monthly": 30, "quarterly": 90, "annual": 365}


def parse_entries(frontmatter):
    """Split front matter into (key, lines) entries; continuation lines stay with their key."""
    leading = []
    entries = []
    for line in frontmatter.splitlines():
        match = KEY_RE.match(line)
        if match:
            entries.append([match.group(1), [line]])
        elif entries:
            entries[-1][1].append(line)
        else:
            leading.append(line)
    return leading, entries


def assert_unique_keys(frontmatter):
    seen = set()
    for line in frontmatter.splitlines():
        match = KEY_RE.match(line)
        if not match:
            continue
        if match.group(1) in seen:
            raise ValueError(f"generated front matter has duplicate key: {match.group(1)}")
        seen.add(match.group(1))


def update_frontmatter(frontmatter, row, frequency, dataset_id):
    leading, entries = parse_entries(frontmatter)
    existing_keys = {key for key, _ in entries}

    # Editorial keys are hand-authored: a repeated one is ambiguous, so reject it.
    editorial_seen = set()
    for key, _ in entries:
        if key in MANAGED_ORDER or key in OBSOLETE_KEYS:
            continue
        if key in editorial_seen:
            raise ValueError(f"duplicate editorial front matter key: {key}")
        editorial_seen.add(key)

    values = {
        "dataset_id": dataset_id,
        "last_checked": row.get("last_checked"),
        "status": row.get("status"),
        "freshness_delta": freshness_delta(row),
        "last_observed": row.get("content_freshness_date"),
        "last_modified": row.get("last_modified"),
        "record_count": row.get("record_count"),
        "column_count": row.get("column_count"),
        "file_size_bytes": health_file_size(row),
        "file_count": row.get("file_count"),
    }
    if row.get("oldest_date") is not None and row.get("newest_date") is not None:
        values["date_range"] = f"{row['oldest_date']} to {row['newest_date']}"

    managed = []
    for key in MANAGED_ORDER:
        value = values.get(key)
        if value is None and not (key in NULLABLE_KEYS and key in existing_keys):
            continue
        managed.append(f"{key}: {yaml_scalar(value)}")

    editorial = list(leading)
    for key, lines in entries:
        if key in MANAGED_ORDER or key in OBSOLETE_KEYS:
            continue
        if (
            key == "next_expected_update"
            and len(lines) == 1
            and re.fullmatch(
                r"\s*\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}Z)?\s*",
                KEY_RE.match(lines[0]).group(2),
            )
        ):
            days = CADENCE_DAYS.get(frequency)
            if days is not None and row.get("newest_date"):
                try:
                    newest = date.fromisoformat(row["newest_date"])
                    lines = [f"{key}: {newest + timedelta(days=days)}"]
                except (TypeError, ValueError, OverflowError):
                    pass
        editorial.extend(lines)

    result = "\n".join(managed + editorial)
    assert_unique_keys(result)
    return result


def display_status(value):
    return str(value).replace("-", " ").capitalize()


def format_checked(value):
    match = re.fullmatch(
        r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z",
        str(value),
    )
    if not match:
        return str(value)
    year, month, day, hour, minute, second = match.groups()
    return f"{year}-{month}-{day} at {hour}:{minute}:{second} UTC."


def generated_sections(row):
    freshness = freshness_delta(row)
    message = str(row.get("message") or "No health-check message was recorded.").strip()
    size = health_file_size(row)
    count = row.get("file_count")

    status = (
        "## Status\n\n"
        f"**Status:** {display_status(row['status'])}\n\n"
        f"**Freshness:** {freshness}\n\n"
        f"{message}\n\n"
    )
    checked = f"## Last checked\n\n{format_checked(row['last_checked'])}\n\n"
    if size is None:
        size_text = "The health snapshot did not report a file size."
    else:
        size_text = f"The checked resource is {int(size):,} bytes."
    if count is not None:
        size_text += f" The snapshot reports {count} file(s)."
    file_size = f"## File size\n\n{size_text}\n\n"
    return status + checked + file_size


def refresh_body(body, row):
    sections = list(re.finditer(r"(?m)^## ([^\n]+)\n", body))
    first_section_start = sections[0].start() if sections else len(body)
    title = re.search(r"(?m)^# .+$", body[:first_section_start])
    if not title:
        raise ValueError("missing level-one title")

    prefix = body[title.start():title.end()] + "\n\n"
    preamble = body[title.end():first_section_start]
    preamble_lines = [
        line
        for line in preamble.splitlines()
        if not re.match(
            r"^\*\*(?:Dataset ID|Status|Freshness|Last checked|File size|Row count|Schema):\*\*",
            line,
        )
    ]
    preserved_preamble = "\n".join(preamble_lines).strip()
    if preserved_preamble:
        preserved_preamble += "\n\n"

    preserved_sections = []
    for index, section in enumerate(sections):
        end = sections[index + 1].start() if index + 1 < len(sections) else len(body)
        if section.group(1).strip() not in AUTO_SECTIONS:
            preserved_sections.append(body[section.start():end].rstrip("\n") + "\n\n")

    return prefix + generated_sections(row) + preserved_preamble + "".join(preserved_sections)


def refresh_report(row):
    dataset_id = row.get("dataset_id")
    if not isinstance(dataset_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", dataset_id):
        raise ValueError(f"invalid dataset_id: {dataset_id!r}")
    path = DATA_DIR / f"{dataset_id}.md"
    if not path.exists():
        # A newly promoted dataset has no legacy report to preserve. Seed the
        # smallest valid report here so every public derivative is generator-owned.
        original = f"---\ndataset_id: {dataset_id}\n---\n\n# {dataset_id}\n"
    else:
        original = path.read_text(encoding="utf-8")
    if manifest_ids is not None and dataset_id not in manifest_ids:
        raise ValueError(f"dataset_id {dataset_id!r} is not in datapulse.json")
    frontmatter, body = split_frontmatter(original, dataset_id, row)
    updated = (
        "---\n"
        + update_frontmatter(frontmatter, row, frequencies.get(dataset_id), dataset_id)
        + "\n---\n\n"
        + refresh_body(body, row).rstrip("\n")
        + "\n"
    )
    temporary = path.with_suffix(".md.tmp")
    try:
        temporary.write_text(updated, encoding="utf-8", newline="\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return True


try:
    health = json.loads(HEALTH_PATH.read_text(encoding="utf-8"))
    datasets = health["datasets"]
    if not isinstance(datasets, list):
        raise TypeError("health.datasets must be an array")
except Exception as error:
    print(f"gen_data_reports: unable to read {HEALTH_PATH}: {error}", file=sys.stderr)
    raise SystemExit(1)

try:
    manifest = json.loads((ROOT / "datapulse.json").read_text(encoding="utf-8"))
    frequencies = {entry["id"]: entry.get("refresh_frequency") for entry in manifest["datasets"]}
    manifest_ids = set(frequencies)
except FileNotFoundError:
    frequencies = {}
    manifest_ids = None
except (OSError, ValueError, KeyError, TypeError) as error:
    print(f"gen_data_reports: unable to read manifest: {error}", file=sys.stderr)
    raise SystemExit(1)

refreshed = 0
skipped = 0
failed = 0
for row in datasets:
    dataset_id = row.get("dataset_id", "<unknown>") if isinstance(row, dict) else "<invalid>"
    try:
        if refresh_report(row):
            refreshed += 1
        else:
            skipped += 1
    except Exception as error:
        failed += 1
        print(f"gen_data_reports: {dataset_id}: {error}", file=sys.stderr)

print(f"Regenerated {refreshed} dataset reports; skipped {skipped}; failed {failed}.")
raise SystemExit(1 if failed else 0)
PY
