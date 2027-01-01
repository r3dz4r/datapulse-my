# Client compatibility

## Public MCP

No tool was added, removed or renamed. No input schema or annotation changed. The regenerated public advertisement matches the archived one after substituting the MCP source revision and date. The four mandatory annotations are present on each advertised tool. This was verified with the in-process server and generation in scratch. See `runs/provenance.json` and `runs/mcp.stdout`.

A missing or malformed snapshot clock now yields the existing `snapshot_stale` refusal even when there are no other refusal reasons. Duplicate dataset IDs, conflicting JSON fields and invalid artifact roots fail before indexing. Clients should treat these as unusable evidence. Avoid selecting a conflicting row or treating a refusal as a successful verification. Reachability through a transport check establishes only what that check measured. It cannot authenticate a receipt or prove a complete body.

## Pro bulk verification and export

The tool inputs, order of first occurrence, error collection, results array in bulk, datasets array in export, status summary and v1 schema identifiers remain. This is an additive extension with **two behavior changes** for unprobed rows. They no longer contribute to verified_count and their receipt_digest is null. A malformed measured clock, absent snapshot clock for a measured row, or observation later than the snapshot becomes an invalid_observation_time error. Strict clients that forbid additional properties or expect a non-null string digest need an update before rollout.

| Field | Interpretation |
| --- | --- |
| requested_count | Length of the input list with repetitions |
| unique_requested_count | Distinct IDs, including those producing errors |
| published_row_count | Rows returned after validating evidence fields, including unprobed rows |
| published_observation_count | Returned rows with a valid observation clock and projectable evidence |
| verified_count | Compatibility field for published_observation_count. Inspect verified_count_scope before using it |
| freshness_classified_count | Measured rows classified fresh, aging or stale |
| unknown_freshness_count | Rows with unknown or unknown-freshness status, potentially including unprobed rows |
| unprobed_count | Rows with no last_checked |
| error_count | Distinct IDs that failed, with per-ID errors |
| receipts_retrieved_count | Zero for these reference-only operations |
| evidence_structurally_validated_count | Zero. No receipt structure was independently checked |
| cryptographically_authenticated_count | Zero. No signature was authenticated by either operation |
| receipt_scope | expected_references_only |
| verified_count_scope | published_observations_with_projectable_evidence |

For the local six-request test, five unique requests yield three rows and two errors. Of the three rows, two are observed, one classified and one unprobed. Two have unknown freshness. These categories overlap. Use unique_requested_count = published_row_count + error_count and published_row_count = published_observation_count + unprobed_count. Never use verified_count as an authenticated-receipt total.

A receipt digest is computed locally over canonical evidence bytes. The two URLs point to expected resources. No receipt fetch is implied. Export retains the explicit disclaimer that it is not a new signature and makes no publisher truth claim. The extra fields affect report_sha256. Recompute it over the entire canonical report without that field. Do not compare digests across schema content changes. Local integration tests fail if these tools fetch receipt bytes and independently recompute the report digest. No authenticated Pro endpoint was contacted.

## CLI and artifact consumers

* A structural per-dataset CLI success still exits zero but explicitly leaves signature, signing identity, issuer and trust chain unverified. Consumers that parse the previous generic success string must migrate. For authenticity, supply cosign and the expected HTTPS identity and issuer and require zero exit status. Absent tools, nonzero verification and missing required evidence fail closed.
* Observation verification authenticates canonical payload bytes under the supplied registry. The receipt hash, key window, predecessor linkage and health artifact binding are distinct checks. Use --require-health-binding when the artifact is mandatory. A day walk without an external head provides no independent anchor.
* Valid historical Ed25519 payloads and normalized health hashes retain their formats. Data outside the strict JSON and timestamp grammar now fails explicitly. Producers must retain raw bytes separately from normalized projections.
* The existing health status taxonomy remains intact. Consumers must allow null age and handle future-last-modified, invalid-last-modified and the separate rejected_content_freshness_date diagnostic. A future effective date can coexist with a usable independent HTTP timestamp.
* The strict input reader in scripts/health_policy.py is a runtime dependency of affected scripts and MCP. Include it in any later authorized packaging exercise. A helper-only revision is outside the current MCP source-marker file list.
