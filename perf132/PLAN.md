# SUMMARY132 — narrow performance hypothesis, NOT RELEASED

Date17 December2026 WIB. Live remains #125 `71b940365d61776763bc762806493c626e94290d`.

## Evidence and hypothesis

Previous matched25-read profile49845256684 recorded SQLSTATE57014 on Book SUMMARY_SQL `c89c2700b1619fa1619f7f385aeace0b6c56a2c8fd8d41774e31e5a07e86f513`. The failed scalar experiment is excluded and must not be retried. No admission/web.py proposal is applied or rerouted.

Read-only schema review confirms non-null debit/kredit bigint columns; existing index0032 covers tenant/account/debit/kredit. No index is proposed without a plan. SUMMARY currently performs numeric casts per input row. Hypothesis: use exact sum(bigint) results, then subtract opening debit and credit totals, preserving grouping, filters, zero behavior, counts and totals. PostgreSQL18 documents [sum(bigint) returning numeric and empty aggregates returning null](https://www.postgresql.org/docs/18/functions-aggregate.html); COALESCE behavior is preserved. [CTEs may be folded when referenced once](https://www.postgresql.org/docs/18/queries-with.html); no materialization assertion is made before the real plan.

## Scope

Private product draft [#126](https://github.com/hadimulyautama/lajur/pull/126) `8aa2210d4aa3f9eeeb039561dcb59778bb577f7a`, tree `5f39d16c19afdd3e101487d79132f19f7af53fa0`. Only one file, only SUMMARY_SQL expression; source outside that literal is identical. Diagnostic `215cd564dccacfa54dcfb361b223c432aa09e384`, tree `7119eeacd5e42b9b6b592bd01e9061553c64464e`, matches live125 runtime except the same Book blob `ded470342180747aed9a172cd342d15e2a0443e0`. No session, identity, RLS,3s SQL limit, DETAIL, writer, schema, cache, workflow or quota change.

## Official targeted runtime gate

[49866515564](https://github.com/hadimulyautama/lajur/actions/runs/49866515564), job153665039009, existing isolated private scale124 workflow. Static parse and pinned PG76 image build completed; canonical fixture/read step IN PROGRESS at checkpoint. This is not proof that preflight or benchmark passed. Logs are not yet published (GitHub BlobNotFound while the job is in progress); do not infer success or run a duplicate job.

Preflight uses real PG types, precision beyond signed64 using VALUES (not invalid ledger writes), and actual public-writer debit/credit opening/cutoff/zero/archive oracles for two tenants, rolled back. Then exact83110 canonical journals A63110/B20000, same0.5CPU/500MB combined app/PG read limit; matrix equality and serial EXPLAIN ANALYZE/BUFFERS before matched ABBA25 HTTP content-ready reads. Metadata is exact live125 in both variants, not the rejected scalar variant. No Beta/production workload or data used.

Existing host/seed/limits/cleanup and workflow are unchanged. Rebuilding the synthetic fixture is necessary because the prior job's fixture was already cleaned. No full CI.

## Reuse and gates

Reuse unchanged DETAIL parity/oracle/plan/pager/RR and UI125 proofs. Product targeted run49867131254 SUCCESS; no new UI suite execution. Native evidence remains pending.

Do not merge/deploy if native integrity or content-completeness gate fails. Reliability before p95. Record per-route faults/SQLSTATE, plans, p50/p95/p99/max, query/connection counts and resources. Use the same conditions for both variants.25 concurrent virtual requests with two principals are not25 distinct people;83,110 journals is not1M/10M. Serial query timing is not end-to-end browser/TLS latency. Preserve failed results, save evidence, verify job-owned fixture/volume/image cleanup.

Rollback, if eventually released, is app-only to #125 on unchanged schema76. No database restore. Any remaining blocker is to be reported concretely, not bypassed.
