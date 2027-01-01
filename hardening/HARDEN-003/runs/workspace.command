set -eu
git branch --show-current
git rev-parse HEAD HEAD:hardening/HARDEN-001 HEAD:attestations/latest/index.json
git merge-base --is-ancestor ede90cf19f79c461e6e937132b5cb25d24cf305a HEAD
git sparse-checkout list
git ls-files -t -- attestations/latest/index.json
test ! -e attestations/latest/index.json
git diff --exit-code HEAD -- hardening/HARDEN-001
test -z "$(git status --porcelain --untracked-files=all -- hardening/HARDEN-001)"
git grep -n 'attestations/latest/index.json' -- mcp/tests/test_server.py scripts/tests/test_gen_dataset_passports.py
git -C hardening/HARDEN-003/.test-tree rev-parse HEAD origin/main HEAD:attestations/latest/index.json
git -C hardening/HARDEN-003/.test-tree log -1 --format=%H origin/main -- mcp/server.py scripts/gen_per_dataset_receipt.py scripts/verify_per_dataset_receipt.py
python3 - <<'PY'
from pathlib import Path
from hashlib import sha256
import re
directory = Path("hardening/HARDEN-003")
inputs = re.findall(r'^([a-f0-9]{64})  (.+)$', (directory / "runs/sources-after.stdout").read_text(), re.M)
assert len(inputs) == 11
for digest, path in inputs:
    assert sha256(Path(path).read_bytes()).hexdigest() == digest
    assert Path(path).read_bytes() == (directory / ".test-tree" / path).read_bytes()
print("All eleven scoped files match the isolated checkout and recorded inputs.")
runs = directory / "runs"
assert (runs / "acceptance.command").read_bytes() == (runs / "acceptance-before.command").read_bytes()
a, b = [(runs / (name + ".stdout")).read_bytes().split(b"\n\n")[0] for name in ("collection", "collection-final")]
assert a == b and len(set(a.splitlines())) == len(a.splitlines()) == 1319
print("Commands identical, ordered collections identical.", sha256(a).hexdigest())
PY
