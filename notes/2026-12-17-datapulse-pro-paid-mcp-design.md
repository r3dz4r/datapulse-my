# DataPulse Pro: paid verification MCP design

**Date:** 2026-12-17
**Status:** design note + first-slice brief; no paid endpoint has been deployed, listed, or announced
**Owner decision:** build a paid DataPulse verification MCP and prepare its marketplace listing. MCPize is the chosen host.
**Related notes:** `notes/x402-revisit-checklist.md` (x402 deferral, authored 2026-08-18, revisit ~2027-02-18)

This note records the paid-product boundary against the current free MCP surface, evaluates the candidate paid capabilities, documents what MCPize actually offers as fetched on 2026-12-17 (including what its documentation leaves unknown), proposes plans, and pins the first minimal code slice.

---

## 1. The free public MCP, as it exists today

The free public endpoint is `https://mcp.data-pulse.my/mcp` (Streamable HTTP, no auth). Its canonical
tool inventory is `mcp.json` (generated from `mcp/server.py`): **19 read-only tools** over the current
manifest catalogue (448 datasets at this commit) and the 10-status taxonomy.

The 19 tools are:

`search_datasets`, `get_dataset`, `get_data_passport`, `find_stale`, `find_anomalies`,
`find_deteriorating`, `find_recovering`, `find_unreliable`, `find_schema_drift`,
`check_reconciliation`, `get_provenance`, `get_evidence`, `verify_dataset`,
`get_freshness_summary`, `verify_evidence`, `trust_verdict`, `verify_attestation`,
`find_by_licence`, `usage_summary`.

It also exposes **8 concrete resources** and **2 resource templates** (`docs/mcp-deploy.md`).

Facts that constrain any paid design:

- **Single-dataset verification is already free.** `verify_dataset` performs the published Sigstore
  receipt check for one id; `verify_evidence` performs a rate-limited, cached (10 minutes),
  transport-only live comparison for one direct-access id and refuses browser-dependent datasets.
  It does not update health artifacts and does not assert semantic truth.
- **Some batching already exists, but only for citation metadata.** `get_provenance` accepts up to
  50 `dataset_ids` and returns per-dataset provenance plus compact published evidence and a receipt
  digest. It is not a compact verification verdict across a portfolio, does not collect unknown ids
  as row-level errors, and returns no cross-dataset status summary.
- **The public edge is rate-limited and single-region.** nginx at the origin allows an average of
  60 requests/minute per IP with a 20-request burst (429 on exhaustion); tool descriptions advertise
  roughly one request/second with a small burst. The durable service runs on one VPS.
- **Telemetry is aggregate-only.** No caller identity or free-form query text is recorded.
- **Read-only by design.** No tool writes to an upstream, and the public server is intentionally
  no-auth; auth/quota/billing for a paid surface must live in front of the server, not in this
  codebase's public path.

The boundary that must survive into any paid listing: DataPulse proves what an official source was
**observed** to be at a known time and makes the observation/evidence reproducible. It never claims
that a publisher's data is semantically true, complete, or fit for a particular use.

---

## 2. What Pro adds, and why someone would pay

Candidates considered:

| Candidate | Buyer value | Why pay / why not first |
|---|---|---|
| **Bulk verify of many dataset ids in one call** | An agent or analyst checking 10–50 sources for a citation set, dashboard, RAG index, or pre-ingest gate currently makes 10–50 calls at ~1 req/s and assembles heterogeneous responses itself. One call returns compact per-id records, status summary, citation text, and receipt references. | **Chosen first slice.** Clear round-trip and rate-limit relief; output standardisation (one schema, deterministic field set) is itself useful; builds only on published artefacts; no upstream fetch and no semantic-truth claim. |
| **Live `verify_evidence` with higher limits** | Fresh transport checks across a batch without the public lock/cache/rate ceiling. | Valuable but not first slice. The public handler serialises outbound checks behind a process-local lock, caches 10 minutes, and has a 5 s per-tool budget. A paid batch needs explicit concurrency caps, source-politeness rules, per-call timeout semantics, and abuse controls. Ship after bulk published verification; keep it transport-only. |
| **Change / status subscription alerts** | Notify when status/freshness/drift changes for a watchlist. | Real recurring value, but not a one-run MCP tool. It needs durable subscriptions, identity, a scheduler, delivery channel, dedupe, and unsubscribe/retention handling; an MCPize request-scoped server that scales to zero has no scheduler storage. Defer until demand is observed. |
| **Signed evidence report export** | A portable audit artefact for a set of datasets: per-dataset published observations, receipt digest, receipt bundle/evidence links, licence/provenance, and a canonical `report_sha256` over the report body. | **Chosen alongside bulk verify** because it shares the same builder. Be precise: this is **not a new signature**. Each dataset record references published signed receipts; the report digest proves report integrity only. A future detached signature would require a deliberate signing-key design, not a key in a hosted MCP container. |
| **Priority SLA** | Guaranteed response / uptime / support response. | Not a code feature and not something this project can honestly sell at launch. MCPize hosting's Pro plan advertises a 99.9% uptime *target*, while a contractual uptime SLA with service credits is Enterprise-only per the gateway page. Keep buyer commitments to what the platform and maintainer can actually provide (best-effort support); do not write an SLA into the listing. |

