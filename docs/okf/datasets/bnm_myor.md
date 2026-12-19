---
type: "Dataset"
title: "Malaysia Overnight Rate (MYOR)"
description: "DataPulse projection of Malaysia Overnight Rate (MYOR) from Bank Negara Malaysia."
resource: "https://api.bnm.gov.my/public/my-overnight-rate"
tags: ["BNM Open API (apikijangportal.bnm.gov.my)","non-vertical","daily"]
sources:
  - {"id": "bnm","resource": "https://api.bnm.gov.my/public/my-overnight-rate","title": "Bank Negara Malaysia"}
generated: {"by": "process:datapulse-pipeline","at": "2026-08-10T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-19T03:47:11Z"}
status: "stable"
datapulse:licence: "Open Government Licence (Malaysia)"
datapulse:attribution: "Source: Bank Negara Malaysia"
datapulse:real_status: "unreachable"
datapulse:health_report: "/data/bnm_myor.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: 1
---

# Summary

Malaysia Overnight Rate (MYOR) is published by Bank Negara Malaysia and tracked by DataPulse. The latest published probe classifies it as `unreachable`.

# Schema

No structural fingerprint was recorded by the latest probe.

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/bnm_myor.md). The probe is described by [the unclassified attested computation](/computations/unclassified.md).
