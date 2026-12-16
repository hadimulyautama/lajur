# PERF136 — Jurnal Umum narrow page-key read hypothesis

Status: PRIVATE experiment, not a released fix. Runtime base is Beta127 de47b740961d0a3d24329bf6a5f2ce073f7ec408. #126 and all identity/auth/admission/host changes are excluded.

## Evidence and hypothesis
The unchanged jurnal_umum.py blobea378112a13e6fdf73006f0c149de73f3ae9f433 is identical in122 and127. GENERAL_SQL default21-row hash9f95d431f272bd6d9d78fb864cf99c87c1ad9fe11854f6f9e0d533e6ccd02ee1 is the largest accumulated mapped non-auth business slow-SQL bucket in stored132 baseline(20.343s/24 captured samples over100ms). This is elapsed execution time, not a server CPU ranking; structural readiness costs and shared CPU contention remain separate.
Stored124 RLS plan on63118 tenant rows: first20.749ms; deep82.577ms, width66 sorting all journal fields,5072KB external merge,634/636 temp blocks. Source unchanged so plan evidence is applicable, but current measurements still required.
Only GENERAL_SQL changes: choose id,company,posted timestamp for the exact existing ORDER/LIMIT/OFFSET, then join the journal using BOTH company and id to fetch date/reference after paging. All remaining joins/payload/columns/RLS are identical. Candidate21-row hash754d78e37a2ee72adb82a1fc0b5cfa936705fb18cc002ede6101beb6826f5ba3. No cache,index,view,DDL,writer,filter,permission,timeout or navigation change; Book carry unchanged and prior proof reused.
This may reduce sort width/temp work; the added PK lookup may cost more. No performance gain or identity-timeout fix claimed until measured.

## Official route and one bounded targeted job
Existing diag/perf-scale124 at848df790ab513707d10a2e484051498166b6f344, prior49879854065 complete/clean.49 workflow trigger headers checked: only scale124 push matches this branch. The workflow06556722... and host28f9af17... are not changed; no full CI/new runner or service.
Reuse canonical83110 seed and same two tenants, same2CPU preparation/.5CPU500MB measured budget. No profiler; previous perf135 observer is not executed. No126 query, auth/session/identity_pool118 edit or new control. Existing fixture-only callbacks remain the same.
One new journal136 helper: preflight literal-only diff/hash; public-writer manual original/correction/reversal fixtures; two-tenant parity at10/20/50/100,first/next/deep/last/empty pages; independent canonical IDs/order/payload/123minor-unit oracle; same RR snapshot during committed append and new-snapshot visibility.
Then sequential ABBA10 SQL samples(first/deep),8actual EXPLAIN ANALYZE BUFFERS TIMINGOFF plans, shared cgroup CPU; no blind DDL.
Actual ASGI four-route mixed ABBA20 at5concurrency with identical warm-up: changed journal pages plus unchanged manual/Book controls. Measure complete content,query/connect counts,CPU,p50/p95. This is a new delta check, not repeating the prior50 identity diagnosis or full business/UI suites. Readiness/auth decisions stay fresh and unchanged.
A diagnostic job success is not automatic release acceptance. Require parity/independent oracles, no candidate content errors, measurable work/performance reduction and no meaningful regression before a private product PR/required checks. If evidence is mixed/negative, HOLD and stop this experiment rather than tune controls.
No claim about100real users,1M/10M scale, Rust reports or general production capacity.

## Recovery / cleanup
App-only rollback to127 with unchanged schema76. No database restoration or migration.
Existing run-labelled host finally and always cleanup must remove this run container/volume/image, including on failure. Save exact proof; source fixture definitions/evidence retained. No Beta test writes/load,quota/access/cost changes, Jurnal sidebar or denied path.

## Fixture correction after first attempt
Run49887484771/job153739217693 failed before SQL parity/plans/timing because synthetic Ubah sent a blank number (22023). Canonical0035 auto-assigns only on Buat; Ubah requires retaining a nonempty existing number. No validator/control/product changed. The fixture now copies first.nomor for edit. It also refreshes the existing exact canonical expected-row census after public-writer edge fixtures, avoiding stale expectations. Initial preflight/seed evidence retained; no candidate performance result from the failed attempt. Both cleanup steps and exact container-volume removal receipt passed. Runtime candidate/helper SQL hashes remain unchanged. A new owned fixture is necessary after cleanup; no previously passed business/UI suite is repeated.
