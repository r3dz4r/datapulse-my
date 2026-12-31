# Mula di sini | Start here
Kenali Data Kita. Know Your Data.

1. Pasang Python 3.9 atau lebih baharu (install Python 3.9+).
2. Jalankan (run) `python freshness.py sample.json` dalam direktori ini.
3. Jangkaan (expected): stale, 48 jam. Tukar observed kepada null: unknown.
4. Cuba data sebenar: https://data.gov.my/ — pilih satu dataset, contohnya harga bahan api. Semak dokumentasi kekerapan penerbitan dan maksud tarikh sebelum menetapkan ambang. (Choose a dataset, e.g. fuel prices; verify cadence and timestamp semantics before setting a threshold.)
5. Catat URL, masa capaian, lesen, bukti dan batasan. (Record URL, retrieval time, license, evidence and limitations.)

Jika bukti tidak mencukupi, laporkan unknown. Never equate a stale timestamp with a confirmed outage. No production changes. Real-data exercise is proposed; no live capture has been validated yet.
