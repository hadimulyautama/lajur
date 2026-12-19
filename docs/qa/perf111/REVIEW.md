# PERF111: current-schema metadata reads
Baseline: released #110 ee920125fa415c0d97dcd164acd1294c1148791e, schema 0076.
Owner: Tim Satu integrator. No Beta database/config changes in this candidate.

Finding P1: the request/worker exact-query allowlist stops at schema74 while
validators now delegate through75 and76. Repeated successor checks are executed
again in the same owned read-only snapshot. Health selects its contract before
wrapping metadata reads, duplicating the selection reads.

Delta: add exact75/76 query keys to the same request/cohort allowlist; wrap the
health selector in that same connection before retaining its selected wrapper.
All validators, SQL, expected catalogue hashes, source pins, RLS, RBAC, journals,
business writers, TLS configuration and transaction/cancellation boundaries stay.
No result survives a request/cohort. Unknown SQL and kwargs still pass through.
No permission/index/schema/Rust/frontend/worker dispatch changes.

Before release: one scoped, private GitHub-hosted job compares released110 and
candidate ABBA on the identical PG18.7 schema76, two synthetic tenants, .5CPU and
500MB. Genuine journal GET handlers/session authentication/RLS execute through a
documented fixture-only socket connection seam. ASGI timings are not public TLS
or browser latency. Current-schema metadata drift, complete page equivalence,
tenant isolation, balanced canonical seed and facts/connection cleanup are checked.
Only five new allowlist/lifetime delta tests run; unchanged business/Rust/browser
and recovery proofs remain from #110. New workflow has one guarded job, only
diag/perf111-catalogue push; no deploy or full CI. Existing workflows untouched.
No prior forbidden environment/transport/ownership methods reused.

Scope limits: sample n20/route/variant has p99 equal to maximum. This is not the
100k/1m/10m or 100-user capacity proof, nor whole-audit completion. No production
benchmark or data-copy. Thresholds200/250ms are engineering goals per Ahmad,
not permission to remove validations or an absolute hold after measured limits.

Rollback: web-only back to exact ee920125 on unchanged schema76, preserving the
#110 asset readers and all journal facts. No DB migration, reverse migration,
volume/secret/flag/resource/topology change. Reconcile current deployment/SHA
before any eventual rollout. Publish only after actual delta metrics and checks.

Measured on3ccf891/run49601501441: allowlist-only Journal p95 remains~2.3s (no material improvement); worker112→88queries,2.697→2.509s. Do not call this a page-speed fix.
Next delta factors only byte-for-byte known catalogue shapes in one current76 snapshot: per-object metadata computed once, then each original scope-specific PostgreSQL JSONB hash reconstructed and compared by the original validators. No cross-request/transaction cache. Unknown SQL remains original, older schemas stay original, partial projection fails closed. Original catalogue plans reused; new projection and every old hash require native equality plus independent function-cost/column drift checks. No schema, grant, index or business-writer change.
The legacy74 mock is repaired to explicitly answer that75/76 discovery probes are absent; it previously raised on an unchanged successor probe. Assertions and production validators stay unchanged.

Native delta caught a transcription error in column ACL projection (record alias instead of grantee OID); corrected to the exact original expression before release. Fixture cleanup verified. Targeted CI also exposed an existing System-seal double validation: system_catalogue selected via financial.installed then called the strict getter which validated again. Use presence only before that same strict getter; preserve partial/drift rejection and legacy fallback. Do not weaken the existing once-per-call assertion.

Exact54911d native run49606316888 passed20 checks and ABBA: Journal p95 2381.605→1393.243ms (manual),2303.280→1395.321ms (general);93→62queries; worker112→58queries and2696.385→1591.516ms max(n2). No connection leaks, journal/facts differences or tenant leakage. Projection31 scopes,1015.159ms execution. No 250ms claim. Cleanup and image removal verified. This is ASGI/socket, not hosted TLS.
Final delta: explicit LIMIT32 on source scope input, whose compiler already refuses more than32 scopes. It cannot discard any accepted input and constrains cardinality estimation. Compare old/unbounded control and bounded plan/JIT, recheck exact hashes and affected ASGI benchmark. Restore the old optional-allowlist ImportError fallback for isolated transport adapters: validators still run their original SQL without reuse; no ready verdict is fabricated. Required transport14 regression exercises this, along with current-schema positive/negative paths. Unchanged Rust/frontend/financial writer tests remain reused.
