---
type: "Dataset"
title: "Cancelled Pharmaceutical Product Registrations"
description: "DataPulse projection of Cancelled Pharmaceutical Product Registrations from National Pharmaceutical Regulatory Agency."
resource: "https://storage.data.gov.my/healthcare/pharmaceutical_products_cancelled.csv"
tags: ["data.gov.my","vertical","monthly"]
sources:
  - {"id": "npra","resource": "https://storage.data.gov.my/healthcare/pharmaceutical_products_cancelled.csv","title": "National Pharmaceutical Regulatory Agency"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-08T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-06T12:36:57Z"}
status: "stable"
datapulse:licence: "Creative Commons Attribution 4.0"
datapulse:attribution: "National Pharmaceutical Regulatory Agency, Ministry of Health Malaysia"
datapulse:real_status: "fresh"
datapulse:health_report: "/data/pharmaceutical_products_cancelled.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: 1594
stale_after: "2027-01-17T12:00:00Z"
datapulse:stale_after_basis: "cadence"
---

# Summary

Cancelled Pharmaceutical Product Registrations is published by National Pharmaceutical Regulatory Agency and tracked by DataPulse. The latest published probe classifies it as `fresh`.

# Schema

- `column_count`: `7`
- `first_row_hash`: `shape-v1:fc910af05cbd89199f7526a0176db20ad7f2f959450c9e49143fb87e79efd0a0`
- `record_count`: `1623`

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/pharmaceutical_products_cancelled.md). The probe is described by [the data_gov_my attested computation](/computations/data-gov-my.md).