### Chosen paid offering (eight-line summary)

1. **Name:** DataPulse Pro — paid workflow tools over DataPulse's published Malaysian public-data observations.
2. **Host:** MCPize-hosted remote MCP server, deployed from the GitHub repo at MCPize's `*.mcpize.run` URL.
3. **Free layer stays free:** the public no-auth MCP at `mcp.data-pulse.my` keeps its 19 single-dataset tools unchanged.
4. **Pro tool 1:** `bulk_verify_datasets` — one read-only call verifies up to 50 dataset ids and returns compact published status/freshness/licence/provenance/citation/receipt records plus a status summary and per-id errors.
5. **Pro tool 2:** `export_evidence_report` — deterministic JSON report for up to 50 ids with the same records, a report title, per-dataset receipt references, and a canonical `report_sha256` (report integrity, not a new signature).
6. **Defensible claims only:** published observations, signed published observations/receipt references, reproducible evidence, no semantic-truth/certification/legal-advice claim, read-only, no upstream writes.
7. **Plans:** Starter **$5/month** (2,000 tool calls/month included; $0.004/call overage) and Pro **$19/month** (25,000 tool calls/month included; $0.001/call overage). Subscription-first through MCPize's dashboard/Stripe; x402 per-call stays deferred behind `notes/x402-revisit-checklist.md`.
8. **First slice:** two Pro tools registered on a separate `pro_mcp` FastMCP app in `mcp/server.py`, selected by `DATAPULSE_PRO_MODE=1`, covered by hermetic tests in `mcp/tests/test_server.py`; free `mcp` inventory and `mcp.json` stay unchanged.

---

## 3. MCPize: what the docs actually say (fetched 2026-12-17)

Sources fetched with `curl` on 2026-12-17: `https://mcpize.com/faq`, `/pricing`, `/terms`,
`/developers`, `/developers/monetize-mcp-servers`, `/docs/monetization`,
`https://docs.mcpize.com/doc/{monetize-your-mcp-server,connect-github-to-mcpize,deploy-github-repo-with-mcp,deploy-server-with-mcpize,create-project-with-mcpize-cli}`,
`https://mcpize.com/case/mcpize-yaml` (the `mcpize.yaml` reference), `/hosting`, `/platform`,
`/gateway`, and the CLI schema `https://raw.githubusercontent.com/mcpize/cli/main/schemas/mcpize.schema.json`.
`https://mcpize.com/docs` itself returns HTTP 404; the docs live at `/docs/monetization` and
`https://docs.mcpize.com`, with the yaml reference at `/case/mcpize-yaml`.

### 3.1 Deployment and runtime

- **Deploy path:** connect a GitHub repo to MCPize, push code, and get a production URL
  `https://<slug>.mcpize.run` (FAQ says usually under 3 minutes; every push to main triggers a
  build/deploy; branch selection is available in the console). Alternatively use the CLI:
  `npx mcpize init`, `mcpize login`, `mcpize deploy`, `mcpize logs`, `mcpize secrets`,
  `mcpize rollback`, `mcpize doctor`. A server deployed on MCPize hosting is approved automatically
  once the deploy succeeds; externally hosted servers submitted through the dashboard get a manual
  review (usually within 24 hours).
- **Runtime:** TypeScript and Python are supported (hosting page says Python 3.10+, Node 18+);
  PHP and container runtime appear in the yaml reference. MCPize auto-detects a project from
  `package.json`, `pyproject.toml`, `requirements.txt`, `Dockerfile`, or `composer.json`;
  `mcpize.yaml` gives full control when needed.
