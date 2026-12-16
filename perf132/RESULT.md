# SUMMARY132 result — native verified, performance release HOLD

Private [#126](https://github.com/hadimulyautama/lajur/pull/126) remains draft at `8aa2210d4aa3f9eeeb039561dcb59778bb577f7a`. Beta#125 `71b9403` unchanged. [Native run49866515564](https://github.com/hadimulyautama/lajur/actions/runs/49866515564) SUCCESS is not a claim that performance is solved.

## VERIFIED
-16 independent public-writer/type/precision/zero/archive/tenant oracle checks, rolled back.
-26 large-fixture summary row/total parity checks;8 real EXPLAIN ANALYZE/BUFFERS plans, exact83110 journals/two companies.
-Actual ASGI full/panel/pager carry checks pass; product95 selected units pass. Existing DETAIL and UI proofs reused.
-At25 concurrent requests, both variants0/50 incomplete/error responses; final candidate fixture/volume/image cleaned. No Beta writes, schema or workflow changes.

## Mixed performance, not a causal fix
| Metric | Baseline | Candidate |
|---|---:|---:|
| p50 content-ready ms |15794.555|16115.53|
| p95 content-ready ms |17902.672|17596.299|
| p99/max ms |18199.106|17685.677|
| Complete/error at25 |50/0|50/0|
| Combined phase CPU seconds |17.931276|17.040346|

p95 improved only1.71%; p50 worsened2.03%. SUM plan timings show alternating~50ms gaps consistent with quota throttling, without per-plan CPU attribution, so do not cherry-pick83→26ms as a stable serial win. Captured SUMMARY slow-query samples increased1088→1515ms mean; samples are thresholded and not a complete wall-time attribution. Current baseline did not reproduce historical3/50 timeout, so no assertion that the rewrite fixed it.

At50 exploratory requests candidate11/50 failed/incomplete, p9539571.82ms. Ten faults are identity pool lease timeouts (fresh session/principal), one is SQLSTATE57014 while resolving journal source numbers.100 was not run. These are two-principal virtual requests, not50 real people; combined0.5CPU/500MB is not hosted topology.

## What the plan actually says
SUMMARY uses the existing tenant/account value index, one bitmap heap scan, one journal hash/seq scan and one aggregate. No repeated per-row subquery/CTE materialization, no SUMMARY temp spill, and no new index evidence. Each role's summary processes63114 or20001 joined rows. Exact aggregation inherently reads qualifying history; numeric casts alone are not established as the main cost.

All ABBA phases average~0.5CPU at the configured limit. Memory approaches the500MB limit; max events occur, but OOM/kill and lock-wait counters remain0. Do not label this OOM. The repeated structural registry SQL `1a6fdbb5...` is the largest captured slow-SQL bucket (50 calls/variant,53.25s vs70.79s accumulated overlapping SQL time); this is not end-to-end latency or permission to retry the failed scalar/admission proposals. An identified timeout location need not be the dominant cause.

## Decision
HOLD #126; preserve full evidence including disappointing/mixed measurements. No merge/deploy or claim of fixing25-read reliability. A new authorized investigation can use the evidence to isolate shared identity/check cost, without modifying rejected web/admission/cache paths. The independent Utang UI handoff is queued separately, not mixed into this SQL candidate.
