# DataPulse Pro — MCPize marketplace listing assets

**Prepared:** 2026-12-17
**Host:** MCPize (`https://<slug>.mcpize.run/mcp`, Streamable HTTP behind the MCPize gateway)
**Status:** listing copy for the first paid slice; not yet published. Prices/compliance facts were
checked against `https://mcpize.com/faq`, `/pricing`, `/terms`, `/docs/monetization`, and
`/case/mcpize-yaml` on 2026-12-17.

---

## Identity

- **Title (<=30 chars):** `DataPulse Pro: Bulk Verify` (26 characters)
- **Category:** `Data and Analytics` (MCPize marketplace slug: `data-analytics`)
- **Short description (<=200 chars):** `Bulk-verify up to 50 Malaysian public dataset observations in one read-only call: status, freshness, licence, provenance, receipt references and a canonical evidence report.`
- **Tags (suggested):** `malaysia`, `open-data`, `verification`, `evidence`, `data-quality`, `mcp`

## Long description

DataPulse Pro adds batch workflow tools on top of DataPulse's published observations of official
Malaysian public datasets. The free public DataPulse MCP remains available separately at
`https://mcp.data-pulse.my/mcp` for single-dataset lookups; this paid server is for agents and
teams that need to verify many dataset ids in one call and keep a reproducible record of what they
relied on.

`bulk_verify_datasets` accepts up to 50 dataset ids and returns one compact, consistent record per
dataset: published status, freshness fields, licence and source provenance, citation text, the
published per-dataset receipt digest, and the published evidence/receipt bundle URLs. Unknown or
unpublished ids are reported per id in an `errors` list without discarding the known ids, and a
`summary.by_status` count gives an immediate portfolio view. The tool reads only DataPulse's
published catalogue and health snapshot; it makes no live upstream request and performs no writes.

`export_evidence_report` returns the same records in a deterministic, titled JSON report envelope
with a `report_sha256` computed over the canonical report body. The digest proves the integrity of
the report contents; it is **not a new signature**. Each dataset record points to DataPulse's
published signed observation/receipt artefacts, which can be checked independently with the
published receipt bundle URL, `verify_dataset` on the free MCP, or the single-file external
verifier.

What DataPulse is — and is not: it observes whether an official source is reachable, how fresh its
content is, which licence applies, whether structure/record count changed, and when the observation
was signed; it makes each observation reproducible. It does not replace the official source, does
not certify that a publisher's data is semantically true, complete, or fit for a particular use,
and does not give legal advice on licences. A stale, discontinued, unreachable, degraded or
unknown-freshness dataset is reported with its explicit status rather than a blanket green tick.

## Plans (suggested for MCPize dashboard)

Prices in USD; billed monthly through MCPize/Stripe. MCPize keeps 20% and the developer keeps 80%
for servers monetizing on/after 2026-06-10; payouts accrue to a $50 balance and go through Stripe
Connect (PayPal fallback where Stripe Connect does not support the country). Subscription only at
launch; x402 per-call is deliberately not enabled in this listing (see the x402 revisit note).

| Plan | Price | Included | Overage | Plan description |
|---|---:|---:|---:|---|
| **Starter** | **$5/month** | 2,000 tool calls/month | $0.004/call | For occasional batch verification and small agent workflows. Both Pro tools included, up to 50 dataset ids per call. |
| **Pro** | **$19/month** | 25,000 tool calls/month | $0.001/call | For teams and pipelines verifying many datasets repeatedly. Both Pro tools included, up to 50 dataset ids per call. No SLA is promised; support is best effort. |

No free plan is needed on this listing: the free public MCP at `https://mcp.data-pulse.my/mcp`
stays free and unchanged, while this paid server carries the batch workflow tools.

## Tools (as implemented by the first slice)

| Tool | One-line description |
|---|---|
| `bulk_verify_datasets` | Verify up to 50 dataset ids in one read-only call: per-dataset published status, freshness, licence, provenance, citation text, receipt digest and receipt/evidence links, plus a status summary and per-id errors. |
| `export_evidence_report` | Return a deterministic titled JSON evidence report for up to 50 dataset ids with the same records and a canonical `report_sha256` over the report body (report integrity, not a new signature). |

All Pro tools are read-only (`readOnlyHint: true`, `destructiveHint: false`,
`idempotentHint: true`, `openWorldHint: true`), never write to upstream sources, and never claim
semantic truth of publisher data.

## Five FAQ entries

**1. Does DataPulse Pro certify that a dataset is accurate or semantically true?**
No. DataPulse observes the condition of an official source — reachability, freshness against
declared cadence, licence, structure/record-count change, and signed observation evidence — and
makes the observation reproducible. It does not assert that a publisher's data is semantically
true, complete, or fit for a particular use, and it is not legal advice on licence interpretation.

