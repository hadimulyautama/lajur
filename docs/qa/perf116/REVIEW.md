# Read-query and identity-connection delta after Beta115

Base: 897e7ea310cfed4241196f723a2d527414b32b37. Schema0076 unchanged.
Discovery run49715211111:64 SQL statements and8 physical connections on the opening-journal fixture, both companies. Diagnostic stack capture is not a latency benchmark.

Changes:
* Twenty exact public Boolean catalogue probes become one batch within the existing owned REPEATABLE READ/READ ONLY ReadSnapshot. No application function/registry, business row, role verdict, source hash or journal result is cached across requests. Existing hash projection, pinned checks, unknown-SQL pass-through and invalidation remain.
* Header company/email and eligible-company count share one SELECT with identical predicates.
* Four identity authorization reads within one synchronous private stream load step share a fresh identity connection, in autocommit. Each SELECT rechecks session expiry, human, company/membership and role; the existing final tenant binding and session comparison remain. PostgreSQL identity LOGIN/validuntil is checked on each reused statement.
* No connection crosses a stream yield, request or company role. Login/logout/writes use original direct connection path. No external pool/service/dependency or new permission. One identity lease may overlap one tenant connection during load; measure the tradeoff rather than claiming a lower peak.

Evidence:
Reuse115 native metadata/hash/drift run49710184838 and worker overlap/queue/cancellation run49711474971 only for unchanged source/config/scope. New native comparison and authorization negatives bind this delta to actual ASGI streamed entry points and PG18.7 on an isolated socket-only fixture with two tenants, .5CPU/500MB. No production latency or volume-scale claims.

Release/rollback:
Web app only. Database image/volume/schema/SQL/reader/Rust/React/workers unchanged. Roll back to known115 deployment1e3a6b80-756e-499a-b8ab-55977162a71c. Required targeted checks and exact runtime readback remain mandatory. Do not combine the separate report-navigation request. No full CI or operational transactions for QA.

## Native result (VERIFIED)
Run49717467638, job153152606199 on sourcebc0de4ef8a507a04a257f05b77a945bf002f4d50:24 native checks and5 new unit cases passed; owned container/volumes/image cleaned.
Two tenants,60 canonical manual journals each,20 displayed plus1 lookahead; ABBA with20 measured samples per variant/route:
- Jurnal Umum:62→42 queries,8→5 physical opens/closes. p95 ASGI1200.924→1192.633ms (0.69%); small difference is not a significant production latency claim.
- Pembelian Aset (empty list):58→43 queries,8→5 connections. p951209.095→1194.591ms (1.20%).
- Python max RSS92916KiB in both variants; CPU block2.609–2.613 versus2.521–2.538sec. No isolated PostgreSQL CPU/RAM measurement or scale claim.
Fresh expiry/logout/company switch/membership revocation/human deactivation/database identity NOLOGIN during load all withheld private content. Canonical fixture facts and System authority unchanged; all connections closed,0 idle transactions.

Only rendering fixtures are adjusted after that native receipt; all four product blobs stay exact. The temporary diagnostic workflow is retained privately in evidence/performance112-20261215 atff5653ca78aeda2314a055055976c1cf9be929c3, rather than shipped as a push-triggered release workflow. Existing required targeted-unit and sales-UI checks are unchanged and must pass on final candidate. The native harness remains in QA source; no passing benchmark is rerun for fixture-only changes.
