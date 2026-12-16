#!/usr/bin/env python3
"""Compare manifest cadences with the announcements on data.gov.my catalogue pages."""

from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__:
    from scripts.health_policy import SURVEY_FREQUENCY, WEEKDAY_DAILY_FREQUENCIES, _normalized_frequency
else:
    from health_policy import SURVEY_FREQUENCY, WEEKDAY_DAILY_FREQUENCIES, _normalized_frequency


DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "datapulse.json"
CATALOGUE_URL = "https://data.gov.my/data-catalogue/"
CATALOGUE_ID = re.compile(r"[A-Za-z0-9_-]+")
NEXT_METADATA = re.compile(r"<script\b[^>]*\bid=[\"']__NEXT_DATA__[\"'][^>]*>(.*?)</script>", re.DOTALL)
REQUEST_TIMEOUT_SECONDS = 6
MAX_WORKERS = 8
MAX_FINDINGS = 20


@dataclass(frozen=True)
class AllowlistEntry:
    declared: str
    publisher: str
    reason: str
    review_by: date


ALLOWLIST = {
    dataset_id: AllowlistEntry(SURVEY_FREQUENCY, "YEARLY", "survey cycle", date(2027, 6, 30))
    for dataset_id in (
        "hh_income", "hh_income_state", "hh_income_district",
        "hh_inequality", "hh_inequality_state", "hh_inequality_district",
        "hh_poverty", "hh_poverty_state", "hh_poverty_district",
        "hh_expenditure_dun", "hh_expenditure_parlimen",
    )
}
ALLOWLIST["poskod"] = AllowlistEntry("as-required", "YEARLY", "reference table", date(2027, 6, 30))
# The payments tables contain monthly observations. The currency table contains annual observations.
ALLOWLIST.update({
    dataset_id: AllowlistEntry("monthly", "DAILY", "publisher metadata defect", date(2027, 3, 31))
    for dataset_id in ("payment_channels", "payment_instruments", "payment_systems")
})
ALLOWLIST["currency_in_circulation_annual"] = AllowlistEntry(
    "annual", "MONTHLY", "publisher metadata defect", date(2027, 3, 31)
)


@dataclass(frozen=True)
class Dataset:
    catalogue_id: str
    declared: str
    cadence_class: str


def _cadence_class(raw: str, dataset_id: str) -> str:
    normalized = _normalized_frequency(raw, dataset_id)
    return "daily" if normalized in WEEKDAY_DAILY_FREQUENCIES else normalized


def _catalogue_id(dataset_id: str, url: str) -> str:
    source = urlsplit(url)
    if source.hostname == "api.data.gov.my" and source.path.rstrip("/") == "/data-catalogue":
        ids = parse_qs(source.query).get("id")
        if ids:
            if len(ids) != 1 or CATALOGUE_ID.fullmatch(ids[0]) is None:
                raise ValueError(f"{dataset_id}: invalid catalogue id parameter")
            return ids[0]
    return dataset_id