- **Transport:** hosted servers speak Streamable HTTP at `https://<slug>.mcpize.run/mcp`
  (the gateway handles auth in front). STDIO servers are auto-bridged to HTTP by MCPize
  (`bridge.mode: stdio` + `startCommand.type: stdio`); a custom Dockerfile must use HTTP.
- **`mcpize.yaml` shape (schema `version: 1`, required `runtime`):** `runtime`, `name`, `description`,
  `entry`, `build.install`, `build.command`, `build.dockerfile` (container only),
  `startCommand.type` (`http|sse|stdio`), `startCommand.command`, `startCommand.args`,
  `secrets` (publisher env vars), `credentials` (subscriber BYOK), `credentials_mode`,
  and an optional top-level `pricing` block for x402. Example from the reference:
  ```yaml
  version: 1
  runtime: python
  entry: server.py
  build:
    install: pip install -r requirements.txt
  startCommand:
    type: http
    command: python server.py
  secrets:
    - name: MY_API_KEY
      required: true
      description: ...
  ```
- **What the repo needs for DataPulse Pro:** a `mcpize.yaml` at repo root (operator-owned next step,
  not in the first code slice), Python runtime, `entry: mcp/server.py`,
  `build.install: pip install -r mcp/requirements.txt` (FastMCP/httpx/cryptography already pinned in
  `mcp/requirements.txt`; `scripts.gen_per_dataset_receipt` and `scripts.verify_per_dataset_receipt`
  are stdlib on import), `startCommand.type: http`, `startCommand.command: python mcp/server.py`,
  and required publisher secrets `DATAPULSE_PRO_MODE=1` and
  `DATAPULSE_DISABLE_LOCAL_ARTIFACTS=1` (the second forces reads from the published
  `DATA_BASE` origin instead of any committed snapshot inside the container). The first slice also
  makes `python mcp/server.py` importable from repo root and honours injected `PORT` on `0.0.0.0`.
- **What the docs do NOT specify (verify at first deploy):** the health-check path/probe timeout
  and expected response, whether the platform injects `PORT` (assumed Cloud Run convention; the
  first slice accepts it), build-context size limits for this large repository, per-plan tool-level
  gating (docs describe plan usage/quotas/overage, not per-tool availability), and exact behavior of
  auto-detection when both `requirements.txt` and `mcpize.yaml` exist. `mcpize doctor` and build logs
  are the documented pre-deploy checks. The docs pages for deploy/connect are short video-step
  pages, so some operational details are not spelled out in text.

### 3.2 Subscriptions, x402, fees, payouts

- **Subscriptions:** buyer picks a plan (monthly/yearly), pays via Stripe Checkout, gets an API key
  tied to the subscription; requests pass through the MCPize gateway, which counts usage and
  enforces quotas. Plans are configured in the dashboard: name, price, included usage, overage rate,
  features. Pricing starts at **$5/month** per FAQ/pricing. Paid server subscription also lifts the
  25,000/month free-account gateway request cap (that cap is for buyers calling servers).
- **x402 pay-per-call:** per-tool pricing in USDC on Base; agent receives HTTP 402 with price,
  attaches signed USDC payment, facilitator verifies/settles to the developer's wallet, then tool
  runs; no signup/API key; min price `0.01`, max `100` USDC per call, up to 6 decimals; test on Base
  Sepolia first. The monetization doc and CLI schema place a `pricing:` block (`protocol: x402`,
  `network`, `recipient`, `asset: usdc`, `tools[]`) in `mcpize.yaml`. **Documentation inconsistency:**
  the `mcpize.yaml` reference FAQ says pricing is configured in the dashboard, not the yaml; the
  monetization doc says the dashboard is the source of truth at runtime and shows the yaml pricing
  block for x402. Treat dashboard as runtime truth and keep yaml in sync (dashboard shows an
  out-of-sync banner).
- **Revenue share:** developers keep **80%**; MCPize takes **20%** for servers monetizing on/after
  2026-06-10 (terms: servers active before that date keep a 15% Founding Member rate permanently;
  a new DataPulse Pro server will be at 80/20). Same split applies to x402; terms state each
  payment records the rate in force.
