# Identity wait analysis after Beta127 — read-only evidence134

Status: VERIFIED observations / causal lease decomposition BLOCKED by missing instrumentation. No product change, test execution, workflow change, fresh load, or deployment in this analysis.

## Exact evidence and scope
- Runtime Beta127: de47b740961d0a3d24329bf6a5f2ce073f7ec408, deployment f10e0d4f-ba0a-461c-96e3-4fd2af2a19f1. UI-only difference from125 is purchasing navigation.
- Existing owned PG18.7 diagnostic: run49866515564/job153665039009, diagnostic source215cd564dccacfa54dcfb361b223c432aa09e384; product candidate8aa2210d4aa3f9eeeb039561dcb59778bb577f7a (PR126 HOLD).
- Identity pool blob5c865ccfc65f4c412a97d79092009f6e83ca2ee8 and stream reader blob5ea176b295d5abe5975a05a106c7234e88080ee3 are unchanged between125 and127. Source-number resolver blobc763e807da1a6aaa95f79293c76d4c89467c8e43 read without mutation.
- native_pages observer blob43d21ae34ecf80ff6d2144576f2dd1846104e3f7. Existing83110-journal, two-tenant, same-resource proof reused. No additional fixture or job created; prior cleanup remains valid.

## Counts and timeline facts
At50 concurrent virtual requests on two synthetic principals:39 complete,11 failed content (22%). HTTP alone reported49 status200; one request had no response. Ten failures originated at identity_pool118.lease:6 fresh-session,4 fresh-principal. One distinct failure was source-number resolution SQLSTATE57014, query9a868ede4e135415e691e79f9b43e2a6c33369628a441aaf97b6becbab1aac31; its SQL and loader frames describe ONE failure, not two.

One fresh-session failure returned in3306.988ms,0 newly opened connections and0 statements for that request. The exact pool condition raises this error after its3-second queue deadline when no reusable lease/capacity is available. This directly demonstrates pool-availability waiting for that request, rather than a slow SQL statement issued by that same request. It does not identify what held the two slots, and does not prove PostgreSQL reached its global connection limit.

The other9 identity failures were observed after approximately35.6–36.1seconds total request time; these totals include earlier work and later fresh identity checks. They are NOT35-second measured lease waits. Five SUCCESSFUL requests did not emit their shell marker until30.10–30.89seconds; without lease/ASGI scheduling events, do not assign that interval to a particular pool.

There are no per-lease entry/acquire/return timestamps, no holder/waiter/ACTIVE time series, and no correlation from each identity query to its lease. The request JSON lines are emitted after asyncio.gather, so their UTC log timestamps are serialization times, NOT request completion times. A lease-level timeline cannot be reconstructed from this run.

## Separate measurements, not an additive waterfall
- Aggregate physical connect measurement includes opening a new owned socket connection and SET statement_timeout/commit. It does NOT time lease acquisition or reuse ping.
- SQL measurement wraps Connection.execute wall time. It includes client/server scheduling and transport, not just PostgreSQL execution CPU. It excludes fetch/render/other waits.
-50-request physical-connect median502.968ms, max2279.267ms. SQL wall-time median14052.237ms, max18707.476ms. End-to-end content-ready median36494.816ms,p9539571.820ms,max39978.948ms.
- Do not subtract these aggregate/overlapping measurements and label the remainder pool wait; that remainder can contain ASGI/thread scheduling, guard queries, fetch, rendering and other unmeasured work.
- Slow SQL samples are recorded ONLY when execute>100ms. Missing samples are not missing executions or zero duration.

## Lease-held query observations
Exact hashes are derived from current source literals plus unchanged LOGIN/expiry clause, checked with a standard SHA256 known vector.
- Reuse ping SELECT1 hash e004ebd5b5532a4b85984a62f8ad48a81aa3460c1ca07701f386135d72cdecf5:20 captured slow samples, max1301.397ms, slow-sample sum7241.105ms.
- Fresh session+LOGIN:5 captured slow samples,max199.698ms.
- Fresh principal+LOGIN:16 captured slow samples,max1610.525ms.
- Sequential controls had no identity ping/session/principal sample above100ms. This does NOT assert that they made no identity queries.
- Reuse ping runs inside an active lease, followed by one fresh allowlisted authorization SELECT. These captured slow operations consume slot-held wall time; waiting for a slot is not the only component. Their partial durations cannot establish total holder occupancy.
- SELECT1 reads no business table; adding a view/index cannot accelerate a table scan that is absent from that statement. No evidence yet justifies changing identity-table indexes or removing the ping/authorization check.

## Shared resource pressure
The50-request phase consumed19.204896CPU-seconds over39.987seconds:0.480278CPU average,96.06% of its0.5CPU quota. Throttled counter increased44.738596seconds; this is a scheduler counter, NOT44.7seconds of additional end-to-end latency or a wall-time percentage. The owned benchmark combines app,PG and client in the same resource group, unlike separate hosted services. Hence this proves pressure in the fixture, not production saturation.
Memory-max events increased1633; OOM and OOM-kill increments are both0. No observed lock waits in the existing whole-run sampler. Neither OOM nor a connection leak is proven.
Whole-run peaks42 connections/29active/40idle-in-transaction are maxima at potentially different instants. They are NOT identity-pool counts, simultaneous sums, or proof that identity leases stayed in a transaction; the identity reader is autocommit by design. The sampler retained only maxima in emitted results, so request-correlated pool occupancy/DB waits are unavailable.

## Causal conclusion and release decision
VERIFIED: identity pool availability timeout is the immediate failure site for10/11 failures; one early request fails before executing SQL. Slower slot-held operations and common CPU pressure coexist. No single causal split between queue delay, holder/query duration and scheduler delay is measurable from existing logs.
NOT VERIFIED: leaked leases, bad identity query plan, exact queue lengths/lease occupancy, OOM, production capacity, or that raising pool size/timeouts would fix content failure.
PR126 remains HOLD. It only rewrites Book SUMMARY arithmetic; its mixed1.71% p95 gain at25 does not establish a fix for this identity bottleneck, and its50-request failure remains. Do not merge/deploy it or change timeouts/access to make the gate pass.

## Formal next step and boundaries
No independent product correction is justified by these measurements yet. Admission/web.py and scalar-fingerprint changes remain excluded; do not retry them, move their logic, cache auth verdicts, bypass LOGIN/expiry, broaden access/pool, loosen timeout, or route around a denial.

The existing official PG18.7 diagnostic factory is the only already-proven synthetic execution route. Before another load run, a separately reviewed QA-only observer proposal can specify monotonic timestamps for lease request/acquire/return, ping/guard execution start/end, capacity/waiter samples, and a matching cgroup/PG wait sample. Do not change application behavior, credentials, guards, pool2/deadline3s, fixture resource limits, or workflow. Redact identity/session values and use request-local diagnostic IDs. This is a PROPOSAL, not approved instrumentation or an executed test. It must not indirectly execute a previously denied change.
There is no standalone non-executing platform permission-review API in the available tools; GitHub code review does not replace a native permission decision. If the observer cannot be approved in the existing diagnostic scope, hold mutative work and route that exact minimum scope to the official reviewer rather than asking Ahmad for another broad routine permission.
A separate read-only EXPLAIN of the source-number UNION could investigate the single57014 case on a permitted fixture; no plan for that exact union has been captured here and no blind index/view is proposed.
