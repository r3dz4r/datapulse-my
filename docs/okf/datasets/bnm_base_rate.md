---
type: "Dataset"
title: "Base Rates / BLR / Effective LR"
description: "DataPulse projection of Base Rates / BLR / Effective LR from Bank Negara Malaysia."
resource: "https://api.bnm.gov.my/public/base-rate"
tags: ["BNM Open API (apikijangportal.bnm.gov.my)","non-vertical","monthly"]
sources:
  - {"id": "bnm","resource": "https://api.bnm.gov.my/public/base-rate","title": "Bank Negara Malaysia"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-10T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-06T11:31:58Z"}
status: "deprecated"
datapulse:licence: "Open Government Licence (Malaysia)"
datapulse:attribution: "Source: Bank Negara Malaysia"
datapulse:real_status: "discontinued"
datapulse:health_report: "/data/bnm_base_rate.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: 12
---

# Summary

Base Rates / BLR / Effective LR is published by Bank Negara Malaysia and tracked by DataPulse. The latest published probe classifies it as `discontinued`.

# Schema

No structural fingerprint was recorded by the latest probe.

# Quirks

discontinued-on-404

# Health

See the [published health report](/data/bnm_base_rate.md). The probe is described by [the unclassified attested computation](/computations/unclassified.md).
