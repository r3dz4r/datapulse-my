set -eu
bash -n scripts/check.sh
bash -n scripts/tests/test_check_adapters.sh
shellcheck --severity=error scripts/check.sh scripts/tests/test_check_adapters.sh
ruff check --no-cache --output-format concise --select E9,F63,F7,F82 scripts/gen_per_dataset_receipt.py scripts/verify_per_dataset_receipt.py scripts/observation_pilot.py scripts/verify_external.py mcp/server.py scripts/tests/test_gen_per_dataset_receipt.py scripts/tests/test_verify_per_dataset_receipt.py scripts/tests/test_observation_pilot.py mcp/tests/test_server.py
ruff check --no-cache hardening/HARDEN-003/*.py
python3 - <<'PY'
import collections, json, subprocess
from pathlib import Path
paths=["scripts/gen_per_dataset_receipt.py","scripts/verify_per_dataset_receipt.py","scripts/observation_pilot.py","scripts/verify_external.py","mcp/server.py","scripts/tests/test_gen_per_dataset_receipt.py","scripts/tests/test_verify_per_dataset_receipt.py","scripts/tests/test_observation_pilot.py","mcp/tests/test_server.py"]
def issues(p,raw):
    run = subprocess.run(['ruff','check','--no-cache','--output-format','json','--stdin-filename',p,'-'],input=raw,stdout=subprocess.PIPE)
    assert run.returncode in (0,1)
    return collections.Counter((item['code'],item['message']) for item in json.loads(run.stdout))
total_before = total_after = 0
for p in paths:
    old=issues(p,subprocess.check_output(['git','show','4ecb744bf41bf60ccbdaebf1bc5af0e3cfb1f826:'+p]))
    updated=issues(p,Path(p).read_bytes())
    print(p, old.total(), '->', updated.total(), 'additional:', dict(updated-old))
    assert not (updated-old)
    total_before+=old.total()
    total_after+=updated.total()
print('total', total_before, '->', total_after)
PY
git diff --check
