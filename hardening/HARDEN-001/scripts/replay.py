#!/usr/bin/env python3
"""Replay pinned archives, preserving every stream. Run from the checkout root."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zipfile

H = Path("hardening/HARDEN-001")
W = H / "work"
ORIGINAL = W / "original"
RUNS = H / "runs"
AUDIT = "543c3a696b4fa5cbcbffda28363828a6ba0c0019"
MAIN = "d2302029140a9965d76cf4ab29b79e0d368f6b33"
BASE = "d0f9781a8bfa9d8fd588b372b0b4d55a57a67556"
CODE = "f512b47d4687d7c8f7ff1bb2a203cbf41c44ed41"
PINS = {"audited-main": AUDIT, "current-main": MAIN, "candidate": CODE}
ARCHIVE = "DataPulse-Cross-Impact-Evidence-20261231.zip"
REPORT = "DataPulse-Cross-Impact-Audit-20261231.md"
DIGESTS = {ARCHIVE: "915c225a307e92bd4da4bcb5ebb637fc6db3c27c3d030b1aa975dacd6bde405c",
           REPORT: "093261631a25a6109c46c5823af4aee6be9fe898cf27a25f7f774c24cf80c726"}


def require(value: object, problem: str) -> None:
    if not value:
        raise ValueError(problem)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git(*args: str) -> bytes:
    return sp.check_output(["git", *args])


def unique(pairs: list) -> dict:
    result = {}
    for key, item in pairs:
        require(key not in result, f"duplicate key {key}")
        result[key] = item
    return result


def load(path: Path) -> object:
    return json.loads(path.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda s: require(False, s))


def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def originals() -> None:
    folder = H / "original-evidence"
    for name, digest in DIGESTS.items():
        require(sha((folder / name).read_bytes()) == digest, name)
    archive = folder / ARCHIVE
    require(archive.stat().st_size == 1333903, "archive size")
    sp.run(["sha256sum", "-c", "SHA256SUMS"], cwd=folder, check=True, stdout=sp.PIPE)
    sp.run(["unzip", "-t", archive], check=True, stdout=sp.PIPE)
    with zipfile.ZipFile(archive) as z:
        hashes = unique([(name, digest) for digest, name in
                         (line.split() for line in z.read("SHA256SUMS").decode().splitlines())])
        require(len(hashes) == 19 and len(z.namelist()) == 20
                and set(z.namelist()) == set(hashes) | {"SHA256SUMS"}, "original inventory")
        for name, digest in hashes.items():
            require(Path(name).name == name and sha(z.read(name)) == digest, name)
        if not ORIGINAL.exists():
            z.extractall(ORIGINAL)
        for name in z.namelist():
            require(z.read(name) == (ORIGINAL / name).read_bytes(), name)


def run(root: Path, label: str, output: Path) -> None:
    jobs = {"audit": ORIGINAL / "audit_probes.py", "jq": ORIGINAL / "jq_probes.py",
            "components": H / "scripts/components.py"}
    if label == "candidate":
        jobs = {"raw": jobs["audit"], **jobs, "audit": H / "scripts/adapter.py"}
    for kind, probe in jobs.items():
        p = sp.run([sys.executable, probe, root], capture_output=True, timeout=180)
        prefix = output / f"{label}-{kind}"
        prefix.with_suffix(".json").write_bytes(p.stdout)
        prefix.with_suffix(".stderr").write_bytes(p.stderr)
        prefix.with_suffix(".exit").write_text(f"{p.returncode}\n")
        if kind == "raw":
            require(p.returncode == 1 and b"NameError: name '_dataset_index'" in p.stderr,
                    "unexpected unadapted AST harness result")
        else:
            require(p.returncode == 0 and not p.stderr, f"{prefix} execution failed")


def assess(folder: Path) -> dict:
    expected = load(ORIGINAL / "probe-results.json")
    jq = load(ORIGINAL / "jq-results.json")
    require(len({x["name"] for x in expected}) == len(expected) == 28, "audit inventory")
    require(len({x["case"] for x in jq}) == len(jq) == 5, "jq inventory")
    results = {}
    for label in PINS:
        fixed = label == "candidate"
        for kind in ["audit", "jq", "components"]:
            prefix = folder / f"{label}-{kind}"
            require(prefix.with_suffix(".exit").read_text() == "0\n", f"{prefix} exit")
            require(prefix.with_suffix(".stderr").read_bytes() == b"", f"{prefix} stderr")
        cases = load(folder / f"{label}-audit.json")
        require(len(cases) == 28, label)
        for i, (case, ref) in enumerate(zip(cases, expected, strict=True)):
            message = f'{label} / {ref["name"]}'
            require(set(case) == set(ref) and case["name"] == ref["name"]
                    and case["expected"] == ref["expected"], message)
            a, b = case["actual"], ref["actual"]
            if 8 <= i <= 10:
                require(a["exit"] == b["exit"] and a["http"] == "200" and
                        (a["stderr"].startswith("curl: (18)") if i > 8 else not a["stderr"]), message)
            elif 15 <= i <= 22:
                code = [0, 1, 1, 1, 1, 1, 1, 0][i-15] if fixed else b["exit"]
                require(type(a["exit"]) is int and a["exit"] == code
                        and a["traceback"] is (False if fixed else b["traceback"])
                        and ("Traceback" in a["stderr"]) is a["traceback"], message)
                if i == 22:
                    marker = "NOT verified (structural checks only)" if fixed else "Verified 1"
                    require(marker in a["stderr"] and not a["stdout"], message)
                elif code == 0:
                    require(not a["stderr"] and "signature: verified" in a["stdout"], message)
                else:
                    require("verification failed" in a["stderr"] or a["traceback"], message)
                    if fixed and i == 20:
                        require("signature: NOT verified" in a["stdout"], message)
            elif not fixed:
                require(a == b, message)
            elif i < 8:
                invalid = ["unknown-freshness", "invalid-freshness-signals"]
                require(a == [invalid, "ObservationReceiptError", invalid, "ObservationReceiptError",
                              "fresh", "fresh", "stale", "unknown"][i], message)
            elif 11 <= i <= 14:
                require(a["exception"] == ("TransportError" if i % 2 else "VerificationError")
                        and ("IncompleteRead" in a["message"] or "incomplete transfer" in a["message"]), message)
            elif i == 23:
                require([a[k] for k in ("requested_count", "unique_requested_count", "unprobed_count",
                                        "error_count", "verified_count", "cryptographically_authenticated_count")]
                        == [3, 2, 1, 1, 0, 0] and a["results"][0]["receipt_digest"] is None, message)
            elif i == 24:
                require(a["match"] is True and a["scope"] == b["scope"] and a["note"] == b["note"], message)
            elif i == 25:
                require(a["exception"] == "ValueError" and "duplicate" in a["message"], message)
            elif i == 26:
                require(a["code"] == "snapshot_stale" and a["outcome"] == "refusal", message)
            elif i == 27:
                require(a["clean_projection"] == b["clean_projection"] and not a["projection_equal"]
                        and not a["raw_equal"] and a["ambiguous_projection"]["exception"] == "NormalizationParseError"
                        and "duplicate" in a["ambiguous_projection"]["message"], message)
            else:
                raise ValueError(message)
        target = [{**jq[0], "status": "unknown-freshness", "staleness_days": None}, *jq[1:]] if fixed else jq
        require(load(folder / f"{label}-jq.json") == target, f"{label} jq")
        c = load(folder / f"{label}-components.json")
        require(c["public"]["code"] == ("snapshot_stale" if fixed else "unknown_freshness")
                and c["pro"]["verified_count"] == (0 if fixed else 1), label + " client")
        for kind in ("original", "duplicate", "empty"):
            require(bool(c["corpus_derived"][kind]) == (fixed and kind != "original"), kind)
        results[label] = {"revision": PINS[label], "observations": len(cases), "jq": len(target),
                          "in_process_and_corpus_controls_match": True}
    return results


if __name__ == "__main__":
    originals()
    if sys.argv[1:] == ["--check"]:
        out = RUNS
    else:
        require(not sys.argv[1:], "use --check to validate stored streams")
        require(not git("diff", CODE, "--", "scripts", "mcp"), "candidate code drift")
        out = Path(tempfile.mkdtemp(dir=W, prefix="replay-"))
        for tag, commit in PINS.items():
            if tag == "candidate":
                run(Path("."), tag, out)
            else:
                with tempfile.TemporaryDirectory(dir=W) as tmp:
                    with sp.Popen(["git", "archive", commit], stdout=sp.PIPE) as archive:
                        sp.run(["tar", "-xf", "-", "-C", tmp], stdin=archive.stdout, check=True)
                        require(archive.wait() == 0, "archive")
                    run(Path(tmp), tag, out)
        print(out)
    print(json.dumps(assess(out), indent=2))
