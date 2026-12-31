#!/usr/bin/env python3
"""Recover the two historical classifiers and test signal/cadence counterfactuals."""
from __future__ import annotations

import collections
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

from replay import AUDIT, H, ORIGINAL, W, git, load, originals, require, save, sha


def keyed(rows: list, key: str = "dataset_id") -> dict:
    result = {r[key]: r for r in rows}
    require(len(result) == len(rows) == 448, f"invalid {key} population")
    return result


def classifier(script: str) -> str:
    return script.split("build_health_snapshot() {", 1)[1].split("\n  '\n", 1)[1].split("\n  ' \"$results_file\"", 1)[0]


def calculate() -> tuple[str, dict]:
    originals()
    snapshot = ORIGINAL / "main-health.json"
    require(git("show", AUDIT + ":health/latest.json") == snapshot.read_bytes(), "wrong health bytes")
    health = load(snapshot)
    clock = health["checked_at"]
    epoch = int(datetime.fromisoformat(clock).timestamp())
    rows = keyed(health["datasets"])
    policy = classifier(git("show", AUDIT + ":scripts/check.sh").decode())
    table = policy.split("def staged_observation_lag_days($id):", 1)[1].split("[$id]", 1)[0]
    staged = json.loads(re.sub("#[^\n]*", "", table))
    with tempfile.TemporaryDirectory(dir=W) as td:
        temp = Path(td)
        manifest = temp / "datapulse.json"
        for path in ("datapulse.json", "compare_health.py", "health_policy.py"):
            name = path if path.endswith(".json") else "scripts/" + path
            (temp / path).write_bytes(git("show", AUDIT + ":" + name))
        entries = keyed(load(manifest)["datasets"], "id")
        historical = sp.check_output([sys.executable, temp / "compare_health.py", snapshot, manifest])
        require(historical == (ORIGINAL / "health-policy-comparison.json").read_bytes(), "historical comparator")
        comparison = keyed(json.loads(historical)["differences"])
        current = sp.check_output([sys.executable, "scripts/compare_health.py", snapshot, manifest])

        def rerate(program: str, evidence: bytes = b"") -> dict:
            # Replay only the carry branch. The published row is evidence of the
            # previous probe, not a reconstruction of the original HTTP response.
            raw = sp.check_output(["jq", "-s", "--slurpfile", "manifest", manifest, "--slurpfile",
                                   "previous", snapshot, "--arg", "schema", health["schema"], "--arg",
                                   "checked_at", clock, "--argjson", "checked_epoch", str(epoch),
                                   "--argjson", "due_mode", "true", program], input=evidence)
            return keyed(json.loads(raw)["datasets"])

        fresh = b"".join(json.dumps(row).encode() + b"\n" for row in rows.values()
                         if row["last_checked"] == clock)
        mixed = rerate(policy, fresh)
        baseline = rerate(policy)
        updated = rerate(classifier(Path("scripts/check.sh").read_text()))
        no_lag = rerate(re.sub(r"def observation_lag_days\(\$entry; \$id\):.*?// staged_observation_lag_days\(\$id\);",
                               "def observation_lag_days($entry; $id): null;", policy, count=1, flags=re.S))
    require(current == historical, "counterfactual changed")
    output = io.StringIO()
    causes = collections.Counter()
    transitions = collections.Counter()
    older = collections.Counter()
    mismatches = []
    for pos, (dataset, row) in enumerate(rows.items()):
        fields = comparison[dataset]["fields"]
        entry = entries[dataset]
        freq = entry["refresh_frequency"]
        config = entry.get("freshness_policy") or {}
        lag = config.get("expected_observation_lag_days", staged.get(dataset))
        prior, other = row["status"], fields["status"]["new"]
        changed = prior != other
        require(prior == baseline[dataset]["status"] == updated[dataset]["status"]
                == fields["status"]["old"], dataset + " carry parity")
        if mixed[dataset]["status"] != prior:
            mismatches.append(dataset)
        content = row.get("content_freshness_date")
        modified = row.get("last_modified")
        carried = row["last_checked"] != clock
        observed_age = None
        if content:
            dt = datetime.fromisoformat(content)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            observed_age = (epoch - dt.timestamp()) / 86400
        without = no_lag[dataset]["status"]
        explanation = "same status"
        decision = "retain"
        intent = "agreement"
        rule = "max whole days HTTP and net content at 1.5x/3x"
        if prior == "reference":
            rule = "versioned data or manifest reference table"
        elif prior == "discontinued":
            rule = "manifest withdrawal or HTTP 404/410"
        elif prior in ("degraded", "unreachable", "browser-dependent", "unknown"):
            rule = "probe outcome precedence"
        elif freq == "as-required":
            rule = "135/270 day fallback"
        elif row.get("realtime_timestamp") is not None:
            rule = "realtime feed clock bounded by response"
        elif (row.get("access_method") or "").lower() == "camofox":
            rule = "browser measurement, whole date or retained status"
        if changed:
            transitions[f"{prior} -> {other}"] += 1
            older["earlier_probe" if carried else "same_probe_clock"] += 1
            intent = "intentional primary policy"
            if without != prior:
                require(lag and without == other, dataset + " lag ablation")
                explanation = "observation lag omitted by comparator"
                decision = "retain lag, review against publisher schedules"
            elif prior == "reference":
                require(config["reference_table"], dataset)
                explanation = "manifest reference_table omitted by comparator"
                decision = "keep clock exemption"
            elif prior == "discontinued":
                require(row["http_status"] in (404, 410), dataset)
                explanation = "withdrawal precedence vs transport failure"
                decision = "keep withdrawal classification"
            elif freq == "as-required":
                require(fields["status_reason"]["new"] == "as-required-no-publisher-date", dataset)
                explanation = "fallback cadence vs required publisher field"
                decision = "retain published default, label inferred cadence"
            else:
                days = {"annual": 365, "daily": 1, "hourly": 1/24,
                        "biennial to triennial (survey years)": 730}[freq]
                def grade(age: float) -> str:
                    return "fresh" if age <= days * 1.5 else "aging" if age <= days * 3 else "stale"
                require(grade(observed_age) == other and grade(int(observed_age)) == prior, dataset)
                if freq == "hourly":
                    explanation = "date-only browser signal vs hourly clock"
                    intent = "insufficient sub-day precision"
                    decision = "retain history, require finer evidence before inferring hourly recency"
                else:
                    explanation = "whole vs fractional age at inclusive threshold"
                    intent = "different rounding conventions"
                    decision = "retain published day buckets, avoid fractional oracle"
            causes[explanation] += 1
        record = dict(dataset_id=dataset, published=prior, alternative=other, changed=changed,
                      checked_at=clock, last_checked=row["last_checked"], earlier_probe=carried,
                      http_status=row.get("http_status"), last_modified=modified,
                      content_freshness_date=content, content_age_days=observed_age,
                      response_timestamp=row.get("response_timestamp"), realtime_timestamp=row.get("realtime_timestamp"),
                      staleness_days=row.get("staleness_days"), frequency=freq, source=row.get("freshness_signal_source"),
                      published_reason=row.get("status_reason"), alternative_reason=fields["status_reason"]["new"],
                      policy=rule, lag_days=lag, lag_source=("manifest" if "expected_observation_lag_days" in config
                                                           else "staged" if lag is not None else ""),
                      without_lag=without, candidate_carry=updated[dataset]["status"], cause=explanation,
                      intentionality=intent, recommendation=decision)
        if pos == 0:
            writer = csv.DictWriter(output, fieldnames=record, lineterminator="\n")
            writer.writeheader()
        writer.writerow(record)
    require(sum(causes.values()) == 133, "transition count")
    return output.getvalue(), dict(clock=clock, rows=len(rows), differences=sum(causes.values()),
                                   transitions=transitions, causes=causes, changed_rows_by_clock=older,
                                   carry_status_matches=len(rows), mixed_reprojection_differences=mismatches,
                                   comparator_sha256=sha(historical))


if __name__ == "__main__":
    table, analysis = calculate()
    path = H / "HARDEN-001-FRESHNESS-POLICY-RECONCILIATION.csv"
    if sys.argv[1:] == ["--write"]:
        path.write_text(table)
        save(H / "runs/reconciliation.json", analysis)
    else:
        require(not sys.argv[1:] and table == path.read_text()
                and analysis == load(H / "runs/reconciliation.json"), "reconciliation drift")
    print(json.dumps(analysis, indent=2))
