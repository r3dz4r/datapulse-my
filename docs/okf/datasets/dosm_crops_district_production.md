---
type: "Dataset"
title: "Crop Production by District"
description: "DataPulse projection of Crop Production by District from Department of Agriculture and Department of Statistics Malaysia."
resource: "https://api.data.gov.my/data-catalogue?id=crops_district_production"
tags: ["DOSM via data.gov.my","non-vertical","annual"]
sources:
  - {"id": "doa","resource": "https://api.data.gov.my/data-catalogue?id=crops_district_production","title": "Department of Agriculture and Department of Statistics Malaysia"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-09T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-05T03:54:27Z"}
status: "stable"
datapulse:licence: "Creative Commons Attribution 4.0"
datapulse:attribution: "Ministry of Agriculture and Food Security, Department of Agriculture, Department of Statistics Malaysia"
datapulse:real_status: "aging"
datapulse:health_report: "/data/dosm_crops_district_production.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: 10000
stale_after: "2025-07-01T12:00:00Z"
datapulse:stale_after_basis: "cadence"
---

# Summary

Crop Production by District is published by Department of Agriculture and Department of Statistics Malaysia and tracked by DataPulse. The latest published probe classifies it as `aging`.

# Schema

- `column_count`: `6`
- `first_row_hash`: `shape-v1:1125c61548f9b47a306c9fbaadc02c1dc10ce6a6f2a94d0c45e103b1cd14dd65`
- `record_count`: `103101`

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/dosm_crops_district_production.md). The probe is described by [the dosm_via_data_gov_my attested computation](/computations/dosm-via-data-gov-my.md).
