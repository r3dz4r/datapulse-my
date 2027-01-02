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
  - {"id": "receipt-generator","resource": "scripts/gen_per_dataset_receipt.py","title": "Per-dataset receipt generator","digest": "sha256:d3aaa0fbd9eee14fd56d04b06ae2a62c25d72d04af12abd1702b117229fb1383"}
  - {"id": "receipt-verifier","resource": "scripts/verify_per_dataset_receipt.py","title": "Per-dataset receipt verifier (attester)","digest": "sha256:dbf4ef0534c0fb29beacf65900a7e7e9541f0ee445b8d8c9cf2fe72aafd9739f"}
  - {"id": "bundle-signer","resource": "scripts/gen_sigstore_bundle.py","title": "Sigstore bundle statement helpers","digest": "sha256:e806cf9b46662cf34a927424825936ee319da7045c1aff7cf67ddee59d3bf50c"}
generated: {"by": "process:datapulse-pipeline","at": "2027-01-02T09:08:06Z"}
verified:
  - {"by": "process:datapulse-health-timer","at": "2027-01-02T09:08:06Z"}
stale_after: "2027-04-02T09:08:06Z"
---

# Computation

Run the recorded DataPulse probe pipeline for the supplied `dataset_id` and inspect the declared receipt fields. Hash the bytes of each declared `sources` path with sha256 and compare against its recorded `digest`; a mismatch means the recipe moved since this bundle was generated.
