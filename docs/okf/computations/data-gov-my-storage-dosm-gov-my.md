---
type: "Attested Computation"
title: "DataPulse probe family: data_gov_my_storage_dosm_gov_my"
description: "Deterministic DataPulse health probe receipt projection for the data_gov_my_storage_dosm_gov_my family. This date governs the probe method, not data freshness; per-dataset freshness signals live on the Dataset concepts."
status: "stable"
runtime: "datapulse-pipeline"
parameters:
  - {"name": "dataset_id","type": "string","required": true}
executor: {"resource": "scripts/gen_per_dataset_receipt.py","receipt": ["dataset_id","last_checked","http_status","content_freshness_date","record_count"]}
attester: {"resource": "scripts/verify_per_dataset_receipt.py"}
sources:
  - {"id": "receipt-generator","resource": "scripts/gen_per_dataset_receipt.py","title": "Per-dataset receipt generator","digest": "sha256:34c960a70db59ccc6b20a6b5444fe57519b8fdd6c250bcc770fa3bf6c34b17da"}
  - {"id": "receipt-verifier","resource": "scripts/verify_per_dataset_receipt.py","title": "Per-dataset receipt verifier (attester)","digest": "sha256:ce85c5683fc050f02c87cbf8828f7431a746489df84c10a6246b3a9b314f451d"}
  - {"id": "bundle-signer","resource": "scripts/gen_sigstore_bundle.py","title": "Sigstore bundle statement helpers","digest": "sha256:e806cf9b46662cf34a927424825936ee319da7045c1aff7cf67ddee59d3bf50c"}
generated: {"by": "process:datapulse-pipeline","at": "2027-01-01T09:31:23Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2027-01-01T09:31:23Z"}
stale_after: "2027-04-01T09:31:23Z"
---

# Computation

Run the recorded DataPulse probe pipeline for the supplied `dataset_id` and inspect the declared receipt fields. Hash the bytes of each declared `sources` path with sha256 and compare against its recorded `digest`; a mismatch means the recipe moved since this bundle was generated.
