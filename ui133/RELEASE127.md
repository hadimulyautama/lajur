# Lajur127 — RELEASED independent supplier-debt navigation

17 December2026 WIB. [PR127](https://github.com/hadimulyautama/lajur/pull/127) merged `de47b740961d0a3d24329bf6a5f2ce073f7ec408`; candidate `646c1504ec458744694491b9ae3598808a577cfb`, tested tree `d4f2dd2e0a467caf2455bfdf2529342a029882c8` matches merge tree. Existing Beta web deployment `f10e0d4f-ba0a-461c-96e3-4fd2af2a19f1` SUCCESS, exact source pin confirmed. No pending/staged work. URL https://lajur-beta-lajur-pg187-build-qa.up.railway.app/

## Change
Remove Utang Pemasok from operational Pembelian stages and procurement navigation on the report page. The report remains in Laporan at the same /pembelian/utang URL; descriptors, filters, role checks and data unchanged. One runtime file only: pembelian_navigasi67.py. All other stages/gates/native links retained. No frontend, web.py, ledger/query, financial writer, session, schema, workflow, database or environment flag change. Held performance126 not included.

Based on Tim Tiga's read Library audit and exact125 blob71f62193. ZIP text unavailable, so source-equivalent implementation was reverified against the frozen exact125 renderer; do not claim unseen patch bytes were used unchanged.

## Checks
-Current [49871868579](https://github.com/hadimulyautama/lajur/actions/runs/49871868579) SUCCESS: 636 selected tests/52 files, including sixteen gate combinations and preserved catalogue URLs.
-120 synthetic actual-presentation browser checks +42 unchanged compiled React checks at1366/360/390, light/dark. Added operational stage/link/current/tap/keyboard checks, report-nav absence, Laporan filtered→Utang→keyboard Back.
-Old tests requiring the duplicate tab updated to require absence in operations AND the original catalogue/report URL; asset-off/login/form protections remain asserted. No gate disabled.
-No full CI. Unchanged financial/tenant proofs reused; no new hosted transaction/QA fixture.
-Official browser login verifier516c0b07 and health/exact-assets verifier783d40b7 resolved VERIFIED; official follow-up returned “Verifier is verified”, preventing duplicate check. Hosted changed pages after login remain unverified because no authenticated browser is available. Synthetic Chromium is not physical Safari/iPhone evidence.

## Rollout
One nondestructive source-only patch685d1468-01b0-4c92-8f63-876aa588a30e changed web71b9403→de47b74. Applied once after exact inspection. Database deployment298feac5 and schema0076 unchanged. Application-only rollback to125 is compatible; no database restore needed/performed.

Four startup workers each scanned2eligible roles with2health updates,0selected/committed/failed/errors/conflicts/health_errors and no timeout. Metadata scan cost~3.6s is not a latency-improvement claim. Scan proof is not due-posting proof. Normal heartbeat updates are not hosted QA transactions.

Owned CI HTTP/build containers ended; heavy83110 fixture, volume and image from performance run49866515564 were independently cleaned. Source fixtures/evidence retained. UI artifact17035460010 retained3days; source/runtime/manifest receipts retained privately here.

## Explicit unresolved boundaries
1. Jurnal Umum remains duplicated in sidebar. Host web.py denial is binding: no read/copy/edit retry, CSS/JS hiding or owner/tool diversion. Current tools have PR code reviews but no standalone non-executing native permission review; no claim this boundary is resolved. Jurnal Manual, aliases, report descriptors/access untouched.
2. Performance126 remains HOLD at8aa2210. [Result](../perf132/RESULT.md): paired25requests baseline/candidate both0/50 errors, p95 only1.71% lower and p50 2.03% worse;50candidate11/50 failures. No claim that timeout is fixed or this UI release improves latency.
