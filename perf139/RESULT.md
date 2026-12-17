# PERF139 verified FIFO slice — release candidate129
Base live127 de47b740961d0a3d24329bf6a5f2ce073f7ec408; exact product
197c91804711d40a8eb1d94101b5c5e41fd8ad2a/tree14967bcfe3184fde6261a005e86f1f1b46a95a30.
Only runtime identity_pool118.py changes; runtime SHA256f65be09ea2dc5b47960f428cf2c242145c173851785aa993f0b87b88b57d384a.
No128 registry/126Book/136General/admission variant. Schema76/ACL/config unchanged.

Mechanism: later borrowers cannot take an available identity connection ahead of
the oldest registered waiter. Oldest-only Event wakeup, lock-protected clear/wait,
deadline/cancel ticket removal and reservation cleanup. Preserve2physical/3second
wait/60second lifetime/15second idle/keyCA binding/ping/autocommit/fresh guarded
session/company/LOGIN/expiry reads/fork behavior. No authentication result cache.
New explicit user scope and native tool reviews accepted; installed official
Codex reviewer gave+1/no suggestions on exact197c at02:43:51UTC (reaction757734435).

Exact targeted49959340047 SUCCESS:8new FIFO/cleanup/fresh-facade cases, mandatory
selector checks; no unchanged business/UI/Book/registry suite repeated or fullCI.
Actual application49961192479/job153996611546 SUCCESS on diagnostic
f2dbe0968b91a18718f21336ab37445cd536b48b.824 runtime/backend/frontend/contract
blobs match product. Owned PG18.7/socket/network-none/schema76,83110 canonical
journals/two companies;2CPUseed then.5CPU/500MB reads. Same4protected actual ASGI
routes and ABBA at5/25. Bothlabels use fresh isolated phase process with genuine
exact baseline127 or current module BEFORE normal caller imports.

192 measured reads plus64 warmups all complete; baseline AND candidate each0
errors in96 measured reads. No timeout was reproduced in THIS matched comparison;
do not claim all historical identity/Book timeouts eliminated. The deterministic
unit delayed-head case proves the anti-barging correction. All8 phase-end pool
states active0/idle0/waiters0, canonical seed debit=credit and tenant sentinels pass.
Owned container/volume and image tag removal verified, no runtime fixture left.

Observed paired aggregates (not production latency):
5parallel40perlabel: p502998.402→3378.891ms(+12.69%);
p954913.317→4395.122ms(−10.55%); sharedCPU13.805689→13.825820s(+0.15%,flat).
25parallel56perlabel: p5024054.660→22141.643ms(−7.95%);
p9524977.993→23938.201ms(−4.16%); sharedCPU26.040073→24.671964s(−5.25%).
All4route p95s improve at25. Perroute5 cohorts small; journal-first tail+1.73%,
overall median is slower at5, consistent with fairness spreading service.
Do not hide this tradeoff or claim a universal speedup.
Cache eligibility differed (5:28→23eligible misses;25:118→64), so do not attribute
all CPU/timing change directly to FIFO. Query counts5:1420→1415;25:2066→2014
are observations, not removed security checks or a promise of fewer queries.
Parallel requests are not people. App+PG+client share.5CPU unlike separate hosted
services. No public TLS/browser/million-row or production capacity guarantee.

Decision: GO for this narrow, review-clean fairness/lifetime correction: deterministic
mechanism and fresh guards verified; actual full-content reliability nonregressing,
tails improve with disclosed median/cache tradeoffs. Overall busy-capacity/performance
audit remains OPEN. No extra load/test repeat required for unchanged artifacts.
Normal private PR merge and one existing Beta WEB source pin only; no DB migration,
new permissions/resources, workflow, cost/quota or fullCI. App rollback127 on
unchanged76; never overwrite DB transactions. Runtime release still needs SUCCESS,
exact SHA/readback/HTTPS/health; not claimed by this pre-release record.
