# Lajur #125 — RELEASED UI only, 17 December2026 WIB

**Active commit:** `71b940365d61776763bc762806493c626e94290d`  
**PR:** [#125](https://github.com/hadimulyautama/lajur/pull/125)  
**Deployment:** `1e3d375d-d464-4ff0-8896-1462e82b5823` SUCCESS on existing lajur-beta/accounting.  
**URL:** https://lajur-beta-lajur-pg187-build-qa.up.railway.app/

## What shipped

Nine audited presentation files: consistent route heading/breadcrumb and real-parent Back behavior; purchasing stage navigation/current labels; wrapped Pembelian Aset stages; React report location and scoped return to a filtered Laporan catalogue. Ordinary roots retain no fake Back. Keyboard access, cancel/recovery controls, desktop and narrow layouts are preserved.

This is an **UI release**, not the25-concurrent-read performance fix. All runtime files outside those nine presentation paths—including web.py, metadata reader, SQL, Rust/business services, financial writers, permissions and session logic—are byte-identical to #124. Schema0076/database deployment unchanged; no migration, settings, volumes or operational transactions altered.

## Exact binding and checks

Candidate `85b492abbe398ceea692fc329a06b015ec64a5c0`, tree `8135c9405333cacc6d78bfaf3ccd40a1b90a9e1d`; normal private merge `71b940365d61776763bc762806493c626e94290d` has that same tested tree. Official branch/PR gates were inspected without admin bypass.
- [49862968361](https://github.com/hadimulyautama/lajur/actions/runs/49862968361):685 selected units across57 files SUCCESS;96 actual-presentation and42 compiled UI checks SUCCESS.
- [49862968378](https://github.com/hadimulyautama/lajur/actions/runs/49862968378): receiving/purchasing frontend recovery and boundary-business SUCCESS.
- Pinned Node22 frontend, TypeScript/Sass/Vite; Chromium1366/360/390, light/dark, loading/empty/error, tab/Back/keyboard and filtered-return delta. No full CI.
- Final compiled proof records actual checkout candidate separately from GitHub event merge SHA; original exact UI/helper proofs reused when unchanged.

## Official rollout and runtime

Single staged patch `e156be46-c0b7-4cae-b7dc-3cbc449ab474`: only existing web source.commitSha43119d3→71b9403. No unrelated/destructive/DB changes. Applied once after inspection, workflow commitChanges/accounting/patch; subsequent readback confirmed active pin, SUCCESS, no staged/pending work. Existing PostgreSQL deployment298feac5 remains untouched.

Railway browser verifier7838ad96 and asset verifier18f504ae resolved VERIFIED. The available follow-up tool returned “Verifier is verified” rather than starting another check; receipts retained in JSON. Browser confirms real login password/submit controls; script confirms health200 and exact SHA256 of three compiled report/receiving assets.

Four startup workers (recurring, prepaid, biaya, aset) each scanned2eligible roles,2health updates,0selected/committed/failed/errors/conflicts/health_errors, timed_outFalse. This proves a successful scan, **not** due posting.

Observed edge smoke: login200/28ms; health200/4115ms; three compiled assets200/3–38ms. These are individual checks, not p95 or comparable workload measurements. The slow health sample is retained; no claim that latency improved.

## Limits, unresolved performance and recovery

Hosted changed business pages were not checked after login because an authenticated browser was unavailable. No request for another login or use of operational transactions. Synthetic Chromium is not physical Safari/iPhone proof.

The failed scalar fingerprint component was forward-excluded together with its tests; all test definitions/source/history and run49845256684 remain preserved under perf128/held and prior commits.3/50→7/50 held content at25concurrent reads remains FAILED/UNRESOLVED, not waived or passed. No rejected web/admission change was applied or retried.

Rollback is application-only to #12443119d3 on unchanged schema76; do not restore or overwrite a database. No rollback was needed/performed. Existing automatic sidebar/session behavior remains.

Official synthetic jobs cleaned their owned HTTP/build containers; no new local or Beta fixture created. Prior native PG fixture cleanup remains reused. Evidence artifact17029852365 is retained for3days; numerical/runtime/manifest proof is committed privately here.
