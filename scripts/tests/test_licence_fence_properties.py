"""Property-based verification of the licence fence, standard library only.

Hypothesis is not an allowed dependency (AGENTS.md), so properties are driven by
seeded ``random.Random`` generators, ``itertools.product`` over small exhaustive
domains, and an explicit adversarial corpus. Every generator is seeded, no case
reads the network or the wall clock, and each run is byte-for-byte repeatable.
"""
from __future__ import annotations

import copy
import itertools
import json
import random
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from scripts.verify_licence_consistency import SPDX_IDS, licence_failures, source_reference

ROOT = Path(__file__).resolve().parents[2]
FENCE = ROOT / "scripts" / "verify_licence_consistency.py"
CASES = 200
SEED = 20261210

SPDX_SAMPLE = tuple(sorted(SPDX_IDS))
# Near-miss licence strings: case, padding, unicode hyphen, zero-width space.
CUSTOM_LICENCES = (
    "Malaysian Government Open Data License 1.0",
    "Terms of Use",
    "mit",
    "MIT ",
    " CC-BY-4.0",
    "cc-by-4.0",
    "CC\u2010BY\u20104.0",
    "Custom\u200b",
    "",
    "   ",
)
NON_STRING_LICENCES: tuple[object, ...] = (None, 0, 1, True, [], {}, ["MIT"], {"id": "MIT"})
CUSTODIAN_NAMES = ("agency", "Agency", "agency ", "bureau")
VALID_REFS = (
    "https://example.test/licence",
    "http://example.test/terms",
    "HTTPS://Example.Test/licence",
    "https://example.test:8443/licence?lang=en#terms",
    "https://[2001:db8::1]/licence",
)
# Every entry must be rejected by the fence.
ADVERSARIAL_REFS: tuple[object, ...] = (
    None,
    0,
    1,
    True,
    1.5,
    [],
    {},
    ["https://example.test/licence"],
    {"url": "https://example.test/licence"},
    b"https://example.test/licence",
    "",
    " ",
    " https://example.test/licence",
    "https://example.test/licence ",
    "\nhttps://example.test/licence",
    "https://example.test/licence\n",
    "\thttps://example.test/licence",
    "https://example.test/licence\t",
    "\u00a0https://example.test/licence",
    "https://example.test/licence\u3000",
    "https://exa\nmple.test/licence",
    "https://example.test/lic\tence",
    "https://example.test/lic\rence",
    "https://example.test/\x00licence",
    "https://example.test/\x1blicence",
    "https://ex\u200bample.test/licence",
    "https://example.test/licence\u202e",
    "htt\u0440s://example.test/licence",
    "\u04bbttps://example.test/licence",
    "http\u0455://example.test/licence",
    "https://",
    "https:///licence",
    "https:licence",
    "https://@/licence",
    "https://:443/licence",
    "https://@:443/licence",
    "//example.test/licence",
    "example.test/licence",
    "javascript:alert(1)",
    "javascript://example.test/%0aalert(1)",
    "data:text/html,licence",
    "data://example.test/licence",
    "file:///licence",
    "file://example.test/licence",
    "ftp://example.test/licence",
    "https://user@example.test/licence",
    "https://user:password@example.test/licence",
    "https://:password@example.test/licence",
    "https://user:@example.test/licence",
    "https://@example.test/licence",
    "https://example.test@evil.test/licence",
    "https://example\uff0ftest/licence",
    "https://[::1/licence",
)
CONTROL_CHARACTERS = tuple(chr(code) for code in (*range(0x00, 0x20), 0x7F, 0x85, 0x200B, 0x200E, 0x2028, 0x2029, 0x202E, 0xFEFF))
WHITESPACE = (" ", "\t", "\n", "\r", "\r\n", "\x0b", "\x0c", "\u00a0", "\u2003", "\u3000")
HOMOGLYPHS = {"h": "\u04bb", "p": "\u0440", "s": "\u0455", "t": "\u0442"}


