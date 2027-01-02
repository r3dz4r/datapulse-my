---
type: "Dataset"
title: "KTMB Komuter Utara Origin-Destination Ridership"
description: "DataPulse projection of KTMB Komuter Utara Origin-Destination Ridership from Keretapi Tanah Melayu Berhad."
resource: "https://storage.data.gov.my/transportation/ktmb/komuter_utara_2027.csv"
tags: ["data.gov.my","non-vertical","daily"]
sources:
  - {"id": "ktmb","resource": "https://storage.data.gov.my/transportation/ktmb/komuter_utara_2027.csv","title": "Keretapi Tanah Melayu Berhad"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-08T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2027-01-02T09:08:06Z"}
status: "stable"
datapulse:licence: "Creative Commons Attribution 4.0"
datapulse:attribution: "Malayan Railways Limited, Ministry of Transport"
datapulse:real_status: "degraded"
datapulse:health_report: "/data/ridership_od_komuter_utara.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: 873130
stale_after: "2027-01-02T12:00:00Z"
datapulse:stale_after_basis: "cadence"
---

# Summary

KTMB Komuter Utara Origin-Destination Ridership is published by Keretapi Tanah Melayu Berhad and tracked by DataPulse. The latest published probe classifies it as `degraded`.

# Schema

- `column_count`: `5`
- `first_row_hash`: `shape-v1:e31e5a55152ec3f528cedc488ce3207a71b3c095f1f64668ec6ecf7565f604b8`
- `record_count`: `4082`

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/ridership_od_komuter_utara.md). The probe is described by [the data_gov_my attested computation](/computations/data-gov-my.md).
