---
type: "Dataset"
title: "PriceCatcher (Grocery Prices)"
description: "DataPulse projection of PriceCatcher (Grocery Prices) from KPDN."
resource: "https://storage.data.gov.my/pricecatcher/pricecatcher_2026-12.parquet"
tags: ["data.gov.my (KPDN)","non-vertical","monthly"]
sources:
  - {"id": "kpdn","resource": "https://storage.data.gov.my/pricecatcher/pricecatcher_2026-12.parquet","title": "KPDN"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-04T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-06T11:31:58Z"}
status: "stable"
datapulse:licence: "Open Government Licence (Malaysia)"
datapulse:attribution: "Ministry of Domestic Trade, Department of Statistics Malaysia"
datapulse:real_status: "fresh"
datapulse:health_report: "/data/pricecatcher.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: null
stale_after: "2027-01-20T12:00:00Z"
datapulse:stale_after_basis: "cadence"
---

# Summary

PriceCatcher (Grocery Prices) is published by KPDN and tracked by DataPulse. The latest published probe classifies it as `fresh`.

# Schema

- `column_count`: `4`
- `record_count`: `117977`

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/pricecatcher.md). The probe is described by [the unclassified attested computation](/computations/unclassified.md).
