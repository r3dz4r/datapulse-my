#!/usr/bin/env python3
"""Join the preserved audit oracle, two baseline runs and the candidate."""
from __future__ import annotations

import csv
import io
import json
import sys

from replay import H, ORIGINAL, RUNS, assess, load, originals, require

CONFIRMED = "confirmed and reproducible"
NO_INCIDENT = "confirmed implementation defect with no observed production incident"
CONTROL = "not reproducible as a defect"
REGISTRY = [
    ("X02", 3, CONFIRMED, "health_policy comparator", "invalid offset cannot supply freshness"),
    ("X02", 3, CONFIRMED, "receipt time parser", "invalid offset cannot supply key validity"),
    ("X02", 3, CONFIRMED, "health_policy comparator", "conflicting zone markers rejected"),
    ("X02", 3, CONTROL, "receipt time parser", "already rejected Z:30"),
    ("X03", 3, CONTROL, "deployment age function", "inclusive ordinary bound"),
    ("X03", 3, CONTROL, "synthetic age function", "January endpoint is below December bound, corrected tests below"),
    ("X03", 3, CONTROL, "deployment age function", "ordinary excess by one microsecond"),
    ("X03", 3, NO_INCIDENT, "direct API only", "boolean rejected before numeric comparison"),
    ("X04", 4, CONTROL, "direct curl flags on loopback", "complete body"),
    ("X04", 4, CONTROL, "direct curl flags on loopback", "short body fails despite HTTP 200"),
    ("X04", 4, CONTROL, "direct curl flags on loopback", "unfinished chunk fails despite HTTP 200"),
    *[("X05", 4, CONFIRMED, path, "incomplete response becomes a typed failure")
      for path in ("pilot fetch", "external verifier fetch") * 2],
    ("X06", 2, CONTROL, "receipt CLI", "legitimate signed receipt retained"),
    ("X06", 2, CONFIRMED, "receipt CLI", "contradictory envelope fails before signature checks"),
    ("X07", 5, CONTROL, "receipt CLI", "array root rejected"),
    ("X07", 5, CONFIRMED, "receipt CLI", "invalid UTF-8 rejected without traceback"),
    ("X07", 5, CONTROL, "receipt CLI", "extreme nesting rejected"),
    ("X06", 7, NO_INCIDENT, "receipt CLI", "tampering always failed, misleading success text corrected"),
    ("X06", 7, CONTROL, "receipt CLI", "artifact mutation fails even with valid signature"),
    ("X08", 7, CONFIRMED, "optional CLI mode only", "explicit structural scope, workflow supplies cosign"),
    ("X09", 8, CONFIRMED, "Pro helper and local FastMCP", "exclude unprobed rows and count unique requests"),
    ("X09", 8, CONTROL, "Pro export", "stable canonical digest, unsigned disclosure retained"),
    ("X06", 2, NO_INCIDENT, "MCP catalogue index with malformed input", "duplicate dataset ID rejected"),
    ("X02", 3, NO_INCIDENT, "public MCP refusal and local FastMCP", "malformed snapshot refused"),
    ("X06", 2, CONFIRMED, "fuel normalizer", "reject contradictory date before projection"),
]


def short(i: int, actual: object) -> str:
    if 15 <= i <= 22:
        return f"exit={actual['exit']} traceback={actual['traceback']} " + (
            "signature scope explicit" if i == 22 and "NOT verified" in actual["stderr"]
            else "scope ambiguous" if i == 22 else
            "signature falsely labelled verified" if i == 20 and "signature: verified" in actual["stdout"]
            else "see streams")
    if i == 23:
        return " ".join(f"{key}={actual.get(key, 'absent')}" for key in
                        ("requested_count", "unique_requested_count", "verified_count", "error_count"))
    if i == 24:
        return f"digest_match={actual['match']}"
    if i == 27:
        return f"equal={actual['projection_equal']} rejection={isinstance(actual['ambiguous_projection'], dict)}"
    if isinstance(actual, dict):
        for key in ("exception", "code", "exit"):
            if key in actual:
                return f"{key}={actual[key]}"
    return json.dumps(actual, separators=(",", ":"))


def matrix() -> str:
    originals()
    assess(RUNS)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "audit_id", "finding", "case", "expected", "audited", "pinned_main",
                "candidate", "baseline_classification", "reachability", "interpretation", "evidence"])
    python = [load(RUNS / f"{name}-audit.json") for name in ("audited-main", "current-main", "candidate")]
    archive = load(ORIGINAL / "probe-results.json")
    for i, (case, meta) in enumerate(zip(archive, REGISTRY, strict=True)):
        source, num, kind, path, note = meta
        w.writerow([f"P{i+1:02}", source, f"HARD-{num:03}", case["name"], json.dumps(case["expected"]),
                    *(short(i, batch[i]["actual"]) for batch in python), kind, path, note, f"runs/*-audit.json [{i}]"])
    jq = [load(RUNS / f"{name}-jq.json") for name in ("audited-main", "current-main", "candidate")]
    for i, case in enumerate(jq[0]):
        def outcome(v: dict) -> str:
            return f"{v['status']} age={v['staleness_days']}"
        w.writerow([f"J{i+1:02}", "X01", "HARD-001", case["case"],
                    ["unknown-freshness", "unknown-freshness", "unknown-freshness", "stale", "fresh"][i],
                    *(outcome(batch[i]) for batch in jq), CONFIRMED if i == 0 else CONTROL,
                    "build_health_snapshot jq", "zero tolerance" if i == 0 else "existing control retained",
                    f"runs/*-jq.json [{i}]"])
    for i, row in enumerate(load(RUNS / "provenance.json")["deployment_age"]):
        w.writerow([f"T{i+1:02}", "X03", "HARD-003", row["end"] + " vs " + str(row["bound_hours"]),
                    row["expected"], row["audited"], row["main"], row["candidate"],
                    CONTROL if row["expected"] == row["audited"] else NO_INCIDENT, "synthetic age function",
                    "integer timedelta oracle", f"runs/provenance.json deployment_age[{i}]"])
    w.writerow(["R01", "comparison", "HARD-006", "status divergence", "preserve primary rules",
                "133 changes", "same classifier source", "448 carry matches", CONFIRMED,
                "compare_health diagnostic", "six causes documented per ID", "runs/reconciliation.json"])
    w.writerow(["B01", "X10", "HARD-005", "pilot-specific oversized metadata analogue", "bounded input",
                "no equivalent incident", "same source", "byte, key and depth bounds", "theoretical risk",
                "evidence loaders", "separate input limits and valid boundary controls", "runs/controls.stdout"])
    for i, key in enumerate(("duplicate", "empty")):
        w.writerow([f"C{i+1:02}", "X11", "HARD-009", key + " failure record mutation", "reject",
                    "accepted", "accepted", "rejected", CONFIRMED, "corpus with derived test history",
                    "case ID and affected set validation", "runs/*-components.json"])
    return buf.getvalue()


if __name__ == "__main__":
    target = H / "HARDEN-001-CROSS-IMPACT-MATRIX.csv"
    text = matrix()
    if sys.argv[1:] == ["--write"]:
        target.write_text(text)
    require(target.read_text() == text, "matrix drift")
    print(len(list(csv.DictReader(io.StringIO(text)))), "rows")
