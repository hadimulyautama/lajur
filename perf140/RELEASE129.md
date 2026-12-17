# Release #129 — RELEASED

The existing Lajur Beta web deployment is SUCCESS and Online on exact `1aa786df4a9736868bdf520b08010e4b92676171`, deployment `e86c0c4d-7eab-4d21-aa8a-6636e8ae9027`. One running replica; no pending or staged changes. This supersedes the earlier staged-not-active checkpoint without removing its history.

The runtime fix queues identity connection borrowers in FIFO order so later arrivals cannot bypass existing waiters. Physical connection limits, acquisition timeout, lifetime/idle limits, fresh session/company/LOGIN/expiry checks, SQL, permissions, schema76 and database data are unchanged.

## Verification
- Exact targeted run [49959340047](https://github.com/hadimulyautama/lajur/actions/runs/49959340047), installed independent Codex review, and native [49961192479](https://github.com/hadimulyautama/lajur/actions/runs/49961192479) reused; no duplicate QA or full CI.
- Railway deployment-scoped health requests return200 repeatedly.
- Railway public edge observed GET /login200 at03:38:00.928UTC (29ms, one public login request, not a benchmark).
- Four startup worker scans completed without timeout/errors: recurring, prepaid, recurring expenses, depreciation. Each selected/committed0. Scan evidence does not prove posting.
- Synthetic runtime fixtures were already cleaned and verified; no hosted transaction or load test performed.

## Limits
No protected after-login browser smoke or separate asset check is claimed. Direct web fetch was unavailable. Official health/login verifiers were attached, but their final verdict cannot be read because get-verifier is absent from the callable tool catalog; ACTIVE at creation is not VERIFIED.

The synthetic baseline and candidate both had0 measured failures in the final native comparison. This narrow fairness fix does not prove that every historical timeout is eliminated. Busy-load capacity/performance remains OPEN. See perf139/RESULT.md for before/after distributions and confounders.

## Recovery
Application-only rollback to `de47b740961d0a3d24329bf6a5f2ce073f7ec408` remains schema-compatible; no database restore or rollback was performed.

[PR129](https://github.com/hadimulyautama/lajur/pull/129)