def brief_policy(value: object) -> bool:
    """The minimum policy: unchanged by strip, http(s) scheme, non-empty netloc, no userinfo."""
    if not isinstance(value, str) or value != value.strip():
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc) and parsed.username is None and parsed.password is None


def strict_policy(value: object) -> bool:
    """The minimum policy plus a printable string and a real host, as the fence enforces."""
    if not brief_policy(value):
        return False
    assert isinstance(value, str)
    return value.isprintable() and bool(urlsplit(value).hostname)


def justified(row: dict, custodians: dict) -> bool:
    """Independent derivation of whether a row may be published, by explicit scan."""
    licence = row.get("licence")
    if type(licence) is str and licence in SPDX_IDS:
        return True
    if strict_policy(row.get("licence_ref")):
        return True
    if type(licence) is not str:
        return False
    for name, entry in (custodians.get("custodians") or {}).items():
        if name != row.get("custodian") or not isinstance(entry, dict):
            continue
        references = entry.get("licence_references")
        if not isinstance(references, dict):
            return False
        return any(key == licence and strict_policy(reference) for key, reference in references.items())
    return False


def random_ref(rng: random.Random) -> object:
    return rng.choice(VALID_REFS) if rng.random() < 0.5 else rng.choice(ADVERSARIAL_REFS)


def random_licence(rng: random.Random) -> object:
    pool = rng.choice((SPDX_SAMPLE, CUSTOM_LICENCES, CUSTOM_LICENCES, NON_STRING_LICENCES))
    return rng.choice(pool)


def random_inputs(rng: random.Random) -> tuple[dict, dict]:
    """One generated manifest and custodian map, sharing licence and custodian vocabularies."""
    rows = []
    for index in range(rng.randint(0, 8)):
        row: dict = {"id": f"row-{index}"}
        if rng.random() < 0.9:
            row["custodian"] = rng.choice((*CUSTODIAN_NAMES, None))
        if rng.random() < 0.95:
            row["licence"] = random_licence(rng)
        if rng.random() < 0.4:
            row["licence_ref"] = random_ref(rng)
        if rng.random() < 0.3:
            row["url"] = rng.choice(VALID_REFS)
        rows.append(row)
    registry: dict = {}
    for name in CUSTODIAN_NAMES:
        shape = rng.random()
        if shape < 0.2:
            continue
        if shape < 0.3:
            registry[name] = {"licence_references": rng.choice(([], "https://example.test/licence", None))}
        elif shape < 0.4:
            registry[name] = {}
        else:
            keys = [value for value in (*CUSTOM_LICENCES, *rng.sample(SPDX_SAMPLE, 2)) if rng.random() < 0.5]
            registry[name] = {"licence_references": {key: random_ref(rng) for key in keys}}
    custodians = {"custodians": registry} if rng.random() < 0.95 else {}
    return {"datasets": rows}, custodians


def generated_cases(seed: int) -> list[tuple[dict, dict]]:
    rng = random.Random(seed)
    return [random_inputs(rng) for _ in range(CASES)]


def single_row(licence: object, custodian: object, references: dict) -> tuple[dict, dict]:
    return {"datasets": [{"id": "row-0", "custodian": custodian, "licence": licence}]}, {"custodians": references}


def test_p1_no_accidental_acceptance() -> None:
    # Invariant: an empty failure list implies every row is independently justified.
    accepted_nonempty = 0
    for manifest, custodians in generated_cases(SEED + 1):
        if not licence_failures(manifest, custodians):
            assert all(justified(row, custodians) for row in manifest["datasets"]), (manifest, custodians)
            accepted_nonempty += bool(manifest["datasets"])
    assert accepted_nonempty > 10, "generator never produced an accepted non-empty manifest"


def test_p2_no_silent_pass() -> None:
    # Invariant: every unjustified row is named in exactly one failure that starts "<id>:".
    unjustified_seen = 0
    for manifest, custodians in generated_cases(SEED + 2):
        failures = licence_failures(manifest, custodians)
        for row in manifest["datasets"]:
            if not justified(row, custodians):
                unjustified_seen += 1
                assert sum(failure.startswith(f"{row['id']}:") for failure in failures) == 1, (row, failures)
    assert unjustified_seen > CASES, "generator produced too few unjustified rows"