**2. How many dataset ids can I verify in one call?**
Both `bulk_verify_datasets` and `export_evidence_report` accept 1–50 dataset ids per call. Input
order is preserved with duplicates removed first-seen; known datasets with a published health row
return structured records, while unknown ids or ids without a published health row are returned in
`errors` rather than failing the whole batch.

**3. Is bulk verification a live check of the upstream source?**
No. These tools read DataPulse's published catalogue and health snapshot (the live published
artefacts behind `www.data-pulse.my`), so they do not fetch upstream sources and do not mutate
anything. For a single-dataset, rate-limited live transport comparison, use `verify_evidence` on the
free public MCP; unlike bulk verify, `verify_evidence` performs a bounded live request and can
return `not_verifiable` (for example for browser-dependent sources). Live transport comparison is
still not a claim of semantic truth.

**4. What does `report_sha256` prove?**
It is the SHA-256 digest (`sha256:` prefix) over the canonical JSON of the report body with
`report_sha256` omitted. A recipient can recompute it to detect edits to the report contents. It is
not a new signature. The dataset records carry `receipt_digest` and published evidence/receipt bundle
URLs, which refer to DataPulse's existing signed observation artefacts and can be checked
independently (free `verify_dataset` or the published external verifier).

**5. How do I connect, and how is billing handled?**
Connect an MCP client to the MCPize server URL ending in `/mcp` using the MCPize gateway's API key
or OAuth 2.1 sign-in; the gateway forwards Streamable HTTP MCP traffic to the server and enforces
plan quotas. Subscriptions are billed in advance monthly through MCPize/Stripe, renew automatically
unless cancelled before the end of the period, and can be changed/cancelled from the MCPize account
per MCPize's terms. Cancellation takes effect at the end of the billing period.

## Three sample calls

All samples are MCP `tools/call` requests to the hosted Pro server; responses are returned as MCP
tool content. The response fields listed are the stable contract; status/freshness values are
dataset-specific observations, not constants.

### 1. Bulk-verify a citation set

```json
{
  "name": "bulk_verify_datasets",
  "arguments": {
    "dataset_ids": ["fuelprice", "cpi_3d", "dosm_lfs_month"]
  }
}
```

Returns `results[]` (one record per dataset id with `status`, `last_checked`,
`content_freshness_date`, `licence`, `source`, `citation_text`, `receipt_digest`,
`evidence_url`, `receipt_bundle_url`), `summary.by_status`, `errors[]`, and
`semantic_truth_claimed: false`.

### 2. Mixed known and unknown ids

```json
{
  "name": "bulk_verify_datasets",
  "arguments": {
    "dataset_ids": ["fuelprice", "not_a_dataset"]
  }
}
```

Returns the known dataset's record in `results[]` and an `errors` entry for `not_a_dataset`
(`{"dataset_id": "not_a_dataset", "error": "unknown_dataset_id"}`); the batch is not discarded.

### 3. Export a canonical evidence report

```json
{
  "name": "export_evidence_report",
  "arguments": {
    "dataset_ids": ["cpi_3d", "cpi_4d", "cpi_5d"],
    "title": "Q4 CPI source audit"
  }
}
```

Returns the report fields plus top-level `datasets[]` and `report_sha256` (`sha256:` over the
canonical JSON of the report body with `report_sha256` omitted). Recompute the digest to confirm
the report body has not changed; verify individual signed receipt references through their
published bundle/evidence URLs or the free `verify_dataset` tool.

---

## Claims checklist (for listing review)

- Uses "published observations", "signed observations/receipts", "reproducible evidence",
  "receipt references" — no "semantic truth", "certified accurate", "truth score", or legal
  permission claims.
- Says the free public MCP is separate and unchanged at `https://mcp.data-pulse.my/mcp`.
- Says report digest is report integrity, not a new signature.
- Does not promise an SLA; Pro plan support is best effort.
- Subscription prices/payout mechanics match MCPize docs fetched 2026-12-17; x402 is not enabled.
- **Do not publish or invoice before the legal pre-launch gates in the 2026-12-17 dotfiles legal
  gap note are cleared:** SSM registration/trade name, Malaysian counsel-reviewed paid ToS and
  PDPA notice in BM/English, BM e-trade listing disclosures, written MCPize merchant-of-record/
  data-role confirmation, per-source licence audit (exclude or mark the 5 datasets with unclear
  licences before charging), attribution in responses, and accountant sign-off on tax/e-Invoice.
  This file is listing copy, not a legal or tax opinion.
