# OPEN-MY-002 — launch readiness / RC handoff

Status: draft review candidate; public launch HOLD. Original Hermes technical PASS applies only to commit 60624e8a3b3c9f490b3db29be58c25be512923ad. No claims of a current live run for the revised collector.

Hermes handoff (user-supplied, not independently verified from files): card t_94365eb6; 31 Dec 2026 09:41:29 UTC / 17:41:29 MYT; 56,965 bytes, 987 rows, 10 columns, SHA-256 834e71c065db39ed80330095893a2bbe7fcdffa5cc53c381e22b676044e02fab. 20 planned CLI cases passed; additional probes identified boolean/infinite threshold, numeric observed timestamp and uncontrolled tracebacks; collector lacked HTTP status. Hermes reported 78/78 manifest entries verified. Archive SHA-256 1f8351cc4e3124beac29584e13196b968306dc0c19be6db8ad5054f31a1f13d2; **archive location missing**, report suffix run-20261231T093848Z/VALIDATION_REPORT.md only. Obtain exact archive path/bytes from Hermes and independently verify the manifest before claiming evidence possession. No existing evidence files overwritten or altered.

RC changes: strict positive finite non-boolean threshold, explicit null-only unknown observation, timezone validation of both timestamps, clean CLI error exit, HTTP status and attribution in evidence, independent local hash/metadata verifier, matching EN/BM guides, field documentation review and private tester protocol.

Local offline regression: Python 3.12, nine named unittest methods with subcases (mocked HTTP, synthetic CSV, invalid inputs, exact boundary, fixture, hash/tamper, malformed data, non-200). No live HTTP test asserted for the revised code. Run from this directory:
```sh
python -m unittest -v test_open_malaysia
```

Gates before launch: repeat live collection and independent hash check at RC commit; recover original evidence archive; run five independent timed human trials; confirm field semantics with publisher or explicitly exclude fields; review licensing/attribution; explicit owner launch approval. No merges, deployment, expenditure or public outreach authorized.
