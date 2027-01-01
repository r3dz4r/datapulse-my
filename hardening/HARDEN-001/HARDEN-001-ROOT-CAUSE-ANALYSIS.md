# HARDEN-001 root cause analysis

The [cross-impact matrix](HARDEN-001-CROSS-IMPACT-MATRIX.csv) indexes all 28 Python and five jq cases, six corrected boundary controls and four additional investigations. In the raw Python replay, `classification` is a string emitted by the original harness, sometimes unconditionally. Read the actual fields and the independent decisions in `scripts/replay.py` and the matrix. This investigation found no evidence of signature forgery, a production incident caused by OPEN-MY or a shared OPEN-MY replay implementation in these paths.

## HARD-001 · Future signals

The direct classifier and due-mode carry calculation floored and clamped negative HTTP age. An observation on 31 December could then treat a 1 January Last-Modified as fresh for zero days. Pinned jq case J01 reproduces this. The curl path also passed arbitrary text to GNU date, which understands relative expressions.

The wire adapter normalizes standard GMT HTTP dates. The classifier validates instants, offsets and calendar round trips, retains the source timestamp and refuses a positive offset from the observation clock. **Forward tolerance is zero**. For a measured time series, invalid or future headers give `unknown-freshness`, null age and `invalid-last-modified` or `future-last-modified`. A carried header is checked against the original observation, so elapsed wall time cannot rehabilitate it. Non-time-series and transport outcomes retain their precedence.

A content date can be a period or a future effective date. Future content alone supplies no evidence of publication. The rejected value is available as `rejected_content_freshness_date` and a separately valid HTTP clock can support a fallback. Publication time never substitutes for probe time. Tests cover equal UTC instants, a microsecond ahead, historic carries, an effective date, a reference and a lag allowance.

## HARD-002 · Ambiguity before canonicalization

Ordinary JSON decoding selected the last occurrence of a member. A contradictory receipt ID could disappear before the payload and signature checks, and contradictory dates could collapse before fuel projection. Separately, dictionary comprehensions could select one of two dataset rows. These are **input interpretation failures**. Mutating the signed payload already failed verification.

The shared byte reader checks key pairs during decoding at every depth. Consumers enforce roots and unique entity identifiers before indexing. DSSE inputs are validated once and the same bytes feed the canonical generator. The downloadable external verifier retains its standalone reader with corresponding checks. Raw capture bytes retain their own digest. The normalized projection and canonical receipt digest identify different objects. Signed field selection and canonical serialization stay unchanged.

## HARD-003 · Parser and arithmetic boundaries

The previous parsers normalized some invalid offsets and accepted conflicting timezone markers on selected paths. The shared parser requires ASCII calendar date and time through seconds, uppercase T, optional one to six fractional digits, then Z, z or a signed HH:MM with hours 00–23 and minutes 00–59. It rejects missing zones, impossible dates and overflow, then normalizes to UTC. Date-only content is interpreted at UTC midnight. The deployment gate keeps its narrower UTC contract. The HTTP wire adapter and day-only corpus metadata have separate grammars. Observation clocks beyond the supplied comparison clock cannot establish freshness.

The archived P06 expectation is incorrect. From 0001-01-01 to 9999-01-01 there are 87,640,656 hours. Its 87,649,392-hour bound ends on 9999-12-31. Adding a microsecond in January remains inside that bound. Both baselines **did** lose a microsecond at the matching January and December bounds. The gate compares integer microseconds against decimal hours, includes equality and rejects booleans, nonfinite values and nonpositive bounds. See T01–T06 and `runs/provenance.json`.

## HARD-004 · Incomplete transfers

The shell collector already used the curl exit status. Both broken loopback responses returned HTTP 200 with curl exit 18. Python urllib readers leaked `IncompleteRead`, and a bounded read alone would allow some short bodies. The pilot and external reader check framing, size, identity encoding and completeness and report typed errors. Non-success or incomplete captures cannot be sealed as full observations. ArcGIS bounds streamed responses and normalizes request and JSON failures. GTFS checks the curl result and limits archive size. Fleet availability consumes history and counts malformed selected records as skipped.

The loopback fixture exercises a declared short body, broken chunk, early close, timeout, unsupported gzip payload, empty 200, excess bytes, HTTP 503 and a subsequent valid 200. The caller must initiate that subsequent request. There is no hidden retry. A header-only reachability check can establish transport status only. An unframed close-delimited response offers no independent expected byte count.

## HARD-005 · Evidence bounds

Invalid UTF-8 escaped the verifier's original exception handling. Arrays and extreme nesting already failed on the audited interpreter. Limits now have explicit diagnostics and compatible writer checks. The original OPEN-MY oversized-column failure was not demonstrated against DataPulse.