- **Payouts:** balance accrues; once it reaches **$50** it is transferred automatically via Stripe
  Connect (no fixed payout day; 2–7 business days per monetization page). Stripe Connect payouts
  cover US, Canada, UK, Switzerland, Norway and all EU countries; elsewhere PayPal is available if
  the account can receive payments. Terms require completed identity verification and tax
  documentation before payouts; suspended developers forfeit pending payouts. Tax handling/VAT/GST
  is handled by MCPize per its pages; developers remain responsible for reporting income.
- **Hosting plans:** Free $0 (1 hosted server, 1 vCPU/512 MB, 20 compute hours, 250K requests/month,
  7-day logs), Starter $9, Pro $29 (2 vCPU/2 GB, 5M requests/month, 99.9% uptime target, PR previews),
  Team $79, Scale $179, Enterprise custom. No overage charges on hosted request allowances; servers
  scale to zero when idle on Free. Start on Free; move up only if observed usage/resources need it.
- **Marketplace quality bar:** terms require genuine functional capabilities, accurate capability/
  limitation descriptions, no misrepresentation of integrations, no trivial placeholder servers;
  servers can be removed at moderation discretion. The listing must state the read-only observation
  boundary and the non-semantic-truth limitation plainly.
- **Auth on the gateway:** API key and OAuth 2.1 with PKCE (email/magic links/social providers per
  FAQ); gateway validates tokens before routing. Rate limiting is described per billing tier.

### 3.3 Prior x402 decision

`notes/x402-revisit-checklist.md` (2026-08-18) records a DEFERRED decision on x402 with a six-trigger
revisit around 2027-02-18, and says not to add x402 payment responses on any DataPulse endpoint
today. The owner decision on 2026-12-17 selects MCPize and allows subscriptions or x402. The
subscription route (MCPize dashboard + Stripe) does not depend on the x402 facilitator/wallet stack
that motivated the deferral and is the recommended launch path. Do **not** enable x402 in the first
listing; if enabled later, re-run that checklist, test on Base Sepolia first through MCPize, and
keep the subscription plans as the primary offer.

---

## 4. Price plans (suggested)

Prices are in USD, billed monthly by MCPize through Stripe; MCPize keeps 20% of gross and the
remaining 80% goes to the developer balance (threshold $50 payout).

| Plan | Monthly price | Included usage | Overage | Notes |
|---|---:|---:|---:|---|
| Starter | **$5** | 2,000 tool calls/month | $0.004/call | Same two Pro tools; enough for occasional batch audits and small agent workflows. |
| Pro | **$19** | 25,000 tool calls/month | $0.001/call | Same two tools at higher volume; lower marginal cost per call. Do not advertise an SLA or priority response guarantee. |

Both plans expose the same tools and the same per-call batch cap (50 dataset ids) — the server does
not attempt to read plan tiers, and MCPize's docs describe the gateway enforcing plan quotas/usage
rather than per-plan tool gating. A single bulk call counts as one tool call regardless of whether
it carries 1 or 50 ids; if that economics proves too generous, the first lever is the plan's
included-call/overage numbers or a future per-id metering feature, not a silent server-side cap.

Optional x402 later (not launch): per-call prices of **$0.02** for `bulk_verify_datasets` and
**$0.05** for `export_evidence_report`, set in the `pricing:` block per the monetization doc, tested
on Base Sepolia, then Base. Same 80/20 split. This remains subordinate to the x402 revisit checklist.

---

## 5. First minimal slice (single codex terra run)

The first slice ships the Pro server surface without touching the free public server's tool
inventory or requiring a new source module:

- **Files:** `mcp/server.py` (code) and `mcp/tests/test_server.py` (hermetic tests appended).
- **Separate Pro app:** add a `pro_mcp` FastMCP instance next to `mcp`, with the same error/usage
  middleware, and register the two Pro tools only on `pro_mcp`. The free `mcp` app keeps its 19
  tools; `mcp.json` remains a free-surface advertisement derived from `mcp`.
- **Pro tools:**
  - `bulk_verify_datasets(dataset_ids: list[str])` — 1–50 ids; de-duplicates first-seen order;
    returns compact records from the published manifest + health snapshot for known ids with a
    health row, and per-id `errors` entries (`unknown_dataset_id` or
    `no_published_health_row`) for the rest. No upstream request; no live fetch; no writes.
  - `export_evidence_report(dataset_ids: list[str], title: str | None = None)` — same records in a
    titled report envelope, plus `report_sha256` computed as
    `sha256:` over canonical JSON (`json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))`)
    of the report body with `report_sha256` omitted. Not a new signature.
