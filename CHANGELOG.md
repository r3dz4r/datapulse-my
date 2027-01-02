# Changelog

This is the chronological project history. Live dataset state belongs in
[`health/latest.json`](health/latest.json) and generated machine-readable state
belongs in [`changelog.json`](changelog.json).

## Version line re-based to 3.5.0 (2026-09-11)

Release numbering continues from the MCP Registry's existing `3.4.x` line rather than the
repository's previous `0.x` line. The registry determines a server's *latest* version by
comparing versions as semver across every published, non-deleted version, and its highest
published version was `3.4.6` — so a `0.x` release can never become the registry's latest and
consumers kept resolving a superseded entry. Publishing above `3.4.6` is the only mechanism the
registry provides. All earlier releases remain tagged and published; only the numbering continues
from this point.

## [3.77.5](https://github.com/r3dz4r/datapulse-my/compare/v3.77.4...v3.77.5) (2027-01-02)


### Bug Fixes

* isolate hardening acceptance temporary paths ([#6380](https://github.com/r3dz4r/datapulse-my/issues/6380)) ([2fa941e](https://github.com/r3dz4r/datapulse-my/commit/2fa941e32843cf9327012119529d24d9a44b0f2d))

## [3.77.4](https://github.com/r3dz4r/datapulse-my/compare/v3.77.3...v3.77.4) (2027-01-02)


### Bug Fixes

* **mcp:** attribute deployed helper revisions ([#6377](https://github.com/r3dz4r/datapulse-my/issues/6377)) ([6e4673d](https://github.com/r3dz4r/datapulse-my/commit/6e4673d10687b69bdc4bf8d7069fed176f07cb67))

## [3.77.3](https://github.com/r3dz4r/datapulse-my/compare/v3.77.2...v3.77.3) (2027-01-01)


### Bug Fixes

* **hardening:** close HARDEN-002 items 1-4 and add the HARDEN-003 evidence package ([#6367](https://github.com/r3dz4r/datapulse-my/issues/6367)) ([cde8300](https://github.com/r3dz4r/datapulse-my/commit/cde83000084f002da9e864ca173ced50658b69d2))

## [3.77.2](https://github.com/r3dz4r/datapulse-my/compare/v3.77.1...v3.77.2) (2027-01-01)


### Bug Fixes

* **hardening:** remediate HARDEN-001 cross-impact audit defects with the release-candidate evidence package ([#6334](https://github.com/r3dz4r/datapulse-my/issues/6334)) ([ede90cf](https://github.com/r3dz4r/datapulse-my/commit/ede90cf19f79c461e6e937132b5cb25d24cf305a))

## [3.77.1](https://github.com/r3dz4r/datapulse-my/compare/v3.77.0...v3.77.1) (2027-01-01)


### Bug Fixes

* **tests:** extend attestation fixture key window past 2027 ([#6343](https://github.com/r3dz4r/datapulse-my/issues/6343)) ([afe4f82](https://github.com/r3dz4r/datapulse-my/commit/afe4f8204ed630adba378cbec8df21494b7a57f5))

## [3.77.0](https://github.com/r3dz4r/datapulse-my/compare/v3.76.0...v3.77.0) (2026-12-30)


### Features

* **mcp:** distinguish evidence refusals from errors ([f74b025](https://github.com/r3dz4r/datapulse-my/commit/f74b02560a6fe72d446ea3e2011aad583cfd5059))


### Bug Fixes

* **mcp:** handle missing refusal reasons ([9665a55](https://github.com/r3dz4r/datapulse-my/commit/9665a55873771dc219beb8191eedd155e0682e36))

## [3.76.0](https://github.com/r3dz4r/datapulse-my/compare/v3.75.0...v3.76.0) (2026-12-30)


### Features

* add agent trust gate bundle ([74809f2](https://github.com/r3dz4r/datapulse-my/commit/74809f20cbcb3759adb5594e1a448eda34f3f563))
* add agent trust gate bundle ([c003207](https://github.com/r3dz4r/datapulse-my/commit/c0032075267a225c85f9312fc13f729e229ead56))

## [3.75.0](https://github.com/r3dz4r/datapulse-my/compare/v3.74.0...v3.75.0) (2026-12-30)


### Features

* bound freshness discovery with completeness receipts ([9ec71d5](https://github.com/r3dz4r/datapulse-my/commit/9ec71d5de68cf51808c989056339df9cd9059f3f))
* **mcp:** bounded find_stale pages with completeness receipt ([8a99cf2](https://github.com/r3dz4r/datapulse-my/commit/8a99cf273875caddf7f7dc80c27f6ab4b7f3ca63))


### Bug Fixes

* **mcp:** give find_stale paging parameters e.g. descriptions ([5148278](https://github.com/r3dz4r/datapulse-my/commit/5148278396af7a5e835b250d18eed2faadd0700d))

## [3.74.0](https://github.com/r3dz4r/datapulse-my/compare/v3.73.12...v3.74.0) (2026-12-29)


### Features

* **mcp:** searchable dataset vocabulary — description, source-tagged aliases, matched_on, coverage ([01fb2bb](https://github.com/r3dz4r/datapulse-my/commit/01fb2bb1a7542e1c379cb7decadca5753349aef9))

## [3.73.12](https://github.com/r3dz4r/datapulse-my/compare/v3.73.11...v3.73.12) (2026-12-28)


### Bug Fixes

* verify full served MCP source revision ([#6122](https://github.com/r3dz4r/datapulse-my/issues/6122)) ([0d77ef6](https://github.com/r3dz4r/datapulse-my/commit/0d77ef660eb66e6dec885e24b772fbdcf2694203))

## [3.73.11](https://github.com/r3dz4r/datapulse-my/compare/v3.73.10...v3.73.11) (2026-12-28)


### Bug Fixes

* **mcp:** harden provenance verification and publish the runtime identity ([#6111](https://github.com/r3dz4r/datapulse-my/issues/6111)) ([824628e](https://github.com/r3dz4r/datapulse-my/commit/824628e65695579ef680c21c2978b500022f94ae))

## [3.73.10](https://github.com/r3dz4r/datapulse-my/compare/v3.73.9...v3.73.10) (2026-12-25)


### Bug Fixes

* **pipeline:** prune quarantined spools on the failure path too ([#5927](https://github.com/r3dz4r/datapulse-my/issues/5927)) ([ff8a1a5](https://github.com/r3dz4r/datapulse-my/commit/ff8a1a54af6570ede217cd1ed9501c38d5dce032))

## [3.73.9](https://github.com/r3dz4r/datapulse-my/compare/v3.73.8...v3.73.9) (2026-12-25)


### Bug Fixes

* **pipeline:** quarantine a pending observation after repeated pre-commit publish failures ([#5916](https://github.com/r3dz4r/datapulse-my/issues/5916)) ([fc47300](https://github.com/r3dz4r/datapulse-my/commit/fc47300ea01a5ce28e7bf3dfbf0d634091ee46ce))

## [3.73.8](https://github.com/r3dz4r/datapulse-my/compare/v3.73.7...v3.73.8) (2026-12-25)


### Bug Fixes

* **record-evidence:** treat HTTP 404 as source_unavailable ([#5898](https://github.com/r3dz4r/datapulse-my/issues/5898)) ([efa01fb](https://github.com/r3dz4r/datapulse-my/commit/efa01fbbc2f6bfb233311173d4cedc19f41c0fd3))

## [3.73.7](https://github.com/r3dz4r/datapulse-my/compare/v3.73.6...v3.73.7) (2026-12-23)


### Bug Fixes

* **deploy:** regenerate RSS feed after observation-build restore ([b648dd6](https://github.com/r3dz4r/datapulse-my/commit/b648dd69e543f0cd5b7ce95a12bef4ce96aaca44))
* **deploy:** regenerate RSS feed after observation-build restore ([7eac3eb](https://github.com/r3dz4r/datapulse-my/commit/7eac3eb92f3dfe47f9ad3c9d494a2afb5d2b83a7))

## [3.73.6](https://github.com/r3dz4r/datapulse-my/compare/v3.73.5...v3.73.6) (2026-12-22)


### Bug Fixes

* **rss:** point dataset item links at served report URLs ([f2628d9](https://github.com/r3dz4r/datapulse-my/commit/f2628d9b63332b4b5ea60596c9879482aaccc2ed))
* **rss:** point dataset item links at served report URLs ([4ab46f3](https://github.com/r3dz4r/datapulse-my/commit/4ab46f3ff81d1829fa2fb914ed47f94c42860d97))

## [3.73.5](https://github.com/r3dz4r/datapulse-my/compare/v3.73.4...v3.73.5) (2026-12-22)


### Bug Fixes

* **reports:** regenerate managed front matter from canonical inputs ([790057b](https://github.com/r3dz4r/datapulse-my/commit/790057bb0cbe40f4df55169a3bfba43d75ec7321))
* **reports:** regenerate Markdown report front matter from canonical inputs ([8b1a0a0](https://github.com/r3dz4r/datapulse-my/commit/8b1a0a04871141fd6306e0c2d076aabbe880d2a2))

## [3.73.4](https://github.com/r3dz4r/datapulse-my/compare/v3.73.3...v3.73.4) (2026-12-21)


### Bug Fixes

* **mcp:** separate signature, row match and chronology in verify_dataset ([d50a66d](https://github.com/r3dz4r/datapulse-my/commit/d50a66d4899aa44f2e1fd26f41cf7343fd088597))
* **mcp:** separate signature, row match and chronology in verify_dataset ([70f6b91](https://github.com/r3dz4r/datapulse-my/commit/70f6b918e4f9e43406c9e1aa3dfaaf56c1cae956))

## [3.73.3](https://github.com/r3dz4r/datapulse-my/compare/v3.73.2...v3.73.3) (2026-12-21)


### Bug Fixes

* **reconciliation:** keep place qualifier alongside granularity terms; strengthen group_key collision test ([119fc85](https://github.com/r3dz4r/datapulse-my/commit/119fc8526a74622d0ea93378b08bf2dcf58c2de1))
* **reconciliation:** require explicit series identity, not URL alone ([cd0b55b](https://github.com/r3dz4r/datapulse-my/commit/cd0b55bdc7af38a5c4a8e8403ebfc6be9389aaf0))
* **reconciliation:** require explicit series identity, not URL alone ([fcbb171](https://github.com/r3dz4r/datapulse-my/commit/fcbb171ec8785ae8646f1f9873aefcd3af0fdc90))
* **reconciliation:** unique group keys, raw coverage granularity, real artifact test ([95b16c3](https://github.com/r3dz4r/datapulse-my/commit/95b16c38dab7d7f33d8c27a4bdd2e42ea58a450a))

## [3.73.2](https://github.com/r3dz4r/datapulse-my/compare/v3.73.1...v3.73.2) (2026-12-21)


### Bug Fixes

* **health:** bound probe evidence to the trend window, track covers_to, align completeness flags ([fb78263](https://github.com/r3dz4r/datapulse-my/commit/fb782634487791acf3247cce4b0c66689a20a8d0))
* **health:** durable 14-day probe ledger and probe-evidence reliability grading ([7c92e64](https://github.com/r3dz4r/datapulse-my/commit/7c92e643622274364dbbf94516841f9cb9c8d927))
* **health:** durable probe ledger and probe-evidence grading ([e8102e2](https://github.com/r3dz4r/datapulse-my/commit/e8102e2cb7116708166d930ff722c0085d550edc))

## [3.73.1](https://github.com/r3dz4r/datapulse-my/compare/v3.73.0...v3.73.1) (2026-12-21)


### Bug Fixes

* **health:** apply strict realtime validation only with realtime evidence; keep Last-Modified fallback ([3aca73a](https://github.com/r3dz4r/datapulse-my/commit/3aca73ae321f0033caa14438844f51f6e1bac0ce))
* **health:** validate GTFS realtime clocks against response time ([6f725cd](https://github.com/r3dz4r/datapulse-my/commit/6f725cde08c4bbedeca6f07bdb3b254696c55735))
* **health:** validate realtime feed clocks against response time with exact boundaries ([880990d](https://github.com/r3dz4r/datapulse-my/commit/880990d792d060edbd899a90ad44bb354e515dce))

## [3.73.0](https://github.com/r3dz4r/datapulse-my/compare/v3.72.6...v3.73.0) (2026-12-19)


### Features

* **probe:** force HTTP/1.1 for bnm-open-api via http-version option ([f3c31b0](https://github.com/r3dz4r/datapulse-my/commit/f3c31b0a2ac10fd3e0f5a5cabc473af793ab590f))
* **probe:** force HTTP/1.1 for bnm-open-api via http-version option ([cc43b1b](https://github.com/r3dz4r/datapulse-my/commit/cc43b1b54590ec6f3cc7de5201e707b86c9a7d3f))

## [3.72.6](https://github.com/r3dz4r/datapulse-my/compare/v3.72.5...v3.72.6) (2026-12-19)


### Bug Fixes

* shorten dataset probe scheduling intervals ([cf37366](https://github.com/r3dz4r/datapulse-my/commit/cf37366eb700ef4e20bea906cd12af71c7f5e948))
* shorten dataset probe scheduling intervals ([349bb7f](https://github.com/r3dz4r/datapulse-my/commit/349bb7f0a8da7c8581d1819fe421d35aed19c2a0))

## [3.72.5](https://github.com/r3dz4r/datapulse-my/compare/v3.72.4...v3.72.5) (2026-12-19)


### Bug Fixes

* **deploy:** refresh data reports after health restore ([31ff21c](https://github.com/r3dz4r/datapulse-my/commit/31ff21cbf5afe0f48e405658ecf7d68df7e392d0))
* **deploy:** refresh data reports after health restore ([6c97b93](https://github.com/r3dz4r/datapulse-my/commit/6c97b93ad98b7a45a3d881dfe70305bde35928de))

## [3.72.4](https://github.com/r3dz4r/datapulse-my/compare/v3.72.3...v3.72.4) (2026-12-19)


### Bug Fixes

* refresh dataset evidence on health deployments ([#5525](https://github.com/r3dz4r/datapulse-my/issues/5525)) ([53ce0b0](https://github.com/r3dz4r/datapulse-my/commit/53ce0b084a06ed9486fcc57628fe0ebf15e48de3))

## [3.72.3](https://github.com/r3dz4r/datapulse-my/compare/v3.72.2...v3.72.3) (2026-12-17)


### Bug Fixes

* bound orphaned observation retention ([#5444](https://github.com/r3dz4r/datapulse-my/issues/5444)) ([4f5ad05](https://github.com/r3dz4r/datapulse-my/commit/4f5ad053ac0469177df3c94fb1388a50c36db4ec))

## [3.72.2](https://github.com/r3dz4r/datapulse-my/compare/v3.72.1...v3.72.2) (2026-12-17)


### Bug Fixes

* **health:** keep health/history_daily.json below the 100 MiB ceiling ([#5415](https://github.com/r3dz4r/datapulse-my/issues/5415)) ([b51e20e](https://github.com/r3dz4r/datapulse-my/commit/b51e20eb7803c568ba8f7cba04812e0720188a36))

## [3.72.1](https://github.com/r3dz4r/datapulse-my/compare/v3.72.0...v3.72.1) (2026-12-17)


### Bug Fixes

* **pipeline:** validate discarded commits during squash recovery ([#5411](https://github.com/r3dz4r/datapulse-my/issues/5411)) ([fe8e6e1](https://github.com/r3dz4r/datapulse-my/commit/fe8e6e1c94554cef8cc0e2b517287f0bbb35ac9c))

## [3.72.0](https://github.com/r3dz4r/datapulse-my/compare/v3.71.6...v3.72.0) (2026-12-17)


### Features

* **mcp:** DataPulse Pro isolated batch verification app ([#5409](https://github.com/r3dz4r/datapulse-my/issues/5409)) ([901d4ec](https://github.com/r3dz4r/datapulse-my/commit/901d4ec4eaa9a0ab3aaf48add02444a5e7dc6659))

## [3.71.6](https://github.com/r3dz4r/datapulse-my/compare/v3.71.5...v3.71.6) (2026-12-16)


### Bug Fixes

* make cadence claims truthful and publish observation age ([#5407](https://github.com/r3dz4r/datapulse-my/issues/5407)) ([3ae2218](https://github.com/r3dz4r/datapulse-my/commit/3ae2218ac9ed0129a33387c1379c72a99981748e))

## [3.71.5](https://github.com/r3dz4r/datapulse-my/compare/v3.71.4...v3.71.5) (2026-12-16)


### Bug Fixes

* **health:** verify publisher cadence and restore probe accuracy ([#5404](https://github.com/r3dz4r/datapulse-my/issues/5404)) ([266efd9](https://github.com/r3dz4r/datapulse-my/commit/266efd949d43731114caac72f9b01551418970b2))

## [3.71.4](https://github.com/r3dz4r/datapulse-my/compare/v3.71.3...v3.71.4) (2026-12-14)


### Bug Fixes

* enforce daily Cloudflare KV write budget ([#5306](https://github.com/r3dz4r/datapulse-my/issues/5306)) ([78c5cbd](https://github.com/r3dz4r/datapulse-my/commit/78c5cbda93e6985fcc25c19583172ee27faae9cb))

## [3.71.3](https://github.com/r3dz4r/datapulse-my/compare/v3.71.2...v3.71.3) (2026-12-14)


### Bug Fixes

* **pipeline:** mcp-sync circuit breaker defers and retries instead of latching ([#5299](https://github.com/r3dz4r/datapulse-my/issues/5299)) ([81622aa](https://github.com/r3dz4r/datapulse-my/commit/81622aa35254355130a2b33536b8b7532bbfa913))

## [3.71.2](https://github.com/r3dz4r/datapulse-my/compare/v3.71.1...v3.71.2) (2026-12-14)


### Bug Fixes

* **pipeline:** refresh the executed entrypoint from the checkout, without root ([#5281](https://github.com/r3dz4r/datapulse-my/issues/5281)) ([02a7261](https://github.com/r3dz4r/datapulse-my/commit/02a7261656c86a8213e24461d85ebf8f0b81a84f))

## [3.71.1](https://github.com/r3dz4r/datapulse-my/compare/v3.71.0...v3.71.1) (2026-12-14)


### Bug Fixes

* **mcp:** bind receipts to published statements ([1848e74](https://github.com/r3dz4r/datapulse-my/commit/1848e74312d4f897cad93a39ac945cf8da44fc80))
* **mcp:** separate receipt binding from evidence currentness in verify_dataset ([feebfd1](https://github.com/r3dz4r/datapulse-my/commit/feebfd142522f624b4e5707eb53ede89adc6fcae))

## [3.71.0](https://github.com/r3dz4r/datapulse-my/compare/v3.70.21...v3.71.0) (2026-12-13)


### Features

* **receipts:** publish partial receipt sets and give verify_dataset a reason ([fb4f1a9](https://github.com/r3dz4r/datapulse-my/commit/fb4f1a92ec14d6365ec7bf15cf7213dc49b98afd))


### Bug Fixes

* **receipts:** publish partial receipt sets and give verify_dataset a reason ([6b26e1a](https://github.com/r3dz4r/datapulse-my/commit/6b26e1a012f2f6c6b5c3462020bab5f63b7d357e))

## [3.70.21](https://github.com/r3dz4r/datapulse-my/compare/v3.70.20...v3.70.21) (2026-12-13)


### Bug Fixes

* **deploy:** run the accepted selector from main's own tree ([#5250](https://github.com/r3dz4r/datapulse-my/issues/5250)) ([05f00ec](https://github.com/r3dz4r/datapulse-my/commit/05f00ecc3405dcc73ee76420a689291edbd059a3))

## [3.70.20](https://github.com/r3dz4r/datapulse-my/compare/v3.70.19...v3.70.20) (2026-12-13)


### Bug Fixes

* **deploy:** resolve the newest accepted evidence set matching the pinned manifest ([#5235](https://github.com/r3dz4r/datapulse-my/issues/5235)) ([1bde4b0](https://github.com/r3dz4r/datapulse-my/commit/1bde4b08281ab87464e6a8dd942d2fcad6f49f93))

## [3.70.19](https://github.com/r3dz4r/datapulse-my/compare/v3.70.18...v3.70.19) (2026-12-12)


### Bug Fixes

* **pipeline:** drop redundant --restart-mode from mcp-sync installer call ([#5201](https://github.com/r3dz4r/datapulse-my/issues/5201)) ([e76f3a7](https://github.com/r3dz4r/datapulse-my/commit/e76f3a77a10706bc7ff89628f27fd841e84a7929))

## [3.70.18](https://github.com/r3dz4r/datapulse-my/compare/v3.70.17...v3.70.18) (2026-12-12)


### Bug Fixes

* self-heal publish ancestry with one bounded merge ([#5199](https://github.com/r3dz4r/datapulse-my/issues/5199)) ([d27f61f](https://github.com/r3dz4r/datapulse-my/commit/d27f61f721680cce413ad97496ec17bd64026288))

## [3.70.17](https://github.com/r3dz4r/datapulse-my/compare/v3.70.16...v3.70.17) (2026-12-12)


### Bug Fixes

* **tests:** assert the verification payload, not a fail-closed literal ([#5197](https://github.com/r3dz4r/datapulse-my/issues/5197)) ([2d3d0d8](https://github.com/r3dz4r/datapulse-my/commit/2d3d0d8c997dd501ad364cde893b60c256b873ff))

## [3.70.16](https://github.com/r3dz4r/datapulse-my/compare/v3.70.15...v3.70.16) (2026-12-11)


### Bug Fixes

* **attestation:** sign each dataset's own probe counts ([#5189](https://github.com/r3dz4r/datapulse-my/issues/5189)) ([7730eca](https://github.com/r3dz4r/datapulse-my/commit/7730eca629f4d1ebf6d4642f78798083d674da2e))
* **pipeline:** deploy MCP to served path ([#5186](https://github.com/r3dz4r/datapulse-my/issues/5186)) ([9f99e46](https://github.com/r3dz4r/datapulse-my/commit/9f99e462069113231acdc3ceb50fbcdb009365d1))

## [3.70.15](https://github.com/r3dz4r/datapulse-my/compare/v3.70.14...v3.70.15) (2026-12-11)


### Bug Fixes

* **pipeline:** quarantine an orphaned pending observation instead of deadlocking produce against publish ([#5182](https://github.com/r3dz4r/datapulse-my/issues/5182)) ([baea07a](https://github.com/r3dz4r/datapulse-my/commit/baea07adf7c974ef02c88816ae1df6b10428ec12))

## [3.70.14](https://github.com/r3dz4r/datapulse-my/compare/v3.70.13...v3.70.14) (2026-12-11)


### Bug Fixes

* **mcp:** resolve current dataset attestation references ([#5179](https://github.com/r3dz4r/datapulse-my/issues/5179)) ([38b6741](https://github.com/r3dz4r/datapulse-my/commit/38b67416d9ab47129f540f041f0897299a58d985))

## [3.70.13](https://github.com/r3dz4r/datapulse-my/compare/v3.70.12...v3.70.13) (2026-12-09)


### Bug Fixes

* **attestations:** supersede appends that lost the successor CAS; land newest live ([#5067](https://github.com/r3dz4r/datapulse-my/issues/5067)) ([03043c2](https://github.com/r3dz4r/datapulse-my/commit/03043c2f356031af74a2c6ec18a8fe04a2312437))

## [3.70.12](https://github.com/r3dz4r/datapulse-my/compare/v3.70.11...v3.70.12) (2026-12-09)


### Bug Fixes

* **attestation:** require positive mergeable verdict before selecting an append ([#5056](https://github.com/r3dz4r/datapulse-my/issues/5056)) ([29798e6](https://github.com/r3dz4r/datapulse-my/commit/29798e68960b0bd471d7cec864581ee2faad4ebc))

## [3.70.11](https://github.com/r3dz4r/datapulse-my/compare/v3.70.10...v3.70.11) (2026-12-09)


### Bug Fixes

* **deploy:** add stale-recovery path to the served report age gate ([#5043](https://github.com/r3dz4r/datapulse-my/issues/5043)) ([6ef6c0f](https://github.com/r3dz4r/datapulse-my/commit/6ef6c0fad1232dc0c1997a0f5d3283a98e3c3866))

## [3.70.10](https://github.com/r3dz4r/datapulse-my/compare/v3.70.9...v3.70.10) (2026-12-07)


### Bug Fixes

* **attestation:** fail the append merge when no append lands ([afc20be](https://github.com/r3dz4r/datapulse-my/commit/afc20be1e3e4a1caeb8d671383218138d3e683ec))
* fail append merge on silent success ([ab5f0dc](https://github.com/r3dz4r/datapulse-my/commit/ab5f0dc2945c314010d7f6592d6a77806599fc6f))

## [3.70.9](https://github.com/r3dz4r/datapulse-my/compare/v3.70.8...v3.70.9) (2026-12-06)


### Bug Fixes

* accept monthly dynamic URL rollover in accepted-health selection ([#4912](https://github.com/r3dz4r/datapulse-my/issues/4912)) ([e645d88](https://github.com/r3dz4r/datapulse-my/commit/e645d88288d9f392b369fbbc93f34801fc992716))

## [3.70.8](https://github.com/r3dz4r/datapulse-my/compare/v3.70.7...v3.70.8) (2026-12-05)


### Bug Fixes

* align health shape basis schema with producers ([#4839](https://github.com/r3dz4r/datapulse-my/issues/4839)) ([53c4ae4](https://github.com/r3dz4r/datapulse-my/commit/53c4ae49af1a1c0f29435bc01d54282ed555ba0d))

## [3.70.7](https://github.com/r3dz4r/datapulse-my/compare/v3.70.6...v3.70.7) (2026-12-04)


### Bug Fixes

* **probe:** read parquet shape from the footer instead of a byte guess ([#4823](https://github.com/r3dz4r/datapulse-my/issues/4823)) ([b0cfc22](https://github.com/r3dz4r/datapulse-my/commit/b0cfc224eb3efff76751897fefea625fcbd0f506))

## [3.70.6](https://github.com/r3dz4r/datapulse-my/compare/v3.70.5...v3.70.6) (2026-12-04)


### Bug Fixes

* **drift:** report record-count shrinkage beyond five percent ([#4816](https://github.com/r3dz4r/datapulse-my/issues/4816)) ([2c77e6f](https://github.com/r3dz4r/datapulse-my/commit/2c77e6fba42d05f4cf5ea6d4f6498de9ce811edb))

## [3.70.5](https://github.com/r3dz4r/datapulse-my/compare/v3.70.4...v3.70.5) (2026-12-04)


### Bug Fixes

* **pipeline:** retire a landed publication instead of holding every cycle ([9144d9e](https://github.com/r3dz4r/datapulse-my/commit/9144d9e5e06adb978657809218f167b8a4c03240))
* **pipeline:** retire a landed publication instead of holding every cycle ([591370a](https://github.com/r3dz4r/datapulse-my/commit/591370a1cbc6ad1cdf3a277f6bc0e91d7ce3cf2b))

## [3.70.4](https://github.com/r3dz4r/datapulse-my/compare/v3.70.3...v3.70.4) (2026-12-03)


### Bug Fixes

* retry per-dataset Sigstore signing ([#4734](https://github.com/r3dz4r/datapulse-my/issues/4734)) ([04b329d](https://github.com/r3dz4r/datapulse-my/commit/04b329d4c615a76b4586bceda1ace6b960299442))

## [3.70.3](https://github.com/r3dz4r/datapulse-my/compare/v3.70.2...v3.70.3) (2026-12-02)


### Bug Fixes

* refuse unusable repository datacontract CLI ([#4662](https://github.com/r3dz4r/datapulse-my/issues/4662)) ([4a892ef](https://github.com/r3dz4r/datapulse-my/commit/4a892ef5f416f4fd8b199551d24dd3f499dccb5c))

## [3.70.2](https://github.com/r3dz4r/datapulse-my/compare/v3.70.1...v3.70.2) (2026-12-01)


### Bug Fixes

* resolve datacontract from the repository virtualenv ([#4619](https://github.com/r3dz4r/datapulse-my/issues/4619)) ([39b8e86](https://github.com/r3dz4r/datapulse-my/commit/39b8e861b124c48cbf7da9be7324327c2f79952f))

## [3.70.1](https://github.com/r3dz4r/datapulse-my/compare/v3.70.0...v3.70.1) (2026-12-01)


### Bug Fixes

* default browser verifier to a published receipt ([#4580](https://github.com/r3dz4r/datapulse-my/issues/4580)) ([7a0be49](https://github.com/r3dz4r/datapulse-my/commit/7a0be49da481ae20bd6a490c4c4114b8a9b2f9b2))

## [3.70.0](https://github.com/r3dz4r/datapulse-my/compare/v3.69.3...v3.70.0) (2026-11-30)


### Features

* add browser verifier for observation receipts ([#4553](https://github.com/r3dz4r/datapulse-my/issues/4553)) ([41edd9c](https://github.com/r3dz4r/datapulse-my/commit/41edd9caf2d27bdfae3181becbf118efb5c08f6c))

## [3.69.3](https://github.com/r3dz4r/datapulse-my/compare/v3.69.2...v3.69.3) (2026-11-30)


### Bug Fixes

* **deploy:** publish discovery docs under well-known ([#4529](https://github.com/r3dz4r/datapulse-my/issues/4529)) ([0a4368b](https://github.com/r3dz4r/datapulse-my/commit/0a4368be033d33b059a980d2b13f5eaa269591ad))

## [3.69.2](https://github.com/r3dz4r/datapulse-my/compare/v3.69.1...v3.69.2) (2026-11-29)


### Bug Fixes

* **attestation:** verify the bound snapshot's receipt, not the served bytes ([#4478](https://github.com/r3dz4r/datapulse-my/issues/4478)) ([5138bb8](https://github.com/r3dz4r/datapulse-my/commit/5138bb891d9ebdd94a5569e753168735dfc87af6))

## [3.69.1](https://github.com/r3dz4r/datapulse-my/compare/v3.69.0...v3.69.1) (2026-11-29)


### Bug Fixes

* **ci:** pin candidate discovery provenance before validation ([#4440](https://github.com/r3dz4r/datapulse-my/issues/4440)) ([73e7cbb](https://github.com/r3dz4r/datapulse-my/commit/73e7cbb43439a966fd41000b32ae241ecb145d2b))

## [3.69.0](https://github.com/r3dz4r/datapulse-my/compare/v3.68.14...v3.69.0) (2026-11-28)


### Features

* **ci:** derive generated surfaces on the merge result ([#4185](https://github.com/r3dz4r/datapulse-my/issues/4185)) ([0fe517a](https://github.com/r3dz4r/datapulse-my/commit/0fe517a30b47572ce9eb6ae233800b23b8d5a1a5))

## [3.68.14](https://github.com/r3dz4r/datapulse-my/compare/v3.68.13...v3.68.14) (2026-11-27)


### Bug Fixes

* **health:** serve the signed accepted-health evidence through the catch-all ([#4305](https://github.com/r3dz4r/datapulse-my/issues/4305)) ([6335aa1](https://github.com/r3dz4r/datapulse-my/commit/6335aa13016aac146eb0678ec962a0303a157a1f))

## [3.68.13](https://github.com/r3dz4r/datapulse-my/compare/v3.68.12...v3.68.13) (2026-11-27)


### Bug Fixes

* **attestations:** cite only resolvable refs and name the file that carried a missing one ([#4298](https://github.com/r3dz4r/datapulse-my/issues/4298)) ([cb548c1](https://github.com/r3dz4r/datapulse-my/commit/cb548c1cdf43cd1aa4b5e04a58a4386be7a98b2a))

## [3.68.12](https://github.com/r3dz4r/datapulse-my/compare/v3.68.11...v3.68.12) (2026-11-27)


### Bug Fixes

* **deploy:** serve the signed publication manifest, verified against its digest ([#4285](https://github.com/r3dz4r/datapulse-my/issues/4285)) ([db01c14](https://github.com/r3dz4r/datapulse-my/commit/db01c1440ffc78ce4bcc2dcea2f597a2ea5698b1))

## [3.68.11](https://github.com/r3dz4r/datapulse-my/compare/v3.68.10...v3.68.11) (2026-11-27)


### Bug Fixes

* **deploy:** probe the pinned binding verifier before injecting first-parent order ([#4275](https://github.com/r3dz4r/datapulse-my/issues/4275)) ([309e054](https://github.com/r3dz4r/datapulse-my/commit/309e054419d7b5c0d1b57c61d26f704118d33bb2))

## [3.68.10](https://github.com/r3dz4r/datapulse-my/compare/v3.68.9...v3.68.10) (2026-11-26)


### Bug Fixes

* **deploy:** inject first-parent order when verifying the publication pseudo-root ([#4236](https://github.com/r3dz4r/datapulse-my/issues/4236)) ([cb241ca](https://github.com/r3dz4r/datapulse-my/commit/cb241cad64f08928dbe0752a477f5be27c5d0bef))

## [3.68.9](https://github.com/r3dz4r/datapulse-my/compare/v3.68.8...v3.68.9) (2026-11-25)


### Bug Fixes

* **publish:** separate fresh health data from signed accepted evidence ([#4181](https://github.com/r3dz4r/datapulse-my/issues/4181)) ([4980129](https://github.com/r3dz4r/datapulse-my/commit/4980129ca5c4c645dfacee69a944d51e5451d1b0))

## [3.68.8](https://github.com/r3dz4r/datapulse-my/compare/v3.68.7...v3.68.8) (2026-11-25)


### Bug Fixes

* **publish:** re-arm pending publication wakes at bounded intervals ([#3563](https://github.com/r3dz4r/datapulse-my/issues/3563)) ([d123bc1](https://github.com/r3dz4r/datapulse-my/commit/d123bc10f5d8d688dd1df73326a8e132fd973c08))

## [3.68.7](https://github.com/r3dz4r/datapulse-my/compare/v3.68.6...v3.68.7) (2026-11-23)


### Bug Fixes

* **contract:** declare only origins that are actually served ([5e93775](https://github.com/r3dz4r/datapulse-my/commit/5e937758cd4813fa687e981db6b1702e3dfb43d3))
* derive public origins from served surfaces ([9b25de5](https://github.com/r3dz4r/datapulse-my/commit/9b25de5de28f4caff6682a4be9d9bea7d615d5e8))
* stop requiring removed api origin ([5e1879a](https://github.com/r3dz4r/datapulse-my/commit/5e1879ad81f8691f258a2cc47aa6add9aa2188e7))

## [3.68.6](https://github.com/r3dz4r/datapulse-my/compare/v3.68.5...v3.68.6) (2026-11-20)


### Bug Fixes

* **pipeline:** hold daily history until its aggregate day advances ([#3804](https://github.com/r3dz4r/datapulse-my/issues/3804)) ([3f0b28d](https://github.com/r3dz4r/datapulse-my/commit/3f0b28d1fd9d759816fd27e7dcbb0859d2c9abc0))

## [3.68.5](https://github.com/r3dz4r/datapulse-my/compare/v3.68.4...v3.68.5) (2026-11-19)


### Bug Fixes

* **deploy:** bound served lag at the append cadence envelope, not 3h ([#3691](https://github.com/r3dz4r/datapulse-my/issues/3691)) ([6e92115](https://github.com/r3dz4r/datapulse-my/commit/6e92115c729daf2a47b3cd53aaee3eb588c0b27e))

## [3.68.4](https://github.com/r3dz4r/datapulse-my/compare/v3.68.3...v3.68.4) (2026-11-18)


### Bug Fixes

* **deploy:** fail the run when served health trails main (served_health_stale) ([#3683](https://github.com/r3dz4r/datapulse-my/issues/3683)) ([0a71b7e](https://github.com/r3dz4r/datapulse-my/commit/0a71b7e95113302b1d5dd797813036109761906e))

## [3.68.3](https://github.com/r3dz4r/datapulse-my/compare/v3.68.2...v3.68.3) (2026-11-18)


### Bug Fixes

* **attestations:** run acceptance hourly with race skips ([#3642](https://github.com/r3dz4r/datapulse-my/issues/3642)) ([6063f18](https://github.com/r3dz4r/datapulse-my/commit/6063f18579e0ce5554bfa750888c836e2aa77600))

## [3.68.2](https://github.com/r3dz4r/datapulse-my/compare/v3.68.1...v3.68.2) (2026-11-18)


### Bug Fixes

* avoid full-history checkout in freshness job ([#3617](https://github.com/r3dz4r/datapulse-my/issues/3617)) ([d5cd261](https://github.com/r3dz4r/datapulse-my/commit/d5cd261ff27f2c76cf01fad901a553eb1a925391))

## [3.68.1](https://github.com/r3dz4r/datapulse-my/compare/v3.68.0...v3.68.1) (2026-11-17)


### Bug Fixes

* **pipeline:** recover a clean unpublished commit from an upstream divergence ([e2bd41b](https://github.com/r3dz4r/datapulse-my/commit/e2bd41b2c1c1d087e20686edc7c5f26f0ff7c598))
* **pipeline:** recover clean unpublished commit divergence ([a403dbd](https://github.com/r3dz4r/datapulse-my/commit/a403dbd92d576ba7e292d6af207f19ad6010ca83))

## [3.68.0](https://github.com/r3dz4r/datapulse-my/compare/v3.67.0...v3.68.0) (2026-11-17)


### Features

* **pipeline:** retain a bounded per-cycle interval history ([86d6a1d](https://github.com/r3dz4r/datapulse-my/commit/86d6a1d7be884523ccb96e69ae4386a6effea5be))
* **pipeline:** retain bounded cycle interval accounting ([18c4abb](https://github.com/r3dz4r/datapulse-my/commit/18c4abb35115a2d4243f19e0d231e14560fb3b44))

## [3.67.0](https://github.com/r3dz4r/datapulse-my/compare/v3.66.2...v3.67.0) (2026-11-17)


### Features

* **pipeline:** attribute health cycle gaps with monotonic boundaries ([fd8ee05](https://github.com/r3dz4r/datapulse-my/commit/fd8ee05868f89f56bc0943a6dcbe560c4cba5259))
* **pipeline:** wake the publisher when remote main moves ([aed630c](https://github.com/r3dz4r/datapulse-my/commit/aed630c098906122455de8bdce0f5357317d3fe2))


### Bug Fixes

* **pipeline:** attribute cycle gaps with monotonic boundaries ([32e156f](https://github.com/r3dz4r/datapulse-my/commit/32e156f9a661bed6a6b0459a5512cd8b12eef795))
* **pipeline:** name the real publish unit in the wake default ([58e8069](https://github.com/r3dz4r/datapulse-my/commit/58e8069312f468dba1c093d4f15afc1d1ba4b36b))
* **pipeline:** wake publisher when remote main changes ([91de5a6](https://github.com/r3dz4r/datapulse-my/commit/91de5a6f8988965a19f966c1c1069b00ca46f99d))

## [3.66.2](https://github.com/r3dz4r/datapulse-my/compare/v3.66.1...v3.66.2) (2026-11-16)


### Bug Fixes

* **pipeline:** expose stage timings and cycle duration ([#3527](https://github.com/r3dz4r/datapulse-my/issues/3527)) ([c1da1f3](https://github.com/r3dz4r/datapulse-my/commit/c1da1f3d3b5ccb6c993e06848b969be03018fb1f))
* **pipeline:** prevent stale OKF bundle replay ([#3526](https://github.com/r3dz4r/datapulse-my/issues/3526)) ([efcdf13](https://github.com/r3dz4r/datapulse-my/commit/efcdf138a73b91edbe6fae0643bd29ed935723e6))

## [3.66.1](https://github.com/r3dz4r/datapulse-my/compare/v3.66.0...v3.66.1) (2026-11-16)


### Bug Fixes

* align health freshness gate with producer cadence ([#3520](https://github.com/r3dz4r/datapulse-my/issues/3520)) ([1325954](https://github.com/r3dz4r/datapulse-my/commit/13259541141c7f702d1834e036a083fb67de5af9))

## [3.66.0](https://github.com/r3dz4r/datapulse-my/compare/v3.65.0...v3.66.0) (2026-11-16)


### Features

* **data:** register kpdn_direct_selling_licences as the 448th dataset ([#3384](https://github.com/r3dz4r/datapulse-my/issues/3384)) ([7072fc1](https://github.com/r3dz4r/datapulse-my/commit/7072fc104bb2dd8c2fc48b23b194ab7843e7703c))

## [3.65.0](https://github.com/r3dz4r/datapulse-my/compare/v3.64.4...v3.65.0) (2026-11-14)


### Features

* **ci:** derive per-dataset surfaces before the aggregates, by convention ([#3411](https://github.com/r3dz4r/datapulse-my/issues/3411)) ([8712a5b](https://github.com/r3dz4r/datapulse-my/commit/8712a5bbc6bbccb86f7300a5aa8906ff4c43ee0f))

## [3.64.4](https://github.com/r3dz4r/datapulse-my/compare/v3.64.3...v3.64.4) (2026-11-13)


### Bug Fixes

* **health:** publish the served snapshot from the deployed revision, receipt-gated ([7816460](https://github.com/r3dz4r/datapulse-my/commit/7816460d36d0f5491075d65e4d5252903b0a6143))
* **publication:** judge served health against the signed artefact we published ([7970b43](https://github.com/r3dz4r/datapulse-my/commit/7970b43217e2e933704f1cde9756681c79d6280c))

## [3.64.3](https://github.com/r3dz4r/datapulse-my/compare/v3.64.2...v3.64.3) (2026-11-13)


### Bug Fixes

* **parity:** remove duplicate served health check ([02d932b](https://github.com/r3dz4r/datapulse-my/commit/02d932b2819bb296d58b8c87b9f73a3dcfb0a344))
* **parity:** remove the duplicate served-health check, pin the real gate ([5bb50b8](https://github.com/r3dz4r/datapulse-my/commit/5bb50b8e2b278e6d740f21e210a1e412f716d40f))

## [3.64.2](https://github.com/r3dz4r/datapulse-my/compare/v3.64.1...v3.64.2) (2026-11-13)


### Bug Fixes

* **attestations:** refuse stale same-day health input ([c20156c](https://github.com/r3dz4r/datapulse-my/commit/c20156c54646d4ed9d4404df5f9a4933b488d27a))
* **deploy:** refuse a served publication that was never fetched ([400cf49](https://github.com/r3dz4r/datapulse-my/commit/400cf49fbd10f9a3a620724290876f19869890f7))
* **publication:** compare served health with deployed snapshot ([0fe0ccf](https://github.com/r3dz4r/datapulse-my/commit/0fe0ccfe067d370e052e740016eed3f03e66bdaf))
* **publication:** judge served content freshness, and refuse stale attestation binds ([52db8df](https://github.com/r3dz4r/datapulse-my/commit/52db8df211b995cda337a182cc2acd7c74d4e7e5))

## [3.64.1](https://github.com/r3dz4r/datapulse-my/compare/v3.64.0...v3.64.1) (2026-11-12)


### Bug Fixes

* **ci:** install pinned Pandoc from the official release asset ([#3322](https://github.com/r3dz4r/datapulse-my/issues/3322)) ([56ac01d](https://github.com/r3dz4r/datapulse-my/commit/56ac01dae5fc5522967c31523873fd7f2418dd35))

## [3.64.0](https://github.com/r3dz4r/datapulse-my/compare/v3.63.3...v3.64.0) (2026-11-12)


### Features

* **scripts:** GTFS realtime fleet-availability report ([#3306](https://github.com/r3dz4r/datapulse-my/issues/3306)) ([5e0fe19](https://github.com/r3dz4r/datapulse-my/commit/5e0fe190faf5364213737064efd22e1cf325278b))

## [3.63.3](https://github.com/r3dz4r/datapulse-my/compare/v3.63.2...v3.63.3) (2026-11-12)


### Bug Fixes

* tolerate transient record evidence source failures ([#3294](https://github.com/r3dz4r/datapulse-my/issues/3294)) ([82f906b](https://github.com/r3dz4r/datapulse-my/commit/82f906b5aebd776adf50bf38ccaae9a15403eceb))

## [3.63.2](https://github.com/r3dz4r/datapulse-my/compare/v3.63.1...v3.63.2) (2026-11-11)


### Bug Fixes

* **telemetry:** tolerate torn rows and reconcile repeated skips ([c53ba37](https://github.com/r3dz4r/datapulse-my/commit/c53ba37eab74bf3f088c7bca5e73c0cdb9a34682))
* **telemetry:** tolerate torn rows and reconcile repeated skips ([88acac6](https://github.com/r3dz4r/datapulse-my/commit/88acac6b57890dd6d6b71752e3ac725e6199a4b4))

## [3.63.1](https://github.com/r3dz4r/datapulse-my/compare/v3.63.0...v3.63.1) (2026-11-10)


### Bug Fixes

* **health:** revert unapproved realtime-30s tier ([21c4d99](https://github.com/r3dz4r/datapulse-my/commit/21c4d998aa9db6031d410e2f388a9f472459c8ca))
* **health:** select probes by declared cadence, not round-robin ([5d5690c](https://github.com/r3dz4r/datapulse-my/commit/5d5690cacd85529c7efd4472b104189e528b76f7))

## [3.63.0](https://github.com/r3dz4r/datapulse-my/compare/v3.62.2...v3.63.0) (2026-11-10)


### Features

* **deploy:** measure the served observation's lag behind main and bound it ([51cd781](https://github.com/r3dz4r/datapulse-my/commit/51cd7812f36019f9ccdcf7e579a28ae347ad95af))

## [3.62.2](https://github.com/r3dz4r/datapulse-my/compare/v3.62.1...v3.62.2) (2026-11-10)


### Bug Fixes

* **envelope:** an isolated build must not reach the network ([bddba32](https://github.com/r3dz4r/datapulse-my/commit/bddba325741b7d3b747029aefbd31bbef698c876))
* **envelope:** seed the manifest the build resolves, not the committed one ([246d13a](https://github.com/r3dz4r/datapulse-my/commit/246d13a92935ff4b5c52c67569595f01863728f2))
* **release:** seed the envelope cache before the isolated builds ([343e797](https://github.com/r3dz4r/datapulse-my/commit/343e79753ee61457256d8bcced1904e09452e024))

## [3.62.1](https://github.com/r3dz4r/datapulse-my/compare/v3.62.0...v3.62.1) (2026-11-09)


### Bug Fixes

* **mcp:** derive the published source stamp through one injectable path ([4c98a9f](https://github.com/r3dz4r/datapulse-my/commit/4c98a9f396df2805963a8bf4410e19f4c3bdc0c6))
* **okf:** emit an unprobed dataset without inventing freshness ([ae6e101](https://github.com/r3dz4r/datapulse-my/commit/ae6e101573314eb6a92d7ae78c5148fdd7eb02bc))
* **telemetry:** append stage journal records atomically ([#3178](https://github.com/r3dz4r/datapulse-my/issues/3178)) ([ec3dd1c](https://github.com/r3dz4r/datapulse-my/commit/ec3dd1cc7a6ce2de1b492eefb0867439327f4769))

## [3.62.0](https://github.com/r3dz4r/datapulse-my/compare/v3.61.0...v3.62.0) (2026-11-08)


### Features

* **catalogue:** onboard the ODIN open-data assessment API (7 datasets) ([fe3c7a7](https://github.com/r3dz4r/datapulse-my/commit/fe3c7a70fdc72115c28d813a73db544a7d168a3e))
* **catalogue:** onboard the ODIN open-data assessment API (7 datasets) ([e499211](https://github.com/r3dz4r/datapulse-my/commit/e4992115c2e0d91220e2add056d0a8fad0e16c17))


### Bug Fixes

* **contract:** exclude explicitly unprobed rows from the datacontract check by predicate ([234fb8c](https://github.com/r3dz4r/datapulse-my/commit/234fb8c60c3291fb2302c5d55976e3a585368191))
* **deploy:** require verified publication for a green run ([#3133](https://github.com/r3dz4r/datapulse-my/issues/3133)) ([38822c0](https://github.com/r3dz4r/datapulse-my/commit/38822c06b863d730dfac687dabbef4238cf47d97))
* **receipts:** skip an explicitly unprobed health row instead of aborting ([f5a281a](https://github.com/r3dz4r/datapulse-my/commit/f5a281a30eaa3d3fac58a2a27dba291a1052fc9e))
* **release:** bring server.json's version back in line with the manifest and VERSION.txt ([e78905c](https://github.com/r3dz4r/datapulse-my/commit/e78905c5053052be30899a8b3759cf4220d1089c))

## [3.61.0](https://github.com/r3dz4r/datapulse-my/compare/v3.60.11...v3.61.0) (2026-11-08)


### Features

* **mcp:** serve /version with the loaded revision and executing-file digest ([5161c21](https://github.com/r3dz4r/datapulse-my/commit/5161c213b428324f64dd0d59888edd4f4b2ae5b2))

## [3.60.11](https://github.com/r3dz4r/datapulse-my/compare/v3.60.10...v3.60.11) (2026-11-08)


### Bug Fixes

* skip passports when health quality profile is absent ([#3111](https://github.com/r3dz4r/datapulse-my/issues/3111)) ([9f67240](https://github.com/r3dz4r/datapulse-my/commit/9f6724017da88af3292365cb307d96f7e29c7f60))

## [3.60.10](https://github.com/r3dz4r/datapulse-my/compare/v3.60.9...v3.60.10) (2026-11-07)


### Bug Fixes

* **docs:** serve server cards under the declared mcp-server-card media type ([919c5ee](https://github.com/r3dz4r/datapulse-my/commit/919c5ee4d0932bdb2d6062e2684434ab857499bb))

## [3.60.9](https://github.com/r3dz4r/datapulse-my/compare/v3.60.8...v3.60.9) (2026-11-07)


### Bug Fixes

* **append:** authenticate the policy API calls and require the token explicitly ([7dde220](https://github.com/r3dz4r/datapulse-my/commit/7dde22072f19948f1ca5c8fa77efbe732bddf760))

## [3.60.8](https://github.com/r3dz4r/datapulse-my/compare/v3.60.7...v3.60.8) (2026-11-07)


### Bug Fixes

* **attestations:** preserve head refresh when staged aliases are absent ([68aefcb](https://github.com/r3dz4r/datapulse-my/commit/68aefcb5dbb1ad0509f169469f62d0e328cf11aa))
* **attestations:** preserve the head refresh when staged daily aliases are absent ([0d455a9](https://github.com/r3dz4r/datapulse-my/commit/0d455a9cf9c20a4feaf1b7bb57e56c6a3c3c80f5))
* **mcp:** prove the installed bytes before reporting the deployment ([5995e2f](https://github.com/r3dz4r/datapulse-my/commit/5995e2faaeed1b26f6f79c9be94c2a3ce3f62f61))
* **mcp:** verify installed bytes before reporting deployment ([5f1b2b6](https://github.com/r3dz4r/datapulse-my/commit/5f1b2b6576a619fd7a886729a61ad978b0e1618f))

## [3.60.7](https://github.com/r3dz4r/datapulse-my/compare/v3.60.6...v3.60.7) (2026-11-05)


### Bug Fixes

* **deploy:** measure accepted report age after publication ([#3027](https://github.com/r3dz4r/datapulse-my/issues/3027)) ([019502c](https://github.com/r3dz4r/datapulse-my/commit/019502c7a91a7d865b9e46bfa160f70be6548f3d))

## [3.60.6](https://github.com/r3dz4r/datapulse-my/compare/v3.60.5...v3.60.6) (2026-11-05)


### Bug Fixes

* **tests:** allow DOSM lookup envelopes to lag observations ([#3035](https://github.com/r3dz4r/datapulse-my/issues/3035)) ([779f839](https://github.com/r3dz4r/datapulse-my/commit/779f839044ff3af4f98053979820cbcad475bc9d))

## [3.60.5](https://github.com/r3dz4r/datapulse-my/compare/v3.60.4...v3.60.5) (2026-11-04)


### Bug Fixes

* **mcp-sync:** accept a stateless server's initialize without Mcp-Session-Id ([#3001](https://github.com/r3dz4r/datapulse-my/issues/3001)) ([f4f6538](https://github.com/r3dz4r/datapulse-my/commit/f4f653824ed41a3916eca7656deea3e9b04205a1))

## [3.60.4](https://github.com/r3dz4r/datapulse-my/compare/v3.60.3...v3.60.4) (2026-11-04)


### Bug Fixes

* **pipeline:** let post-push recovery proceed when origin/main advanced ([#2999](https://github.com/r3dz4r/datapulse-my/issues/2999)) ([e6d50dd](https://github.com/r3dz4r/datapulse-my/commit/e6d50dd05527b9921e366a4ac7e3d7fdfd99d081))

## [3.60.3](https://github.com/r3dz4r/datapulse-my/compare/v3.60.2...v3.60.3) (2026-11-02)


### Bug Fixes

* **mcp:** resolve the deployed revision from the work-tree root ([5d8f80b](https://github.com/r3dz4r/datapulse-my/commit/5d8f80b24a8f562385416c484a8e0f4f85847fee))

## [3.60.2](https://github.com/r3dz4r/datapulse-my/compare/v3.60.1...v3.60.2) (2026-11-02)


### Bug Fixes

* **mcp-sync:** diagnose served identity mismatch by verdict and wrong input ([5af8a70](https://github.com/r3dz4r/datapulse-my/commit/5af8a70e9c7bcafcad399b96d4fea4e8680f1a49))
* **mcp-sync:** name the wrong input in a served-identity mismatch ([413d54f](https://github.com/r3dz4r/datapulse-my/commit/413d54ff1fed75d277c867c003c5599964a97540))

## [3.60.1](https://github.com/r3dz4r/datapulse-my/compare/v3.60.0...v3.60.1) (2026-11-02)


### Bug Fixes

* **pipeline:** restore checkout and add atomic installer ([882b634](https://github.com/r3dz4r/datapulse-my/commit/882b63481b75ce5e49207b6ced713d87b6f21a30))
* **pipeline:** restore the checkout after publish and install from the repo ([27f76cd](https://github.com/r3dz4r/datapulse-my/commit/27f76cd9838a6a8f4b5ed601e6baeff150052345))

## [3.60.0](https://github.com/r3dz4r/datapulse-my/compare/v3.59.13...v3.60.0) (2026-11-02)


### Features

* **pipeline:** give the DataPulse pipeline script a home in this repo ([bf0b353](https://github.com/r3dz4r/datapulse-my/commit/bf0b35343d9967beafa6fb3c6029740f1d81c679))
* **scripts:** bring pipeline script into datapulse repo ([5b4038d](https://github.com/r3dz4r/datapulse-my/commit/5b4038d1ce37235eb871b7c7cd000aab05b5738f))

## [3.59.13](https://github.com/r3dz4r/datapulse-my/compare/v3.59.12...v3.59.13) (2026-11-02)


### Bug Fixes

* **envelopes:** regenerate data/json and assert licence against the manifest ([60a0929](https://github.com/r3dz4r/datapulse-my/commit/60a0929ff6628fc43e280f5bbff436ee2ea6b2b9))
* **envelopes:** regenerate data/json and assert licence against the manifest ([9172146](https://github.com/r3dz4r/datapulse-my/commit/917214607d7cbdbc614c1caac7858a57398d431c))
* **jsonld:** regenerate the catalogue and assert licence against the manifest ([ec673c6](https://github.com/r3dz4r/datapulse-my/commit/ec673c6de4c8366b97b461a90cb57a7081e25073))
* **jsonld:** regenerate the catalogue and assert licence against the manifest ([7f9ffaa](https://github.com/r3dz4r/datapulse-my/commit/7f9ffaae2612800d37758919f3d1d867c01c3bae))

## [3.59.12](https://github.com/r3dz4r/datapulse-my/compare/v3.59.11...v3.59.12) (2026-11-02)


### Bug Fixes

* **mcp:** run HTTP transport statelessly ([a8e81e6](https://github.com/r3dz4r/datapulse-my/commit/a8e81e6bdec696f5c164e39cac203e417a273c35))

## [3.59.11](https://github.com/r3dz4r/datapulse-my/compare/v3.59.10...v3.59.11) (2026-11-02)


### Bug Fixes

* **deltas:** keep a published cycle delta when release regeneration sees moved inputs ([#2969](https://github.com/r3dz4r/datapulse-my/issues/2969)) ([1ed00b8](https://github.com/r3dz4r/datapulse-my/commit/1ed00b875defc2e07278b400498cc6e1ea82baba))

## [3.59.10](https://github.com/r3dz4r/datapulse-my/compare/v3.59.9...v3.59.10) (2026-10-31)


### Bug Fixes

* **ci:** bound provenance checkout without losing history ([#2910](https://github.com/r3dz4r/datapulse-my/issues/2910)) ([35eada9](https://github.com/r3dz4r/datapulse-my/commit/35eada9cfec02a3c45ed759944d1286ec558fa52))

## [3.59.9](https://github.com/r3dz4r/datapulse-my/compare/v3.59.8...v3.59.9) (2026-10-31)


### Bug Fixes

* separate URL availability and bound unreachable retries ([#2889](https://github.com/r3dz4r/datapulse-my/issues/2889)) ([0cc06ce](https://github.com/r3dz4r/datapulse-my/commit/0cc06ce94ee4fd535c331fae22c49ccbf04571b9))

## [3.59.8](https://github.com/r3dz4r/datapulse-my/compare/v3.59.7...v3.59.8) (2026-10-30)


### Bug Fixes

* **deploy:** restore the accepted observation build before publication ([#2874](https://github.com/r3dz4r/datapulse-my/issues/2874)) ([b3c817a](https://github.com/r3dz4r/datapulse-my/commit/b3c817a853d42a50b6bb8a00b417374757ffe658))

## [3.59.7](https://github.com/r3dz4r/datapulse-my/compare/v3.59.6...v3.59.7) (2026-10-30)


### Bug Fixes

* **health:** name the key and duration when a KV write fails ([#2844](https://github.com/r3dz4r/datapulse-my/issues/2844)) ([2e42d7f](https://github.com/r3dz4r/datapulse-my/commit/2e42d7fb1f13540f593f35ded77ee3bf22a57891))

## [3.59.6](https://github.com/r3dz4r/datapulse-my/compare/v3.59.5...v3.59.6) (2026-10-30)


### Bug Fixes

* skip unconfirmed dynamic URL probes ([#2835](https://github.com/r3dz4r/datapulse-my/issues/2835)) ([554cbb8](https://github.com/r3dz4r/datapulse-my/commit/554cbb8db6a965bcd6142688a690db2c551d217d))

## [3.59.5](https://github.com/r3dz4r/datapulse-my/compare/v3.59.4...v3.59.5) (2026-10-30)


### Bug Fixes

* reduce latest health KV payload ([#2831](https://github.com/r3dz4r/datapulse-my/issues/2831)) ([050d1ce](https://github.com/r3dz4r/datapulse-my/commit/050d1ce04b8a4a290475ae63768a987ea608bd20))

## [3.59.4](https://github.com/r3dz4r/datapulse-my/compare/v3.59.3...v3.59.4) (2026-10-30)


### Bug Fixes

* accept no-response status in dataset passports ([#2828](https://github.com/r3dz4r/datapulse-my/issues/2828)) ([d2ce29b](https://github.com/r3dz4r/datapulse-my/commit/d2ce29b69f6afc9183ba1f8abbe8bbe4da47e22d))

## [3.59.3](https://github.com/r3dz4r/datapulse-my/compare/v3.59.2...v3.59.3) (2026-10-29)


### Bug Fixes

* bound daily-history KV publication to 4 MiB ([#2822](https://github.com/r3dz4r/datapulse-my/issues/2822)) ([9b4f986](https://github.com/r3dz4r/datapulse-my/commit/9b4f9864ad0112fef4e420abd479af8de59d346b))
* **deploy:** sign main's accepted chain head without an append wait ([#2823](https://github.com/r3dz4r/datapulse-my/issues/2823)) ([e2ca513](https://github.com/r3dz4r/datapulse-my/commit/e2ca513168dffb95ff107237bd669f0a46840976))
* **health:** serve accepted report on canonical routes ([#2807](https://github.com/r3dz4r/datapulse-my/issues/2807)) ([32b2aae](https://github.com/r3dz4r/datapulse-my/commit/32b2aae9016e748fafb5287895898a09cb76a515))

## [3.59.2](https://github.com/r3dz4r/datapulse-my/compare/v3.59.1...v3.59.2) (2026-10-28)


### Bug Fixes

* **attestations:** skip unstaged aliases for immutable-only days ([#2806](https://github.com/r3dz4r/datapulse-my/issues/2806)) ([e95de69](https://github.com/r3dz4r/datapulse-my/commit/e95de6985dd7e3c32d1c7a3d7f17db715cef388a))

## [3.59.1](https://github.com/r3dz4r/datapulse-my/compare/v3.59.0...v3.59.1) (2026-10-27)


### Bug Fixes

* **pages:** allow first accepted report publication ([#2804](https://github.com/r3dz4r/datapulse-my/issues/2804)) ([e3003bb](https://github.com/r3dz4r/datapulse-my/commit/e3003bb7854f01bcfe2d3d720de630da8b755490))

## [3.59.0](https://github.com/r3dz4r/datapulse-my/compare/v3.58.5...v3.59.0) (2026-10-27)


### Features

* **deploy:** publish the accepted dated health report instead of waiting for a candidate ([#2802](https://github.com/r3dz4r/datapulse-my/issues/2802)) ([0a9de9b](https://github.com/r3dz4r/datapulse-my/commit/0a9de9bad3c95f6b9347cbe4f03a52d04738e3dd))

## [3.58.5](https://github.com/r3dz4r/datapulse-my/compare/v3.58.4...v3.58.5) (2026-10-26)


### Bug Fixes

* **deploy:** sign main's accepted head and delete the append waits ([#2778](https://github.com/r3dz4r/datapulse-my/issues/2778)) ([d4271ef](https://github.com/r3dz4r/datapulse-my/commit/d4271ef2149a95afc12c1613d0540d2f7e94c25e))

## [3.58.4](https://github.com/r3dz4r/datapulse-my/compare/v3.58.3...v3.58.4) (2026-10-26)


### Bug Fixes

* **deploy:** mint a token per phase so append submission and acceptance can exceed 60 minutes ([#2775](https://github.com/r3dz4r/datapulse-my/issues/2775)) ([0fdd3a2](https://github.com/r3dz4r/datapulse-my/commit/0fdd3a2747f84be5de8b334b2fbc842b2689afa9))

## [3.58.3](https://github.com/r3dz4r/datapulse-my/compare/v3.58.2...v3.58.3) (2026-10-26)


### Bug Fixes

* **attestations:** make a second append child of one parent unmergeable ([#2774](https://github.com/r3dz4r/datapulse-my/issues/2774)) ([a8dba49](https://github.com/r3dz4r/datapulse-my/commit/a8dba49732e3bd705291bad56b4bb116f92a2163))

## [3.58.2](https://github.com/r3dz4r/datapulse-my/compare/v3.58.1...v3.58.2) (2026-10-26)


### Bug Fixes

* classify gzipped attestation revisions as append-only ([#2769](https://github.com/r3dz4r/datapulse-my/issues/2769)) ([aa37673](https://github.com/r3dz4r/datapulse-my/commit/aa37673332bb17c4a539a3e9d4dd3280da3b2fac))

## [3.58.1](https://github.com/r3dz4r/datapulse-my/compare/v3.58.0...v3.58.1) (2026-10-26)


### Bug Fixes

* **attestations:** refuse stale Rekor witness on append rebuild ([#2761](https://github.com/r3dz4r/datapulse-my/issues/2761)) ([a3e1315](https://github.com/r3dz4r/datapulse-my/commit/a3e13157c5fe72e8584a3788e3db273ffacee176))

## [3.58.0](https://github.com/r3dz4r/datapulse-my/compare/v3.57.15...v3.58.0) (2026-10-25)


### Features

* **health:** dry-run snapshot publisher (migration step 3) ([#2738](https://github.com/r3dz4r/datapulse-my/issues/2738)) ([ccc5643](https://github.com/r3dz4r/datapulse-my/commit/ccc5643bc084db1d99e17bc5500deb7e4d2ec075))

## [3.57.15](https://github.com/r3dz4r/datapulse-my/compare/v3.57.14...v3.57.15) (2026-10-25)


### Bug Fixes

* **pages:** give the publication cycle room to load — 24h freshness bound and measured wait budgets ([#2704](https://github.com/r3dz4r/datapulse-my/issues/2704)) ([e342572](https://github.com/r3dz4r/datapulse-my/commit/e3425721e10a238ebe75bec2267c0a9111c8fd21))

## [3.57.14](https://github.com/r3dz4r/datapulse-my/compare/v3.57.13...v3.57.14) (2026-10-25)


### Bug Fixes

* **ci:** judge the merge ref against the base it contains ([#2691](https://github.com/r3dz4r/datapulse-my/issues/2691)) ([29219bb](https://github.com/r3dz4r/datapulse-my/commit/29219bb42048588c0f881e67fc55b0af5ec4394f))

## [3.57.13](https://github.com/r3dz4r/datapulse-my/compare/v3.57.12...v3.57.13) (2026-10-25)


### Bug Fixes

* **attestations:** require byte equality for the scores projection ([#2679](https://github.com/r3dz4r/datapulse-my/issues/2679)) ([28f7e71](https://github.com/r3dz4r/datapulse-my/commit/28f7e71ef452a976ceb87346ab8a095a7cd82b7e))

## [3.57.12](https://github.com/r3dz4r/datapulse-my/compare/v3.57.11...v3.57.12) (2026-10-23)


### Bug Fixes

* **ci:** bound projection refresh wait before Pages deployment ([568c7c6](https://github.com/r3dz4r/datapulse-my/commit/568c7c6d8213681d882ca7b6a9948e4d4c361782))
* **ci:** wait for an open projection refresh before refusing, and stop claiming a PR that cannot be known ([ce0bcef](https://github.com/r3dz4r/datapulse-my/commit/ce0bcef8d434e33e0415116ccc486096b7d8159b))
* **deploy:** wait for committed projections without PR lookup ([6a867a8](https://github.com/r3dz4r/datapulse-my/commit/6a867a84924fe242f6c9e8e48b07e8f170a79985))

## [3.57.11](https://github.com/r3dz4r/datapulse-my/compare/v3.57.10...v3.57.11) (2026-10-23)


### Bug Fixes

* **deploy:** verify noop append acceptance ([367989d](https://github.com/r3dz4r/datapulse-my/commit/367989d2c43d097597ac9a613bbb0acee469df23))
* **deploy:** verify noop append acceptance and derive the projection checkout set ([80965be](https://github.com/r3dz4r/datapulse-my/commit/80965be5f6768563ea3424ab7fce30285cbf442f))

## [3.57.10](https://github.com/r3dz4r/datapulse-my/compare/v3.57.9...v3.57.10) (2026-10-22)


### Bug Fixes

* **attestations:** project frozen scores with selectors ([#2602](https://github.com/r3dz4r/datapulse-my/issues/2602)) ([a46c404](https://github.com/r3dz4r/datapulse-my/commit/a46c404e745b10e2bc5edd3a2611cc5bcd3c9228))

## [3.57.9](https://github.com/r3dz4r/datapulse-my/compare/v3.57.8...v3.57.9) (2026-10-22)


### Bug Fixes

* **attestations:** stage scores from projected revision ([#2600](https://github.com/r3dz4r/datapulse-my/issues/2600)) ([a0a1e50](https://github.com/r3dz4r/datapulse-my/commit/a0a1e503a2379b0d9852aeedffa91b014b870b27))

## [3.57.8](https://github.com/r3dz4r/datapulse-my/compare/v3.57.7...v3.57.8) (2026-10-22)


### Bug Fixes

* **attestations:** write and check the binding projection ([#2594](https://github.com/r3dz4r/datapulse-my/issues/2594)) ([4e9443b](https://github.com/r3dz4r/datapulse-my/commit/4e9443bfb54463a280b1e0632cb80579d98d2c36))

## [3.57.7](https://github.com/r3dz4r/datapulse-my/compare/v3.57.6...v3.57.7) (2026-10-22)


### Bug Fixes

* **attestations:** compare changed projections to candidate head ([#2590](https://github.com/r3dz4r/datapulse-my/issues/2590)) ([f5f88a9](https://github.com/r3dz4r/datapulse-my/commit/f5f88a92873726b6240032fda3915ecf36dd00c6))

## [3.57.6](https://github.com/r3dz4r/datapulse-my/compare/v3.57.5...v3.57.6) (2026-10-22)


### Bug Fixes

* **attestations:** rebuild overtaken append candidates ([#2587](https://github.com/r3dz4r/datapulse-my/issues/2587)) ([69555b4](https://github.com/r3dz4r/datapulse-my/commit/69555b42615ad9189f8d97fedeea7180f9e66b82))

## [3.57.5](https://github.com/r3dz4r/datapulse-my/compare/v3.57.4...v3.57.5) (2026-10-22)


### Bug Fixes

* **health:** retry transient KV publish failures ([#2582](https://github.com/r3dz4r/datapulse-my/issues/2582)) ([84d6f8d](https://github.com/r3dz4r/datapulse-my/commit/84d6f8d326ef42a6430c3a9b22dba0e0e2573030))

## [3.57.4](https://github.com/r3dz4r/datapulse-my/compare/v3.57.3...v3.57.4) (2026-10-21)


### Bug Fixes

* **ci:** never let the required check be skipped on a PR head ([#2279](https://github.com/r3dz4r/datapulse-my/issues/2279)) ([9cb1b6a](https://github.com/r3dz4r/datapulse-my/commit/9cb1b6a440a42918ece2c9f01b0d734bcbd0fd88))

## [3.57.3](https://github.com/r3dz4r/datapulse-my/compare/v3.57.2...v3.57.3) (2026-10-21)


### Bug Fixes

* **deploy:** require committed attestation projections ([#2578](https://github.com/r3dz4r/datapulse-my/issues/2578)) ([efff556](https://github.com/r3dz4r/datapulse-my/commit/efff556d6c1b3a9710d3c26abcb64b65ae6d8a12))

## [3.57.2](https://github.com/r3dz4r/datapulse-my/compare/v3.57.1...v3.57.2) (2026-10-21)


### Bug Fixes

* **attestations:** admit projection refresh and supersede stale PRs ([#2575](https://github.com/r3dz4r/datapulse-my/issues/2575)) ([01b4943](https://github.com/r3dz4r/datapulse-my/commit/01b4943778b912b7c3d77ec484873fc38c093995))

## [3.57.1](https://github.com/r3dz4r/datapulse-my/compare/v3.57.0...v3.57.1) (2026-10-21)


### Bug Fixes

* **attestations:** derive projections from accepted Git head ([#2564](https://github.com/r3dz4r/datapulse-my/issues/2564)) ([c2d8cb5](https://github.com/r3dz4r/datapulse-my/commit/c2d8cb5290ea61745a78a5122f3c44f38d62dd56))

## [3.57.0](https://github.com/r3dz4r/datapulse-my/compare/v3.56.1...v3.57.0) (2026-10-21)


### Features

* **attestations:** derive accepted projections after merge ([#2504](https://github.com/r3dz4r/datapulse-my/issues/2504)) ([a8b14a8](https://github.com/r3dz4r/datapulse-my/commit/a8b14a8b7a74ced3974e42740568f358fa98de5c))

## [3.56.1](https://github.com/r3dz4r/datapulse-my/compare/v3.56.0...v3.56.1) (2026-10-20)


### Bug Fixes

* **deploy:** raise the attestation restore bound to 140s ([974cf29](https://github.com/r3dz4r/datapulse-my/commit/974cf29c4ddf9d976c47d698d8f956e3ad61a657))

## [3.56.0](https://github.com/r3dz4r/datapulse-my/compare/v3.55.40...v3.56.0) (2026-10-20)


### Features

* **deploy:** bounded publication successor so the lane restarts itself ([ad0b393](https://github.com/r3dz4r/datapulse-my/commit/ad0b3930057626b1515fa5cddfb0a2227cff6a38))

## [3.55.40](https://github.com/r3dz4r/datapulse-my/compare/v3.55.39...v3.55.40) (2026-10-20)


### Bug Fixes

* **deploy:** restore only differing attestation paths ([fb518d2](https://github.com/r3dz4r/datapulse-my/commit/fb518d20770d6d0749b697aa0788d1738338a2d3))
* **deploy:** restore only the attestation paths that differ ([3174a89](https://github.com/r3dz4r/datapulse-my/commit/3174a895518366a130cdfd8a8deea09c9b5ae486))
* **test:** stub restore helper in acceptance harness ([e92632f](https://github.com/r3dz4r/datapulse-my/commit/e92632f9b618c216b06a9785a5095b5390c58e50))

## [3.55.39](https://github.com/r3dz4r/datapulse-my/compare/v3.55.38...v3.55.39) (2026-10-20)


### Performance Improvements

* **attestations:** bound append discovery to spine and delta ([9a14e53](https://github.com/r3dz4r/datapulse-my/commit/9a14e53b219b7cf85baab5d930bdd83b95970e87))
* **attestations:** bound append verification to the delta and the spine ([1c0aaeb](https://github.com/r3dz4r/datapulse-my/commit/1c0aaeb5ae34086d1834be61dc1e2944319b2237))

## [3.55.38](https://github.com/r3dz4r/datapulse-my/compare/v3.55.37...v3.55.38) (2026-10-20)


### Performance Improvements

* **attestations:** derive accepted state from the chain spine ([d144cc1](https://github.com/r3dz4r/datapulse-my/commit/d144cc1342163bfb81ef84a5cf377f084aa187c5))
* **attestations:** make the append verifier fit its submission bound ([b21d21f](https://github.com/r3dz4r/datapulse-my/commit/b21d21f49c0fbd7e575fa1db84cde128ea2bdcb5))
* avoid rehashing unchanged accepted attestation files ([bee7b70](https://github.com/r3dz4r/datapulse-my/commit/bee7b70db3194773c0383540f5efc722afb3e1f7))

## [3.55.37](https://github.com/r3dz4r/datapulse-my/compare/v3.55.36...v3.55.37) (2026-10-19)


### Bug Fixes

* avoid duplicate attestation append verification ([#2288](https://github.com/r3dz4r/datapulse-my/issues/2288)) ([729774e](https://github.com/r3dz4r/datapulse-my/commit/729774ef32ba9208481e39a546eb6f0c6a20084f))

## [3.55.36](https://github.com/r3dz4r/datapulse-my/compare/v3.55.35...v3.55.36) (2026-10-19)


### Performance Improvements

* **attestation:** verify each discovered append set once per call ([118070e](https://github.com/r3dz4r/datapulse-my/commit/118070eea550793b16584a3093cb805c7c61661a))
* verify discovered append sets once per call ([09ec6e8](https://github.com/r3dz4r/datapulse-my/commit/09ec6e8cf2bffb6054576a78093b8dd0d7722074))

## [3.55.35](https://github.com/r3dz4r/datapulse-my/compare/v3.55.34...v3.55.35) (2026-10-19)


### Bug Fixes

* **ci:** require a verification profile for every main push ([2d29f9c](https://github.com/r3dz4r/datapulse-my/commit/2d29f9cbc243016ee66d67a4b8fa7c157212ee52))
* **ci:** require verification profile for main pushes ([e332430](https://github.com/r3dz4r/datapulse-my/commit/e332430b8d7da0ab0cc9b2c1b6ee56a23fc31c06))
* **ci:** widen the push gate and measure coverage on job results ([7bf36ec](https://github.com/r3dz4r/datapulse-my/commit/7bf36ecec8940e3d2aa099321b04338d3abd02ac))
* **ci:** widen the push gate and measure coverage on job results ([6ce712f](https://github.com/r3dz4r/datapulse-my/commit/6ce712f7954474b429d0c17e9e94dbd478f61b1e))

## [3.55.34](https://github.com/r3dz4r/datapulse-my/compare/v3.55.33...v3.55.34) (2026-10-19)


### Bug Fixes

* **ci:** give health-integrity full history so chain linearity can resolve the graph ([e5c9878](https://github.com/r3dz4r/datapulse-my/commit/e5c9878ed8ff1affe607acf55766e3cbde1e19eb))
* **ci:** give health-integrity full history so chain linearity can resolve the graph ([860a229](https://github.com/r3dz4r/datapulse-my/commit/860a2296560b0081b51cde12cfbf06ae9195afbc))

## [3.55.33](https://github.com/r3dz4r/datapulse-my/compare/v3.55.32...v3.55.33) (2026-10-19)


### Bug Fixes

* **ci:** assert the separated concurrency lanes in the attestation contract ([7643cba](https://github.com/r3dz4r/datapulse-my/commit/7643cba99d7265b94e075960c8256194d6893b7e))
* **ci:** assert the separated concurrency lanes in the attestation contract ([92fc2f3](https://github.com/r3dz4r/datapulse-my/commit/92fc2f3a78d0855ac3b4d65f0f805d5f532a427a))
* **ci:** fail the deploy run when the production publication is stale ([b9e8a90](https://github.com/r3dz4r/datapulse-my/commit/b9e8a90c80ccc9c410b6d304679b0513b3cc21d6))
* **ci:** separate deploy and attestation concurrency lanes ([676a5cf](https://github.com/r3dz4r/datapulse-my/commit/676a5cf484c9efca316f239f71ff5f73aeca0019))
* separate deploy and attestation concurrency lanes ([627e58d](https://github.com/r3dz4r/datapulse-my/commit/627e58d97695ea1a4914ec2fc2576938f553aef6))

## [3.55.32](https://github.com/r3dz4r/datapulse-my/compare/v3.55.31...v3.55.32) (2026-10-18)


### Bug Fixes

* **deploy:** budget attestation restore from cold measurement ([a4a2fb7](https://github.com/r3dz4r/datapulse-my/commit/a4a2fb7d5e72d69192416b81d756303b05fd4c45))
* **deploy:** budget the attestation restore from a cold measurement ([bc91163](https://github.com/r3dz4r/datapulse-my/commit/bc911634a0f59c7eae34e02f9feee03deffb239d))

## [3.55.31](https://github.com/r3dz4r/datapulse-my/compare/v3.55.30...v3.55.31) (2026-10-18)


### Bug Fixes

* **ci:** queue shared production promotions so the daily append producer is not starved ([5823adb](https://github.com/r3dz4r/datapulse-my/commit/5823adb0d8a74132a3e13273a71c50013bd68962))
* **ci:** queue shared production promotions to prevent starvation ([3ded35a](https://github.com/r3dz4r/datapulse-my/commit/3ded35a886bc1577e52de1001c9dff6c6f29f30c))
* **deploy:** attribute append wait timeouts and fail closed ([788e4a4](https://github.com/r3dz4r/datapulse-my/commit/788e4a4786cbc84d1e73ad0721242eb392a9bc4b))
* **deploy:** attribute append wait timeouts and stop the false green deferral ([2129e4a](https://github.com/r3dz4r/datapulse-my/commit/2129e4a441ee5bfc24ee954fd7a43ca74aa42c43))
* **deploy:** restore bounded append wait deferral ([4389c65](https://github.com/r3dz4r/datapulse-my/commit/4389c65291b5d533f8fc79726a98fa8a39ebb9b9))
* **deploy:** restore bounded append-wait deferral, keep the attribution ([11e0a16](https://github.com/r3dz4r/datapulse-my/commit/11e0a161a7c43be50af830cb7b118f491fe6466d))

## [3.55.30](https://github.com/r3dz4r/datapulse-my/compare/v3.55.29...v3.55.30) (2026-10-18)


### Bug Fixes

* **attestations:** reconcile forks by first merged child ([f97e9f5](https://github.com/r3dz4r/datapulse-my/commit/f97e9f5213a01f34dccf23cffe32538a91b3b271))
* **attestations:** stream accepted ledger reads and pin fork refusal ([01aa9f1](https://github.com/r3dz4r/datapulse-my/commit/01aa9f1c665273557a0bfec3b9c934a0108ab0db))
* **urls:** follow the probe policy's monthly roll in the manifest ([f63aeb5](https://github.com/r3dz4r/datapulse-my/commit/f63aeb51e8ceae7e80518b36169b671ad60f861d))
* **urls:** follow the probe policy's monthly roll in the manifest ([5141eab](https://github.com/r3dz4r/datapulse-my/commit/5141eab9c4d7cb2782779c8ea9159f61f03b986e))

## [3.55.29](https://github.com/r3dz4r/datapulse-my/compare/v3.55.28...v3.55.29) (2026-10-17)


### Bug Fixes

* **mcp:** admit a degraded headerless snapshot as a legitimate state ([7594e98](https://github.com/r3dz4r/datapulse-my/commit/7594e98a312dba0d48ccdd93260ab7e2c50d2ec4))

## [3.55.28](https://github.com/r3dz4r/datapulse-my/compare/v3.55.27...v3.55.28) (2026-10-16)


### Bug Fixes

* align append mirror verification with candidate projection ([28f326a](https://github.com/r3dz4r/datapulse-my/commit/28f326ac6e0e9e67e0fe044314c9bcf064d70a43))
* **append:** resolve the day after alignment and raise once on a stale projection ([08ec0ca](https://github.com/r3dz4r/datapulse-my/commit/08ec0caf8343030babb8da25ca3e782f8d155b28))

## [3.55.27](https://github.com/r3dz4r/datapulse-my/compare/v3.55.26...v3.55.27) (2026-10-16)


### Bug Fixes

* **ci:** check discovery provenance against candidate history ([3ae3d59](https://github.com/r3dz4r/datapulse-my/commit/3ae3d59cff6fb1d228eef18116522c84a192d638))

## [3.55.26](https://github.com/r3dz4r/datapulse-my/compare/v3.55.25...v3.55.26) (2026-10-16)


### Bug Fixes

* allow health-only Pages publication without accepted append ([c066fa3](https://github.com/r3dz4r/datapulse-my/commit/c066fa34acfdca3940b68fe458a94abe65d3f834))
* preserve settled Pages source on deferred health publish ([f853bc5](https://github.com/r3dz4r/datapulse-my/commit/f853bc5edc120c8ecc2941f03f9cf31d5f391952))
* publish the Pages summary on a health-only change ([beb2825](https://github.com/r3dz4r/datapulse-my/commit/beb28252267b70ccc3ed059b550f99a36f37de4b))

## [3.55.25](https://github.com/r3dz4r/datapulse-my/compare/v3.55.24...v3.55.25) (2026-10-16)


### Bug Fixes

* **mcp:** derive initialize dataset count ([ce17694](https://github.com/r3dz4r/datapulse-my/commit/ce17694f4bc0cafd93ebf4822dcf97aac1d5275d))
* **mcp:** derive the initialize dataset count from the manifest ([298cd2b](https://github.com/r3dz4r/datapulse-my/commit/298cd2bb2ccca0417d1b7eccaf56a79af26c4fa9))
* **nginx:** record the deliberate 503 for the paused engine surface ([a192084](https://github.com/r3dz4r/datapulse-my/commit/a192084446d61fa1cc52546f05d0e42d803dcc44))
* **nginx:** record the deliberate 503 for the paused engine surface ([7639aa2](https://github.com/r3dz4r/datapulse-my/commit/7639aa2e0a986aef0c60b56b412fd00396371587))
* refresh MCP discovery source identity ([9b7c1cc](https://github.com/r3dz4r/datapulse-my/commit/9b7c1ccb5cb33f598c833fa67cfb66d5f56d7762))
* refresh MCP discovery source identity ([d7ff433](https://github.com/r3dz4r/datapulse-my/commit/d7ff4330d0b97916d4837c3752c376cd1d4fee4b))

## [3.55.24](https://github.com/r3dz4r/datapulse-my/compare/v3.55.23...v3.55.24) (2026-10-15)


### Bug Fixes

* **ci:** let receipt-bearing health cycles take the fast path ([d3595ad](https://github.com/r3dz4r/datapulse-my/commit/d3595ad03a29d3a0e356e2b01c94e1a0a4559f9c))
* **ci:** let receipt-bearing health cycles take the fast path ([d9efa41](https://github.com/r3dz4r/datapulse-my/commit/d9efa41308341f1c820b5818445b932aedf0f5a8))

## [3.55.23](https://github.com/r3dz4r/datapulse-my/compare/v3.55.22...v3.55.23) (2026-10-15)


### Bug Fixes

* **registry:** follow the version-listing cursor before comparing ([efa6714](https://github.com/r3dz4r/datapulse-my/commit/efa6714c4eaad2469f557927a7d70805dcdc2fb7))

## [3.55.22](https://github.com/r3dz4r/datapulse-my/compare/v3.55.21...v3.55.22) (2026-10-15)


### Bug Fixes

* **ci:** classify a real health-cycle merge as health-only ([d221dd3](https://github.com/r3dz4r/datapulse-my/commit/d221dd3123495e9e6e5d2aca027ca81daa7ebf0e))

## [3.55.21](https://github.com/r3dz4r/datapulse-my/compare/v3.55.20...v3.55.21) (2026-10-15)


### Bug Fixes

* arm attestation append PRs with merge commits ([453f507](https://github.com/r3dz4r/datapulse-my/commit/453f507a2d13bc2f37cc3cb4b3d11ca8034ebb8e))

## [3.55.20](https://github.com/r3dz4r/datapulse-my/compare/v3.55.19...v3.55.20) (2026-10-15)


### Bug Fixes

* **ci:** defer publication pending append acceptance ([920973f](https://github.com/r3dz4r/datapulse-my/commit/920973fb169bd015c08c75371a9553654552d0a2))
* **ci:** defer publication pending append acceptance ([39aedd4](https://github.com/r3dz4r/datapulse-my/commit/39aedd42a98e1b3ffca63460a819da365bf1f7fb))
* **preview:** exclude the whole served /health/ namespace by rule, not by a hand-listed trio ([fca9c53](https://github.com/r3dz4r/datapulse-my/commit/fca9c53d8054f5fd001f2063225b6473339f3139))
* **preview:** skip the KV-backed health fetches when those surfaces are published elsewhere ([a696e9d](https://github.com/r3dz4r/datapulse-my/commit/a696e9ddca881cbac2123564f0cbe4d91c93bab1))
* **preview:** skip the KV-backed health fetches when those surfaces are published elsewhere ([f1abf82](https://github.com/r3dz4r/datapulse-my/commit/f1abf820a3c9aa856cbca07cd3a215c234b6212f))

## [3.55.19](https://github.com/r3dz4r/datapulse-my/compare/v3.55.18...v3.55.19) (2026-10-14)


### Bug Fixes

* **tests:** make the suite resolvable from a linked worktree ([#1557](https://github.com/r3dz4r/datapulse-my/issues/1557)) ([053ce0e](https://github.com/r3dz4r/datapulse-my/commit/053ce0ee979361cc7f3be6dd973941b730f25f2a))

## [3.55.18](https://github.com/r3dz4r/datapulse-my/compare/v3.55.17...v3.55.18) (2026-10-14)


### Bug Fixes

* transfer verified Pages build as tar artifact ([#1548](https://github.com/r3dz4r/datapulse-my/issues/1548)) ([9edbe98](https://github.com/r3dz4r/datapulse-my/commit/9edbe98749ac8184906382553ece106e398a7bf1))

## [3.55.17](https://github.com/r3dz4r/datapulse-my/compare/v3.55.16...v3.55.17) (2026-10-14)


### Bug Fixes

* **deploy:** diagnose append acceptance timeouts and refusals ([#1529](https://github.com/r3dz4r/datapulse-my/issues/1529)) ([4553bdf](https://github.com/r3dz4r/datapulse-my/commit/4553bdf5d04ebd64aa811dbb01cb895d072e382b))
* **deploy:** keep the required-check rollup when PR identity needs a second lookup ([#1540](https://github.com/r3dz4r/datapulse-my/issues/1540)) ([6c4b334](https://github.com/r3dz4r/datapulse-my/commit/6c4b334c2ae1d53b6f8f0aa1c6f21d04a17a8bf3))

## [3.55.16](https://github.com/r3dz4r/datapulse-my/compare/v3.55.15...v3.55.16) (2026-10-14)


### Bug Fixes

* verify live documentation counts against canonical sources ([#1506](https://github.com/r3dz4r/datapulse-my/issues/1506)) ([cc4db97](https://github.com/r3dz4r/datapulse-my/commit/cc4db976ed6fed64bc29016c7b1cdc261bfab1f3))

## [3.55.15](https://github.com/r3dz4r/datapulse-my/compare/v3.55.14...v3.55.15) (2026-10-13)


### Bug Fixes

* **pages:** load served health for preview proof checks ([#1465](https://github.com/r3dz4r/datapulse-my/issues/1465)) ([1effbd0](https://github.com/r3dz4r/datapulse-my/commit/1effbd058b49d7e5823f55a8e1cfb2f919af1312))

## [3.55.14](https://github.com/r3dz4r/datapulse-my/compare/v3.55.13...v3.55.14) (2026-10-13)


### Bug Fixes

* **pages:** bound full attestation revisions per day ([3bde366](https://github.com/r3dz4r/datapulse-my/commit/3bde3668ef836570566188c90f704e5bfcfcc849))
* **pages:** bound full attestation revisions per day ([7cb9a91](https://github.com/r3dz4r/datapulse-my/commit/7cb9a914cdc1ab8ccd071d3728425334dfcbcee7))

## [3.55.13](https://github.com/r3dz4r/datapulse-my/compare/v3.55.12...v3.55.13) (2026-10-13)


### Bug Fixes

* **ci:** give append acceptance coherent ordered time bounds ([dca76cc](https://github.com/r3dz4r/datapulse-my/commit/dca76cc1e31437f4e67098df8ac22b5aab17b444))
* **ci:** give append acceptance coherent ordered time bounds ([2a79326](https://github.com/r3dz4r/datapulse-my/commit/2a79326bcbf85a130c006339081852fa88c1c7d8))

## [3.55.12](https://github.com/r3dz4r/datapulse-my/compare/v3.55.11...v3.55.12) (2026-10-13)


### Bug Fixes

* **deploy:** re-settle advancing main before signing ([9ad6247](https://github.com/r3dz4r/datapulse-my/commit/9ad62471a9e89fa800c1c9954faef9f18d3988a0))
* **deploy:** re-settle advancing main before signing ([155a47f](https://github.com/r3dz4r/datapulse-my/commit/155a47fa2df822e620c5184d172dbc056e043c33))

## [3.55.11](https://github.com/r3dz4r/datapulse-my/compare/v3.55.10...v3.55.11) (2026-10-13)


### Bug Fixes

* **pages:** promote the newest bounded settled main revision ([435e3fa](https://github.com/r3dz4r/datapulse-my/commit/435e3faa2d0018aaaf490667f216b49dbfed2cb9))
* **pages:** promote the newest bounded settled main revision ([09de75d](https://github.com/r3dz4r/datapulse-my/commit/09de75d25a2237635ef16a94f1747fbd00f2a83c))

## [3.55.10](https://github.com/r3dz4r/datapulse-my/compare/v3.55.9...v3.55.10) (2026-10-13)


### Bug Fixes

* **deploy:** hard-bound authoritative append acceptance ([4abd4fa](https://github.com/r3dz4r/datapulse-my/commit/4abd4fa984f62e602e55b4f72a333d329938bd8a))
* **deploy:** hard-bound the authoritative append acceptance step ([a94db87](https://github.com/r3dz4r/datapulse-my/commit/a94db872aeceb5b8d8940e3559c5f3ff572a9701))

## [3.55.9](https://github.com/r3dz4r/datapulse-my/compare/v3.55.8...v3.55.9) (2026-10-13)


### Bug Fixes

* **deploy:** wait for accepted append before signing candidate ([4a0ecf4](https://github.com/r3dz4r/datapulse-my/commit/4a0ecf4267e7b6b54dfdaf1b956b292dd1d65c97))
* **deploy:** wait for an accepted append before generating the run's candidate ([868a80f](https://github.com/r3dz4r/datapulse-my/commit/868a80ff32e085ccd6bff29546d7519747e452e8))

## [3.55.8](https://github.com/r3dz4r/datapulse-my/compare/v3.55.7...v3.55.8) (2026-10-13)


### Bug Fixes

* arm append auto-merge before publication wait ([13e3769](https://github.com/r3dz4r/datapulse-my/commit/13e376905e3378f57f761e3f1ae6ced5e583c9d8))
* **deploy:** arm merge-on-green for the append PR before the publication wait ([c89393c](https://github.com/r3dz4r/datapulse-my/commit/c89393cfe92705b469fb1e57e8a2a8fcd3e437b5))

## [3.55.7](https://github.com/r3dz4r/datapulse-my/compare/v3.55.6...v3.55.7) (2026-10-12)


### Bug Fixes

* **attestations:** size day cap for committed revision cadence ([597c326](https://github.com/r3dz4r/datapulse-my/commit/597c326f00c025b9f216fb9e218a43ea325044ac))
* **attestations:** size the day cap for the committed revision cadence ([af2d07b](https://github.com/r3dz4r/datapulse-my/commit/af2d07b899323c5143e1ba06671d3e8b58a6e6ba))

## [3.55.6](https://github.com/r3dz4r/datapulse-my/compare/v3.55.5...v3.55.6) (2026-10-12)


### Bug Fixes

* **attestations:** store the revision snapshot once, cheaply, and cap the day ([1c98c47](https://github.com/r3dz4r/datapulse-my/commit/1c98c476a4b0a831a25bb18aeb6ab858664ad9b9))

## [3.55.5](https://github.com/r3dz4r/datapulse-my/compare/v3.55.4...v3.55.5) (2026-10-12)


### Bug Fixes

* **publication:** wait for the append's acceptance instead of refusing and resubmitting ([d3084d5](https://github.com/r3dz4r/datapulse-my/commit/d3084d51423184ed8f923f7c6d33685fa9ae8e66))
* **publication:** wait for the append's acceptance instead of refusing and resubmitting ([645ff42](https://github.com/r3dz4r/datapulse-my/commit/645ff4222c35ceabd11bfb75961a8851b5ddae40))

## [3.55.4](https://github.com/r3dz4r/datapulse-my/compare/v3.55.3...v3.55.4) (2026-10-12)


### Bug Fixes

* **discovery:** refresh MCP provenance artifacts ([4dea438](https://github.com/r3dz4r/datapulse-my/commit/4dea4380422ee6f8f29c91ee51af656abc1414be))
* **discovery:** refresh the MCP provenance artifacts ([267507d](https://github.com/r3dz4r/datapulse-my/commit/267507d2fde970b3cd8099037440b225957164a0))
* **mcp:** return actionable tool error envelopes ([e324227](https://github.com/r3dz4r/datapulse-my/commit/e324227ee4f82c060964ff96e40d2acc9a0d401b))
* **public:** unsurface NPRA companion page ([63f4730](https://github.com/r3dz4r/datapulse-my/commit/63f47308b36ff856a5650d56f92fa74ebffeeab3))
* **public:** unsurface the NPRA companion page ([85e5c66](https://github.com/r3dz4r/datapulse-my/commit/85e5c66ab7212b145250feab4dd7d29643d6e13f))

## [3.55.3](https://github.com/r3dz4r/datapulse-my/compare/v3.55.2...v3.55.3) (2026-10-12)


### Bug Fixes

* **pages:** restore six-day attestation window ([2886148](https://github.com/r3dz4r/datapulse-my/commit/28861480c3e0c706d8183e6a1da3f0f8ba4f6ce1))
* **pages:** select served attestations for both deploy paths ([68690ab](https://github.com/r3dz4r/datapulse-my/commit/68690ab16a025be2f01e6695c4144d7392542c81))
* **pages:** select served attestations for both deploy paths ([37cbad7](https://github.com/r3dz4r/datapulse-my/commit/37cbad79856eef97f98557885d0761352c0f4aa8))

## [3.55.2](https://github.com/r3dz4r/datapulse-my/compare/v3.55.1...v3.55.2) (2026-10-10)


### Bug Fixes

* **attestations:** verify the late witness outside the set digest ([#1026](https://github.com/r3dz4r/datapulse-my/issues/1026)) ([c2b6e04](https://github.com/r3dz4r/datapulse-my/commit/c2b6e041332ce35d80c518ca303d56e2265cf92c))

## [3.55.1](https://github.com/r3dz4r/datapulse-my/compare/v3.55.0...v3.55.1) (2026-10-10)


### Bug Fixes

* **attestation:** let the publisher preflight run ahead of the served plane ([#1022](https://github.com/r3dz4r/datapulse-my/issues/1022)) ([32d684e](https://github.com/r3dz4r/datapulse-my/commit/32d684e17f631ae73baa3ebb8fa15190ac795332))

## [3.55.0](https://github.com/r3dz4r/datapulse-my/compare/v3.54.3...v3.55.0) (2026-10-10)


### Features

* **attestations:** content-addressed append sets ([#1003](https://github.com/r3dz4r/datapulse-my/issues/1003)) ([bc1361b](https://github.com/r3dz4r/datapulse-my/commit/bc1361b56091e6e01d2ef1c0a5377e36bf405918))

## [3.54.3](https://github.com/r3dz4r/datapulse-my/compare/v3.54.2...v3.54.3) (2026-10-10)


### Bug Fixes

* **health:** bound published daily history below KV ceiling ([#1004](https://github.com/r3dz4r/datapulse-my/issues/1004)) ([c99b821](https://github.com/r3dz4r/datapulse-my/commit/c99b82124c94fc6cb0e1cdba9d56988fffa86d16))

## [3.54.2](https://github.com/r3dz4r/datapulse-my/compare/v3.54.1...v3.54.2) (2026-10-10)


### Bug Fixes

* **pages:** bound attestation upload and guard file count ([#1001](https://github.com/r3dz4r/datapulse-my/issues/1001)) ([2eeefb9](https://github.com/r3dz4r/datapulse-my/commit/2eeefb9c3bfe9a64afefdd2006a7ee6a4f9a5699))

## [3.54.1](https://github.com/r3dz4r/datapulse-my/compare/v3.54.0...v3.54.1) (2026-10-10)


### Bug Fixes

* **deploy:** avoid duplicate open attestation appends ([#999](https://github.com/r3dz4r/datapulse-my/issues/999)) ([032dbd0](https://github.com/r3dz4r/datapulse-my/commit/032dbd0d95d9de91c8c460f21525dfb01819ccd0))

## [3.54.0](https://github.com/r3dz4r/datapulse-my/compare/v3.53.8...v3.54.0) (2026-10-10)


### Features

* **evidence:** widen the bounded record-evidence cohort from 1 dataset to 65 ([#960](https://github.com/r3dz4r/datapulse-my/issues/960)) ([5576031](https://github.com/r3dz4r/datapulse-my/commit/55760318d24132a7f1bd69a6ad1ab774a268aea9))
* **passports:** cite the per-dataset receipt, digest-bound to the MCP ([#994](https://github.com/r3dz4r/datapulse-my/issues/994)) ([3631c9f](https://github.com/r3dz4r/datapulse-my/commit/3631c9f220ce05c6bd4f02932efdbc6a42fd5277))


### Bug Fixes

* **attestations:** parse produced append pull request day ([#992](https://github.com/r3dz4r/datapulse-my/issues/992)) ([9929528](https://github.com/r3dz4r/datapulse-my/commit/99295289d9a0ffccbe4bd54cfcb31504cef8b1e3))
* **ci:** keep observation receipts on the release path ([#993](https://github.com/r3dz4r/datapulse-my/issues/993)) ([01304c3](https://github.com/r3dz4r/datapulse-my/commit/01304c38ad69eef6c6dc6f50f4c8b629757fa645))

## [3.53.8](https://github.com/r3dz4r/datapulse-my/compare/v3.53.7...v3.53.8) (2026-10-09)


### Bug Fixes

* **ci:** verified append fast path, so an append PR can finish inside main's cadence ([#936](https://github.com/r3dz4r/datapulse-my/issues/936)) ([61e670c](https://github.com/r3dz4r/datapulse-my/commit/61e670c159066e942386306c06bcb08a9ad39967))

## [3.53.7](https://github.com/r3dz4r/datapulse-my/compare/v3.53.6...v3.53.7) (2026-10-09)


### Bug Fixes

* **attestations:** close superseded append siblings ([#908](https://github.com/r3dz4r/datapulse-my/issues/908)) ([469b993](https://github.com/r3dz4r/datapulse-my/commit/469b9938d76376ca8af86a958d9a84054f59d6c9))

## [3.53.6](https://github.com/r3dz4r/datapulse-my/compare/v3.53.5...v3.53.6) (2026-10-09)


### Bug Fixes

* classify append environment refusal and extend arm retry ([#882](https://github.com/r3dz4r/datapulse-my/issues/882)) ([0fb8d58](https://github.com/r3dz4r/datapulse-my/commit/0fb8d580710411c7a534251d4e5e91a4255ca044))

## [3.53.5](https://github.com/r3dz4r/datapulse-my/compare/v3.53.4...v3.53.5) (2026-10-09)


### Bug Fixes

* **ci:** wait for unstable auto-merge status ([#853](https://github.com/r3dz4r/datapulse-my/issues/853)) ([fd486a8](https://github.com/r3dz4r/datapulse-my/commit/fd486a83aea5f43e34988dcd231a6e36a4f4ab25))

## [3.53.4](https://github.com/r3dz4r/datapulse-my/compare/v3.53.3...v3.53.4) (2026-10-09)


### Bug Fixes

* **ci:** abandon the jammed concurrency group blocking every promotion ([#843](https://github.com/r3dz4r/datapulse-my/issues/843)) ([7ab951d](https://github.com/r3dz4r/datapulse-my/commit/7ab951d98c94ff5f74ec8392929c5137a2dffd19))

## [3.53.3](https://github.com/r3dz4r/datapulse-my/compare/v3.53.2...v3.53.3) (2026-10-09)


### Bug Fixes

* **ci:** schedule health automation promotion from main ([#840](https://github.com/r3dz4r/datapulse-my/issues/840)) ([90226a2](https://github.com/r3dz4r/datapulse-my/commit/90226a24bb9fd368ffa317f82450facd67902339))

## [3.53.2](https://github.com/r3dz4r/datapulse-my/compare/v3.53.1...v3.53.2) (2026-10-09)


### Bug Fixes

* **attestations:** auto-merge daily witness append ([#836](https://github.com/r3dz4r/datapulse-my/issues/836)) ([f6f7953](https://github.com/r3dz4r/datapulse-my/commit/f6f79539af37207b62f406adc40568b90997adba))

## [3.53.1](https://github.com/r3dz4r/datapulse-my/compare/v3.53.0...v3.53.1) (2026-10-08)


### Bug Fixes

* **dashboard:** stop embedding the attestation index in the homepage ([#830](https://github.com/r3dz4r/datapulse-my/issues/830)) ([c5fda84](https://github.com/r3dz4r/datapulse-my/commit/c5fda849630eecd277aca63ddcdf1f9880ad5652))

## [3.53.0](https://github.com/r3dz4r/datapulse-my/compare/v3.52.2...v3.53.0) (2026-10-08)


### Features

* **data:** onboard the MECo electoral-map tables (3 datasets) ([#827](https://github.com/r3dz4r/datapulse-my/issues/827)) ([d852a4b](https://github.com/r3dz4r/datapulse-my/commit/d852a4bac4595fdd0ed0bb4e0ed28aefb2601473))

## [3.52.2](https://github.com/r3dz4r/datapulse-my/compare/v3.52.1...v3.52.2) (2026-10-08)


### Bug Fixes

* **ci:** install health integrity dependencies ([#825](https://github.com/r3dz4r/datapulse-my/issues/825)) ([aabcb73](https://github.com/r3dz4r/datapulse-my/commit/aabcb7391460349ec964c41b73131dd09ecfb220))
* **data:** guard source observation claims against check dates ([#824](https://github.com/r3dz4r/datapulse-my/issues/824)) ([7a18162](https://github.com/r3dz4r/datapulse-my/commit/7a1816279cf8b60688589c3e9eefae0055f0c349))

## [3.52.1](https://github.com/r3dz4r/datapulse-my/compare/v3.52.0...v3.52.1) (2026-10-08)


### Bug Fixes

* **ci:** give artifact-only pull requests a fast required check ([#819](https://github.com/r3dz4r/datapulse-my/issues/819)) ([f81a83b](https://github.com/r3dz4r/datapulse-my/commit/f81a83b3fd77f079b41a979e5b0fbef12427140e))

## [3.52.0](https://github.com/r3dz4r/datapulse-my/compare/v3.51.9...v3.52.0) (2026-10-08)


### Features

* **data:** onboard the MECo election-results corpus (12 datasets) ([#818](https://github.com/r3dz4r/datapulse-my/issues/818)) ([c64e06f](https://github.com/r3dz4r/datapulse-my/commit/c64e06f76e80337a2b2f286bccb77782e2203d3d))

## [3.51.9](https://github.com/r3dz4r/datapulse-my/compare/v3.51.8...v3.51.9) (2026-10-08)


### Bug Fixes

* **ci:** run required check for merge queue groups ([#732](https://github.com/r3dz4r/datapulse-my/issues/732)) ([25524df](https://github.com/r3dz4r/datapulse-my/commit/25524df0ede2f1de455c990b2cde7e1f5bf7d012))
* **provenance:** regenerate the discovery surfaces for the newest mcp/ revision ([#729](https://github.com/r3dz4r/datapulse-my/issues/729)) ([f1e416c](https://github.com/r3dz4r/datapulse-my/commit/f1e416c81f454980177222e332b45ebccc97cd4f))

## [3.51.8](https://github.com/r3dz4r/datapulse-my/compare/v3.51.7...v3.51.8) (2026-10-08)


### Bug Fixes

* make the onboarding loop stop fighting back (three verified fixes) ([#530](https://github.com/r3dz4r/datapulse-my/issues/530)) ([9de8df7](https://github.com/r3dz4r/datapulse-my/commit/9de8df7820fc4d3ccef0834e28df184f3981efcb))

## [3.51.7](https://github.com/r3dz4r/datapulse-my/compare/v3.51.6...v3.51.7) (2026-10-08)


### Bug Fixes

* **attestations:** stop the shadow-checkout fixture writing through to the checkout ([#812](https://github.com/r3dz4r/datapulse-my/issues/812)) ([f2f3238](https://github.com/r3dz4r/datapulse-my/commit/f2f323805fb150a7090df9cb45282499040ab005))

## [3.51.6](https://github.com/r3dz4r/datapulse-my/compare/v3.51.5...v3.51.6) (2026-10-08)


### Bug Fixes

* **attestations:** resolve the append day from the candidate's own index ([#809](https://github.com/r3dz4r/datapulse-my/issues/809)) ([83b4967](https://github.com/r3dz4r/datapulse-my/commit/83b4967b991e4a5bca44683ae9850c53eb513598))

## [3.51.5](https://github.com/r3dz4r/datapulse-my/compare/v3.51.4...v3.51.5) (2026-10-08)


### Bug Fixes

* **attestations:** verify an append against the base, not against byte identity ([#805](https://github.com/r3dz4r/datapulse-my/issues/805)) ([9afd60f](https://github.com/r3dz4r/datapulse-my/commit/9afd60fd91c805c0cc0414f64b542ba73e107b9a))

## [3.51.4](https://github.com/r3dz4r/datapulse-my/compare/v3.51.3...v3.51.4) (2026-10-07)


### Bug Fixes

* **attestations:** resolve the day directory after alignment ([#802](https://github.com/r3dz4r/datapulse-my/issues/802)) ([d4101c8](https://github.com/r3dz4r/datapulse-my/commit/d4101c8b18eaf11e8831c8d24f8a125cd9a20271))

## [3.51.3](https://github.com/r3dz4r/datapulse-my/compare/v3.51.2...v3.51.3) (2026-10-07)


### Bug Fixes

* **attestations:** resolve projection directory after base alignment ([#799](https://github.com/r3dz4r/datapulse-my/issues/799)) ([afd2fa7](https://github.com/r3dz4r/datapulse-my/commit/afd2fa7f5eec6f0bdbbe5cc59870e7352a51ca71))

## [3.51.2](https://github.com/r3dz4r/datapulse-my/compare/v3.51.1...v3.51.2) (2026-10-07)


### Bug Fixes

* **attestations:** accept the v2 chain index in the served-release verifier ([#795](https://github.com/r3dz4r/datapulse-my/issues/795)) ([15ee193](https://github.com/r3dz4r/datapulse-my/commit/15ee193099bf5e125a319d7988bcfe4b2b5b296b))

## [3.51.1](https://github.com/r3dz4r/datapulse-my/compare/v3.51.0...v3.51.1) (2026-10-07)


### Bug Fixes

* **attestations:** stage the legacy mirror after the refresh that rewrites it ([#792](https://github.com/r3dz4r/datapulse-my/issues/792)) ([71f4a15](https://github.com/r3dz4r/datapulse-my/commit/71f4a15cce9ac338dc67655878955409e22b0a69))

## [3.51.0](https://github.com/r3dz4r/datapulse-my/compare/v3.50.2...v3.51.0) (2026-10-07)


### Features

* **health:** derive the trust summary from the manifest so dataset additions pass the release build ([#789](https://github.com/r3dz4r/datapulse-my/issues/789)) ([d00395f](https://github.com/r3dz4r/datapulse-my/commit/d00395f82b3d1c09cbcef48ee071069c9a37dcd2))

## [3.50.2](https://github.com/r3dz4r/datapulse-my/compare/v3.50.1...v3.50.2) (2026-10-07)


### Bug Fixes

* **attestations:** rebuild the projection from the accepted base after aligning to it ([#783](https://github.com/r3dz4r/datapulse-my/issues/783)) ([d5b5f37](https://github.com/r3dz4r/datapulse-my/commit/d5b5f37fd697c588751a25b48393d890c664fdf1))

## [3.50.1](https://github.com/r3dz4r/datapulse-my/compare/v3.50.0...v3.50.1) (2026-10-07)


### Bug Fixes

* **provenance:** agent.json records the newest mcp/ revision again ([da94462](https://github.com/r3dz4r/datapulse-my/commit/da94462cddca205ea427db91e9c61bd03811adde))

## [3.50.0](https://github.com/r3dz4r/datapulse-my/compare/v3.49.1...v3.50.0) (2026-10-07)


### Features

* **attestation:** witness every append on demand and require one ([#766](https://github.com/r3dz4r/datapulse-my/issues/766)) ([e917e18](https://github.com/r3dz4r/datapulse-my/commit/e917e183de06431cbe88e44902f639b8b2e0e14e))

## [3.49.1](https://github.com/r3dz4r/datapulse-my/compare/v3.49.0...v3.49.1) (2026-10-07)


### Bug Fixes

* **attestations:** accept an append source that is behind main ([9bfa8cf](https://github.com/r3dz4r/datapulse-my/commit/9bfa8cf854363b498a12a462e01741496aff7890))
* **ci:** stop the deploy checkout persisting the read-only token ([9f62832](https://github.com/r3dz4r/datapulse-my/commit/9f6283290eeae3c0623d20876b7b90083d8bfe00))

## [3.49.0](https://github.com/r3dz4r/datapulse-my/compare/v3.48.7...v3.49.0) (2026-10-07)


### Features

* **attestation:** same-day append, licence gate, and full licence alignment ([#548](https://github.com/r3dz4r/datapulse-my/issues/548)) ([d72cf35](https://github.com/r3dz4r/datapulse-my/commit/d72cf35959524851e457f62e9f259ba3ece38353))


### Bug Fixes

* **attestation:** allow advancing latest scores projection ([fc84f35](https://github.com/r3dz4r/datapulse-my/commit/fc84f355bcf0bf22e795cfa9fca21f1e70e6aa9b))
* **attestation:** clear both blockers on the required check ([dc9e149](https://github.com/r3dz4r/datapulse-my/commit/dc9e1496da957e81f381182eea29725bde11301d))
* **provenance:** regenerate the discovery surfaces for the newest mcp/ revision ([9743229](https://github.com/r3dz4r/datapulse-my/commit/97432294aef3658a5d21482e09a19da5c6a28380))

## [3.48.7](https://github.com/r3dz4r/datapulse-my/compare/v3.48.6...v3.48.7) (2026-10-06)


### Bug Fixes

* **verify:** make the non-local release-invariant path resolvable and stop it aborting on republish churn ([#684](https://github.com/r3dz4r/datapulse-my/issues/684)) ([9f48e31](https://github.com/r3dz4r/datapulse-my/commit/9f48e31759b598a50edb899488173b35ddd84d5d))

## [3.48.6](https://github.com/r3dz4r/datapulse-my/compare/v3.48.5...v3.48.6) (2026-10-06)


### Bug Fixes

* **attestation:** accept content-addressed correction refs in both validators ([1db6f8c](https://github.com/r3dz4r/datapulse-my/commit/1db6f8c28557f1d81b101f08a81fa15c671db79b))
* **attestation:** accept content-addressed correction refs in both validators ([31d785e](https://github.com/r3dz4r/datapulse-my/commit/31d785e4391311f6434861525eae8296fa707e4a))
* **ci:** check the README against its template instead of only regenerating it ([#662](https://github.com/r3dz4r/datapulse-my/issues/662)) ([87fc01e](https://github.com/r3dz4r/datapulse-my/commit/87fc01e8088a66653f354bb63b8d76cca1bee96e))
* **release:** accept content-addressed chain-head refs in the release contract ([#668](https://github.com/r3dz4r/datapulse-my/issues/668)) ([f5040e8](https://github.com/r3dz4r/datapulse-my/commit/f5040e85c2aeb8402a1034d7aa514b073c3e727e))

## [3.48.5](https://github.com/r3dz4r/datapulse-my/compare/v3.48.4...v3.48.5) (2026-10-06)


### Bug Fixes

* **docs:** use the documented type key in every MCP client block ([3c98837](https://github.com/r3dz4r/datapulse-my/commit/3c988375c856ac2701ed37c92c42ea42fecd2d74))
* **docs:** use the documented type key in every MCP client block and generate the learn quickstart region ([7cb2cbc](https://github.com/r3dz4r/datapulse-my/commit/7cb2cbccf46825fed4e83feb1bad7d630d0af195))

## [3.48.4](https://github.com/r3dz4r/datapulse-my/compare/v3.48.3...v3.48.4) (2026-10-06)


### Bug Fixes

* **deploy:** fetch corrected-plane revisions so the fast path can preserve them ([#630](https://github.com/r3dz4r/datapulse-my/issues/630)) ([d50d5cb](https://github.com/r3dz4r/datapulse-my/commit/d50d5cb6350649738e572cbea0917ec876ffdeb0))

## [3.48.3](https://github.com/r3dz4r/datapulse-my/compare/v3.48.2...v3.48.3) (2026-10-06)


### Bug Fixes

* **attestations:** make a same-day correction reach the signed evidence ([#616](https://github.com/r3dz4r/datapulse-my/issues/616)) ([30837b3](https://github.com/r3dz4r/datapulse-my/commit/30837b3663abef96a213b63a5eb44fcf14aa65c7))

## [3.48.2](https://github.com/r3dz4r/datapulse-my/compare/v3.48.1...v3.48.2) (2026-10-05)


### Bug Fixes

* **telemetry:** let a coalesced stage attempt be superseded by the work record ([#598](https://github.com/r3dz4r/datapulse-my/issues/598)) ([8c0b569](https://github.com/r3dz4r/datapulse-my/commit/8c0b5696ba9106e108f6bde885c060db2ed034e5))

## [3.48.1](https://github.com/r3dz4r/datapulse-my/compare/v3.48.0...v3.48.1) (2026-10-05)


### Bug Fixes

* **dosm:** restore feature counting and MCP catalogue count ([94aaa56](https://github.com/r3dz4r/datapulse-my/commit/94aaa56f0ffbb8281882c466acd739044bd9c31e))
* **dosm:** restore the four source paths the revert removed ([c1858f7](https://github.com/r3dz4r/datapulse-my/commit/c1858f73dc417f8c891e1e898b35ea7b6b4d2f39))
* **dosm:** restore the shipped GeoJSON envelope behaviour ([01b6ad6](https://github.com/r3dz4r/datapulse-my/commit/01b6ad67a13137c9d4a9dace4806b7854ea01ee9))
* infer fields from GeoJSON features ([30a73e9](https://github.com/r3dz4r/datapulse-my/commit/30a73e966c2307a452dc7b6792ba0b6a5d2970c5))
* **repo-consistency:** refresh MCP source stamps and drop the stale 418-dataset claims ([#585](https://github.com/r3dz4r/datapulse-my/issues/585)) ([98f00a3](https://github.com/r3dz4r/datapulse-my/commit/98f00a35f0d3e9b570830b14595ff30769745e4f))

## [3.48.0](https://github.com/r3dz4r/datapulse-my/compare/v3.47.4...v3.48.0) (2026-10-03)


### Features

* **attestations:** derive probe counts from a committed probe-count artifact ([#501](https://github.com/r3dz4r/datapulse-my/issues/501)) ([1d7550c](https://github.com/r3dz4r/datapulse-my/commit/1d7550cc4baa95c5858ef33a435084120f6d2be7))

## [3.47.4](https://github.com/r3dz4r/datapulse-my/compare/v3.47.3...v3.47.4) (2026-10-03)


### Bug Fixes

* **attestations:** publish null probe counts when the history source is absent ([#496](https://github.com/r3dz4r/datapulse-my/issues/496)) ([5389e0e](https://github.com/r3dz4r/datapulse-my/commit/5389e0e4e0a58e88c0f26b01b79fd34760bf06e1))

## [3.47.3](https://github.com/r3dz4r/datapulse-my/compare/v3.47.2...v3.47.3) (2026-10-03)


### Bug Fixes

* **attestations:** refresh the manifest's refs on the reuse path ([#492](https://github.com/r3dz4r/datapulse-my/issues/492)) ([de66dbb](https://github.com/r3dz4r/datapulse-my/commit/de66dbbaed297c24d2d01a5dcbc5dc7153344fd1))

## [3.47.2](https://github.com/r3dz4r/datapulse-my/compare/v3.47.1...v3.47.2) (2026-10-03)


### Bug Fixes

* **probe:** derive ePerolehan freshness from HTTP listing ([e353027](https://github.com/r3dz4r/datapulse-my/commit/e353027f76e1d22f41ffe6d0b8117b1617981028))
* **probe:** derive ePerolehan freshness from the served HTML over plain HTTP ([ea324a4](https://github.com/r3dz4r/datapulse-my/commit/ea324a490f204ff291a317f420ff868c45a87338))

## [3.47.1](https://github.com/r3dz4r/datapulse-my/compare/v3.47.0...v3.47.1) (2026-10-03)


### Bug Fixes

* **ci:** stop the release-invariant gate failing for environmental reasons ([62fb21e](https://github.com/r3dz4r/datapulse-my/commit/62fb21e8fcee1cb04e2174fc01e91c3cbfd2c375))
* **health:** keep the refresh's status change without restamping provenance ([8f5ab28](https://github.com/r3dz4r/datapulse-my/commit/8f5ab28ca8dc75d3ebc7b7df66af9d2aa8ad05d3))
* **health:** record a predicted dataset URL only when the upstream serves it ([43f4041](https://github.com/r3dz4r/datapulse-my/commit/43f40419766156fc5e044f9f4da710246bff6c32))
* **health:** record a predicted dataset URL only when the upstream serves it ([ee90dc5](https://github.com/r3dz4r/datapulse-my/commit/ee90dc563b653231b5f312fb4e196f456409bdbb))
* **health:** refresh pricecatcher out of a discontinued status it never earned ([76559fb](https://github.com/r3dz4r/datapulse-my/commit/76559fbf783fc6ed1c1d8c1c9aba907336734275))

## [3.47.0](https://github.com/r3dz4r/datapulse-my/compare/v3.46.0...v3.47.0) (2026-10-03)


### Features

* **data:** onboard five DOSM boundary GeoJSON datasets ([515d0c9](https://github.com/r3dz4r/datapulse-my/commit/515d0c90eb5782673ffa144d6b3bbfca64ae3a08))
* **data:** register DOSM boundary GeoJSON references ([e0b439c](https://github.com/r3dz4r/datapulse-my/commit/e0b439c083b53547d2133e246a04c3d77edb7b81))


### Bug Fixes

* **dashboard:** keep expanded register within HTML budget ([db1415d](https://github.com/r3dz4r/datapulse-my/commit/db1415dc0e4f6daae0b18fafea7e118fc1e31927))


### Reverts

* **data:** withdraw the DOSM boundary onboarding pending the attestation window ([9a47fd3](https://github.com/r3dz4r/datapulse-my/commit/9a47fd3b91b0a5986a890fce487292eaf7781581))

## [3.46.0](https://github.com/r3dz4r/datapulse-my/compare/v3.45.1...v3.46.0) (2026-10-02)


### Features

* **pipeline:** classify per-dataset pages as health-cycle output ([#453](https://github.com/r3dz4r/datapulse-my/issues/453)) ([d01f593](https://github.com/r3dz4r/datapulse-my/commit/d01f593f1cdaa935bb743fa540153ceba342d4c3))

## [3.45.1](https://github.com/r3dz4r/datapulse-my/compare/v3.45.0...v3.45.1) (2026-10-02)


### Bug Fixes

* **datasets:** point page canonicals at the served URL and stop the per-cycle timestamp ([#446](https://github.com/r3dz4r/datapulse-my/issues/446)) ([eca4b87](https://github.com/r3dz4r/datapulse-my/commit/eca4b8709cb3ff455ca97dbfcddc235073b74a45))

## [3.45.0](https://github.com/r3dz4r/datapulse-my/compare/v3.44.2...v3.45.0) (2026-10-02)


### Features

* **datasets:** add per-dataset indexable pages derived from manifest and health snapshot ([#435](https://github.com/r3dz4r/datapulse-my/issues/435)) ([f236637](https://github.com/r3dz4r/datapulse-my/commit/f23663745372061486b6756bb85d092b374c4314))

## [3.44.2](https://github.com/r3dz4r/datapulse-my/compare/v3.44.1...v3.44.2) (2026-10-02)


### Bug Fixes

* **preview:** scope Cloudflare token to same-repo PRs ([50c58ef](https://github.com/r3dz4r/datapulse-my/commit/50c58effb5cc0594f8bf570a1fa6db56f6969adc))
* **preview:** scope the Cloudflare token to same-repo PRs ([bad10d5](https://github.com/r3dz4r/datapulse-my/commit/bad10d5c71ecf90166696c5520780337c469aea5))

## [3.44.1](https://github.com/r3dz4r/datapulse-my/compare/v3.44.0...v3.44.1) (2026-10-01)


### Bug Fixes

* **verify:** make the KV-surface exclusion argument-only ([cc0d477](https://github.com/r3dz4r/datapulse-my/commit/cc0d47712b702f9004471c8100e1ab7e63d6bbe0))

## [3.44.0](https://github.com/r3dz4r/datapulse-my/compare/v3.43.5...v3.44.0) (2026-10-01)


### Features

* add opt-in signed health integration and local Pages rehearsal ([4765192](https://github.com/r3dz4r/datapulse-my/commit/476519284a591fdec23c71144d268b32e399b7af))
* stage exact signed health publication and verified reader ([c3d47ef](https://github.com/r3dz4r/datapulse-my/commit/c3d47ef33569bbe6aae919f2098d913e6518b0c6))
* staged signed health response and verified reader ([23af3d4](https://github.com/r3dz4r/datapulse-my/commit/23af3d4d229dbb921f09b3943cf3829d1674eb95))


### Bug Fixes

* close deferred signed health integration review findings ([2030dc5](https://github.com/r3dz4r/datapulse-my/commit/2030dc5833519f0d1c8c80db14727a99193afee4))

## [3.43.5](https://github.com/r3dz4r/datapulse-my/compare/v3.43.4...v3.43.5) (2026-10-01)


### Bug Fixes

* **mcp:** derive published source revision ([3fad944](https://github.com/r3dz4r/datapulse-my/commit/3fad944a7664be7f5a844a693a47aa2b4918895b))
* **mcp:** scope deployment revision to served code ([04696b2](https://github.com/r3dz4r/datapulse-my/commit/04696b2d180634b69bd2e7a68b4ea67e2606d6a1))

## [3.43.4](https://github.com/r3dz4r/datapulse-my/compare/v3.43.3...v3.43.4) (2026-09-30)


### Bug Fixes

* **mcp:** align recorded source stamp ([1a81df5](https://github.com/r3dz4r/datapulse-my/commit/1a81df54975485373534fde024770507cde16dd5))
* **provenance:** derive MCP revision from history ([7951d02](https://github.com/r3dz4r/datapulse-my/commit/7951d02e1161fdb16cc50ed336f454213de76fa7))
* **provenance:** derive the expected MCP revision from history, not a remembered stamp ([4f5b02e](https://github.com/r3dz4r/datapulse-my/commit/4f5b02e7ba2be66ec657f3571785cdab18e706e0))
* **provenance:** fall back to checked-out MCP history ([b08edf9](https://github.com/r3dz4r/datapulse-my/commit/b08edf9c62475da421680b23e235d1b110f549e0))
* **provenance:** recover dangling default refs ([5ef7cb0](https://github.com/r3dz4r/datapulse-my/commit/5ef7cb0226ca6be209ced07393bdd19da4b057ef))
* **provenance:** resolve default branch without origin HEAD ([87dac36](https://github.com/r3dz4r/datapulse-my/commit/87dac36676ab3f6806deddf0a492c275cc3c4d54))
* **test:** assert the verifier's derived revision, not the recorded stamp ([2620ed8](https://github.com/r3dz4r/datapulse-my/commit/2620ed84e541edf36637f681ef5d36b2c3153ff9))

## [3.43.3](https://github.com/r3dz4r/datapulse-my/compare/v3.43.2...v3.43.3) (2026-09-30)


### Bug Fixes

* **discovery:** regenerate agent.json for the corrected source stamp ([10f91b6](https://github.com/r3dz4r/datapulse-my/commit/10f91b694a2858d17cf5c621918999a36f8d8ee1))
* **mcp:** align deployed source stamp ([400a6b1](https://github.com/r3dz4r/datapulse-my/commit/400a6b121d03a40fb1d83c0353ae328b3927ea39))
* **mcp:** align recorded deployed provenance ([2022a7e](https://github.com/r3dz4r/datapulse-my/commit/2022a7eabb5bfc6c615273e8156109e1246e84b8))
* **mcp:** align recorded provenance with the served build, and audit it ([ad00787](https://github.com/r3dz4r/datapulse-my/commit/ad007878fb1e2171fb961ea8f1fc87c98554015d))

## [3.43.2](https://github.com/r3dz4r/datapulse-my/compare/v3.43.1...v3.43.2) (2026-09-30)


### Bug Fixes

* **deploy:** publish health artifacts to the isolated preview KV ([e808d36](https://github.com/r3dz4r/datapulse-my/commit/e808d361042ecdf12f55f5fe48284af65a650cbb))
* **deploy:** publish health artifacts to the isolated preview KV ([c77ea74](https://github.com/r3dz4r/datapulse-my/commit/c77ea74709f19bb5a9484f56b28451a2f9588bd3))

## [3.43.1](https://github.com/r3dz4r/datapulse-my/compare/v3.43.0...v3.43.1) (2026-09-29)


### Bug Fixes

* **pages:** exclude oversized staged assets ([eabfb1f](https://github.com/r3dz4r/datapulse-my/commit/eabfb1fe5d0e00eb1637753a9d865e87bcb97b37))
* **pages:** exclude oversized staged assets before upload ([48ca0a1](https://github.com/r3dz4r/datapulse-my/commit/48ca0a17a27e1de6464fcb7538a45dbc5d695877))

## [3.43.0](https://github.com/r3dz4r/datapulse-my/compare/v3.42.1...v3.43.0) (2026-09-28)


### Features

* **staging:** isolate the preview environment from production data ([#243](https://github.com/r3dz4r/datapulse-my/issues/243)) ([4e06a36](https://github.com/r3dz4r/datapulse-my/commit/4e06a36c9f8d25e4b27ae1dc9ae8f1687513eee9))


### Bug Fixes

* **health:** cache the health snapshot for 5 minutes at the layer that owns it ([#238](https://github.com/r3dz4r/datapulse-my/issues/238)) ([427cc9e](https://github.com/r3dz4r/datapulse-my/commit/427cc9e8a58fd13d5c3fda560bb1b925c64361da))

## [3.42.1](https://github.com/r3dz4r/datapulse-my/compare/v3.42.0...v3.42.1) (2026-09-28)


### Performance Improvements

* **health:** minify the served health snapshot and cache it for 5 minutes ([#236](https://github.com/r3dz4r/datapulse-my/issues/236)) ([218eda4](https://github.com/r3dz4r/datapulse-my/commit/218eda4384aa2e5744963d69212ea530487fdfc5))

## [3.42.0](https://github.com/r3dz4r/datapulse-my/compare/v3.41.1...v3.42.0) (2026-09-28)


### Features

* **web:** retire the duplicate /catalogue page and redirect it ([be56f66](https://github.com/r3dz4r/datapulse-my/commit/be56f665f8980e043165484bbc8468e34f04a0b2))

## [3.41.1](https://github.com/r3dz4r/datapulse-my/compare/v3.41.0...v3.41.1) (2026-09-27)


### Bug Fixes

* **mcp:** bound upstream latency so a slow upstream cannot own the response ([#232](https://github.com/r3dz4r/datapulse-my/issues/232)) ([94daf2a](https://github.com/r3dz4r/datapulse-my/commit/94daf2a806cd420d4b84473a57235f984441d314))

## [3.41.0](https://github.com/r3dz4r/datapulse-my/compare/v3.40.0...v3.41.0) (2026-09-27)


### Features

* **probe:** derive expected_record_count from recorded evidence ([#229](https://github.com/r3dz4r/datapulse-my/issues/229)) ([1985f3a](https://github.com/r3dz4r/datapulse-my/commit/1985f3ae9bd6b4712c940e1ceef1d31bacd9cd4f))

## [3.40.0](https://github.com/r3dz4r/datapulse-my/compare/v3.39.3...v3.40.0) (2026-09-26)


### Features

* **probe:** record the shape facts the probe already receives ([#226](https://github.com/r3dz4r/datapulse-my/issues/226)) ([7dc34f3](https://github.com/r3dz4r/datapulse-my/commit/7dc34f3fe9aecd52edec1c661f95599acb8d0966))

## [3.39.3](https://github.com/r3dz4r/datapulse-my/compare/v3.39.2...v3.39.3) (2026-09-26)


### Bug Fixes

* **mcp:** classify an unknown-tool call as a caller error, not an internal fault ([31043af](https://github.com/r3dz4r/datapulse-my/commit/31043aff55da0be22cf34be46d780b9ee7013d4f))

## [3.39.2](https://github.com/r3dz4r/datapulse-my/compare/v3.39.1...v3.39.2) (2026-09-26)


### Bug Fixes

* **mcp:** classify handler errors by their real type, not FastMCP's wrapper ([0188eaa](https://github.com/r3dz4r/datapulse-my/commit/0188eaa591b266442a864a6dacc4c0b2a8384bbc))

## [3.39.1](https://github.com/r3dz4r/datapulse-my/compare/v3.39.0...v3.39.1) (2026-09-26)


### Bug Fixes

* **health:** grade a measured browser row instead of short-circuiting it ([2db1112](https://github.com/r3dz4r/datapulse-my/commit/2db11122e332f578ec0b5331945e19e91dc71d3e))
* **health:** grade a measured browser row instead of short-circuiting it ([69d156e](https://github.com/r3dz4r/datapulse-my/commit/69d156e01b4bc66fa7084eebbffcc16581edd0b5))

## [3.39.0](https://github.com/r3dz4r/datapulse-my/compare/v3.38.4...v3.39.0) (2026-09-26)


### Features

* **surfaces:** declare the catalogue and give it an llms.txt rendering ([a944c31](https://github.com/r3dz4r/datapulse-my/commit/a944c31345a1ffbcc0826276cb02aebeae283fd8))
* **surfaces:** declare the catalogue and give it an llms.txt rendering ([dcc0b7c](https://github.com/r3dz4r/datapulse-my/commit/dcc0b7c8709c67fb0a54d17d0a2a840b64230ab7))

## [3.38.4](https://github.com/r3dz4r/datapulse-my/compare/v3.38.3...v3.38.4) (2026-09-26)


### Bug Fixes

* **policy:** band survey datasets on content age, and make the published rule match the served one ([#212](https://github.com/r3dz4r/datapulse-my/issues/212)) ([04479dd](https://github.com/r3dz4r/datapulse-my/commit/04479dd99a492b079afbb4f4ac285c767cefc147))

## [3.38.3](https://github.com/r3dz4r/datapulse-my/compare/v3.38.2...v3.38.3) (2026-09-26)


### Bug Fixes

* **tests:** stop the generator harness reading the repository's git directory ([c682b6b](https://github.com/r3dz4r/datapulse-my/commit/c682b6b57875bfc4f05f4c6bba06cbc19ae9aa5e))
* **tests:** stop the generator harness reading the repository's git directory ([c1e8753](https://github.com/r3dz4r/datapulse-my/commit/c1e8753a7592883c7d9db9933125773a4c38ced3))

## [3.38.2](https://github.com/r3dz4r/datapulse-my/compare/v3.38.1...v3.38.2) (2026-09-26)


### Bug Fixes

* **verify:** check every declared alias, not three hardcoded ones ([97acf45](https://github.com/r3dz4r/datapulse-my/commit/97acf45288a0c0fb26540ab967592408913419f1))
* **verify:** check every declared alias, not three hardcoded ones ([c37c6a9](https://github.com/r3dz4r/datapulse-my/commit/c37c6a9ae50610c206f6ae5530fa70a29a93bb22))


### Reverts

* **config:** drop the /catalogue declaration ([eff2d14](https://github.com/r3dz4r/datapulse-my/commit/eff2d149a2dd2107220a41d65a117dc616fe6e46))

## [3.38.1](https://github.com/r3dz4r/datapulse-my/compare/v3.38.0...v3.38.1) (2026-09-26)


### Bug Fixes

* **cadence:** one cadence per publisher page, and the publisher's declared vocabulary ([#208](https://github.com/r3dz4r/datapulse-my/issues/208)) ([e1d2016](https://github.com/r3dz4r/datapulse-my/commit/e1d20168150a640a1f3ffc926cc6ca9566577b43))

## [3.38.0](https://github.com/r3dz4r/datapulse-my/compare/v3.37.2...v3.38.0) (2026-09-26)


### Features

* **verify:** report the observation's age as a stated fact ([#205](https://github.com/r3dz4r/datapulse-my/issues/205)) ([86dda19](https://github.com/r3dz4r/datapulse-my/commit/86dda19cd5032c314b9a7917cbe7b34e4b9bd4aa))

## [3.37.2](https://github.com/r3dz4r/datapulse-my/compare/v3.37.1...v3.37.2) (2026-09-25)


### Bug Fixes

* **deploy:** stop the alias probe following the redirect it asserts on ([36c5835](https://github.com/r3dz4r/datapulse-my/commit/36c58354f53cd6a1ef74d3a1dc7254e51e388fa3))
* preserve redirect semantics for served aliases ([b244de3](https://github.com/r3dz4r/datapulse-my/commit/b244de383f2cdb27a4116b611dae7ee60e11591d))

## [3.37.1](https://github.com/r3dz4r/datapulse-my/compare/v3.37.0...v3.37.1) (2026-09-25)


### Bug Fixes

* coalesce and retry Pages deploys ([929df9d](https://github.com/r3dz4r/datapulse-my/commit/929df9d6f84f7382f9f70a674a7422c4691ea938))
* distinguish served-surface transport failures ([0b1d105](https://github.com/r3dz4r/datapulse-my/commit/0b1d105dc3b1a00aeaad04360fcea8060a46900c))
* make Pages redirect gate extensible ([ffd5b4f](https://github.com/r3dz4r/datapulse-my/commit/ffd5b4f58ccd42a3ca3159b223da0b0f91c972bb))
* **npra:** make payload rendering idempotent ([28d77b0](https://github.com/r3dz4r/datapulse-my/commit/28d77b0a9b7296629e9aca1ab413d991b89611b1))
* remove superseded Pages deploy coalescing gate ([5126eee](https://github.com/r3dz4r/datapulse-my/commit/5126eee4cdb9fc2d3310c330d21a6a24082e3000))
* scope NPRA runtime marker to canonical output ([8c2ae5a](https://github.com/r3dz4r/datapulse-my/commit/8c2ae5aa96a7b8b4375d2f773970f26ee1fc3062))

## [3.37.0](https://github.com/r3dz4r/datapulse-my/compare/v3.36.2...v3.37.0) (2026-09-25)


### Features

* publish ARD discovery surfaces ([4fd950b](https://github.com/r3dz4r/datapulse-my/commit/4fd950be3125f4cb15ec7cde0ab743f765b537c7))
* publish ARD-conformant AI catalog ([6e2fa78](https://github.com/r3dz4r/datapulse-my/commit/6e2fa7891c3680ae03d41641643db2a9a6c87422))


### Bug Fixes

* make AI catalog card verification commit-stamp aware ([8019e59](https://github.com/r3dz4r/datapulse-my/commit/8019e5912a77bbbf32be4826d03cb58eb6c39a3f))

## [3.36.2](https://github.com/r3dz4r/datapulse-my/compare/v3.36.1...v3.36.2) (2026-09-24)


### Bug Fixes

* bound compact health history generation ([d373912](https://github.com/r3dz4r/datapulse-my/commit/d3739128c58d031349b4e8141c7bed5de8046727))

## [3.36.1](https://github.com/r3dz4r/datapulse-my/compare/v3.36.0...v3.36.1) (2026-09-23)


### Bug Fixes

* **openwiki:** drop the whole sentence carrying a commercial claim ([c93a7c6](https://github.com/r3dz4r/datapulse-my/commit/c93a7c63f2a8507910b0d4f0f90a42669398a6cf))
* **openwiki:** reject and neutralise commercial claims in generated pages ([0a71375](https://github.com/r3dz4r/datapulse-my/commit/0a71375c6df495f77484880498ea46f5ef73d3be))

## [3.36.0](https://github.com/r3dz4r/datapulse-my/compare/v3.35.1...v3.36.0) (2026-09-23)


### Features

* **observation:** profile pharmaceutical_products so its changes become diffable ([#179](https://github.com/r3dz4r/datapulse-my/issues/179)) ([fd93e2c](https://github.com/r3dz4r/datapulse-my/commit/fd93e2c2b3557276414b25acdd440c1c11bce871))

## [3.35.1](https://github.com/r3dz4r/datapulse-my/compare/v3.35.0...v3.35.1) (2026-09-22)


### Bug Fixes

* **observation:** normalize fuelprice from the JSON array it actually is ([#177](https://github.com/r3dz4r/datapulse-my/issues/177)) ([b389936](https://github.com/r3dz4r/datapulse-my/commit/b389936af23ac68a9be8b6fb88d5a9c02798e4a1))

## [3.35.0](https://github.com/r3dz4r/datapulse-my/compare/v3.34.2...v3.35.0) (2026-09-21)


### Features

* **mcp:** report the denominator behind trust_distribution ([#173](https://github.com/r3dz4r/datapulse-my/issues/173)) ([015fe17](https://github.com/r3dz4r/datapulse-my/commit/015fe17e61e88f6a555016bffa78cd2f706963a9))

## [3.34.2](https://github.com/r3dz4r/datapulse-my/compare/v3.34.1...v3.34.2) (2026-09-21)


### Bug Fixes

* **discovery:** align agent.json provenance with the declared source commit ([#170](https://github.com/r3dz4r/datapulse-my/issues/170)) ([27042c8](https://github.com/r3dz4r/datapulse-my/commit/27042c839cbb48a61ae07e5e070e81bc123b5777))

## [3.34.1](https://github.com/r3dz4r/datapulse-my/compare/v3.34.0...v3.34.1) (2026-09-21)


### Bug Fixes

* **invariants:** scope README-to-health parity to the release path ([#168](https://github.com/r3dz4r/datapulse-my/issues/168)) ([f33c440](https://github.com/r3dz4r/datapulse-my/commit/f33c4401b7ada644b3641c31671c157173ed73c1))

## [3.34.0](https://github.com/r3dz4r/datapulse-my/compare/v3.33.2...v3.34.0) (2026-09-21)


### Features

* **docs:** publish the data collection statement and signal AI-crawler permissions ([#166](https://github.com/r3dz4r/datapulse-my/issues/166)) ([ff0d4db](https://github.com/r3dz4r/datapulse-my/commit/ff0d4db3010cbbbb4339b55caabf010736cb5be2))

## [3.33.2](https://github.com/r3dz4r/datapulse-my/compare/v3.33.1...v3.33.2) (2026-09-21)


### Bug Fixes

* **mcp:** stop republishing unrecognised dataset ids in usage_summary ([#164](https://github.com/r3dz4r/datapulse-my/issues/164)) ([126b357](https://github.com/r3dz4r/datapulse-my/commit/126b35756508b0f88d43c1d3a9635c13ec03862e))

## [3.33.1](https://github.com/r3dz4r/datapulse-my/compare/v3.33.0...v3.33.1) (2026-09-21)


### Bug Fixes

* **mcp:** require served identity before readiness ([1fd2057](https://github.com/r3dz4r/datapulse-my/commit/1fd205798ef56fa2f4b9f966b060e1caf1740ca7))

## [3.33.0](https://github.com/r3dz4r/datapulse-my/compare/v3.32.0...v3.33.0) (2026-09-21)


### Features

* **mcp:** clarify tool selection guidance ([50bf779](https://github.com/r3dz4r/datapulse-my/commit/50bf779373afa21e8c02968495abe48aef4125a2))

## [3.32.0](https://github.com/r3dz4r/datapulse-my/compare/v3.31.1...v3.32.0) (2026-09-21)


### Features

* **keys:** give every registry key a purpose and make it load-bearing ([#160](https://github.com/r3dz4r/datapulse-my/issues/160)) ([cbd9ec2](https://github.com/r3dz4r/datapulse-my/commit/cbd9ec20369a99776f28f7345360273f15f7af02))

## [3.31.1](https://github.com/r3dz4r/datapulse-my/compare/v3.31.0...v3.31.1) (2026-09-21)


### Bug Fixes

* **mcp:** accept JSON-only health probes ([8b592ec](https://github.com/r3dz4r/datapulse-my/commit/8b592ec2911c4467e56251cdf9a0e073629ff9e5))

## [3.31.0](https://github.com/r3dz4r/datapulse-my/compare/v3.30.1...v3.31.0) (2026-09-21)


### Features

* **vectors:** publish the vector-signing key and the re-sign tool ([#155](https://github.com/r3dz4r/datapulse-my/issues/155)) ([05d5e86](https://github.com/r3dz4r/datapulse-my/commit/05d5e86e9c696715e76e0337cb665c268c396a5c))

## [3.30.1](https://github.com/r3dz4r/datapulse-my/compare/v3.30.0...v3.30.1) (2026-09-20)


### Bug Fixes

* **health:** publish parity digests ([02d256d](https://github.com/r3dz4r/datapulse-my/commit/02d256dd35c27f7456c6e0d2627f2f79d575cc72))
* **health:** verify served health by published digest instead of a 12 MB fetch ([a05f8b0](https://github.com/r3dz4r/datapulse-my/commit/a05f8b0df631721e7a94225dfe248d4e83713509))

## [3.30.0](https://github.com/r3dz4r/datapulse-my/compare/v3.29.4...v3.30.0) (2026-09-20)


### Features

* **config:** add the series identity registry and its verifier ([#148](https://github.com/r3dz4r/datapulse-my/issues/148)) ([63e485d](https://github.com/r3dz4r/datapulse-my/commit/63e485dd754a7eab3df24b5011126ed2950cb68a))

## [3.29.4](https://github.com/r3dz4r/datapulse-my/compare/v3.29.3...v3.29.4) (2026-09-20)


### Bug Fixes

* **readme:** derive the health block from the committed artifact; correct four claims ([#145](https://github.com/r3dz4r/datapulse-my/issues/145)) ([8e057da](https://github.com/r3dz4r/datapulse-my/commit/8e057da02f75018297dd65f1a62c8344823454c2))

## [3.29.3](https://github.com/r3dz4r/datapulse-my/compare/v3.29.2...v3.29.3) (2026-09-20)


### Bug Fixes

* **mcp:** make delegated mode complete without the operator's home or user bus ([afd9025](https://github.com/r3dz4r/datapulse-my/commit/afd90255d3023a3cf8776b937d5471e756e9d084))

## [3.29.2](https://github.com/r3dz4r/datapulse-my/compare/v3.29.1...v3.29.2) (2026-09-20)


### Bug Fixes

* **observation:** select the receipt-signing key by scope, not by count ([124b8f9](https://github.com/r3dz4r/datapulse-my/commit/124b8f97aea2ddd99bfab23c5dd2c031f9d5552e))

## [3.29.1](https://github.com/r3dz4r/datapulse-my/compare/v3.29.0...v3.29.1) (2026-09-19)


### Bug Fixes

* **mcp:** let the sync deploy without a user systemd bus ([6335e7e](https://github.com/r3dz4r/datapulse-my/commit/6335e7e527039d1be6c07ce1c2795d3290272cbe))
* **scripts:** surface unchecked artifact claims and resolve the signed artifact locator ([1e84b32](https://github.com/r3dz4r/datapulse-my/commit/1e84b3225724d20b0257972dcb429cb9e8ea6c03))
* **scripts:** surface unchecked artifact claims and resolve the signed artifact locator ([7f4b593](https://github.com/r3dz4r/datapulse-my/commit/7f4b5937aa77a123b9806172d97c54a79bd5a244))

## [3.29.0](https://github.com/r3dz4r/datapulse-my/compare/v3.28.4...v3.29.0) (2026-09-19)


### Features

* **keys:** publish the observer cycle-attestation key ([e877554](https://github.com/r3dz4r/datapulse-my/commit/e877554047bfa3e67c7398a74b035bd165aab493))
* **observation:** counter-sign receipt payloads with the observer cycle key ([a49de4b](https://github.com/r3dz4r/datapulse-my/commit/a49de4b32e56ae1bf42fcb3eeca4fcb1e43a2e1a))

## [3.28.4](https://github.com/r3dz4r/datapulse-my/compare/v3.28.3...v3.28.4) (2026-09-19)


### Bug Fixes

* **artifacts:** set artefact modes explicitly and make store roots overridable ([c469740](https://github.com/r3dz4r/datapulse-my/commit/c4697400f989e429160fb499d7dd443726d639b0))

## [3.28.3](https://github.com/r3dz4r/datapulse-my/compare/v3.28.2...v3.28.3) (2026-09-19)


### Bug Fixes

* **deploy:** return real 404s and serve a real catalogue page ([614b0e7](https://github.com/r3dz4r/datapulse-my/commit/614b0e76d253de36a051e3c0283361557635bf6e))
* **deploy:** return real 404s and serve a real catalogue page ([cc3485e](https://github.com/r3dz4r/datapulse-my/commit/cc3485edcea35c25054c214b99501fb35d2d838f))

## [3.28.2](https://github.com/r3dz4r/datapulse-my/compare/v3.28.1...v3.28.2) (2026-09-19)


### Bug Fixes

* **verify:** check a receipt's claims against the artifact, not only its digest ([b2d63e8](https://github.com/r3dz4r/datapulse-my/commit/b2d63e8f89d1ba9422e5015161b5bc342d9f6cae))

## [3.28.1](https://github.com/r3dz4r/datapulse-my/compare/v3.28.0...v3.28.1) (2026-09-19)


### Bug Fixes

* **parity:** retry transport failures, never a real server answer ([11438b4](https://github.com/r3dz4r/datapulse-my/commit/11438b407928909573a951202433a3286e8b726b))

## [3.28.0](https://github.com/r3dz4r/datapulse-my/compare/v3.27.0...v3.28.0) (2026-09-19)


### Features

* **observation:** sign through the signer socket by default ([8356839](https://github.com/r3dz4r/datapulse-my/commit/8356839aa040441c6ebefce1560bbd57b26fd4d8))
* **observation:** sign through the signer socket by default ([11fb8b3](https://github.com/r3dz4r/datapulse-my/commit/11fb8b34555e64ea5fd6e836b9058d555c5dfc36))

## [3.27.0](https://github.com/r3dz4r/datapulse-my/compare/v3.26.0...v3.27.0) (2026-09-19)


### Features

* **observation:** sign through the signer socket instead of holding the key ([52af644](https://github.com/r3dz4r/datapulse-my/commit/52af6441b6a6f4e1df212fccbbe0f7cea58a94e9))
* **observation:** sign through the signer socket instead of holding the key ([1cbe2d5](https://github.com/r3dz4r/datapulse-my/commit/1cbe2d58f13688258d023becd5f6ba698133ac8d))

## [3.26.0](https://github.com/r3dz4r/datapulse-my/compare/v3.25.0...v3.26.0) (2026-09-18)


### Features

* **surfaces:** declare the served observation receipts, and prove their content ([b3edd23](https://github.com/r3dz4r/datapulse-my/commit/b3edd23a085ca7940696f3ce7ec0c4a223d515f3))
* **surfaces:** declare the served observation receipts, and prove their content ([195d27b](https://github.com/r3dz4r/datapulse-my/commit/195d27bb107e080aa3727a69af7c2cfdf293351a))

## [3.25.0](https://github.com/r3dz4r/datapulse-my/compare/v3.24.2...v3.25.0) (2026-09-18)


### Features

* **observation:** bind the receipt to the commit that carries the artifact ([ba333c2](https://github.com/r3dz4r/datapulse-my/commit/ba333c2a32bdd44ac904e6ef55de7663800b89fa))
* **observation:** bind the receipt to the commit that carries the artifact ([9f9df79](https://github.com/r3dz4r/datapulse-my/commit/9f9df7995cb73f7a204c7b04591f9cf7dcaea5af))


### Bug Fixes

* **deploy:** deploy when the observation receipts change ([1179d73](https://github.com/r3dz4r/datapulse-my/commit/1179d7354db77f227ee68f9fb14f0895378bde75))
* **deploy:** deploy when the observation receipts change ([94fb821](https://github.com/r3dz4r/datapulse-my/commit/94fb82121ef6ee353d7b08b59f063cde301782d1))

## [3.24.2](https://github.com/r3dz4r/datapulse-my/compare/v3.24.1...v3.24.2) (2026-09-18)


### Bug Fixes

* **deploy:** serve observation receipts from the directory they are written to ([5b27f0e](https://github.com/r3dz4r/datapulse-my/commit/5b27f0eb09e25ecd95b7f95b4efe6de805595d6d))

## [3.24.1](https://github.com/r3dz4r/datapulse-my/compare/v3.24.0...v3.24.1) (2026-09-18)


### Bug Fixes

* **observation:** bind the observation, not the liveness clock ([07040cc](https://github.com/r3dz4r/datapulse-my/commit/07040ccff824f3309d27fbe7f30d4d1eff9b0ae2))

## [3.24.0](https://github.com/r3dz4r/datapulse-my/compare/v3.23.5...v3.24.0) (2026-09-18)


### Features

* **observation:** publish the observation key and the served path for receipts ([f4b4223](https://github.com/r3dz4r/datapulse-my/commit/f4b42234bae0b7bc38c6fb8b7eb2b1aada335c8e))
* **observation:** publish the observation key and the served path for receipts ([58d7a0f](https://github.com/r3dz4r/datapulse-my/commit/58d7a0fa47ca1c72f561fede71a780e767b295a2))
* **observation:** sign an observation receipt inside the observing process ([9eb51b0](https://github.com/r3dz4r/datapulse-my/commit/9eb51b0e5c7bef6911e3270864eaa69518e19f7f))
* **observation:** sign and verify a host-side observation receipt ([507c5cb](https://github.com/r3dz4r/datapulse-my/commit/507c5cba29d94b2125082eaa6bdece3ed3e4f1dd))
* **observation:** sign one receipt per observed state, accumulated per day ([b6c681f](https://github.com/r3dz4r/datapulse-my/commit/b6c681fa8f0df35712416b9de9cd7586b465b068))


### Bug Fixes

* **observation:** make the verifier usable by a third party ([efdb8b8](https://github.com/r3dz4r/datapulse-my/commit/efdb8b8b060e1c0521d161d8112c5deab921c87a))

## [3.23.5](https://github.com/r3dz4r/datapulse-my/compare/v3.23.4...v3.23.5) (2026-09-17)


### Bug Fixes

* **ci:** stop the MCP registry publish failing on a benign duplicate race ([973c7d8](https://github.com/r3dz4r/datapulse-my/commit/973c7d8d4749b4f8a6dfa3b3e135f4bf2725ba1a))
* **ci:** stop the MCP registry publish failing on a benign duplicate race ([0430f54](https://github.com/r3dz4r/datapulse-my/commit/0430f54db050aece2365976ab18425b6efe2215d))

## [3.23.4](https://github.com/r3dz4r/datapulse-my/compare/v3.23.3...v3.23.4) (2026-09-17)


### Bug Fixes

* **freshness:** drop the camofox branch reorder, keep re-age and lag allowance ([c61af37](https://github.com/r3dz4r/datapulse-my/commit/c61af379c8d8fd1b8d9298a7aa5d99e086f14dcc))
* **freshness:** re-age carried-over rows and stop reading series lag as publisher silence ([517824c](https://github.com/r3dz4r/datapulse-my/commit/517824c77519e456e5efebe9173c9b30698d9b58))
* **freshness:** re-age carried-over rows and stop reading series lag as publisher silence ([d656e09](https://github.com/r3dz4r/datapulse-my/commit/d656e099897748f8eedc127555308833dc819ff3))

## [3.23.3](https://github.com/r3dz4r/datapulse-my/compare/v3.23.2...v3.23.3) (2026-09-16)


### Bug Fixes

* **telemetry:** accept the observation-capture stage in the summarizer too ([50ea072](https://github.com/r3dz4r/datapulse-my/commit/50ea07276e6a30874f387540c0c6a7a975258911))
* **telemetry:** accept the observation-capture stage root ([7616a67](https://github.com/r3dz4r/datapulse-my/commit/7616a67f36a3197e71b323925dcc33abb5c466fb))

## [3.23.2](https://github.com/r3dz4r/datapulse-my/compare/v3.23.1...v3.23.2) (2026-09-16)


### Bug Fixes

* **mcp:** accept the natural singular argument for get_provenance ([#95](https://github.com/r3dz4r/datapulse-my/issues/95)) ([93f155c](https://github.com/r3dz4r/datapulse-my/commit/93f155cb636a99b447276bda2877bcf70db37893))

## [3.23.1](https://github.com/r3dz4r/datapulse-my/compare/v3.23.0...v3.23.1) (2026-09-16)


### Bug Fixes

* **observation:** print what the payload is, not a captured yes/no ([#93](https://github.com/r3dz4r/datapulse-my/issues/93)) ([5dde114](https://github.com/r3dz4r/datapulse-my/commit/5dde114a228bea1aae5fa08e0617eef8074b4df0))

## [3.23.0](https://github.com/r3dz4r/datapulse-my/compare/v3.22.2...v3.23.0) (2026-09-16)


### Features

* **observation:** explicit opt-in to write the pilot into the production store ([#91](https://github.com/r3dz4r/datapulse-my/issues/91)) ([4f0ca9b](https://github.com/r3dz4r/datapulse-my/commit/4f0ca9bfabe12259fe51eb14f5be901f2e2e6d62))

## [3.22.2](https://github.com/r3dz4r/datapulse-my/compare/v3.22.1...v3.22.2) (2026-09-16)


### Bug Fixes

* **mcp:** size the post-restart readiness wait in seconds, and report what it waited ([#89](https://github.com/r3dz4r/datapulse-my/issues/89)) ([8812bad](https://github.com/r3dz4r/datapulse-my/commit/8812bad7dee809579850f336aa918d57ef92226b))

## [3.22.1](https://github.com/r3dz4r/datapulse-my/compare/v3.22.0...v3.22.1) (2026-09-16)


### Bug Fixes

* **mcp:** stamp the MCP source marker from HEAD and fail when the served version disagrees ([#87](https://github.com/r3dz4r/datapulse-my/issues/87)) ([2360a06](https://github.com/r3dz4r/datapulse-my/commit/2360a060add131a26a238ffe7fa3dbf727eedf03))

## [3.22.0](https://github.com/r3dz4r/datapulse-my/compare/v3.21.1...v3.22.0) (2026-09-16)


### Features

* **observation:** pilot capture driver with per-dataset cadence gate (Task 6.1 part B) ([#85](https://github.com/r3dz4r/datapulse-my/issues/85)) ([8c43771](https://github.com/r3dz4r/datapulse-my/commit/8c437717b3f0733611e930aed05564d06326bfd2))

## [3.21.1](https://github.com/r3dz4r/datapulse-my/compare/v3.21.0...v3.21.1) (2026-09-16)


### Bug Fixes

* **observation:** read the envelopes the store contains, and fail the verdict on ones it cannot ([c84fe25](https://github.com/r3dz4r/datapulse-my/commit/c84fe2549724ceaca69d9901fe1f3a3ccb1f7f47))
* **observation:** read the envelopes the store contains, and fail the verdict on ones it cannot ([92edf58](https://github.com/r3dz4r/datapulse-my/commit/92edf582bd0e9cda180cbc10244567130ae98dc6))

## [3.21.0](https://github.com/r3dz4r/datapulse-my/compare/v3.20.1...v3.21.0) (2026-09-16)


### Features

* **observation:** change report with a claim boundary (Task 4.3) ([4751e8a](https://github.com/r3dz4r/datapulse-my/commit/4751e8a31c6584b9f2a07bb3551a839cdacae50b))
* **observation:** change report with a claim boundary (Task 4.3) ([db5d9e1](https://github.com/r3dz4r/datapulse-my/commit/db5d9e1e166d6eb68ebba5901ee665f4e063ada7))

## [3.20.1](https://github.com/r3dz4r/datapulse-my/compare/v3.20.0...v3.20.1) (2026-09-16)


### Bug Fixes

* **attestation:** produce the daily Rekor witness even when the dated set already exists ([ac2cc1e](https://github.com/r3dz4r/datapulse-my/commit/ac2cc1e966f122ff897c021257d17da4e7497db5))

## [3.20.0](https://github.com/r3dz4r/datapulse-my/compare/v3.19.1...v3.20.0) (2026-09-16)


### Features

* **observation:** bounded diff module, part A — shape and the cheap dimensions (Task 4.2) ([b4fac23](https://github.com/r3dz4r/datapulse-my/commit/b4fac234b1ae86cb5940be8c85e09cf5927dbe8b))
* **observation:** bounded diff module, part A (Task 4.2) ([432f250](https://github.com/r3dz4r/datapulse-my/commit/432f250edba89190aacc29c35d53291a2d3823e6))
* **observation:** record-level counts and incomparability (Task 4.2 part B) ([4315b5a](https://github.com/r3dz4r/datapulse-my/commit/4315b5a2bec73645a8c92f19034f2e0f0e895ac6))
* **observation:** record-level counts and incomparability (Task 4.2 part B) ([044a826](https://github.com/r3dz4r/datapulse-my/commit/044a826597947d0c78a54d1cb9b146f22e2b7875))

## [3.19.1](https://github.com/r3dz4r/datapulse-my/compare/v3.19.0...v3.19.1) (2026-09-15)


### Bug Fixes

* **observation:** bound predecessor ordering by the capture's own instant (+ make the guard real) ([32ca368](https://github.com/r3dz4r/datapulse-my/commit/32ca368d4ea672111171e29139f7e24b155825b4))

## [3.19.0](https://github.com/r3dz4r/datapulse-my/compare/v3.18.0...v3.19.0) (2026-09-15)


### Features

* **observation:** prove predecessor links and enforce the four constraints (Task 4.1) ([f7915fa](https://github.com/r3dz4r/datapulse-my/commit/f7915fa28ba9b0c0bb6e8934b1afc0eef5297236))
* **observation:** prove predecessor links, and enforce the four constraints (Task 4.1) ([f1b9dd3](https://github.com/r3dz4r/datapulse-my/commit/f1b9dd34ba709c2913db5e67ca50e3d6eb285f2d))

## [3.18.0](https://github.com/r3dz4r/datapulse-my/compare/v3.17.0...v3.18.0) (2026-09-15)


### Features

* **observation:** link captured observations into evidence, additively (Task 3.3) ([a3ba6fa](https://github.com/r3dz4r/datapulse-my/commit/a3ba6fac649c0edfbd3c27b78d8ef5a3f54fb8b7))


### Bug Fixes

* **verifier:** scope the pre-history exemption per dataset, not per record ([9e19eda](https://github.com/r3dz4r/datapulse-my/commit/9e19eda42f10cfdfb7a160df3c6b082ce6788b8a))
* **verifier:** scope the pre-history exemption per dataset, not per record ([85ac655](https://github.com/r3dz4r/datapulse-my/commit/85ac65509a98c823445c614ef38d8f4ba6068d60))

## [3.17.0](https://github.com/r3dz4r/datapulse-my/compare/v3.16.0...v3.17.0) (2026-09-15)


### Features

* **observation:** JSON normalization profile + tests pinning both profiles (Task 3.2 parts 2-3) ([de1d3bc](https://github.com/r3dz4r/datapulse-my/commit/de1d3bc7c811006de93bf13afefeae3291012a3a))
* **observation:** register the JSON normalization profile (Task 3.2 part 2) ([3d301d2](https://github.com/r3dz4r/datapulse-my/commit/3d301d2c7c56ba93f1ef6b547e852571285c5527))

## [3.16.0](https://github.com/r3dz4r/datapulse-my/compare/v3.15.0...v3.16.0) (2026-09-15)


### Features

* **observation:** versioned normalization profiles, part 1 (Task 3.2) ([d06ab08](https://github.com/r3dz4r/datapulse-my/commit/d06ab0856f8a7843678169497e2e7140522e631f))
* **observation:** versioned normalization profiles, part 1 (Task 3.2) ([02244b8](https://github.com/r3dz4r/datapulse-my/commit/02244b82ee45d4958577934de94919f465ddeacb))

## [3.15.0](https://github.com/r3dz4r/datapulse-my/compare/v3.14.0...v3.15.0) (2026-09-15)


### Features

* **observation:** capture source responses at observation time (Task 3.1) ([a6f6104](https://github.com/r3dz4r/datapulse-my/commit/a6f6104e48b873cab3c3fb80ae5df11526389e67))
* **observation:** capture source responses at observation time (Task 3.1) ([e3abd68](https://github.com/r3dz4r/datapulse-my/commit/e3abd6865a9d882f2bb20c625b110e884fa28c42))

## [3.14.0](https://github.com/r3dz4r/datapulse-my/compare/v3.13.0...v3.14.0) (2026-09-15)


### Features

* **observation:** prove a retained observation survives archive and restore (Task 2.3) ([4556084](https://github.com/r3dz4r/datapulse-my/commit/45560841b6d0375ede6ea8ae7f46ea0825351efd))
* **observation:** prove a retained observation survives archive and restore (Task 2.3) ([2b246f0](https://github.com/r3dz4r/datapulse-my/commit/2b246f094ad11d8920d7b166dd327c8454c08648))

## [3.13.0](https://github.com/r3dz4r/datapulse-my/compare/v3.12.0...v3.13.0) (2026-09-15)


### Features

* **observation:** add the store gates and the dry-run cleanup report (Task 2.2a) ([df10718](https://github.com/r3dz4r/datapulse-my/commit/df10718778f468e6ef582c1aa18ead5553d93cf7))
* **observation:** store gates, dry-run cleanup report, and integrity verification (Task 2.2) ([c32b243](https://github.com/r3dz4r/datapulse-my/commit/c32b2434900c029bd0ce2b6cdcff0ee70f65142c))
* **observation:** verify stored bytes against the digest that names them (Task 2.2b) ([d0ffc09](https://github.com/r3dz4r/datapulse-my/commit/d0ffc0952a180dffc5be2d6a696d59e4a583e5b9))

## [3.12.0](https://github.com/r3dz4r/datapulse-my/compare/v3.11.0...v3.12.0) (2026-09-15)


### Features

* **observation:** add the content-addressed observation store (Task 2.1) ([f27c095](https://github.com/r3dz4r/datapulse-my/commit/f27c0956be6a860659fffd69b759d44121c6dd19))
* **observation:** add the content-addressed observation store (Task 2.1) ([211c092](https://github.com/r3dz4r/datapulse-my/commit/211c092e5a199e5d27c0d0c8fe422ce4a6c57bf5))


### Bug Fixes

* **docs:** drop an unscoped authority claim from the store layout doc ([a3f7799](https://github.com/r3dz4r/datapulse-my/commit/a3f77996932d569a2d485140f468203799333048))

## [3.11.0](https://github.com/r3dz4r/datapulse-my/compare/v3.10.1...v3.11.0) (2026-09-15)


### Features

* **passport:** declare privacy classification instead of hardcoding it ([6810d48](https://github.com/r3dz4r/datapulse-my/commit/6810d482a99ae2c8ba0bcc4f5e7131b39f8633ad))
* **passport:** declare privacy classification instead of hardcoding it ([d477870](https://github.com/r3dz4r/datapulse-my/commit/d47787022ffe05c79d10415b2eed2db0cafabd1e))

## [3.10.1](https://github.com/r3dz4r/datapulse-my/compare/v3.10.0...v3.10.1) (2026-09-15)


### Bug Fixes

* **attestation:** commit the daily Rekor evidence its binding references ([98dadeb](https://github.com/r3dz4r/datapulse-my/commit/98dadeb0bed4870ea1a7fc77ad8cc0e9e60d996b))
* commit daily Rekor evidence ([5bca38e](https://github.com/r3dz4r/datapulse-my/commit/5bca38e446427ab200bf1c6dfe17b99d42e159dc))

## [3.10.0](https://github.com/r3dz4r/datapulse-my/compare/v3.9.0...v3.10.0) (2026-09-15)


### Features

* **register:** surface each dataset's verdict age beside its status ([bf3d794](https://github.com/r3dz4r/datapulse-my/commit/bf3d7941e3b5b018fb1b81a3133c5ca27534d4de))
* show dataset verdict probe ages ([55e2773](https://github.com/r3dz4r/datapulse-my/commit/55e2773d4fcacb52aeec7e3b698b97aa8d9d29cd))


### Bug Fixes

* wire register probe age selector ([ca40423](https://github.com/r3dz4r/datapulse-my/commit/ca4042354807b27a1b326c0f45cc5b4805669f11))

## [3.9.0](https://github.com/r3dz4r/datapulse-my/compare/v3.8.1...v3.9.0) (2026-09-15)


### Features

* **kv:** add a publication cadence gate to the health-index publisher ([ca7954d](https://github.com/r3dz4r/datapulse-my/commit/ca7954d517879606396fd0e7a2309e8ef431c886))


### Bug Fixes

* distinguish throttled health index publishes ([500604a](https://github.com/r3dz4r/datapulse-my/commit/500604a68484cd590cdbab02a1590be84ad57f66))
* **kv:** throttle health-index publication to stay under the KV write ceiling ([d9d1ae6](https://github.com/r3dz4r/datapulse-my/commit/d9d1ae6a7b8df4481e36c74345246d5963bfee96))

## [3.8.1](https://github.com/r3dz4r/datapulse-my/compare/v3.8.0...v3.8.1) (2026-09-14)


### Bug Fixes

* **security:** require explicit KV credential injection ([d748ab1](https://github.com/r3dz4r/datapulse-my/commit/d748ab16ffbd27e21c1515ffc8de5553399d8d63))

## [3.8.0](https://github.com/r3dz4r/datapulse-my/compare/v3.7.0...v3.8.0) (2026-09-14)


### Features

* **health:** serve the health artifact family from KV at its existing URLs ([b26db41](https://github.com/r3dz4r/datapulse-my/commit/b26db418831a0f5493915a45c3e6ceb497846002))
* **observation:** require field-level provenance in the envelope contract ([4c92edf](https://github.com/r3dz4r/datapulse-my/commit/4c92edfcf52f4af53ae86ee103ecf47412765fef))


### Bug Fixes

* **attestation:** land the daily anchor through a gated pull request ([b2f2444](https://github.com/r3dz4r/datapulse-my/commit/b2f24443fed4d838a4b251e49059fab522def875))
* **attestation:** land the daily anchor through a gated pull request ([689cd77](https://github.com/r3dz4r/datapulse-my/commit/689cd77bc764e2546922003430a6fe7a9c8438ed))
* **attestation:** let the anchor rebase after the narrowed commit ([c03213c](https://github.com/r3dz4r/datapulse-my/commit/c03213c2c99274dfe7c711269b8c0399365acfe6))
* **attestation:** let the anchor rebase after the narrowed commit ([3b10179](https://github.com/r3dz4r/datapulse-my/commit/3b10179bb5da88606b7a791af3b785587ea5053c))
* **attestation:** read the DSSE envelope the signing planes actually emit ([6d7aa42](https://github.com/r3dz4r/datapulse-my/commit/6d7aa422166f7551c7c60b5bc340d30fd2cba61b))
* **attestation:** read the DSSE envelope the signing planes actually emit ([0c4b575](https://github.com/r3dz4r/datapulse-my/commit/0c4b575ce7f11bdb26539bf09729710977539731))
* **attestation:** stop duplicating the Authorization header on the anchor push ([2927005](https://github.com/r3dz4r/datapulse-my/commit/29270050dfb4cc5baeb3b2cc4cb5aaebf920d6c4))
* **attestation:** stop duplicating the Authorization header on the anchor push ([485e940](https://github.com/r3dz4r/datapulse-my/commit/485e940b48f395294b9f3b80b995c46b0cb927a8))
* **attestation:** verify the inclusion proof the log actually publishes ([b00e953](https://github.com/r3dz4r/datapulse-my/commit/b00e953f9fb9a9f9c9c068129e98c7497fa7b4ae))
* **attestation:** verify the inclusion proof the log actually publishes ([8a9899f](https://github.com/r3dz4r/datapulse-my/commit/8a9899fcb6c75f83d167da0603febfb6f60fb922))
* **deploy:** give the served verifier its import, and align its freshness rule ([e45463f](https://github.com/r3dz4r/datapulse-my/commit/e45463fb9ba383da5e3206c1de5a7d7ace93186d))
* **deploy:** the served proof check compares freshness, not equality ([3205da9](https://github.com/r3dz4r/datapulse-my/commit/3205da9799f872b4329612d7e84a1c9169db8a6f))
* **deploy:** verify the served register projection through its endpoint ([33eabac](https://github.com/r3dz4r/datapulse-my/commit/33eabac1cfaae3b901c13652e7852f69d73d0425))
* **kv:** give the health-index publish real timeout headroom and a verdict ([1691bed](https://github.com/r3dz4r/datapulse-my/commit/1691bed49168f15ac7b9ec26c8ceb7d2bb858ca0))


### Performance Improvements

* **deploy:** trigger on the code plane, not on health-cycle data ([b1f0aa1](https://github.com/r3dz4r/datapulse-my/commit/b1f0aa1a25e53cbc3960e691bd768b4a0d6229ba))

## [3.7.0](https://github.com/r3dz4r/datapulse-my/compare/v3.6.0...v3.7.0) (2026-09-13)


### Features

* **health:** read the KV health index at page load with a static fallback ([8bf7400](https://github.com/r3dz4r/datapulse-my/commit/8bf740020c84622c34dfad5b5952e2b8e98a37bb))
* **historic:** add the historical-observation envelope contract ([15098ea](https://github.com/r3dz4r/datapulse-my/commit/15098eaa96128fe04127b60fff0348bec80f8f97))
* **kv:** publish a bounded health index to Cloudflare KV ([bffaf61](https://github.com/r3dz4r/datapulse-my/commit/bffaf6154602bc11628b9ffff8021a64d447783d))
* **telemetry:** accept sub-stages under the closed root vocabulary ([49e83dc](https://github.com/r3dz4r/datapulse-my/commit/49e83dc55373b4da2310b7e1019db4f95a3b4c40))


### Bug Fixes

* **deploy:** publish Pages Functions so /health/index.json is served ([07a78b3](https://github.com/r3dz4r/datapulse-my/commit/07a78b312cd4fb8b6bda349271c7522c814296d7))
* **docs:** drop the unscoped claim phrase from the observation contract ([29c7f90](https://github.com/r3dz4r/datapulse-my/commit/29c7f900579f6bc9d48ff3ed1479059d17a182d2))
* **tests:** drop the ripgrep dependency so the shell tests can run in CI ([bf56960](https://github.com/r3dz4r/datapulse-my/commit/bf5696084b4cfdcba8deca8cdc1ea8c94c537b42))
* **url-drift:** audit the canonical manifest, not the dashboard's inline payload ([ae258f5](https://github.com/r3dz4r/datapulse-my/commit/ae258f587e9ed5b60c30e54986a82f81f62da650))


### Performance Improvements

* **dashboard:** move the embedded dataset payload to a runtime fetch ([dcafd03](https://github.com/r3dz4r/datapulse-my/commit/dcafd035aaf1448cbd553d0f81a137e11039e56c))
* **rss:** render the feed in one jq pass instead of eight per dataset ([12e85f1](https://github.com/r3dz4r/datapulse-my/commit/12e85f10017f94a3cc6ac13d776c123d8d3de5c5))

## [3.6.0](https://github.com/r3dz4r/datapulse-my/compare/v3.5.0...v3.6.0) (2026-09-12)


### Features

* **health:** fingerprint structure for non-tabular sources ([a7b0b36](https://github.com/r3dz4r/datapulse-my/commit/a7b0b366667850130faec1a69650d4c712d2c6df))
* **mcp:** attribute MCP requests to their source in the journal ([0746ed2](https://github.com/r3dz4r/datapulse-my/commit/0746ed2364d3a2be8600bd78b4b00177163ab4ad))
* **mcp:** declare usage ledger schema era ([33f0e1d](https://github.com/r3dz4r/datapulse-my/commit/33f0e1d03ce3be16effa5f4ee2673d7e5a6577be))
* **okf:** pin each Attested Computation's sources by content digest ([0b779f2](https://github.com/r3dz4r/datapulse-my/commit/0b779f26a575e2b1ddb23ca282ef820dd77e0aec))


### Bug Fixes

* **attestation:** stop the anchor job writing to the release PR branch ([8da3974](https://github.com/r3dz4r/datapulse-my/commit/8da3974a1d5054f989988b887d919880edbc2b6a))
* **attestation:** stop the anchor job writing to the release PR branch ([56b8686](https://github.com/r3dz4r/datapulse-my/commit/56b86866d355d26cdf1d3a388959aabff3a9c812))
* **health:** record shape_basis only as a positive finding ([1c6e264](https://github.com/r3dz4r/datapulse-my/commit/1c6e264bbccf82e065440eed25a12897f5439bd1))
* **mcp:** populate usage result summaries and classify usage errors ([a96163a](https://github.com/r3dz4r/datapulse-my/commit/a96163adce18d01a02dd27f2c48f301bf405523e))
* **okf:** bind Attested Computation trust state to the method ([dcd824f](https://github.com/r3dz4r/datapulse-my/commit/dcd824f7514de68dcb5bf9164569c412a9246862))
* **okf:** name the real attester in Attested Computation concepts ([a0090b0](https://github.com/r3dz4r/datapulse-my/commit/a0090b07e26488e14968d275368a7c738df3d3b8))

## [0.13.0](https://github.com/r3dz4r/datapulse-my/compare/v0.12.0...v0.13.0) (2026-09-11)


### Features

* **attestation:** enforce shared signing workflow contract ([80dd926](https://github.com/r3dz4r/datapulse-my/commit/80dd926b751cb10e384072ab70ee629ca53c25ba))
* **attestations:** enforce chain forward-linearity seed ([6d96ea4](https://github.com/r3dz4r/datapulse-my/commit/6d96ea47f9ce011511425a982e06dca6044a4ffb))
* **attestations:** forward Rekor reference into fresh-day binding generation ([d2912ea](https://github.com/r3dz4r/datapulse-my/commit/d2912ea34ed88167124a670a5e323f0a96bca4da))
* **audit:** extend HS-05 failure corpus ([b0f2e35](https://github.com/r3dz4r/datapulse-my/commit/b0f2e35186997371bb0f6d59d8299a4f740e6de3))
* **mcp:** add deterministic agent task suite ([dbcbdd0](https://github.com/r3dz4r/datapulse-my/commit/dbcbdd0df630a30af4e5f080509e480830ec491b))
* **mcp:** add privacy-preserving HTTP request correlation ([91d1813](https://github.com/r3dz4r/datapulse-my/commit/91d1813a0c565162469014fd4d8710a808e5b960))
* **mcp:** bind evidence tools to receipt digests ([be25713](https://github.com/r3dz4r/datapulse-my/commit/be2571329bc1d38b57b5766f3b77b07411b082fd))
* **mcp:** clarify citation and verification contract ([38f601d](https://github.com/r3dz4r/datapulse-my/commit/38f601d70d35a9984c672db2e38a6eb3231129f4))
* **mcp:** complete private MCPVerse benchmark lane ([3bb58e0](https://github.com/r3dz4r/datapulse-my/commit/3bb58e02e7c4172d59179d2b1afd792ee0dfc0f6))
* **mcp:** expose receipt digests ([4ff7deb](https://github.com/r3dz4r/datapulse-my/commit/4ff7debd8294f7825cd218ea6b3d272e6cb92b4d))
* **mcp:** improve tool selection metadata ([8345353](https://github.com/r3dz4r/datapulse-my/commit/83453539e83ef7cc3ed9973ac747e3d4fd80f668))
* **mcp:** optimize DataPulse discovery metadata ([f67c239](https://github.com/r3dz4r/datapulse-my/commit/f67c23982b1ed0ce77f4238fa77728f932a31f9b))
* **observability:** add sanitized pipeline run receipts ([fcb17e4](https://github.com/r3dz4r/datapulse-my/commit/fcb17e448a0f55d2e0c61ecb02fb2785e2b1475a))
* **passport:** complete evidence-bounded dataset passport contracts ([586f601](https://github.com/r3dz4r/datapulse-my/commit/586f601d47c89eef7e9ae25f66444e7356c84838))
* **public:** add datapulse_summary.json rollup for downstream consumers ([cf3f394](https://github.com/r3dz4r/datapulse-my/commit/cf3f3948c78d87419d73a06085bb7fa52d084a44))
* **quality:** publish additive six-dimension readiness profiles ([7584a4e](https://github.com/r3dz4r/datapulse-my/commit/7584a4e623b543a65b7074233b8727d54b394166))
* **readme:** full deterministic README auto-generator (owned-block composition) ([006e416](https://github.com/r3dz4r/datapulse-my/commit/006e4169e1593ab15708238205134383eca37864))
* **release:** bind preview and production to one artifact ([0919413](https://github.com/r3dz4r/datapulse-my/commit/0919413c6ec832554d621090b49b0cacd5e375e3))
* **release:** one version authority with a fail-closed identity gate ([9840d17](https://github.com/r3dz4r/datapulse-my/commit/9840d17853cb7d6943fe9622bd88c5341ef01e69))
* **sg:** enrich 5 Singapore dataset metadata from catalog API + static map ([e4b5300](https://github.com/r3dz4r/datapulse-my/commit/e4b530052e1972ee1f57870ed2d7327a0299d4ad))
* **shadow:** add non-authoritative health candidate contract ([91690a2](https://github.com/r3dz4r/datapulse-my/commit/91690a25d3588f04635d9d5d1cc111be43f3bc43))
* **trust:** add local evidence graph contract ([1c6644f](https://github.com/r3dz4r/datapulse-my/commit/1c6644f4eab0955c4d9d617d59ad45500c950ccd))
* **workflow:** add guarded Rekor producer to daily attestation workflow ([9013faa](https://github.com/r3dz4r/datapulse-my/commit/9013faaa84c29ef13ad2c62931478c40115ecf7a))


### Bug Fixes

* **attestations:** refresh_chain_head tolerates committed same-day dated set ([0f8d751](https://github.com/r3dz4r/datapulse-my/commit/0f8d751b673934742144ce4e44ce64d25bc18100))
* **attestations:** reuse valid same-day evidence ([27541ba](https://github.com/r3dz4r/datapulse-my/commit/27541ba0e196e6e14e9227f20edc191ae7bf7431))
* **ci:** authenticate release automation with a GitHub App token ([d292a32](https://github.com/r3dz4r/datapulse-my/commit/d292a32ac921af46bcc1cf7ed2fa428ecf5a1d56))
* **ci:** authenticate the anchor job with the App token too ([f82bc80](https://github.com/r3dz4r/datapulse-my/commit/f82bc800ac33517644ae9ae7cfca784123cef1bd))
* **ci:** classify generated passports and public summary as health-cycle outputs ([7a10708](https://github.com/r3dz4r/datapulse-my/commit/7a107087503c6ff5862f3b39a6b68c78680d834d))
* **ci:** classify health badge outputs correctly ([22603b4](https://github.com/r3dz4r/datapulse-my/commit/22603b4d25ed0317316dbe6521e544eb38043339))
* **ci:** give release automation a non-GITHUB_TOKEN credential ([f702381](https://github.com/r3dz4r/datapulse-my/commit/f702381f064fa376e675c9ee4e9c2a466546addb))
* **ci:** harden production attestation gate ([f6eb99f](https://github.com/r3dz4r/datapulse-my/commit/f6eb99f3360d4fa034fd57d2e9ada82a45a461db))
* **ci:** isolate health-only workflow runs ([0a4c518](https://github.com/r3dz4r/datapulse-my/commit/0a4c518e88ecfe34690370cf58c8b7d04b391c4a))
* **ci:** make release reproducibility deterministic with a shared envelope source cache ([db6388d](https://github.com/r3dz4r/datapulse-my/commit/db6388d741b79ea11a24c4a93e19baab74e66775))
* **ci:** restore audit contract fixtures ([829a23f](https://github.com/r3dz4r/datapulse-my/commit/829a23f99a79fab4ca4fc60ac49b2aed852f6ff2))
* **ci:** separate README generation from health commits ([16482fa](https://github.com/r3dz4r/datapulse-my/commit/16482fa801c155801b72e9eefba279d2e35b7a07))
* **discovery:** register agent catalog and workflow routes ([497df77](https://github.com/r3dz4r/datapulse-my/commit/497df770c2235242cbaed467a013030004f35b4e))
* **docs:** align MCP tool counts with canonical catalogue ([15159fb](https://github.com/r3dz4r/datapulse-my/commit/15159fb95f3fce71f85131b8c66e7590b6ce5cd6))
* **docs:** link agent workflows markdown ([c9d0bba](https://github.com/r3dz4r/datapulse-my/commit/c9d0bbab665009fc9d2702d444d562b043a3f579))
* **docs:** refresh generated MCP reference ([7ab25be](https://github.com/r3dz4r/datapulse-my/commit/7ab25be68961f4bed8549acbf3aa0f827b57ce4a))
* **health:** preserve unknown record tolerance ([5099d10](https://github.com/r3dz4r/datapulse-my/commit/5099d10a5cda715efe6c23f4d76f0d500a99fe41))
* **health:** record passport telemetry stage ([9ec6add](https://github.com/r3dz4r/datapulse-my/commit/9ec6add3d1a1e942a8d39b453ff590e88299b01b))
* **mcp:** correlate usage ledger and journal events ([2c66a1a](https://github.com/r3dz4r/datapulse-my/commit/2c66a1a2ea550b7986c354a3abbdc3c51dfb9811))
* **mcp:** enforce canonical public-surface facts ([db93b9e](https://github.com/r3dz4r/datapulse-my/commit/db93b9edf1c92e0e562ec4eab2d3ca8d62a6787e))
* **mcp:** guard source identity generation ([1cbf6bc](https://github.com/r3dz4r/datapulse-my/commit/1cbf6bc7d7a17e3248aa6ec83a32154a8e90c54e))
* **mcp:** preserve dev fixture source marker ([fdc34d9](https://github.com/r3dz4r/datapulse-my/commit/fdc34d9d56278f76fb95323ebd982a2b7b43967d))
* **mcp:** publish on content drift, not a version-string match ([67ca204](https://github.com/r3dz4r/datapulse-my/commit/67ca2044816eb45ab9b0b9fb6351280421a1a457))
* **mcp:** synchronize dataset passport health ([e8676e7](https://github.com/r3dz4r/datapulse-my/commit/e8676e7ed95903d2cf6840f92bf3e5ecc72181ed))
* **mcp:** use Starlette middleware wrapper ([fcae241](https://github.com/r3dz4r/datapulse-my/commit/fcae24120d86a7971000b566fb193db9e0510b8a))
* **pages:** publish public summary artifact ([5681d22](https://github.com/r3dz4r/datapulse-my/commit/5681d225d4a8cab3c73fc926982ee3e7692d857e))
* **release:** close the release path — identity gate, content-aware publication, release-safe tag semantics ([3b54718](https://github.com/r3dz4r/datapulse-my/commit/3b547180e4d2902eb28104e3f306b9dec39f46a8))
* **release:** make server.json release-managed by release automation ([4cc71bc](https://github.com/r3dz4r/datapulse-my/commit/4cc71bcbe7896073381b608babd0c0c17ccfd824))
* **release:** treat a tag behind the manifest as a release in flight ([8143177](https://github.com/r3dz4r/datapulse-my/commit/81431775e0267306bd06ec15326d6c2652b21d31))
* **schema:** allow title/description/publisher/last_updated_at/frequency on dataset ([59d6cc8](https://github.com/r3dz4r/datapulse-my/commit/59d6cc8324fee3205d759425489dd9c80169b0b5))
* **telemetry:** accept the passports stage in the run receipt summarizer ([bb01f54](https://github.com/r3dz4r/datapulse-my/commit/bb01f54580482d40c0eaed1b3a01c43d24cd6895))


### Performance Improvements

* **mcp:** reduce verification latency tail ([6e5e48a](https://github.com/r3dz4r/datapulse-my/commit/6e5e48a88195831fa04fd74acdc69904de668a24))


### Reverts

* roll back SG metadata enrichment (e4b53005 + 59d6cc83) ([9dcdeb7](https://github.com/r3dz4r/datapulse-my/commit/9dcdeb77fb5ab23415b24e4ee5862e2f450d0774))

## [0.12.0](https://github.com/r3dz4r/datapulse-my/compare/v0.11.0...v0.12.0) (2026-09-06)


### Features

* **agent:** add Malaysian public-data citation recipe ([9c45450](https://github.com/r3dz4r/datapulse-my/commit/9c45450fc30a08328755d86ef7b6974c7bd840f5))
* **audit:** add pinned mcpgrade replay script and drop hardcoded score from README ([746a075](https://github.com/r3dz4r/datapulse-my/commit/746a0756be5aaddb4b70ccc4cd31c158e2c3763f))
* **mcp:** add citation resource template ([a2a5ab7](https://github.com/r3dz4r/datapulse-my/commit/a2a5ab7c7624e257bf5760887252392661c1ffd3))
* **mcp:** publish citation resource metadata ([7b71f3c](https://github.com/r3dz4r/datapulse-my/commit/7b71f3c4cb14a7526c63792f5a680a5391252103))
* **release:** honour ALLOW_UNATTESTED_HEALTH bypass in release-build attestation step ([fbe06a9](https://github.com/r3dz4r/datapulse-my/commit/fbe06a91e0741c782692e882e1ab1c3e617724a3))


### Bug Fixes

* **ci:** align Pages preview branch alias ([bf9c65e](https://github.com/r3dz4r/datapulse-my/commit/bf9c65e172b47c1fb3fba045b252f7bc96446d22))
* **ci:** correct preview verifier shell quoting ([510dc19](https://github.com/r3dz4r/datapulse-my/commit/510dc1973747c46b5ec7b6fcaee5eebbae77e1dd))
* **ci:** reuse served verifier for preview promotion ([c6e1a1c](https://github.com/r3dz4r/datapulse-my/commit/c6e1a1c0d2543684f93c54d33815dfd4709388fa))
* **ci:** scope licence-source claim and align deploy-verify test with recorded stamp ([19c19bb](https://github.com/r3dz4r/datapulse-my/commit/19c19bbe5dcdc9a141d7cbb4da9bc8c7548ba851))
* **ci:** set executable bit on audit_mcpgrade.sh ([bc0acc6](https://github.com/r3dz4r/datapulse-my/commit/bc0acc638f72921036928c2ba627710438b3f4b0))
* **ci:** stage Pages artifact before production promotion ([dc776a8](https://github.com/r3dz4r/datapulse-my/commit/dc776a8d0442f58dbb1175ba68d79d5a2dd85613))
* **ci:** use bounded Pages preview alias ([4c5173f](https://github.com/r3dz4r/datapulse-my/commit/4c5173ff38e85cde83df06122f86ea3214df7208))
* **mcp:** align source identity markers ([2e508e4](https://github.com/r3dz4r/datapulse-my/commit/2e508e40e68597b7d1a684a8cea4f8fd2e58770d))
* **scripts:** read MCP deploy stamp from version suffix and compare to mcp.json ([7747eba](https://github.com/r3dz4r/datapulse-my/commit/7747eba5fda2b91652b74d9893adb94a5fc17bff))
* **tests:** rename mcp source-sync test to unique basename (pytest collision) ([6f8edce](https://github.com/r3dz4r/datapulse-my/commit/6f8edce7bb170539050a1f93223b646098cdde36))

## [0.11.0](https://github.com/r3dz4r/datapulse-my/compare/v0.10.0...v0.11.0) (2026-09-05)


### Features

* **data:** add current ST license registers ([2a5c559](https://github.com/r3dz4r/datapulse-my/commit/2a5c5597ae77fc98eb65cfa6b69ca36f48ab7c04))
* **data:** onboard 10 ST MyEnergyStats dashboards (HTML, CBAM lane) ([9edb24a](https://github.com/r3dz4r/datapulse-my/commit/9edb24a477ec7620bd09be90642230e7dddc3d8c))
* **data:** onboard 8 KKMNOW github live-tail parquet datasets ([7ebfbb7](https://github.com/r3dz4r/datapulse-my/commit/7ebfbb7253aecf3986d94678d5f7fa02cc124d03))
* **data:** onboard ST National Energy Balance 2022 PDF with pdfplumber probe ([583f175](https://github.com/r3dz4r/datapulse-my/commit/583f1759e233d676522fdd14cbaf60cec64d0c2a))
* **docs:** add Documentation nav dropdown and ship three HTML doc pages ([7873e64](https://github.com/r3dz4r/datapulse-my/commit/7873e6403db72df61b7bc6540a671b23c3d67278))
* **docs:** generalize health-methodology HTML generator to multi-doc manifest ([fdeb6a9](https://github.com/r3dz4r/datapulse-my/commit/fdeb6a99667528b3aa7c3c16656d27ea77ea9664))
* **engine:** add Apache Parquet ingestion for github-hosted MOH data ([5b8c7d6](https://github.com/r3dz4r/datapulse-my/commit/5b8c7d6797948648e52cab938f87d71e00ab9810))
* **register:** drop access-method filter and bucketize recency ([bb0e61d](https://github.com/r3dz4r/datapulse-my/commit/bb0e61d3183177719a5672bd3fae882dbe75816c))
* **register:** remove duplication for a more coherent, legible page ([fe99c5a](https://github.com/r3dz4r/datapulse-my/commit/fe99c5a3df7f8a16d4141d83b5779620f1bfc72b))
* **register:** remove the 'N of total datasets require a real browser' aside note ([4e25593](https://github.com/r3dz4r/datapulse-my/commit/4e255932e3acd42864ac2ea018463066b325ace2))
* **register:** rename Dashboard label to Register, add /register alias, title-copy update ([ad2576d](https://github.com/r3dz4r/datapulse-my/commit/ad2576d7c6c0cb8ef4102184df332b888b9a64a9))
* **register:** semantic tone on observation-status legend (register Slice B) ([2cd9477](https://github.com/r3dz4r/datapulse-my/commit/2cd94770fd7fe6c404b4c1f1ef32d223dbe5aa3b))
* **register:** split muddled Publisher/Category filter + revise payload ceilings ([5a23a3c](https://github.com/r3dz4r/datapulse-my/commit/5a23a3c1d504c1c02d93db9408dc2b8639609758))


### Bug Fixes

* **ci:** align release checks with 412-dataset health ([1e4ea05](https://github.com/r3dz4r/datapulse-my/commit/1e4ea059b4193d3d11c51e5814b83dc61aed62cf))
* **cicd:** deploy root-title check matches the canonical 'DataPulse Dataset Register' ([1084449](https://github.com/r3dz4r/datapulse-my/commit/10844499ef200b77cfddc2f6b6e2fdfa8317d112))
* **cicd:** drop the removed dashboard-browser-facts marker from the release gate configs ([28d5ecb](https://github.com/r3dz4r/datapulse-my/commit/28d5ecb800bf8eb5639e41adcbecda838a941fc4))
* **ci:** persist health-only attestation plane ([81f0de8](https://github.com/r3dz4r/datapulse-my/commit/81f0de8a92cad926dcfaab486e9920a26ee7c352))
* **ci:** refresh chain head before Sigstore sign ([3c23ed8](https://github.com/r3dz4r/datapulse-my/commit/3c23ed8fec41ab50c655039f7287ce8489638c85))
* **ci:** retain hidden attestation files in upload ([fdc54c9](https://github.com/r3dz4r/datapulse-my/commit/fdc54c94e910f33226bf751c3c7ae6a343352c5e))
* **data:** align pricecatcher URL and KKMNOW test ([4e43204](https://github.com/r3dz4r/datapulse-my/commit/4e43204af62b9aee0a94ccab5debd617e62a9723))
* **data:** count multiline ST register CSV records correctly ([bba1bfe](https://github.com/r3dz4r/datapulse-my/commit/bba1bfeb52514035c456153143f7f682d2dd9d5d))
* **data:** probe ST MyEnergyStats through report protocol ([dffa2b1](https://github.com/r3dz4r/datapulse-my/commit/dffa2b1688b78685fa306bea298edabe11381ce0))
* **data:** unify manifest methodology_version to 2 ([a79bb08](https://github.com/r3dz4r/datapulse-my/commit/a79bb0882f4f79aec47befad199485e8755064e7))
* **deploy:** cancel stale health deploys in-progress and parallelise receipt signing ([347ff20](https://github.com/r3dz4r/datapulse-my/commit/347ff2089d32e31febf654a8588eeeb271e9d8a0))
* **mcp:** relax MET-weather freshness guard to accept honest source disposition ([083af97](https://github.com/r3dz4r/datapulse-my/commit/083af976d207119e408fd0e3d6f7ebc985a46e4c))
* **nav:** add chevron affordance + rounded dropdown panel ([bbb73d7](https://github.com/r3dz4r/datapulse-my/commit/bbb73d738805dc1692acbea981e85f807ea4c6bd))
* **register:** hidden filter rows were not visually hidden (display overrode [hidden]) ([2917195](https://github.com/r3dz4r/datapulse-my/commit/2917195e442b580b265099bd2b7c75121686880a))
* **register:** make the register nav self-contained so it renders without the external stylesheet ([627c3fc](https://github.com/r3dz4r/datapulse-my/commit/627c3fc5d8d3e6a7d038e650270645474f257439))
* **verify:** BNM stale-200 guard must not require every documented stale dataset to be stale right now ([d0ea6da](https://github.com/r3dz4r/datapulse-my/commit/d0ea6dab451c4735ed9a8be7f9ffa9667c636685))
* **web:** add a register-coherent documentation article template to datapulse.css ([2d2c32d](https://github.com/r3dz4r/datapulse-my/commit/2d2c32dec2823a5e76c47a794d63d16b2e4e61c8))
* **web:** unify doc-page typography onto the register's Inter theme in datapulse.css ([f7574f9](https://github.com/r3dz4r/datapulse-my/commit/f7574f98d539257dd258726abb9790ba4c1a07dc))

## [0.10.0](https://github.com/r3dz4r/datapulse-my/compare/v0.9.1...v0.10.0) (2026-08-29)


### Features

* **datapulse:** add Learn builder page ([08a0ddd](https://github.com/r3dz4r/datapulse-my/commit/08a0ddd50b0fa6822fa33d326661219e526df8f8))
* **datapulse:** canonicalize public website origin ([8708136](https://github.com/r3dz4r/datapulse-my/commit/87081368e395da6213f325bf1214b248bdea3e3b))
* **datapulse:** canonicalize www origin across source owners ([a2a5e0d](https://github.com/r3dz4r/datapulse-my/commit/a2a5e0d37d60d00f11b4f6c7304ef45360f3e4c0))
* **datapulse:** generate current-origin links and manifest schema ([75260e1](https://github.com/r3dz4r/datapulse-my/commit/75260e15284fe5d041eb12ded0bb8dfa01e8d78f))
* **datapulse:** generate trust verification landing page ([dff2420](https://github.com/r3dz4r/datapulse-my/commit/dff2420c439fe4d008a474c36e0c7a24a1764e83))
* **datapulse:** live evidence receipt and bounded register on landing ([e83f3c7](https://github.com/r3dz4r/datapulse-my/commit/e83f3c7bcae2663039cb295a810d10b1f667931a))
* **openwiki:** deterministic canonical-facts injector + 4 stale pages ([8ab904f](https://github.com/r3dz4r/datapulse-my/commit/8ab904f7145527aefb6a5d3251b96272b068781a))


### Bug Fixes

* **ci:** align served-surface verify with www-canonical routing; color prose to brand ([31253a8](https://github.com/r3dz4r/datapulse-my/commit/31253a8efed064ddab191f35674555d88a1aded3))
* **ci:** include /learn.html in release-invariant pages assertion ([a0bfa72](https://github.com/r3dz4r/datapulse-my/commit/a0bfa72659b0e381ef35e4881771701d43bb27a6))
* **ci:** non-blocking deploy when P6 signer lane is down (artifact_signed:false) ([b241916](https://github.com/r3dz4r/datapulse-my/commit/b241916a8005d6f63c314856b427b1a93e22494b))
* **ci:** preserve release proof across health-only deploys ([3e331b4](https://github.com/r3dz4r/datapulse-my/commit/3e331b45661d677806324b77fdc01779d68360c9))
* **ci:** smoke-test /dashboard surface in post-deploy invariants ([0cd1f70](https://github.com/r3dz4r/datapulse-my/commit/0cd1f70e7967d0aaef4aa305eecfa3638fac9347))
* **ci:** sync-aware post-deploy invariants and dual-plane path filter ([13fbb21](https://github.com/r3dz4r/datapulse-my/commit/13fbb2125a6949725ef65ccefbdfda698c4502c3))
* **ci:** update methodology + deploy-verify gates for shared-template refactor ([324a203](https://github.com/r3dz4r/datapulse-my/commit/324a20352dde1d431ab783dd2bcff4e5108d2f9b))
* **ci:** verify dashboard markers from /dashboard surface ([15ab351](https://github.com/r3dz4r/datapulse-my/commit/15ab351f514b88c6a8e0c5c9172eaadc74c7d472))
* **ci:** wait_synced release proof and legacy format gate ([1b992fc](https://github.com/r3dz4r/datapulse-my/commit/1b992fc9a6774704b50adceb9c3503208f178803))
* **crypto:** derive attestation artifact_signed from rekor witness presence ([d39bec0](https://github.com/r3dz4r/datapulse-my/commit/d39bec0064af22711f5c070cfc0945b574e718e5))
* **datapulse:** add google fonts to landing head and repair catalogue nav anchor ([d2f7fc1](https://github.com/r3dz4r/datapulse-my/commit/d2f7fc1a94a9c7ba5fd50f7e35bd348201f68ada))
* **datapulse:** register Learn page in discovery ([f2c79f2](https://github.com/r3dz4r/datapulse-my/commit/f2c79f2769fb06754cf4231e50853362e89f12d4))
* **datapulse:** remove NPRA Pro Paddle checkout from the public NPRA page ([2a52856](https://github.com/r3dz4r/datapulse-my/commit/2a52856992b8361e8fff30987c40d184770e864f))
* **datapulse:** render health-methodology field list as bullets and restore prose spacing ([9502ec7](https://github.com/r3dz4r/datapulse-my/commit/9502ec7370c472811b77bfbbcff2d89bbf53233f))
* **datapulse:** restore vertical rhythm + section separation in methodology prose ([2b7cc9d](https://github.com/r3dz4r/datapulse-my/commit/2b7cc9de8b94e917fac4ea87af3e3047c8dbfe53))
* **datapulse:** scroll methodology tables horizontally on mobile ([8cc6235](https://github.com/r3dz4r/datapulse-my/commit/8cc62351ea7cb234661bdf120b766886c36e110d))
* **datapulse:** wrap long inline code on mobile in methodology content ([d06ede7](https://github.com/r3dz4r/datapulse-my/commit/d06ede7fcfc75122c97796aed4c5481fc367ba0e))
* **deploy:** preserve Cloudflare trust plane after Pages retirement ([15cd464](https://github.com/r3dz4r/datapulse-my/commit/15cd464d1dc08f6b388545e6ba72340bb7d6dbd6))
* **headers:** use prefix paths and add /assets cache rule ([60d4500](https://github.com/r3dz4r/datapulse-my/commit/60d4500651262d86ee73c6c09fb345d9ddedba49))
* **openwiki:** merge inject and verify into one shell step ([bd13212](https://github.com/r3dz4r/datapulse-my/commit/bd132121c68b78db22b8bdeaec217037a3336e19))
* **openwiki:** neutralize forbidden claims in injector ([cba173d](https://github.com/r3dz4r/datapulse-my/commit/cba173d5605ed118f53e3beb0f29a472043861f5))
* **openwiki:** stop auto-firing on workflow file edits ([ce993e8](https://github.com/r3dz4r/datapulse-my/commit/ce993e84f2c5218399dcee6b4396f11ce1b6c3f0))
* **openwiki:** switch provider from openai-chatgpt (OAuth) to openai (API key) ([ecc84be](https://github.com/r3dz4r/datapulse-my/commit/ecc84bed5dedac27f0b667ef702b4da369affb43))
* **openwiki:** use gpt-5.6-luna (real model) instead of invented gpt-5.6-mini ([6cad556](https://github.com/r3dz4r/datapulse-my/commit/6cad55608b904a859092ec599c304d85ef0f1327))
* remove Google Fonts dependency from all HTML pages ([e744e89](https://github.com/r3dz4r/datapulse-my/commit/e744e89b39e3cbffeca7005805491ff489b627c0))
* **web:** make root the canonical landing route ([a2907a7](https://github.com/r3dz4r/datapulse-my/commit/a2907a794fd571a2a65516ea3a709ed2d71fc2aa))

## [0.9.1](https://github.com/r3dz4r/datapulse-my/compare/v0.9.0...v0.9.1) (2026-08-20)


### Bug Fixes

* **ci:** use github token for anchor attestation ([#20](https://github.com/r3dz4r/datapulse-my/issues/20)) ([83fa749](https://github.com/r3dz4r/datapulse-my/commit/83fa7499845552e7f75939f7f44afafd57f869d1))
* **nginx:** correct MCP vhost hostname ([#19](https://github.com/r3dz4r/datapulse-my/issues/19)) ([1fbe7db](https://github.com/r3dz4r/datapulse-my/commit/1fbe7db4483c1b9c1ebb80c3a703dec6439590ae))

## [0.9.0](https://github.com/r3dz4r/datapulse-my/compare/v0.8.0...v0.9.0) (2026-08-18)


### Features

* **attestation:** publish real Ed25519 key registry + first daily digests ([05081da](https://github.com/r3dz4r/datapulse-my/commit/05081da271dabc632ea3dbb804ca16ea13839f2c))
* **attestation:** signed probe attestation chain + trust_verdict + verify_attestation (the alpha) ([e27b1e8](https://github.com/r3dz4r/datapulse-my/commit/e27b1e82d1bf58c8300f42b53af02e11ad4d816d))
* **drift:** add schema/content drift detection, expose via MCP ([280ddef](https://github.com/r3dz4r/datapulse-my/commit/280ddefaa96b5ca1d0e4a94fc013fe8fa4db2d00))
* **embed:** self-heal changelog-strip in docs/index.html ([d7c9381](https://github.com/r3dz4r/datapulse-my/commit/d7c9381a49151b8925217025502661965dc33a3a))
* **evidence:** evidence receipts + verify_evidence live check — completes trust-layer moat plan ([c01aaf0](https://github.com/r3dz4r/datapulse-my/commit/c01aaf0f88811b27ca7b0176a3f81913eb730a90))
* **generator:** own MCP inventory in llms.txt, README.md, agent.json, docs/mcp-deploy.md ([b39e728](https://github.com/r3dz4r/datapulse-my/commit/b39e728c0a67b06bb2985133dfdd61e92c34a3bc))
* **mcp:** observability foundation — per-buyer JSONL usage sink + usage_summary tool ([4ee851a](https://github.com/r3dz4r/datapulse-my/commit/4ee851a5847ad198179d2cfd8acae2a1edb41900))
* **mcp:** polish tool descriptions and publish score ([79f586c](https://github.com/r3dz4r/datapulse-my/commit/79f586c62e377835b3c027061d1b6475e47e8ec0))
* **methodology:** self-healing page — extract from code, keep prose ([babc03b](https://github.com/r3dz4r/datapulse-my/commit/babc03b9e5c04eeaf18df34e9f409d2ced3c51c9))
* **nav:** self-healing site nav from assets/site-nav.html partial ([8b4877f](https://github.com/r3dz4r/datapulse-my/commit/8b4877fe05602b37eebc391f81f6023a08003cf1))
* **reconciliation:** cross-source duplicate detection + MCP exposure ([2aba9ec](https://github.com/r3dz4r/datapulse-my/commit/2aba9ec869a613c1eaa5b60e7a4310db3e666f4b))
* **reliability:** expose reliability scoring — find_unreliable + min_reliability filter + resource ([9b6b732](https://github.com/r3dz4r/datapulse-my/commit/9b6b7323cad834160962aeaae757524f724f3d6e))
* **scoring:** methodology v2 — missing-signal weighting + reference cap ([be3fcae](https://github.com/r3dz4r/datapulse-my/commit/be3fcae5d38389907358b55694f95a83ae0d0e3c))
* **scoring:** methodology_version 3 with explicit component availability ([57002f1](https://github.com/r3dz4r/datapulse-my/commit/57002f1fcd085203d27185ea786651aaf0ce54c3))
* **theme:** uniform prose typography across all pages ([6b61e1c](https://github.com/r3dz4r/datapulse-my/commit/6b61e1cb915eb324a2771ad0ebacee68a8193a24))


### Bug Fixes

* **ci:** bind DATAPULSE_ATTESTATION_PRIVATE_KEY_FILE secret to deploy step ([d8af2f1](https://github.com/r3dz4r/datapulse-my/commit/d8af2f1871143170963ab4e707c7f7327814e2da))
* **ci:** copy .attestations/ to _site for chain_head.json access ([ada4ca1](https://github.com/r3dz4r/datapulse-my/commit/ada4ca1f16620b1fd268b8d10781b7c47930188c))
* **ci:** deterministic-safety-net green — archives dir + history fixture ([eaab5a6](https://github.com/r3dz4r/datapulse-my/commit/eaab5a608336ea752e6676430eec93869bb486d8))
* **ci:** freshness workflow checks pipeline-liveness, not data freshness ([2c68852](https://github.com/r3dz4r/datapulse-my/commit/2c6885247c3c3daf1af6fcf35e4d3129b42fc07f))
* **ci:** release-please concurrency block — cancel in-flight runs on new push ([aa72932](https://github.com/r3dz4r/datapulse-my/commit/aa72932781fc66ce7d759f868ba89d75c32caa1f))
* **ci:** use GITHUB_TOKEN for attestation anchor injection ([677218e](https://github.com/r3dz4r/datapulse-my/commit/677218e49efe4f7b15748753bb5b6fe99be7b151))
* **ci:** wire DATAPULSE_ARCHIVES_DIR through harness + defensive generate.sh fallback ([36ce9e6](https://github.com/r3dz4r/datapulse-my/commit/36ce9e6d23018454280a0346b444fa91f6c87317))
* **ci:** write the attestation key to a temp file before gen runs ([eaa2cc2](https://github.com/r3dz4r/datapulse-my/commit/eaa2cc2cc83589864958e44a82eeb26a1902fbea))
* **dashboard:** clarify ODIN [#1](https://github.com/r3dz4r/datapulse-my/issues/1) claim with freshness gap framing ([0af9882](https://github.com/r3dz4r/datapulse-my/commit/0af98825022d4e8aec66e790eda821add6dce951))
* **generator:** substitute dataset count in agent.json description ([e85e6c4](https://github.com/r3dz4r/datapulse-my/commit/e85e6c43d0f4ef710a11f8f9d0cd953dcce2d478))
* **health:** audit + reduce 32 unknown-freshness to 0 ([371bf43](https://github.com/r3dz4r/datapulse-my/commit/371bf432d8ac18df3bd5ed7ab4d12e1c5f0f6096))
* **invariants:** include tool annotations in MCP expected_tools ([988f29d](https://github.com/r3dz4r/datapulse-my/commit/988f29db77c2c92d82d9d5624854c588f5b86a20))
* **llms.txt:** correct tool count 15 → 16 in prose paragraph ([d48f3cb](https://github.com/r3dz4r/datapulse-my/commit/d48f3cbfa0a0fb7df3196475feb00d8bf66aed67))
* **mcp:** serialize tool annotations into mcp.json; add PRIVACY.md ([16cfe7b](https://github.com/r3dz4r/datapulse-my/commit/16cfe7b1b83e966130a4738d3834046362bf2853))
* **methodology:** defensive timer read for CI / non-systemd environments ([40fdc81](https://github.com/r3dz4r/datapulse-my/commit/40fdc816f2f81050dc7d645c962a7ef9ecece6a7))
* **methodology:** render with shared datapulse.css + site-nav ([2f1956f](https://github.com/r3dz4r/datapulse-my/commit/2f1956f8b09311a8f169c63a26f6318f3a45390f))
* **migrations:** trim-history single-pass partition (was O(n²)) ([5ad1225](https://github.com/r3dz4r/datapulse-my/commit/5ad1225bad91bc0019718c911ea5b0838728de5a))
* **nav:** eliminate wrapped-row gap between nav links on mobile ([1aa7578](https://github.com/r3dz4r/datapulse-my/commit/1aa75782c91cea85c58dc2fa79f934bc5d5bfa93))
* **telemetry:** add attestation-score to allowed stages ([38bb5dd](https://github.com/r3dz4r/datapulse-my/commit/38bb5dde5bfea27113867ef662fb0617b0356a05))
* **workflow:** suppress Pages deploy on heartbeat-only pushes ([d15dda2](https://github.com/r3dz4r/datapulse-my/commit/d15dda20292479a94ca81db053ac1055f2b88615))

## [0.8.0](https://github.com/r3dz4r/datapulse-my/compare/v0.7.0...v0.8.0) (2026-08-15)


### Features

* **attestation:** publish real Ed25519 key registry + first daily digests ([cf738fd](https://github.com/r3dz4r/datapulse-my/commit/cf738fd506ad20e998011b20d02ef6a22b6676fe))
* **attestation:** signed probe attestation chain + trust_verdict + verify_attestation (the alpha) ([11ec455](https://github.com/r3dz4r/datapulse-my/commit/11ec455b2ca24bce91398159ff1f991aac4cc509))


### Bug Fixes

* **ci:** bind DATAPULSE_ATTESTATION_PRIVATE_KEY_FILE secret to deploy step ([5d60a56](https://github.com/r3dz4r/datapulse-my/commit/5d60a56b8f304b504c6849a393d55fbe2100df25))
* **ci:** copy .attestations/ to _site for chain_head.json access ([a55b3ad](https://github.com/r3dz4r/datapulse-my/commit/a55b3ad0995ced853960529a02f4be93275e74dd))
* **ci:** write the attestation key to a temp file before gen runs ([77f42a7](https://github.com/r3dz4r/datapulse-my/commit/77f42a79b5090a41a0b841cb4b704e7d690ab439))

## [0.7.0](https://github.com/r3dz4r/datapulse-my/compare/v0.6.0...v0.7.0) (2026-08-15)


### Features

* **evidence:** evidence receipts + verify_evidence live check — completes trust-layer moat plan ([8fbc66c](https://github.com/r3dz4r/datapulse-my/commit/8fbc66c9baccb49253dc75e7fe1e150a0251803f))
* **reconciliation:** cross-source duplicate detection + MCP exposure ([b00fd1a](https://github.com/r3dz4r/datapulse-my/commit/b00fd1a0fb669443c4ad36e9b08881e615326b42))
* **reliability:** expose reliability scoring — find_unreliable + min_reliability filter + resource ([105e178](https://github.com/r3dz4r/datapulse-my/commit/105e1786d199d2fc10ccf80153cc1fc22b177989))

## [0.6.0](https://github.com/r3dz4r/datapulse-my/compare/v0.5.0...v0.6.0) (2026-08-15)


### Features

* **anomaly:** calibrate detection — 12/14 rolling tolerance + strict &gt;3x cadence fallback ([e1cfab3](https://github.com/r3dz4r/datapulse-my/commit/e1cfab3fe6e4ea96060aa30e7de7268f67450da6))
* **drift:** add schema/content drift detection, expose via MCP ([859b1bd](https://github.com/r3dz4r/datapulse-my/commit/859b1bd0760f9f063a6ab45e93a15bda1380f048))
* **mcp:** expose anomaly detection — find_anomalies tool + datapulse://anomalies resource ([de3f084](https://github.com/r3dz4r/datapulse-my/commit/de3f084add4e0e3a087edfd5ee208eb3d3fa88c4))
* **trends:** add dataset trend tracking + reliability scoring, expose via MCP ([5706ca6](https://github.com/r3dz4r/datapulse-my/commit/5706ca6a1ed698dc08b0cc1ee35af2972e41763a))


### Bug Fixes

* **docs:** add find_anomalies to llms.txt tool table ([a36ccd9](https://github.com/r3dz4r/datapulse-my/commit/a36ccd97f334415ece0fdc62542938286455d800))

## [0.5.0](https://github.com/r3dz4r/datapulse-my/compare/v0.4.2...v0.5.0) (2026-08-15)


### Features

* **catalogue:** add 4 legal advisory datasets (JBG) to manifest ([fc23623](https://github.com/r3dz4r/datapulse-my/commit/fc23623757b792f70205b2f8bbb86f73a27c057c))
* **catalogue:** generate artifacts for legal_advisory datasets ([a9ad153](https://github.com/r3dz4r/datapulse-my/commit/a9ad1533a10a81f0ad7fd97b34ff3176b668d440))


### Bug Fixes

* **catalogue:** add expected_record_count to legal_advisory entries ([2abe022](https://github.com/r3dz4r/datapulse-my/commit/2abe0228db02996a943b5b2af397b59fd82d4e92))
* **catalogue:** register jbg custodian (Legal Aid Department) ([9481d4c](https://github.com/r3dz4r/datapulse-my/commit/9481d4c540078b687463bf8e652d3be152e7b137))
* **dashboard:** regenerate embedded data + filters for 389 datasets ([4f43b75](https://github.com/r3dz4r/datapulse-my/commit/4f43b75796aa08c5b60b1788a080bf5a91545aa2))
* **mcp:** regenerate mcp.json with 389-dataset descriptions ([5dd028d](https://github.com/r3dz4r/datapulse-my/commit/5dd028d900bb228e57ecd1491a82917d2caf7dbc))

## [0.4.2](https://github.com/r3dz4r/datapulse-my/compare/v0.4.1...v0.4.2) (2026-08-15)


### Bug Fixes

* **mcp:** _fetch_json follows redirects so tools survive DATA_BASE drift ([bf303d7](https://github.com/r3dz4r/datapulse-my/commit/bf303d7792dc8ad4a334d002b523570ecc33bb77))

## 2026-08-06

- Repaired the manifest schema and agent-discovery contracts (`c2aac5c`).
- Wired README summary generation into the 15-minute service source and made
  the summary match the current health snapshot (`606d0bb`).
- Regenerated the JSON-LD catalog with 122 dereferenceable dataset URLs and
  expanded the dashboard graph from 50 to 122 objects (`1b7359b`).
- Regenerated the entry-point and operational documentation from live sources.

## 2026-08-05

- Added dynamic PriceCatcher URLs, CSV/parquet row-count handling, failed-probe
  preservation, and more reliable browser polling.
- Added the README trust-summary generator and initial Pages invariant gate
  (`f618bba`).
- Corrected BNM 1700 freshness handling and made the dashboard display the
  declared MYT publication time (`0dc0712`).

## 2026-08-04

- Added 30 GTFS feeds—16 static and 14 realtime—bringing the catalog to 122
  datasets (`1eb668f`).
- Added namespaces, tiered `--due` probing, JSON-LD, agent discovery files,
  Plausible analytics, and deploy-on-health-workflow completion.
- Distinguished stale data from missing freshness evidence and restored the
  browser-dependent status for browser-only sources.

## 2026-08-03

- Expanded coverage from 13 to 92 datasets across economic, demographic,
  health, utilities, transport, and government-open-data sources.
- Replaced blanket health claims with the eight-status trust taxonomy
  (`0659220`).
- Deployed the read-only MCP service and added adoption issue/PR templates.

## 2026-08-02

- Added the health probe, weekly fallback workflow, badges, RSS feed, samples,
  embedded-data dashboard, GitHub Pages deployment, and agent-ready index.
- Added MET Malaysia, DOE browser-backed sources, iDengue, and initial OpenDOSM
  datasets.

## 2026-08-01

- Added PriceCatcher and four BNM publication-time datasets, growing the
  initial catalog to seven datasets.
- Added the scheduled OpenWiki refresh and corrected the fuel-price schema.

## 2026-07-31

- Created the repository, manifest, contribution model, licence, and the first
  `fuelprice` and `eperolehan-diklankan` health records.