| Limit | Rationale and test |
| --- | --- |
| 64 MiB JSON or published artifact | The audited snapshot measured 13,076,723 bytes, the manifest 541,830 and the day 57,063. Leave growth room while bounding reads. Tests exercise a scaled producer limit and actual 67,108,864 and 67,108,865 byte inputs. |
| 4,096 UTF-8 bytes per field name | The largest measured key in those documents was 39 bytes. Bound pathological metadata without restricting ordinary values to the key limit. |
| 64 container levels | The largest measured depth was 10. Reject extreme nesting with controlled errors including parser recursion failures. |
| 25 MiB pilot transfer | Match the global raw policy in config/observation-policies.json. Lower dataset retention limits still apply. |
| Configured ArcGIS response cap and GTFS 250,000,000-byte envelope | Retain collector-specific ceilings. The GTFS static download uses the existing decompression budget as its download ceiling too. |

See `runs/dimensions.json`. These bounds do not guarantee peak resident memory. Decoding and canonicalization allocate additional memory. JSONL history is processed by line. Monitor growth and reconsider caps before introducing larger legitimate products.

## HARD-006 · Two different policy questions

`build_health_snapshot` in scripts/check.sh owns publication. The optional `--compare-health` path asks how a simplified Python classifier would rate that same evidence. It supplies frequency and type without all manifest overrides. It prioritizes the content clock and uses fractional days. Using its output as a release oracle would incorrectly treat intended policy differences as defects.

The archived comparator output reproduced byte for byte. Both jq carry projections preserved all 448 statuses. The audited mixed projection, passing rows with the exact batch clock through the updated-row branch, also matched all 448. This is a replay of stored fields. The original HTTP conversations cannot be recovered. The [ledger](HARDEN-001-FRESHNESS-POLICY-RECONCILIATION.csv) gives both outcomes, signals, clock differences, applied rules, lag removal and recommended treatment for every ID.

| Disjoint reason for a status change | Rows | Evidence |
| --- | ---: | --- |
| Whole-day age versus fractional days | 75 | Floor and fractional grades independently reproduce opposite sides of the inclusive cadence threshold. |
| Content observation lag | 31 | Removing the allowance alone changes the published outcome to the comparator's. It never discounts HTTP age. |
| As-required defaults | 21 | Primary uses 135 and 270 days. The diagnostic requires an explicit publisher date field. |
| Date-only browser measurements | 2 | doe_apims and doe_rqims provide day precision against hourly cadence. Neither reconstruction proves hourly currency. |
| Reference override | 2 | The diagnostic misses the manifest reference_table flag. |
| Withdrawal precedence | 2 | HTTP 404 maps to discontinued in primary and unreachable in the diagnostic. |

The 133 differences include 116 earlier observations and 17 observations at the snapshot clock. These clock counts overlap the six causes. Both classifiers use the same snapshot, so website lag cannot explain these differences. There were 58 fresh to aging, 39 aging to stale, 19 fresh to unknown-freshness, 11 fresh to stale and two each of aging to unknown-freshness, reference to unknown-freshness and discontinued to unreachable. Preserve domain rules. No historical row was rewritten. Review sub-day publisher precision separately.

## HARD-007 · Scope of verification

The per-dataset CLI could print generic success after canonical structure, digest and statement comparisons with a synthetic signature. This path intentionally omits cryptographic checks when no cosign executable is selected. Output now names the unperformed checks. Requested verification requires the artifact and successful cosign identity and issuer verification. The Pages workflow requests cosign on the batch and per-item paths and withholds failed items. No workflow edits were made.

The observation CLI also printed successful signature and receipt identity lines on a failing tamper case. It now distinguishes those checks. The standalone verifier's head path had unresolved references. A synthetic signed chain exercises the real Ed25519 check and rejects a substituted head signature before the injected Rekor boundary. Historical evidence uses the supplied key registry. Registry ownership, key custody and independent transparency-log inclusion remain outside that test.

## HARD-008 · Row presence versus observation

The Pro helper counted projected rows even without last_checked. It also deduplicated output while reporting the original request length. Counters now identify row presence, valid observation clocks, classifications, unique requests and the absence of cryptographic operations. The refusal path validates the public snapshot clock. See the [client contract](HARDEN-001-API-COMPATIBILITY.md).

## HARD-009 · Exact accounting

Set membership hid duplicate failure IDs and empty dataset lists let per-dataset checks run zero times. Both mutations were accepted by each baseline using the repository's derived history fixture. The verifier now enforces ID uniqueness, affected-set rules, required evidence, typed fields and chronological checks. The two aggregate records and the explicit BNM sentinel retain their documented empty sets. Derived history is test data and cannot establish historical prevalence.

The repository runner delegates to pytest with its exit status. The CI gate invokes pytest directly. This package also binds the test inventory, candidate and streams, checks actual outcomes against explicit expectations and runs deliberate corruptions. An omitted or skipped test cannot supply a pass. The checksum manifest detects accidental substitution when compared to the independently retained archive digest. It provides no signing identity.

## Fuel fields

The fuel projection preserves diesel_skds and diesel_budi, including nulls. The mutation test changes each value separately and observes a different projection digest. Whitespace changes raw bytes without changing that projection. These fields can therefore affect normalized difference detection and digests of captured observations. Neither field defines a freshness clock or a direct economic claim in the reviewed health or receipt paths. Receipts bind health claims and artifacts. They supply no formal definition for either price. No official definition was established within the permitted sources. Keep the values and exclude unverified subsidy, eligibility or price interpretations from economic conclusions.
