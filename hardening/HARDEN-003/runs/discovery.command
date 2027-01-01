set -eu
python3 scripts/gen_mcp_reference.py
python3 scripts/gen_mcp_reference.py --check
jq '.tools | length' mcp.json
jq -e 'all(.tools[]; (.annotations | has("readOnlyHint") and has("destructiveHint") and has("idempotentHint") and has("openWorldHint")))' mcp.json
git diff --stat -- agent.json mcp.json README.md llms.txt docs/mcp-reference.md docs/mcp-deploy.md
python3 - <<'PY'
from pathlib import Path
import json, subprocess
for p, section, prefix in (("mcp.json","server","source_"),("agent.json","source","")):
    original = json.loads(subprocess.check_output(["git","show","HEAD:"+p]))
    output = json.loads(Path(p).read_bytes())
    for field in ("commit_sha","commit_date"):
        key = prefix + field
        print(p, key, "before", original[section][key], "after", output[section][key])
        assert output[section][key]
        original[section][key] = output[section][key]
    print(p, "unchanged except for source identity:", original==output)
    if p == "mcp.json":
        assert original["tools"] == output["tools"]
PY
