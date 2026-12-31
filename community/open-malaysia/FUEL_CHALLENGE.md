# Challenge 001: Fuel Price Detective | Detektif Harga Bahan Api

- Source: Ministry of Finance, Malaysia, via [data.gov.my](https://data.gov.my/data-catalogue/fuelprice).
- [CSV](https://storage.data.gov.my/commodities/fuelprice.csv); [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retain attribution and source/license links; clearly mark any modified or derived data.
- Catalogue checked 31 Dec 2026: weekly updates; last listed update 30 Dec 23:59 MYT; next 6 Jan 2027 23:59 MYT. These are historical observations, not today's status on later runs.
- The date field is the effective date, not a publication timestamp. Rows include levels and weekly changes; do not mix them.

Run the collector and verifier as described in [English](START_HERE.md) or [BM](MULA_DI_SINI.md). Independently compare the raw file's hash (Linux: sha256sum FOLDER/source.csv; macOS: shasum -a 256 FOLDER/source.csv; Windows PowerShell: Get-FileHash -Algorithm SHA256 FOLDER/source.csv). Replace FOLDER with your own evidence directory.

Inspect the latest level rows and compare effective dates and values with the relevant official announcement. Record catalogue update separately, including retrieval time and link. Unchanged values and pre-scheme blanks are not automatically anomalous. Unknown if evidence is missing. Never describe a network failure as a confirmed outage.

Hermes reported successful captures on 31 Dec 2026, but RC1 acceptance failed. The OPEN-MY-003 archive was verified locally; see [RC2 hardening](OPEN_MY_004.md). RC2 requires its own live run. The local verifier assesses consistency only, not publisher authenticity; retain the bundle digest separately. See [field documentation investigation](FIELD_REVIEW.md) before interpreting diesel_skds or diesel_budi. No anomaly is asserted.

BM: Semak baris level terkini dan bandingkan dengan kenyataan rasmi yang berkaitan. Catat tarikh kuat kuasa berasingan daripada tarikh penerbitan. Jangan anggap nilai tidak berubah atau ruang kosong sebelum skim diperkenalkan sebagai ralat tanpa bukti.
