python3 -B - <<'PY'
import json
import subprocess
import sys
from pathlib import Path

previous = Path("/home/redza/.worktrees/wt-dp-harden-002-acceptance/hardening/HARDEN-002")
clients = json.loads((previous / "runs/api-comparison.json").read_bytes())
result = subprocess.run([sys.executable, "-B", str(previous / "scripts/client_contract.py"), str(Path.cwd())],
                        stdout=subprocess.PIPE, check=True)
current = json.loads(result.stdout)
for service in ("public", "pro"):
    assert clients["baseline"][service] == clients["candidate"][service] == current[service]
    print(service, "tool input schemas unchanged")
for label, api in [*clients.items(), ("checkout", current)]:
    sample = api["sample"]
    print(label, sample["schema"], "digest type", type(sample["results"][0]["receipt_digest"]).__name__,
          "count", sample["verified_count"], "errors", sample["error_count"])
payload = current["sample"]
print(json.dumps(payload, indent=2, sort_keys=True))
assert payload["schema"] == "datapulse/pro/bulk-verification/v2"
assert payload["results"][0]["receipt_digest"] is None
assert payload["published_row_count"] == payload["published_observation_count"] + payload["unprobed_count"] == 1
assert payload["unique_requested_count"] == payload["published_row_count"] + payload["error_count"] == 2
assert payload["receipts_retrieved_count"] == payload["receipt_content_matched_count"] == payload["cryptographically_authenticated_count"] == 0
PY