def _read_manifest(path: Path) -> dict[str, Dataset]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    rows = manifest.get("datasets") if isinstance(manifest, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("manifest must contain a nonempty datasets array")
    datasets: dict[str, Dataset] = {}
    for row in rows:
        dataset_id = row.get("id") if isinstance(row, dict) else None
        if not isinstance(dataset_id, str) or CATALOGUE_ID.fullmatch(dataset_id) is None:
            raise ValueError("manifest dataset must have a valid ID")
        if dataset_id in datasets:
            raise ValueError(f"duplicate manifest dataset ID {dataset_id!r}")
        raw = row.get("refresh_frequency")
        url = row.get("url", "")
        if not isinstance(raw, str) or not isinstance(url, str):
            raise ValueError(f"{dataset_id}: expected a string refresh_frequency and URL")
        datasets[dataset_id] = Dataset(_catalogue_id(dataset_id, url), raw, _cadence_class(raw, dataset_id))
    return datasets


def _read_fixture(path: Path) -> dict[str, str | None]:
    frequencies = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(frequencies, dict) or any(
        value is not None and (not isinstance(value, str) or not value.strip())
        for value in frequencies.values()
    ):
        raise ValueError("fixture must map dataset IDs to nonempty frequency strings or null")
    return frequencies


def _fetch_frequency(catalogue_id: str) -> str | None:
    try:
        with urlopen(CATALOGUE_URL + catalogue_id, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            page = response.read().decode("utf-8")
    except HTTPError as exc:
        if exc.code not in (404, 410):
            raise
        exc.close()
        return None
    except UnicodeDecodeError:
        return None

    match = NEXT_METADATA.search(page)
    if match is None:
        return None
    try:
        # pageProps holds the announcement before the translated UI labels.
        frequency = json.loads(match[1])["props"]["pageProps"].get("frequency")
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        return None
    return frequency if isinstance(frequency, str) and frequency.strip() else None


def _live_frequencies(datasets: dict[str, Dataset]) -> dict[str, str | None]:
    by_catalogue_id: dict[str, str | None] = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        catalogue_ids = dict.fromkeys(dataset.catalogue_id for dataset in datasets.values())
        requests = {catalogue_id: pool.submit(_fetch_frequency, catalogue_id) for catalogue_id in catalogue_ids}
        for catalogue_id, future in requests.items():
            try:
                by_catalogue_id[catalogue_id] = future.result()
            except (OSError, HTTPException):
                # An absent result means the request failed. None means the page has no cadence.
                continue
    return {
        dataset_id: by_catalogue_id[dataset.catalogue_id]
        for dataset_id, dataset in datasets.items() if dataset.catalogue_id in by_catalogue_id
    }


def _audit(datasets: dict[str, Dataset], frequencies: dict[str, str | None], today: date) -> int:
    compared = agreed = allowlisted = unexplained = 0
    findings = [
        f"{dataset_id}: obsolete allowlist entry (dataset absent from manifest)"
        for dataset_id in sorted(ALLOWLIST.keys() - datasets.keys())
    ]
    for dataset_id, dataset in datasets.items():
        entry = ALLOWLIST.get(dataset_id)
        publisher = frequencies.get(dataset_id)
        if publisher is None:
            if entry:
                findings.append(f"{dataset_id}: allowlist entry could not be verified")
            continue

        compared += 1
        claim = f"{dataset_id}: declared {dataset.declared!r}, publisher {publisher[:80]!r}"
        try:
            publisher_class = _cadence_class(publisher, dataset_id)
        except ValueError:
            unexplained += 1
            findings.append(f"{claim} (unsupported publisher cadence)")
            continue

        if dataset.cadence_class == publisher_class:
            agreed += 1
            if entry:
                findings.append(f"{claim} (obsolete allowlist entry)")
        elif entry and (dataset.declared, publisher) == (entry.declared, entry.publisher) and today <= entry.review_by:
            allowlisted += 1
        else:
            unexplained += 1
            if entry and today > entry.review_by:
                claim += f" (allowlist review date expired {entry.review_by})"
            elif entry:
                claim += " (stale allowlist entry)"
            findings.append(claim)

    for finding in findings[:MAX_FINDINGS]:
        print(finding)
    if len(findings) > MAX_FINDINGS:
        print(f"… {len(findings) - MAX_FINDINGS} more findings")
    unresolved = len(datasets) - compared
    print(f"compared={compared} agreed={agreed} allowlisted={allowlisted} unexplained={unexplained} unresolved={unresolved}")

    unavailable = len(datasets.keys() - frequencies.keys())
    if unavailable * 2 >= len(datasets):
        print(f"Publisher requests failed for {unavailable} of {len(datasets)} datasets")
        return 3
    return int(bool(findings))


def main(argv: list[str] | None = None) -> int:
    """Run the audit against the live publisher or an offline frequency map."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="fetch publisher catalogue pages")
    mode.add_argument(
        "--fixture", "--quick-test", type=Path, metavar="JSON",
        help="offline map of dataset ID to frequency (null for no cadence, omit for a failed request)",
    )
    args = parser.parse_args(argv)
    try:
        datasets = _read_manifest(args.manifest)
        frequencies = _read_fixture(args.fixture) if args.fixture else _live_frequencies(datasets)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return _audit(datasets, frequencies, date.today())


if __name__ == "__main__":
    raise SystemExit(main())
