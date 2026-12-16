# Lease135: separate queue waiting, connection use and CPU

Status: VERIFIED diagnostic observations. Performance acceptance: NOT PASSED. No product correction, merge or deploy.

## Exact scope
- Official existing single-job run49879854065/job153712219380 SUCCESS, source848df790ab513707d10a2e484051498166b6f344, treef531b345fadf5ef5ea538239e55947ffc797704e.
- All runtime blobs equal released Beta127 de47b740961d0a3d24329bf6a5f2ce073f7ec408. The126 arithmetic experiment was removed from the diagnostic runtime; source/runtime/auth/session controls were not changed.
- Workflow06556722baa48c3c70fdff8041fc3c31f93599ba, host28f9af17c9dc4735cae08e967b5e1c28739ffe24 unchanged; one existing factory, no full CI/new access/hosted data.
- The QA-only profiler observed unchanged lease/Condition methods without replacing them. Its tiny self-check passed lifecycle/wait/slot/readiness/profiler-restoration checks. It did not cache or change authorization.
- Owned PG18.7/schema76; same83110 canonical journals, two synthetic principals, four existing routes. Preparation used the unchanged canonical writer. Seed time680.572seconds is dataset construction, NOT application request latency.
- Existing exact business, SQL parity, UI and prior load evidence reused; no25ABBA/browser/full suite repetition. Only8 warm-up reads then ONE50-request instrumented burst.

## Measured separation
All values below are specific to this instrumented fixture, not production SLA or a before/after improvement claim.

| Metric | Result |
|---|---:|
| Requests |50|
| Complete content |39|
| Failed content |11|
| HTTP200 / no response |46 /4|
| Measured lease attempts |213|
| Successfully yielded / released |202 /202|
| Failed before reservation or query |11|
| Attempts that waited |106|
| Successful-request fresh identity leases |5 each|
| Total identity statements |401:202 fresh guards +199 reuse pings|
| Condition waiting, aggregate |134873.287ms|
| Acquisition time, aggregate |155925.749ms|
| Condition wait share of acquisition |86.50%|
| Wait per successful lease p95 |2098.370ms|
| Wait per failed lease p50 / max |3000.195 /3008.797ms|
| Reservation to counter release p50 / p95 |102.297 /797.370ms|
| Yielded-ready read use p50 / p95 |73.691 /397.997ms|
| Reservation before ready p50 / p95 |30.384 /389.486ms|
| Aggregate counter-held / ready-read / pre-ready |38835.233 /18989.663 /19201.363ms|
| Aggregate reuse ping wall time |17246.406ms|
| Fresh session / principal guard wall time |9772.218 /9201.920ms|
| Connection counter after final release |0|

401 identity statements are part of 1378 measured application statement calls. The successful requests used5 fresh guards and4–5 reuse pings each (9–10 identity statements), not5 newly opened physical connections. Current two-slot and3-second controls and all fresh LOGIN/expiry/tenant checks remain intact.

Eleven failures were all fresh-session pool timeouts in this run (5 journal_deep,2 journal_first,2 manual_first,2 ledger). Each failed lease had no reservation and issued no query; all measured wait intervals are about3seconds. This directly separates the immediate failures from a slow SQL statement within those failing leases. The earlier source-number57014 did NOT recur; do not call that separate problem fixed.

The202 successful leases each have reservation,ready,resume and release observations; no completed lease remained outstanding at the end. This run does not exhibit a persistent unreleased lease. It does not prove absence of every possible leak outside this scope.

## Queue order: concrete additional finding
For every timeout, later-entering lease attempts obtained a connection before the older waiter expired. Counts of such later successes per failed lease:69,69,56,44,38,32,29,29,30,26,25 (see exact intervals in timeline JSON). The unchanged code does not enforce FIFO: new callers may take an idle connection while an awakened older waiter is rescheduled. This demonstrates overtaking in this run. It does NOT establish that FIFO alone would meet all deadlines or remove the overall latency tail.

The observed ACTIVE counter briefly reached4, while simultaneous ready-connection reads reached at most2. This is not evidence of four physical identity connections: an idle connection may transfer before the returning caller performs its final ACTIVE decrement. Therefore reservation→counter-release intervals can overlap during handoff. Report ready-use and wait separately; do not treat this counter or global DB peaks as a physical-pool leak.

## CPU and interpretation limits
- Measured burst59.295seconds,29.578619CPU-seconds:0.498838CPU average,99.77% of the0.5CPU shared fixture quota.
- Throttled counter+70.319975seconds; scheduler counter, not an additive wall-time latency percentage. OOM and OOM-kill increments0, sampled lock waits0.
- Sampled global connection peak41,active9,idle-transaction39; those are whole-fixture counts, NOT identity pool counts. The identity reader remains autocommit. Maxima are not simultaneous sums.
- Profiler saw15,797,819 events. The measured body of13,446 relevant callbacks took30.749ms, but that EXCLUDES dispatch/filter overhead of the other events and other observer cost. Do not call total profiling overhead30ms or negligible.
- Content-ready p5052810.464ms,p9558980.985ms,max59285.529ms include instrumentation overhead and cannot be compared with the prior uninstrumented40-second burst as a product regression or optimization result.
- The original uninstrumented run already showed0.480CPU of0.5, so resource contention was not introduced solely as a conclusion from this profiler. Its exact contribution to each guard wait is still not measurable server CPU attribution.
- The sum of queue waiting is not total end-to-end latency. Some successful requests spend much longer outside identity leasing. Do not claim an identity fix will solve every slow endpoint.
- App,PG and load client share this fixture quota; separate hosted services are different.50 virtual requests are not50 real people. No production capacity claim.

## Formal next step; no scope expansion executed
Immediate cause is proven pool-availability timeout during a burst, with overtaking and slowed slot-held work under common resource pressure. There is no justified view/index fix for a Condition wait or SELECT1, and no evidence supporting larger limits, longer timeouts or cached authorization.

A narrow prospective performance review could assess fair lease acquisition in identity_pool118 while retaining2 physical connections, the3-second budget, fresh guards,TLS/rotation/revocation and error behavior. It would need explicit review of that source scope and a bounded delta test; it is NOT implemented or approved by this diagnostic result, and zero failures from fairness alone is not promised. Do not move this logic into web.py/admission or another owner/path to bypass a prior denial. An independent SQL-plan investigation can target non-auth CPU work, but no additional query change or run was started here.

This completes the authorized one-step diagnosis. PR126 remains HOLD/unmerged/undeployed. Beta127 and Jurnal Umum host boundary remain unchanged. No chat permission request, broad CI, quota change or new service.

## Cleanup
Both always cleanup steps SUCCESS. Host emitted PERF119_SCALE_FIXTURE_VOLUME_REMOVED after exact run-label checks and post-removal container assertion; run-specific image removal SUCCESS. Temporary owned fixture/container/volume/image removed; repository fixture definitions and unique proof retained.
