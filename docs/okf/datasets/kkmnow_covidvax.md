---
type: "Dataset"
title: "KKMNOW COVID-19 Vaccine Registrations"
description: "DataPulse projection of KKMNOW COVID-19 Vaccine Registrations from Ministry of Health Malaysia."
resource: "https://raw.githubusercontent.com/MoH-Malaysia/kkmnow-data/main/covidvax_01_waffle.parquet"
tags: ["github.com/MoH-Malaysia/kkmnow-data","non-vertical","daily"]
sources:
  - {"id": "kkm","resource": "https://raw.githubusercontent.com/MoH-Malaysia/kkmnow-data/main/covidvax_01_waffle.parquet","title": "Ministry of Health Malaysia"}
generated: {"by": "process:datapulse-pipeline","at": "2026-09-04T00:00:00Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2026-12-08T05:34:03Z"}
status: "stable"
datapulse:licence: "MIT License"
datapulse:attribution: "Source: Ministry of Health Malaysia (Kementerian Kesihatan Malaysia)"
datapulse:real_status: "unknown-freshness"
datapulse:health_report: "/data/kkmnow_covidvax.md"
datapulse:methodology_version: 3
datapulse:expected_record_count: null
---

# Summary

KKMNOW COVID-19 Vaccine Registrations is published by Ministry of Health Malaysia and tracked by DataPulse. The latest published probe classifies it as `unknown-freshness`.

# Schema

- `column_count`: `5`
- `record_count`: `3240`

# Quirks

No probe quirks were recorded.

# Health

See the [published health report](/data/kkmnow_covidvax.md). The probe is described by [the github_parquet attested computation](/computations/github-parquet.md).
