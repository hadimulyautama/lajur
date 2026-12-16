# PERF125 matched comparison / release review

VERIFIED initial reliability slice, not overall capacity acceptance.

Product1166ee7e633e0cd5c1997750249e7650613895f3; diagnostic caf24a6151c78ae37e35379f39349aa81ac3c67c [run49815287873](https://github.com/hadimulyautama/lajur/actions/runs/49815287873) SUCCESS including cleanup. Runtime application, SQL, backend, Dockerfile and dependency blobs match product exactly; test fixture/header mock and diagnostic scripts differ only. Source branch#122 unchanged, schema0076.

Fixed83,110 public-posted journals, tenantA63,110/B20,000; same2principals, four routes, tenantA80%/B20%, .5CPU500MB combined app+PG+client. ABBA baseline/candidate/candidate/baseline,20requests eachphase at5concurrent;40pervariant. Baseline swaps only DETAIL_SQL to exact historical hash; no validation disabled.

## Results to complete data
Baseline errors6/40 (all6/10 ledger), candidate0/40 (ledger0/10); both candidate/baseline cold5bursts had0errors. Aggregate p50 4002.122→3991.386ms; p95 7297.141→6201.190ms (-15.019%); p99/max8012.139→6877.372ms. n40, exploratory not stable p99 or productionSLA. No250ms claim.
Ledger p50 6593.203→4497.091ms, p95/max8012.139→6877.372ms. Perroute table incomparison.json. Otherroute changes are shared-resource/noise, not code improvements.

Matched phase aggregate CPU18.823658→17.250080s; temp133157742→41549824bytes,22→8files. No OOM/oom_kill increments in read phases. Snapshot memory endpoints not equivalent peakRAM proof. Whole-run peakmemory499998720 includes cold phases/ramp and does not establish OOM. Physicalconnectcounts remain3–4 for successfulcandidate; querycounts31–41 unchanged by this SQL optimization.

14large two-tenant SQL parity checks pass sizes10/20/50/100, offsets/deep/beyondempty; reuse five independent oracle checks49812620373. Actual fullpage→parsed nextpage→carry and progressive detail GET passed ASGI synthetic. No realbrowser/TLS/hosted authenticated proof claimed; UI bytes and routes unchanged.

## Important remaining limits
At10concurrent exploratoryrequests,1/20held, p9511885.796ms; ramp stopped immediately,25/50/100NOTRUN. Its perrequest trace was not emitted by summary-only ramp, so newfailure cause/route is NOTyet proved; don't ascribe to OOM or ledger. Existingroot already proved ledger57014 at5. Nextdelta must emit ramp rows and compare same four-case mix1vs5/10; don't rerun root or passed correctness suites unnecessarily. No capacity/usercount claim. Dedicatedcandidate mixed1control notyetmeasured.

## Release decision for firstslice
Safe incremental release ofbook-query optimization per explicit parent mandate allowing independent verifiedslices. Does notclaim allperformance complete; retain10loadfailure asactivework. RequiredselectedCI49817037382 succeeds94units, no fullCI; no unresolvedPRreviewthreads. Normalmerge only, noadminbypass. App-only rollback#122, noDDL/datarestore. Sidebar/session source unchanged. Runtime readback still required afterrelease; not yetRELEASED.
