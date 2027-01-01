set -eu
bash -n scripts/check.sh
bash -n scripts/tests/test_check_adapters.sh
ruff check --no-cache hardening/HARDEN-003/*.py
python3 -m pytest -q hardening/HARDEN-003/test_validate_acceptance.py
git diff --exit-code HEAD -- scripts/tests/fixtures/okf/expected hardening/HARDEN-001 agent.json mcp.json docs .github/workflows
git diff --check
git status --short --untracked-files=no
python3 -B - <<'PY'
import subprocess,re,hashlib
from pathlib import Path
root=Path("hardening/HARDEN-003")
current = set(subprocess.check_output(["git","diff","--name-only","HEAD"],text=True).splitlines())
files = dict((path,digest) for digest,path in re.findall(r'^([0-9a-f]{64})  (.+)$',(root/"runs/sources-after.stdout").read_text(),re.M))
assert len(files)==11 and current==set(files)
for path,digest in files.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    assert Path(path).read_bytes()==(root/".test-tree"/path).read_bytes()
print("Only the eleven specified tracked files differ and all bytes match the tested sources.")
PY
