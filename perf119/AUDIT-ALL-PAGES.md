# Performance audit119 — source coverage and evidence boundary
Candidate c1a00b30f66e3f899f121b67ce51565709de80d2; base118 1be3841dfd593ca3749d64b344afa81ea44a1a2e. Private repo only. Schema0076 unchanged.

## Coverage
The census inventories all329 Python modules,2962 functions,1088 static SQL source sites,111 frontend and99 Rust sources. It registers501 routes under the audit feature configuration. There are283 non-API GET paths; aliases, status and choice endpoints are included, so this is not283 unique screens. The module inventory has352 GET registrations in65 direct handler files including API/aliases; deepest UI path6/API7. Runtime fixture registration/coverage is reported separately in each matrix; source registration is not browser or runtime verification.

Lists, detail, edit/delete confirmation, print, status, choice/filter endpoints and their shared read dependencies are in scope. The native matrix follows internal read links and tabs only; it never submits a financial confirmation or mutates hosted data. Cases without a genuine source document, required input, status or role remain explicitly unverified. No claim of every historical state, browser, production data volume or all-page SLA is made.

## Confirmed findings and implementation
|ID|Source/function|Cause|Change|Evidence/status|
|--|--|--|--|--|
|119-META|catalogue_reads118._query/fill; catalogue_grouped119.grouped|Repeated correlated aggregation/CTE scans for31 metadata scopes|Materialize per-scope serialized aggregates once; deduplicate trigger membership with UNION; retain JSONB fallback and exact hash/order|Two-tenant31-hash parity and EXPLAIN ANALYZE probe49750445748:1686.954/1687.277ms→505.618/510.254ms. Partial probe passes; that overall run failed later at a fixture transaction precondition. Final HTTP benchmark pending.|
|119-PREVIEW|penjualan47_preview._Preview|Repeated metadata reads within one rollback-only RR preview|Exact allowlist reuse only within owned transaction; clear/disable on unlisted operations/savepoint boundaries; rollback and close always|12 algorithm checks+5 existing boundaries. Run49746697050 single shipping edit6098.270→2116.878ms,274→67 external SQL calls; not p95.|
|119-ASSET-PROOF|aset_susut_posting.journal_proofs; aset_susut_koreksi.apply_reversals|Header/number and leg reads for each journal|Two bounded ANY-array reads, unchanged scalar proof cardinality failure and exact header/leg/source checks|120 real canonical journal proofs240→2 reads with identical hashes; tenantB sees zero. This is proof-reader parity, not fabricated positive depreciation posting.|
|119-ASSET-GET|pembelian_aset65_web.detail/edit/duplicate/finance_get|Document existence/options reloaded through different snapshots|One RR/RO document+supporting choices snapshot before rendering; final fresh session guard retained|7 targeted contracts; final populated native HTTP matrix pending.|
|119-BANK|rekonsiliasi_bank_api.review|Evidence, period and remaining allocation queries per pair, up to50|Validate shape, batch evidence/journal/date/used-capacity queries; same RLS, active/cancel predicates and error ordering|9 targeted invariants. Existing company/bank and company/journal/ordinal indexes already available. Native50-pair HTTP/parity gate pending.|
|119-ASSETS|frontend_assets.artifact|8-slot LRU smaller than9 explicit entry names plus default alias, causing repeated immutable manifest/file hashing|16-slot immutable-artifact metadata cache; unchanged paths/content/headers|2 complete sweep/traversal checks. No tenant/balance cache.|
|119-PREPAID|biaya_dimuka_web.hold|One period RPC per actual recognition date, up to121 including payment|One date-array period read with duplicate dates removed; original payment/recognition order and first closed/unavailable error kept|3 new independent long-plan/error-order checks. Native49760890684121-date parity on two principals; real detail/edit/delete HTTP200, one period read; canonical facts unchanged; fixture removed.|

## Other source review dispositions
Most static loop hints are cursor/list/dict comprehensions with one execute, constant metadata capability loops, bounded account categories, or intentional paged historical evidence batches, rather than a query per rendered row. Reviewed examples: conversion listing, DP/shipping listing/history, expense print version and journal-number resolution, bank history/source links, recurring-tax choices, prepaid/recurring status batches. Import and financial writer loops retain their business checks; they were not rewritten as read optimizations.

The Rust DAO/repository path retains the public versioned facades, bounded transport, tenant identity and server-owned transaction orchestration. Canonical report SQL retains posted ledger/cutoff, complete totals, unmatched cash provenance and same-snapshot pagination. A financial report may intentionally aggregate the entire authorized history; it is not equivalent to a routine20-row list.

## View/index decisions
No persistent view, materialized balance, summary table or index is added in this candidate. The measured metadata bottleneck is repeated processing of materialized catalogue data, not a missing index on a business table. A normal view does not materialize this work.
Bank allocation composite indexes already cover the predicates, so adding duplicates is not justified.
The earlier200k-row temporary journal-order probe is not accepted as a canonical/RLS index benchmark.
Large-ledger ordering/deep OFFSET, asset-list status/balance LATERAL before LIMIT, and report-source correlated classification remain scale-plan questions. They are recorded for representative canonical/RLS profiling; no improvement or index necessity is asserted without that evidence. No stale accounting cache/invalidation shortcut is introduced.

## Gates, reuse and limits
Mandatory targeted CI49761072652 passed951 tests in83 selected groups; unchanged sales UI browser suite skipped. No full CI.
Prepaid delta source feec67c3 matches c1a00b30 product; its extra files are QA only. Broader native source bcc49a1f matches all product changes except the separately verified prepaid delta. Test-fake transport changes preserve old closed-period/source/number/actor assertions.
Native49755376338 compiled but hit its20-minute job limit before a complete runtime result. Cleanup succeeded. Its nonexistent partial results are not treated as passes. Diagnostic timing/log streaming changes are private on diag/source120-owned-tls, not deployed product changes. Native49759532055 is the pending bounded rerun for unfinished measurements; no previous successful suite is intentionally rerun except mandatory current-artifact gates.

Rollback application to118 is schema-compatible; no data restore/migration is needed. Before rollout check current live SHA, pending operations and exact one-service non-destructive source diff. Verify terminal Railway SUCCESS plus runtime SHA/health/assets/worker scans. Hosted write fixtures and full CI are prohibited. Monitoring sample is sparse and not a regression/SLA proof.
