set -eu
git diff -U0 -- agent.json mcp.json
git diff --exit-code HEAD -- README.md llms.txt docs/mcp-reference.md docs/mcp-deploy.md
python3 - <<'PY'
from pathlib import Path
import json,subprocess
for p,section,prefix in (("mcp.json","server","source_"),("agent.json","source","")):
    previous=json.loads(subprocess.check_output(["git","show","HEAD:"+p]))
    current=json.loads(Path(p).read_bytes())
    for key in (prefix+"commit_sha",prefix+"commit_date"):
        previous[section][key]=current[section][key]
    if p=="agent.json":
        previous["last_updated"]=current["source"]["commit_date"]
    assert previous==current
print("Only the two source stamps and the matching agent.last_updated moved.")
PY
