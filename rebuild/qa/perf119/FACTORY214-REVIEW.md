# PROFILE214 — review only, not executable release proof

Current runtime binding: cadd16f42f113be3881f2ac7022847c59b96c3c6 (#140).

The active branch of this PR deliberately remains historical. DO NOT MERGE, ACTIVATE, OR RUN THIS PR. The new host guard requires that runtime as an ancestor and permits only its exact QA file allowlist. This review branch is expected to fail that guard; it cannot be treated as current source or used for a benchmark.

This proposal prepares current140-only diagnostics: retain canonical83110-journal seed/two companies, same four full-content cases, .5CPU/500MB/network-none socket fixture and owned cleanup. Drop the old127/FIFO substitution and old ABBA experiment. One new plain/observed phase at5 and25 is proposed to determine observer overhead and execution/fetch attribution, not a product A/B improvement claim. Missing lease wait/PID coverage stays UNAVAILABLE, notzero.

No product, host web.py, identity pool, auth/session, SQL, writer, roles, timeouts or schema is changed. Existing QA-only fixture seams are preserved; the new observer touches only the native_pages QA wrapper and pass-through ASGI observer. It never inspects private pool waiters/caller locals or adds an Event profiler.

Proof reused: observer14929+2; six new adapter contracts passed (five initial, one exact sentinel-fixture correction then isolated rerun). New capacity/host files compile only, never imported/run. No native measurement, database, CI job, budget change or deployment has occurred. Fixed-branch push triggers do not match review/perf213-public-factory; changed QA paths do not match PR workflow paths.

Reviewer focus: current-source binding, ASGI ContextVar propagation and exclusive wall accounting; fetch wrapper protocol parity; retaining content/error/tenant oracle; preserving all factory checks/limits/cleanup. The pure lease wait source remains unavailable without separately approved seam; do not route around protected auth/pool restrictions. Postgres CPU requires attested owned backend PID coverage and cannot be inferred by subtracting Python CPU from cgroup totals.

After review only: assemble the reviewed QA on exact current source via normal permitted route, recheck native approval and genuine factory policy, then one targeted measurement. If that route is unavailable, stop there with exact guard evidence. Do not activate historical141, revive held126/128/137B, run a hosted load, or claim capacity solved.
