set -eu
python3 scripts/observation_pilot.py --selftest
python3 scripts/verify_external.py --self-test
python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
with TemporaryDirectory(dir="hardening/HARDEN-003") as tmp:
    outputs = []
    for target in ("first", "second"):
        folder = Path(tmp) / target
        subprocess.run(["python3", "scripts/gen_per_dataset_receipt.py", "--quick-test", "--data-dir", str(folder)], check=True)
        outputs.append({p.name: p.read_bytes() for p in folder.iterdir()})
    assert len(outputs[0]) == 6 and outputs[0] == outputs[1]
    for name, data in sorted(outputs[0].items()):
        print(name, sha256(data).hexdigest())
PY
python3 scripts/gen_mcp_reference.py --validate-only
jq -e 'all(.tools[]; (.annotations | has("readOnlyHint") and has("destructiveHint") and has("idempotentHint") and has("openWorldHint")))' mcp.json