def test_p3_count_and_order() -> None:
    # Invariant: failures correspond one-to-one with unjustified rows, in row order.
    for manifest, custodians in generated_cases(SEED + 3):
        failures = licence_failures(manifest, custodians)
        expected = [row["id"] for row in manifest["datasets"] if not justified(row, custodians)]
        assert len(failures) == len(expected), (manifest, custodians, failures)
        assert all(failure.startswith(f"{identifier}:") for failure, identifier in zip(failures, expected)), (expected, failures)


def test_p4_licence_key_isolation() -> None:
    # Invariant: a custodian reference keyed under one licence never justifies a row declaring another.
    rng = random.Random(SEED + 4)
    candidates = [value for value in (*CUSTOM_LICENCES, "Terms of Use ", "terms of use", "Terms\u00a0of Use") if value not in SPDX_IDS]
    pairs = [(declared, keyed) for declared, keyed in itertools.permutations(candidates, 2)]
    for _ in range(CASES):
        declared, keyed = rng.choice(pairs)
        reference = rng.choice(VALID_REFS)
        manifest, custodians = single_row(declared, "agency", {"agency": {"licence_references": {keyed: reference}}})
        assert len(licence_failures(manifest, custodians)) == 1, (declared, keyed)
        if declared.strip():
            same_key = single_row(declared, "agency", {"agency": {"licence_references": {declared: reference}}})
            assert not licence_failures(*same_key), declared


def test_p5_custodian_isolation() -> None:
    # Invariant: a reference held by one custodian never justifies a row under a different custodian.
    rng = random.Random(SEED + 5)
    names = (*CUSTODIAN_NAMES, "AGENCY", "agency\u200b", "")
    pairs = list(itertools.permutations(names, 2))
    for _ in range(CASES):
        (row_custodian, holder), licence = rng.choice(pairs), rng.choice([value for value in CUSTOM_LICENCES if value.strip()])
        reference = rng.choice(VALID_REFS)
        manifest, custodians = single_row(licence, row_custodian, {holder: {"licence_references": {licence: reference}}})
        assert len(licence_failures(manifest, custodians)) == 1, (row_custodian, holder, licence)
        assert not licence_failures(*single_row(licence, holder, {holder: {"licence_references": {licence: reference}}}))


def mutate(rng: random.Random, base: str) -> str:
    """One adversarial mutation of a valid reference."""
    kind = rng.randrange(7)
    if kind == 0:
        return rng.choice(WHITESPACE) + base if rng.random() < 0.5 else base + rng.choice(WHITESPACE)
    if kind == 1:
        position = rng.randrange(len(base) + 1)
        return base[:position] + rng.choice(CONTROL_CHARACTERS) + base[position:]
    if kind == 2:
        scheme, rest = base.split("://", 1)
        indexes = [index for index, char in enumerate(scheme) if char.lower() in HOMOGLYPHS]
        index = rng.choice(indexes)
        return scheme[:index] + HOMOGLYPHS[scheme[index].lower()] + scheme[index + 1:] + "://" + rest
    if kind == 3:
        return rng.choice(("https://", "http://", "//", "https:")) + "/" + base.split("://", 1)[1].split("/", 1)[-1]
    if kind == 4:
        return "//" + base.split("://", 1)[1]
    if kind == 5:
        return rng.choice(("javascript", "data", "file", "ftp", "httpx")) + "://" + base.split("://", 1)[1]
    scheme, rest = base.split("://", 1)
    return f"{scheme}://{rng.choice(('user', 'user:pw', ':pw', '', 'user:'))}@{rest}"


