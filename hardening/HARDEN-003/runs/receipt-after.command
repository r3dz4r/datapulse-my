python3 -B - <<'PY'
import hashlib
import json
import tempfile
from pathlib import Path
from scripts import gen_per_dataset_receipt as producer, verify_per_dataset_receipt as verifier

previous = Path("/home/redza/.worktrees/wt-dp-harden-002-acceptance/hardening/HARDEN-002/runs")
row = json.loads((previous / "public-evidence.json").read_bytes())
original = json.dumps(dict(schema=producer.HEALTH_SCHEMA, datasets=[row]), separators=(",", ":")).encode()
duplicate = original.replace(b'"status":"fresh"', b'"status":"stale","status":"fresh"')
assert duplicate != original and duplicate.count(b'"status":') == 2
sha = lambda raw: hashlib.sha256(raw).hexdigest()
mismatches = 0
with tempfile.TemporaryDirectory(dir="hardening/HARDEN-003") as directory:
    root = Path(directory)
    manifest, health = root / "manifest", root / "health"
    manifest.write_text(json.dumps({"datasets": [{"id": "fuelprice", "licence": row["licence"]}]}))
    clean = root / "ordinary"
    for label, wire, allowed in [
        ("ordinary", original, True),
        ("duplicate", duplicate, False),
        ("oversize", b'{"' + b'x'*4097 + b'":1,' + original[1:], False),
        ("at-limit", b'{"' + b'x'*4096 + b'":1,' + original[1:], True),
    ]:
        health.write_bytes(wire)
        output = root / label
        print(label, "raw", sha(wire))
        try:
            result = producer.generate_receipts(health, manifest, output)
        except producer.StatementError as error:
            print("producer rejected", str(error).replace(directory, "<tmp>"))
            assert not output.exists()
            generated = False
        else:
            assert result == ["fuelprice"]
            evidence = (output / "fuelprice.receipt.evidence.json").read_bytes()
            statement = (output / "fuelprice.receipt.statement.json").read_bytes()
            assert evidence == (previous / "public-evidence.json").read_bytes()
            print("producer emitted", json.loads(evidence)["status"], "evidence", sha(evidence), "statement", sha(statement))
            (output / "fuelprice.receipt.sigstore.json").write_bytes((previous / "public-bundle.json").read_bytes())
            generated = True
        try:
            digest = verifier.verify_receipt(dataset_id="fuelprice", health=health, manifest=manifest,
                data_dir=output if generated else clean, identity="https://example.invalid/workflow",
                issuer="https://example.invalid/issuer")
        except ValueError as error:
            print("structural verifier rejected", str(error).replace(directory, "<tmp>"))
            verified = False
        else:
            print("structural verifier accepted", digest)
            assert digest == sha((previous / "public-evidence.json").read_bytes())
            verified = True
        assert health.read_bytes() == wire
        mismatches += (generated, verified) != (allowed, allowed)
print("unexpected round trips:", mismatches, "(structure only, authentication unchecked)")
raise SystemExit(int(mismatches != 0))
PY
