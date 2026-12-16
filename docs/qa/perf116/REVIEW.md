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
