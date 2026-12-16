# Lajur115 — measured performance release
Status: RELEASED
Product: 897e7ea310cfed4241196f723a2d527414b32b37
PR: https://github.com/hadimulyautama/lajur/pull/115
Railway deployment: 1e3a6b80-756e-499a-b8ab-55977162a71c SUCCESS
Database: schema0076, deployment298feac5 unchanged.

The proven cost was repeatedly aggregating and serializing public catalogue metadata across31 overlapping validation scopes. Each original JSONB element now gets PostgreSQL-generated canonical text once per fresh RR/read-only snapshot; calibrated layout uses that text, while unrecognized layout uses the original JSONB construction. All original hashes, role/source/registry checks and tenant/period behavior remain. This does not move all validation to startup or cache a ready/permission verdict across requests.

Worker projections use the same proven kernel, a fresh layout check and a weak-reference queue per event loop. They run one at a time; unsupported layout retains the original small queries. Cancellation closes the real waiting connection and subsequent work resumes. No timeout increase, privilege change, writer, journal, scheduler date or schema change.

Evidence:
-49710184838:24 checks, original31 hashes for both staff tenants and identity, formatting fallback/empty/Unicode/drift, actual authenticated streamed routes and canonical ledger. Paired114→115 p95 Journal1188.661→978.488ms; Asset Purchase1191.481→970.962ms,20samples each. Asset list empty.
-49711474971:18 new async checks on final candidate. Synchronous symbols/QUERY/layout bound by AST and SHA rather than rerunning HTTP. Three4-worker+health rounds4.71–4.78s under20s; maximum statement1668.768ms under unchanged4s; peak worker projection1.16opened/16closed, no leaks, fallback/cancellation/drift/facts pass.
-Exact-head integration checks PASS; old unrelated UI/financial/Rust proofs reused; full CI NOT RUN.
-Owned synthetic containers/volumes/images cleaned after proof. Raw samples and manifest in this private evidence branch.
-Readback through03:49:39UTC: exact active SHA, health200, initial4scans complete and no subsequent worker/DB timeout/errors for more than5minutes. Quiet logs are not proof of per-poll heartbeat or posting.

Limits:250ms remains unmet;8connections and58–62queries/request remain in measured routes. Fixture timings exclude public network/browser/TLS and high-volume concurrency; n20 p99 is sample maximum. No independently sampled PG CPU/RAM reduction; no authenticated hosted visual smoke. No cache contract or security check was removed. Further connection/query work needs its own profiling/delta evidence.