- **Output boundary markers:** both responses carry `scope: "published_observations"`,
  `semantic_truth_claimed: false`, the snapshot timestamp/schema, status counts, per-record citation
  text, `receipt_digest`, and the published receipt evidence/bundle URLs. All tool annotations are
  the existing read-only four-hint set; descriptions say read-only, published-artefact-only, no
  semantic-truth claim, and report digest is not a signature.
- **Entrypoint readiness:** select `pro_mcp` when `DATAPULSE_PRO_MODE` is truthy
  (`1/true/yes/on`), else `mcp`; keep the existing `mcp.run(...)` call intact (existing AST test
  requires exactly one `mcp.run` with `stateless_http=True`); bind `0.0.0.0` on an injected `PORT`
  when `MCP_HOST`/`MCP_PORT` are unset; make `python mcp/server.py` from repo root import `scripts`
  by inserting the repo root on `sys.path` before those imports.
- **Out of scope for the slice:** `mcpize.yaml`/dashboard listing/payout setup (operator deployment
  steps), live batch `verify_evidence`, alerts, any new signing key, any change to free tool
  count/metadata, `mcp.json`/`agent.json` regeneration, and any network calls in tests.
- **Why this is safe for the gate:** the only authorised non-test source path is the existing
  `mcp/server.py`; its dependent test modules are derived by `scripts/brief-blast-radius.sh` (repo
  absent this tool, so the dotfiles script is used against the brief). Tests are appended to the
  existing `mcp/tests/test_server.py`, avoiding a missing new test path at preflight.

### Acceptance shape

`bash scripts/tests/run-all.sh <the full derived dependent-module set> -k "test_pro_" -q && bash scripts/tests/test_pipeline_checkout_restore.sh`

The `-k "test_pro_"` selector runs the new hermetic tests without executing the whole dependent
suite (the full tree is minutes-scale); the derived module paths are named in the acceptance so the
closure gate sees complete coverage. The shell dependent `test_pipeline_checkout_restore.sh` is run
separately because the repository runner passes arguments to pytest.

---

## 6. Risks and watch items

- **Legal / pre-revenue gates (from the 2026-12-17 dotfiles notes):** two companion notes were
  authored in parallel on 2026-12-17 — a pre-revenue legal gap note and a draft ToS/privacy
  skeleton. They are research/drafting support, not legal advice. Before publishing the paid
  listing or taking a first payment, complete their hard gates: confirm SSM sole-proprietorship/
  trade-name registration; have Malaysian counsel finalise paid ToS and a PDPA privacy notice in
  Bahasa Malaysia and English; publish the 2024 e-trade Schedule disclosures in Bahasa Malaysia;
  confirm in writing with MCPize who is merchant/seller of record, data-controller roles, refund
  handling, and the Malaysia payout route/fees; complete a per-source commercial-reuse licence
  audit (the catalogue records 5 datasets with unstated/unverified licence — exclude or clearly
  mark them from the paid tier until written permission, and verify the 115 "OGL Malaysia" labels);
  preserve attribution/licence links/notices in paid responses and never paywall required notices;
  and get accountant sign-off on service-tax/income-tax/e-Invoice treatment. The first code slice
  does not implement a licence-clearance filter; that is a pre-launch product/data gate.
- **MCPize docs gaps:** healthcheck path, `PORT` injection, large-repo build context, and build
  commands are not fully specified in fetched docs; verify with `mcpize doctor`/build logs and a
  first free-plan deploy before publishing the listing.
- **Data freshness vs. container copy:** without `DATAPULSE_DISABLE_LOCAL_ARTIFACTS=1`, the server
  could read a committed snapshot inside the container. Set the secret in deployment.
- **Payout/identity:** Stripe Connect identity + tax docs are mandatory; suspended accounts forfeit
  pending payouts; do not publish paid plans until identity/payout path is confirmed.
- **x402:** deferred checklist remains in force; launch subscription-only.
- **Quality/moderation:** the listing must avoid overclaiming and must describe the observation
  boundary explicitly; MCPize can remove servers that misrepresent capabilities.
- **Blast radius on the free server:** the Pro app is separate and tests assert the free 19-tool
  inventory is unchanged, but any edit to `mcp/server.py` touches the deployed source identity; the
  full repo CI/derive flow (not the scoped acceptance) remains the authority before landing.
