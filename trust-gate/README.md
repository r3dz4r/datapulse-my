# DataPulse trust gate

This read-only gate directs an agent to check Malaysian public datasets before citing figures. Call `verify_dataset(dataset_id)`, then `trust_verdict(dataset_id)`, and only then cite. See [SKILL.md](SKILL.md) for verdicts and limitations.

From a checkout, load or install the harness directory while keeping the shared skill in place:

- Claude: `claude --plugin-dir ./trust-gate/claude` (local session; the fixed shared-skill pointer may be rejected by Claude's validator).
- Codex: install the plugin from `./trust-gate/codex` using a compatible plugin loader.
- Gemini: `gemini extensions install ./trust-gate/gemini`.

After MCP initialization, compare `serverInfo.version` (`v<ver>+<sha7>`) with the first seven characters of `source_commit_sha` in https://www.data-pulse.my/mcp.json. If they differ, report that the MCP deployment is stale and do not present the answer as current.
