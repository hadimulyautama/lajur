# #124 measured scope and release decision

Product 02061171b7f6f5337885a5156c9fe21cff26c42c, tree 38fa40f7d9688787bf6480895767a6975a5b6a15; [matched run49838454847](https://github.com/hadimulyautama/lajur/actions/runs/49838454847) source 19c90b2be1fee9bbf817d1e9e3c88b705a2d0747. Runtime blobs match product; actual previous Book module and previous metadata fill/registry implementations form the #123 baseline. Same 83110 canonical journals, two companies, four routes/80:20 principals, combined .5CPU/500MB, cold/warm ABBA.

## VERIFIED within scope
At ten concurrent virtual reads, 40 observations per variant: all expected records/valid empty states complete, no held content for either variant. p50 baseline7712.130→candidate6266.780ms; p9514184.478→9082.067ms (35.97% lower); max14312.500→9582.337ms. Phase CPU 19.025327→14.527456s (23.64% lower). Temp bytes20774912 per phase unchanged; connections3–4 remain; query ranges include31–45 (extra cheap stamp checks, not a claim of fewer queries). Baseline warm metadata330 memory.max events; candidate warm0; total resource peak499998720bytes, OOM/kill0. These are cgroup observations, not a general OOM diagnosis or Railway billing/resource guarantee.

Cold ten: both0/10 held, p9521793.410→9167.014ms. Sequential20 each: both0 held, p95913.911→514.877ms. Descriptive small samples, not SLA confidence. Every candidate warm phase improves vs adjacent comparison; failed prior run remains retained, not overwritten.

Native ASGI actual Book pager first576.655ms, next597.755ms (content-ready575.163/596.761). Page1 last running balance100000020 equals page2 carry100000020; page2 last100000040. First-page/actual link/page2/progressive-panel passed. No browser paint, network RTT, Rust report or real TLS claim.

## Explicit remaining limit
Exploratory25 concurrent virtual reads:1/25 held, Book SUMMARY_SQL c89c2700b1619fa1619f7f385aeace0b6c56a2c8fd8d41774e31e5a07e86f513, SQLSTATE57014; p9521008.508ms. Ramp stopped;50/100 not run. No equivalent baseline25 measurement, so no before/after claim for25 and no claim that this is a new code regression. Larger/mixedmillion-row volume remains unproven. Follow-up must optimize summary/query/connection load; do not describe performance under all busy workloads as complete.

## Release rationale and boundaries
The current app-only slice reduces first-page Book work and coalesces eligible cold metadata fills, with bounded timeout/fork fallback and original validators. The authorized staged performance approach permits shipping this measured ten-read improvement separately from the unresolved25-read summary limit. Required targeted CI49838273051 passed100 units; new native cohort49837668337 passed; previous Book14parity/5independent/RR/physicalplan proofs reused, unchanged epoch120 boundary proofs reused. No fullCI, new index/view/DDL/grant, business writer or data changes. Sidebar/sessions and schema0076 remain. App-only rollback to live#12308bf2e82; no database restore. All this run's owned fixture/volume and image cleanup passed. This document is measured candidate evidence, not proof of deployment. Runtime release must be verified separately.
