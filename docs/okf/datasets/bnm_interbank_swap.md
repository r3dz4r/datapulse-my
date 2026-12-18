---
type: "Dataset"
title: "Interbank Swap"
description: "DataPulse projection of Interbank Swap from Bank Negara Malaysia."
resource: "https://api.bnm.gov.my/public/interbank-swap"
tags: ["BNM Open API (apikijangportal.bnm.gov.my)","non-vertical","daily (weekdays)"]
sources:
  - {"id": "bnm","resource": "https://api.bnm.gov.my/public/interbank-swap","title": "Bank Negara Malaysia"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-10T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-18T03:51:03Z"}
status: "stable"
datapulse:licence: "Open Government Licence (Malaysia)"
datapulse:attribution: "Source: Bank Negara Malaysia"
datapulse:real_status: "unreachable"
datapulse:health_report: "/data/bnm_interbank_swap.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: 2
---

# Summary

Interbank Swap is published by Bank Negara Malaysia and tracked by DataPulse. The latest published probe classifies it as `unreachable`.

# Schema

No structural fingerprint was recorded by the latest probe.

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/bnm_interbank_swap.md). The probe is described by [the unclassified attested computation](/computations/unclassified.md).
