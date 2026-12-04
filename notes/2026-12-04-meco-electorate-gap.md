# GE15 electorate catalogue check — 2026-12-04

Board card `t_8f258201` · repository revision `0e2e2ee8a92c02029e121aec2fd840d7315d7aea`

**The repository does not catalogue 21,173,638 as a GE15 electorate total or as a dataset row count.** There is no dataset ID, file or field carrying that value in the tracked checkout. The literal search found zero matches, and neither `datapulse.json` → `datasets[].expected_record_count` nor `health/latest.json` → `datasets[].record_count` equals `21173638`. The manifest contains 15 `meco_` IDs, covering 12 results CSVs and three maps CSVs.

**Closest existing entry is `meco_consol_stats` (MECo Consolidated Contest Statistics).** `data/json/meco_consol_stats.json` → `fields[]` lists `date`, `election`, `state`, `seat` and the integer `voters_total`. The last field describes the electorate for a contest. The repository has the field definition and probe metadata. It does not contain the CSV rows needed to verify a GE15 sum. `meco_raw_stats` exposes the same field and the same row count. `meco_cartogram_electorate_k` has 207 rows of cartogram scale factors (`k`).

| Card requirement | GE15 electorate of 21,173,638 | Closest entry `meco_consol_stats` |
| --- | --- | --- |
| Licence | Missing. The catalogue has no licence tied to the source of this figure. | Present. `datapulse.json` → `datasets[id=meco_consol_stats].licence` is `CC0-1.0`, also present in `data/jsonld/meco_consol_stats.json` → `license`. |
| Custodian | Missing. The catalogue identifies no custodian for the source of this figure. | Present. The same manifest row has `custodian: thevesh` and `steward: Thevesh Theva`. `custodians.json` → `custodians.thevesh.name` confirms the name. |
| Size | Missing. There is no file size tied to a GE15 electorate dataset. | Present in probe metadata. `health/latest.json` → `datasets[dataset_id=meco_consol_stats].content_length` is **1,379,215 bytes**. The manifest row has no size field. |
| Record count | Missing. There is no GE15-specific `21173638` value. The catalogue does not establish that the figure counts records. | Present. The manifest row has `expected_record_count: 10092`. The `2026-11-08T04:37:31Z` probe in `health/latest.json` and `data/json/meco_consol_stats.json` both show `record_count: 10120`. These are full CSV contest-row counts. |

The `meco_consol_stats` attestation dated 2026-12-01 identifies the source via `payload.source_url` and carries a `payload.content_fingerprint` object. Its payload has no `record_count` or `content_length` fields.

**Follow-up brief.** Verify the source and what 21,173,638 counts, then add only the sourced GE15 electorate total to `meco_consol_stats` if it derives from its `voters_total` values. A verified distinct dataset would need its own licence, custodian, byte size and row count.

## Commands run

```bash
git status --porcelain=v1 --untracked-files=all
git rev-parse --show-toplevel HEAD
bash -c 'test -f notes/2026-12-04-meco-electorate-gap.md'
git grep -Il -E '21,173,638|21173638|21[._ ]173[._ ]638' -- .
jq -r '.datasets | map(select(.id | startswith("meco_"))) | group_by(.source)[] | [length,.[0].source] | @tsv' datapulse.json
jq -r '.datasets[] | select(([.id,.name,.source,.url] | join(" ") | test("electorate|electoral.roll|voter|GE15|meco|election|spr.gov.my"; "i")) and (.id | startswith("meco_") | not)) | [.id,.name,.source,.url] | @tsv' datapulse.json
jq -r '.datasets[] | select(.expected_record_count == 21173638) | .id' datapulse.json
jq -r '.datasets[] | select(.record_count == 21173638) | .dataset_id' health/latest.json
jq -c '.datasets[] | select(.id | test("^meco_(consol_stats|raw_stats|cartogram_electorate_k)$")) | {id,source,licence,custodian,steward,expected_record_count,size_fields:(keys | map(select(test("size|length"))))}' datapulse.json
jq -c '.datasets[] | select(.dataset_id | test("^meco_(consol_stats|raw_stats|cartogram_electorate_k)$")) | {dataset_id,record_count,content_length,shape_basis,last_checked}' health/latest.json
jq '.custodians.thevesh' custodians.json
jq -c '{file:input_filename,id,licence,record_count,fields:[.fields[].name]}' data/json/meco_{consol_stats,raw_stats,cartogram_electorate_k}.json
jq -c '{file:input_filename,identifier,license,creator}' data/jsonld/meco_{consol_stats,raw_stats,cartogram_electorate_k}.json
git ls-files 'samples/*meco*' 'data/*meco*.csv' 'data/*meco*.parquet'
git ls-files 'attestations/*/meco_consol_stats.json' | tail -1 | xargs jq -c '{file:input_filename,keys:(.payload|keys),dataset_id:.payload.dataset_id,record_count:.payload.record_count,content_length:.payload.content_length}'
git ls-files 'attestations/*/meco_consol_stats.json' | tail -1 | xargs jq -c '.payload | {date,source_url,content_fingerprint_type:(.content_fingerprint|type),content_fingerprint_keys:(.content_fingerprint|if type=="object" then keys else [] end)}'
test -f notes/2026-12-04-meco-electorate-gap.md
grep -c meco notes/2026-12-04-meco-electorate-gap.md
git diff --check
git diff --no-index --check /dev/null notes/2026-12-04-meco-electorate-gap.md
```

The pre-write file check and tracked-file literal search each exited `1` (file absent and no match, respectively). The final file check exited `0`. The no-index diff exited `1` for the new file and printed no whitespace errors.
