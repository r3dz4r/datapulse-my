# GE15 electorate decision, 2026-12-04

Board card `t_8f258201` · checkout `9aadbaf77c6d933603100ff2a2dc4ccb822ae61c`

**Verdict — 21173638 is derivable with provenance as the GE15 parliamentary electorate by summing integer `voters_total` over the 222 rows where `election == "GE-15"` in the declared `meco_consol_stats` CSV, probed 2026-12-04 UTC.** [Attested source URL](https://raw.githubusercontent.com/Thevesh/paper-meco-results/main/data/consol_stats.csv)

The 221 contests dated 2022-11-19 account for 21,039,771 registered voters. P.017 Padang Serai in Kedah, dated 2022-12-07, adds 133,867. The 222 rows cover each seat code from `P.001` through `P.222` once. Across the 10,202 CSV rows, only `GE-15` has an election-label sum of 21,173,638. Zero individual `voters_total` cells equal that figure.

Both tracked `meco_consol_stats` attestations dated 2026-12-04 declare the same `payload.source_url` as the manifest. Their fingerprints cover the first row or headers. The SHA-256 below identifies the complete CSV bytes returned by each live probe. The live file contained 10,202 rows and 1,386,559 bytes. The [earlier gap note](2026-12-04-meco-electorate-gap.md) records the previous probe's 10,120 rows and 1,379,215 bytes.

## Live probe command

```bash
python3 - <<'PY'
import csv
import hashlib
import io
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.request import urlopen

source_url = "https://raw.githubusercontent.com/Thevesh/paper-meco-results/main/data/consol_stats.csv"
target = 21173638
print(f"probe_utc={datetime.now(timezone.utc).isoformat(timespec='seconds')}", flush=True)
print(f"source_url={source_url}", flush=True)
with urlopen(source_url, timeout=30) as response:
    body = response.read()
    print(f"http_status={response.status}")
    print(f"effective_url={response.geturl()}")
print(f"csv_bytes={len(body)}")
print(f"csv_sha256={hashlib.sha256(body).hexdigest()}")

reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""))
rows = list(reader)
print(f"csv_header={','.join(reader.fieldnames)}")
print(f"csv_rows={len(rows)}")

ge15 = [row for row in rows if row["election"] == "GE-15"]
if not ge15:
    raise SystemExit("No GE-15 rows")
seat_counts = Counter(row["seat"].split(maxsplit=1)[0] for row in ge15)
expected_seats = {f"P.{i:03d}" for i in range(1, 223)}
print(f"ge15_rows={len(ge15)}")
print(f"ge15_distinct_seat_codes={len(seat_counts)}")
print(f"ge15_missing_seat_codes={sorted(expected_seats - seat_counts.keys())}")
print(f"ge15_extra_seat_codes={sorted(seat_counts.keys() - expected_seats)}")
print(f"ge15_duplicate_seat_codes={sorted(seat for seat, count in seat_counts.items() if count > 1)}")

by_date = defaultdict(list)
for row in ge15:
    by_date[row["date"]].append(int(row["voters_total"]))
for date, counts in sorted(by_date.items()):
    print(f"ge15_poll_date={date} rows={len(counts)} voters_total_sum={sum(counts)}")
    if len(counts) == 1:
        row = next(row for row in ge15 if row["date"] == date)
        print(f"ge15_single_contest={row['seat']} state={row['state']} voters_total={row['voters_total']}")

print(f"ge15_voters_total_sum={sum(sum(counts) for counts in by_date.values())}")
totals = Counter()
for row in rows:
    if row["voters_total"]:
        totals[row["election"]] += int(row["voters_total"])
print(f"election_labels_with_voters_total_sum_equal_to_{target}={sorted(label for label, total in totals.items() if total == target)}")
print(f"individual_voters_total_cells_equal_to_{target}={sum(row['voters_total'] == str(target) for row in rows)}")
PY
```

### Run 1 (exit 0)

```text
probe_utc=2026-12-04T11:35:53+00:00
source_url=https://raw.githubusercontent.com/Thevesh/paper-meco-results/main/data/consol_stats.csv
http_status=200
effective_url=https://raw.githubusercontent.com/Thevesh/paper-meco-results/main/data/consol_stats.csv
csv_bytes=1386559
csv_sha256=92870d5b7dfac9176a032844a5c9a9810e88a16850e5d84b9dc27eb9d805de0b
csv_header=date,election,state,seat,voters_total,ballots_issued,ballots_not_returned,votes_rejected,votes_valid,majority,n_candidates,voter_turnout,majority_perc,votes_rejected_perc,ballots_not_returned_perc
csv_rows=10202
ge15_rows=222
ge15_distinct_seat_codes=222
ge15_missing_seat_codes=[]
ge15_extra_seat_codes=[]
ge15_duplicate_seat_codes=[]
ge15_poll_date=2022-11-19 rows=221 voters_total_sum=21039771
ge15_poll_date=2022-12-07 rows=1 voters_total_sum=133867
ge15_single_contest=P.017 Padang Serai state=Kedah voters_total=133867
ge15_voters_total_sum=21173638
election_labels_with_voters_total_sum_equal_to_21173638=['GE-15']
individual_voters_total_cells_equal_to_21173638=0
```

### Run 2 (exit 0)

```text
probe_utc=2026-12-04T11:35:54+00:00
source_url=https://raw.githubusercontent.com/Thevesh/paper-meco-results/main/data/consol_stats.csv
http_status=200
effective_url=https://raw.githubusercontent.com/Thevesh/paper-meco-results/main/data/consol_stats.csv
csv_bytes=1386559
csv_sha256=92870d5b7dfac9176a032844a5c9a9810e88a16850e5d84b9dc27eb9d805de0b
csv_header=date,election,state,seat,voters_total,ballots_issued,ballots_not_returned,votes_rejected,votes_valid,majority,n_candidates,voter_turnout,majority_perc,votes_rejected_perc,ballots_not_returned_perc
csv_rows=10202
ge15_rows=222
ge15_distinct_seat_codes=222
ge15_missing_seat_codes=[]
ge15_extra_seat_codes=[]
ge15_duplicate_seat_codes=[]
ge15_poll_date=2022-11-19 rows=221 voters_total_sum=21039771
ge15_poll_date=2022-12-07 rows=1 voters_total_sum=133867
ge15_single_contest=P.017 Padang Serai state=Kedah voters_total=133867
ge15_voters_total_sum=21173638
election_labels_with_voters_total_sum_equal_to_21173638=['GE-15']
individual_voters_total_cells_equal_to_21173638=0
```

## Checkout and verification commands

```bash
git status --short --untracked-files=all
git rev-parse HEAD
bash -c 'test -f notes/2026-12-04-meco-electorate-decision.md'
git ls-files 'attestations/2026-12-04/**/meco_consol_stats.json' | xargs -r jq -c '{file:input_filename,payload:(.payload|{dataset_id,date,source_url,checked_at,content_fingerprint})}'
jq -c '.datasets[] | select(.id=="meco_consol_stats") | {id,source,url,licence,custodian}' datapulse.json
test -f notes/2026-12-04-meco-electorate-decision.md
grep -c meco_consol_stats notes/2026-12-04-meco-electorate-decision.md
git diff --check
git diff --no-index --check /dev/null notes/2026-12-04-meco-electorate-decision.md
git status --short --untracked-files=all
```

The pre-write control exited `1`.
