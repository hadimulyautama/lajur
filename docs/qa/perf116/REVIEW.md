# Beta116 — read query/connection optimization

Base897e7ea310cfed4241196f723a2d527414b32b37, schema0076 unchanged.
Production source validated on9e23168d8c8c58f5bd4858271cd7da1986b51d79.

Changes:
- Twenty exact public Boolean catalogue probes batch within one owned RR/RO ReadSnapshot; validators still inspect their exact original rows. No application registry/writer is prefetched and no result crosses a request/transaction/tenant.
- Header company/email and eligible-company count share one SELECT, identical authorization predicates.
- One lazily acquired identity connection serves the non-yielding stream load step. Every pre/post session, expiry, human/company/membership/role query still executes, in autocommit; database identity LOGIN/validuntil also rechecked. No connection or ContextVar token crosses a stream yield.
- Tenant connections and login/logout/write paths remain separate and fresh. There is no cross-request pool. The identity read connection may overlap one tenant connection during load.

VERIFIED:
- Native PG18.7 run49717467638 onbc0de4e: public probe equivalence for tenantA/B/identity and partial-catalogue rejection. Reused by exact blob hashes; not rerun after the lazy-lease delta.
- Lazy-lease delta run49718597271, job153156387200 on9e23168:17 native checks and6 new unit cases passed. Fresh expiry/logout/company switch/membership revocation/human deactivation/identity NOLOGIN during load withholds private content. Complete page identities match both variants, canonical facts/System authority unchanged,0 leaked connections/idle transactions.
- Owned runtime fixtures, volumes and image tags removed in both runs.
- Existing115 metadata/hash/drift proof49710184838 and worker overlap/queue/cancellation49711474971 reused for unchanged scope. No worker, schema, financial writer, Rust/React or permission change.

Paired ABBA measurement for the final production blobs, two tenants with60 canonical manual journals each,20 displayed+1 lookahead,1 HTTP user,.5CPU/500MB:
|Route|SQL|Physical opens/closes|ASGI p50 ms|ASGI p95 ms|ASGI p99/max ms|
|---|---|---|---|---|---|
|Jurnal Umum|62→42|8→5|911.993→898.426|981.948→904.912|984.926→973.072|
|Pembelian Aset (empty)|58→43|8→5|906.141→895.761|978.338→910.311|981.794→978.626|

p95 reduction7.85%/6.95% in this profile. Python peak RSS93068KiB unchanged; CPU per block2.113–2.155→2.059–2.069sec. SQL execution timing does not independently prove lower PostgreSQL CPU. Prior run varied materially (p95~1200ms); do not generalize a narrow fixture to production. The250ms target remains unmet. These are ASGI TestClient+real socket-only PostgreSQL measurements, not public TLS or browser latency. No cold-database/100k/1m/10m/concurrency-scale claim; p99 atn20 is sample maximum.

Final rendering-fixture/negative-test corrections and docs do not change the four production blobs. Required targeted-unit/sales-UI checks remain unchanged. The temporary diagnostic workflow is retained privately with evidence rather than shipped as a release push workflow; the QA harness/definitions remain. No passing native benchmark rerun for fixture-only changes.

Release/rollback:
Web source pin only; database image/volume/schema/SQL untouched. Known115 image deployment1e3a6b80-756e-499a-b8ab-55977162a71c is the rollback. Exact merge tree, required checks, official staged diff, SUCCESS runtimeSHA/health/assets and worker follow-up must be verified. Separate report-navigation patch excluded. No full CI, hosted QA writes, new access or services.
