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

## Exact compatibility delta after first build gate
Run49950409185 stopped before fixture creation: the optimized client guard also
changed renderer output and correctly failed the original immutable76 checksums.
Nothing was tested or installed. Cleanup passed; no data fixture existed.
Do NOT change Dockerfile pins, startup76, approved DDL or checksum checks.

Two additional product files are now submitted for official review:
- next110_registry76_installer.sql: verbatim original source127 registry query;
- next110_ap_bundle.py: for the exact already-sealed after.REGISTRY_SQL condition
only, substitute the byte-pinned original installer query during immutable76
rendering. Keep expected hash, parameters, all source76 conditions and all other
queries exactly unchanged. Verify both original manifest/SQL checksums through
the unchanged actual Docker build. Application startup uses optimized query.

Successor harness allowlist is exactly these4product+profile+thisdoc (6files);
all runtime/control files outside those remain equal to127. The initial failed
build is retained and not relabeled as pass. This compatibility correction is
necessary to keep the approved installer unchanged, not a change in DB policy.

## B exact index-expression delta
Application49951634883 completed192 measured reads on83110 synthetic journals,
both fixtures and image removed. Candidate0/96; baseline1/96 with Book DETAIL57014,
not an identity timeout. At5, p954004.277→3591.293ms, CPU flat−0.31%, Book tail
4004.277→4503.877ms. At25 p9517908.140→17094.713ms,CPU−5.86%, but baseline
had41 eligible cache misses vs candidate0; do NOT attribute this whole gain to SQL.
The A filter alone is not a persuasive uniform latency/CPU solution.

EXPLAIN shows index projection3140 sharedhits, and original SQL computes
pg_get_indexdef twice (JSON value and ORDER key). B materializes each selected
relation's index definitions once in this statement, then preserves the exact
JSON array field order and ORDER BY definition. No cross-request cache; fresh
catalog read and canonical expected digest remain unchanged. Fixed name scope
and all other metadata clauses unchanged. New SQL hasha04c6e0a0f9615561d63bf5a17e81b0d792933717e87a334c45191d5baa1246b.
Same4product files and6file native-contract boundary, no factory/workflow/control
changes. Reuse the18 prior native cases on unchanged branches; new delta checks
exercise positive full-digest equality and a new/renamed real controlled index
in rollback-only fixture transactions. New ABBA/plan/CPU pair is required because
the index computation changed. This is not a repeat of passed unchanged tests.