def test_p6_predicate_soundness_adversarial() -> None:
    # Invariant: source_reference is True only for a strip-stable http(s) string with a netloc and no userinfo.
    rng = random.Random(SEED + 6)
    generated = [mutate(rng, rng.choice(VALID_REFS)) for _ in range(CASES)]
    for value in (*ADVERSARIAL_REFS, *VALID_REFS, *generated):
        accepted = source_reference(value)
        assert not accepted or brief_policy(value), repr(value)
        assert accepted == strict_policy(value), repr(value)
    assert not any(source_reference(value) for value in ADVERSARIAL_REFS)
    assert all(source_reference(value) for value in VALID_REFS)
    for value in VALID_REFS:
        for control in CONTROL_CHARACTERS:
            assert not source_reference(value[:8] + control + value[8:]), repr(control)


def test_p7_exhaustive_small_domain() -> None:
    # Invariant: over scheme x host x userinfo x padding the predicate equals the policy and a component oracle.
    schemes = ("http", "https", "HTTPS", "ftp", "file", "javascript", "data", "", "htt\u0440s")
    hosts = ("example.test", "example.test:443", ":443", "")
    userinfos = (None, "", "user", "user:pw", ":pw")
    paddings = (("", ""), (" ", ""), ("", " "), ("\n", ""), ("", "\n"), ("\t", "\t"), ("\u00a0", ""), ("", "\r\n"))
    count = 0
    for scheme, host, userinfo, (lead, trail) in itertools.product(schemes, hosts, userinfos, paddings):
        authority = ("" if userinfo is None else f"{userinfo}@") + host
        value = f"{lead}{scheme + ':' if scheme else ''}//{authority}/licence{trail}"
        oracle = scheme.lower() in {"http", "https"} and host.split(":")[0] != "" and userinfo is None and not lead and not trail
        assert source_reference(value) == oracle == strict_policy(value), repr(value)
        assert not source_reference(value) or brief_policy(value), repr(value)
        count += 1
    assert count == len(schemes) * len(hosts) * len(userinfos) * len(paddings)


def test_p8_no_mutation() -> None:
    # Invariant: licence_failures leaves its manifest and custodian inputs unchanged.
    for manifest, custodians in generated_cases(SEED + 8):
        before = copy.deepcopy((manifest, custodians))
        licence_failures(manifest, custodians)
        assert (manifest, custodians) == before


@pytest.mark.parametrize(
    ("datasets", "custodians"),
    [
        (["not-a-row"], {"custodians": {}}),
        ([None], {"custodians": {}}),
        ([7], {"custodians": {}}),
        ([["id", "licence"]], {"custodians": {}}),
        ([{"id": "ok", "custodian": "agency", "licence": "MIT"}, "not-a-row"], {"custodians": {}}),
        ({"row": {"licence": "custom"}}, {"custodians": {}}),
        ([{"id": "x", "custodian": "agency", "licence": "custom"}], {"custodians": {"agency": "not-an-entry"}}),
        ([{"id": "x", "custodian": "agency", "licence": "custom"}], {"custodians": ["agency"]}),
    ],
)
def test_p9_malformed_input_cannot_crash_cli(tmp_path: Path, datasets: object, custodians: object) -> None:
    # Invariant: a malformed manifest makes the CLI exit 1 with a licence consistency message and no traceback.
    (tmp_path / "datapulse.json").write_text(json.dumps({"datasets": datasets}))
    (tmp_path / "custodians.json").write_text(json.dumps(custodians))
    result = subprocess.run([sys.executable, str(FENCE), "--root", str(tmp_path)], capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 1, result.stderr
    assert "licence consistency" in result.stderr
    assert "Traceback" not in result.stderr


def test_p10_real_manifest_passes() -> None:
    # Invariant: the published manifest is fully licensed, and is large enough that this is not vacuous.
    manifest = json.loads((ROOT / "datapulse.json").read_text())
    custodians = json.loads((ROOT / "custodians.json").read_text())
    assert len(manifest["datasets"]) > 400
    assert licence_failures(manifest, custodians) == []
    assert all(justified(row, custodians) for row in manifest["datasets"])
