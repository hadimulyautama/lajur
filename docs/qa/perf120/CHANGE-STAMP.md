# Change-stamped canonical catalogue hashes
User-authorized follow-up to119 (4da76f26f287cc11c334dceb1fb74ee809a25a78). No DDL/migration/view/index, new grants, writer, financial cache or permission-policy change.

## Scope
The existing full startup/readiness checks remain authoritative. A cold principal/source/state performs them completely. Only successful64-hex metadata and pinned registry rows matching next110_startup.catalogue_checks may be reused. Every request still evaluates its validators, presence probes, live session/membership/role/company binding and business rules. No ready boolean, session, permission decision, financial result or business row is stored.

## Conservative change detection
Before reuse, the server reads database/session identity, postmaster/config generation, current snapshot, live WAL insertion point, readonly isolation, no assigned localXID, recovery/temp status, effective schemas and deparser settings. No active/prepared writer may hold an exclusive transactionID lock. A second live read confirms the stamp before a hit is used. Full-query output is published only when a second stamp still matches and all rows match the compiled expectations. These read-only PostgreSQL functions require no new privileges.

Any cluster write, schema/ACL/function change, commit/abort, restart, config/deparser change, different endpoint/role, unsuitable snapshot or60second age causes a miss. This is deliberately broader than schema-only invalidation: heavy write workloads may receive little cache benefit and must retain complete validation. Unsupported/malformed marker disables reuse; database failures fail closed. Readwrite/escaped/ended transactions are ineligible. There is no schema-version-only trust or time-only freshness assumption.

The cache stores at most16process-local entries, max128canonical hashes each. Forked processes never reuse parent entries. Returned strings/tuples are immutable; ordinary query rows always go to PostgreSQL. Current migration/readiness/seal and TLS paths are unchanged. Rollback119 simply performs the previous complete reads; no database restore is needed.

## Evidence and limits
New unit tests cover marker changes, writers, session/role/deparser isolation, malformed output, expiry, fork, capacity, publication/hit races and async behavior. Native proof uses the existing owned PG18.7 .5CPU/500MB factory, real current76 validators and two isolated principals. UI/financial/TLS controls whose source/config/scope remain unchanged reuse119evidence. Only new cache boundary and affected HTTP paths need new proof; no fullCI.

Existing baseline binding is preserved: projection111 is now an intentional original rather than an unchanged file; its frozen118/119 blob remains0e5bb487001d41f150a0f76258cba80013914724. Metadata QUERY and _query AST remain frozen. No workflow/required-check/policy is relaxed. Synthetic factories are removed after evidence. Hosted authenticated browser and large-scale/concurrent performance must not be claimed without observed proof.

Known mutable sales previews explicitly opt out of global reuse and its marker probes; their original request-local metadata cache, rollback and separate Save transaction remain unchanged. Readonly request and worker cache behavior is unchanged by this opt-out.
