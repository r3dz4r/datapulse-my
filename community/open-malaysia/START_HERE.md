# Start here — Fuel Price Detective
[Versi Bahasa Melayu](MULA_DI_SINI.md)

Tester release candidate only. You need Python 3.9+ and Git (or a downloaded copy); no paid API, packages or account. Use a disposable local copy of the approved commit, not a production checkout. All commands below run from `community/open-malaysia`. On Windows use `py -3` instead of `python` if necessary.

## 1. Practise offline
Run `python freshness.py sample.json`. Expect `stale`, 48 hours. Copy sample.json to practice.json, edit only the copy with a text editor, and run `python freshness.py practice.json` after each change:
- Set observed to JSON null (without quotes): unknown.
- Set observed to the exact checked timestamp: fresh, 0 hours.
- Set max_hours to true: error, exit 2, not a result.

This is synthetic practice, not evidence about Malaysia.

## 2. Collect real evidence
Read [Fuel Price Detective](FUEL_CHALLENGE.md) first. Run:
```sh
python collect_fuel.py
```
Copy the printed evidence folder name into the verification command (replace FOLDER):
```sh
python verify_evidence.py FOLDER
```
Expect verified: true with verification_scope: local_bundle_consistency. This checks the CSV, metadata and report against each other, not the truth of the recorded source or capture time. Save bundle_sha256 separately (for example, send the value privately to the coordinator). On a later check, run `python verify_evidence.py FOLDER --expected-bundle-sha256 DIGEST`, replacing DIGEST with that independently retained value. A matching digest is byte equality to that reference, not government authentication. A failed download is not evidence of an outage. Keep the original folder unchanged; each collection creates a new folder.

## 3. Submit a private trial result
Use [tester instructions](TESTER_PROTOCOL.md) and [contribution guide](CONTRIBUTING.md). Record source, UTC/MYT retrieval, catalogue publication cadence, actual update date, effective date, evidence hash, license and limitations. The effective date is not the publication timestamp; an unchanged price is not proof of stale data. If evidence or metadata is missing, say unknown. Never commit secrets, personal data, local reports or evidence. No launch or public posts.
