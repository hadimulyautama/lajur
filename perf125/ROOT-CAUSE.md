# PERF125: held content under five concurrent reads

Status: VERIFIED root cause; candidate IMPLEMENTED, NOT RELEASED. 2026-12-16.

Baseline product #122 dbcda8ede36e9d6091329b7be7a7d79f0c96097d; schema0076. Exact seed 83,110 public canonical journal postings: tenantA63,110, tenantB20,000. Read resources combined application+PostgreSQL+ASGI client .5CPU/500MB, unlike separate hosted services. No Beta writes, full CI, grants or schema changes.

## Root cause
Run [49811802398](https://github.com/hadimulyautama/lajur/actions/runs/49811802398), source eb2fed356a037f61cdbab121a34ff2e93c43361c. Three bounded rounds,20requests each,5concurrent, identical four-route mix:7/60 held content, all Expanded Buku Besar. HTTP200 shell precedes failed loader.

Every captured failure is QueryCanceled/SQLSTATE57014 for buku_besar.DETAIL_SQL (SHA256 d9e4358f0df4c3fe2c99899106e72ff2c139dd896d9ee44d49033210dfdb8fca), execution3.003–3.088s against unchanged3s statement_timeout. Loader frames details→ReadSnapshot.execute→psycopg. No fresh-session/principal failures in these7. No OOM diagnosis made; root run lacks read-phase memory.events (observer corrected for comparison). Query decorates and windows entire account history before selecting page.

Round p95 content-ready:10307.749/6598.915/6400.675ms, max10717.051/7284.628/7160.816ms; errors2/2/3. These are small exploratory samples, not production SLA/capacity.

## Candidate and independent correctness
PR [123](https://github.com/hadimulyautama/lajur/pull/123), exact1166ee7e633e0cd5c1997750249e7650613895f3. Runtime delta only DETAIL_SQL, candidate SHA256 d07bafbfb66ef9ceabd3316637d887fa7b8c2ff2b7e81d93cebf16bdcb4886a0. Select page first, retain full-period count and preceding carry from canonical snapshot, decorate/window selected rows.11-column contract, deterministic ordering, RLS and3s timeout unchanged. No summary cache, stale balance, index, migration, posting or permission change.

15book units+14two-tenant SQL parity checks passed before a QA-only wrong tuple-index oracle failure in run49812016377. Corrected QA8/9/10 columns; run [49812620373](https://github.com/hadimulyautama/lajur/actions/runs/49812620373) passed five independent public-writer balance/carry/cutoff cases. Opening100, debit86,credit12,12rows,closing174; page2 carry159 andbalances166/174. Constraints checked then ownedtransaction rollback.

Required targeted CI [49817037382](https://github.com/hadimulyautama/lajur/actions/runs/49817037382) SUCCESS on1166ee7:94selected units (15+24+26+9+5+6+9). Sales-browser paths correctly skipped, not browser proof. Initial CI failed only obsolete mockIdentity1-column versus existing3-column header, fixed fixture without altering app/assertions.

Frozen baseline book preserved exact historical b25fd3e4b2d6406f7d66e4d7f0bb3860164a5e89; manifest reclassified unchanged→original, no baseline weakening.

## Remaining measurement
Matched ABBA comparison source caf24a6151c78ae37e35379f39349aa81ac3c67c, run49815287873 still active at checkpoint. No merge/deploy until content completeness, measured improvement, source binding and official gates pass. Dedicated mixed1vs5 candidate control remains unmeasured; do not equate ledger-only warmup with mixed1. Reuse valid proofs, do not repeat root reproduction.

## Cleanup/limits/rollback
Root and small native owned fixtures cleaned. First serial setup run49808928772 hit seed deadline before HTTP and cleaned; not app failure. Parallel public-writer preparation retains exact counts.

App-only rollback to#122 with schema0076 unchanged; no restoring databases/history. Beta unchanged. No real browser/network/TLS/Rust report proof claimed by ASGI observation. Million/10million data and100distinct users not measured. Remaining readiness/report/deep-page work is separate.
