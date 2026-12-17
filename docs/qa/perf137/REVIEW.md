# PERF137 exact successor review request

User mandate, 17 December2026: “ajukan ke reviewer resmi, lalu kerjakan sampai lulus QA dan rilis. jangan ulang tes yang sudah lulus.”

Product base is released127 de47b740961d0a3d24329bf6a5f2ce073f7ec408.
Only next110_registry.sql and its matching next110_startup.py SQL byte pin change:
early pg_proc.proname (84names) and pg_class.relname (36names) predicates.
The final120 exact identities, all observed metadata fields, nested registries,
canonical expected registry digest, fresh checks, permissions and business behavior remain.
No scalar/result cache, auth/session/pool/admission/host/config/DDL/index/workflow change.

This is the concrete new native QA contract submitted through the official reviewer:
the existing single-job metadata76 factory, unchanged workflow, owner/network-none,
no ports,0.5CPU/500MB, generated fixture-only credentials, socket-only PG18.7,
schema75→76 official installer and existing A/B/identity roles. No new GRANT.
Scope is EXACTLY the four named files in the successor harness, from base127;
immutable old111 scope remains preserved in commit09b95c4 and is not claimed to cover137.
Frozen workflow/cache/projection/Jurnal blobs must match127; all other tree files
must equal127. No more permissive runner, alternate tool/identity or hosted data.
The workflow's legacy step labels mention110; BASE, exact pins and this review
define137, and no110 result is being represented as new evidence.

QA delta: startup and raw registry output parity for three existing roles;
rollback-only independent function/relation/marker drift rejection;
unrelated-object and overload exact-scope parity; canonical facts unchanged;
ABBA32 native query timings plus EXPLAIN ANALYZE and cgroup CPU; leak/cleanup.
Do not repeat unaffected business/browser tests. Component success alone is
not release acceptance: only proceed to authorized actual application delta
if speed/resource results support the hypothesis. Failure or regression holds release.
No full CI, no production fixtures or timeout/control changes.

Rollback is application-only to verified127 with schema76 unchanged.
Native authorization and independent code review remain separate gates.
No deployment in this diagnostic push. No auto-merge.
