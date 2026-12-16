# Performance #124 — measured HOLD

Source 94e5d480c899a28f6f7b765c2e54af787c99576f; [run 49830443621](https://github.com/hadimulyautama/lajur/actions/runs/49830443621). All completed synthetic fixtures/volumes removed.

83110 public-writer journals, two tenants, combined application+PostgreSQL+ASGI 0.5 CPU/500MB. Native ASGI content-ready, not hosted/browser/TLS latency or production capacity. Exact #123 baseline vs candidate 0a173666; ABBA 40 samples each at concurrency 10, same route/tenant mix.

Warm expected content was correct, 0/40 held for each. Baseline p50 6183.899 ms / p95 10154.221 ms / max 11651.451 ms; candidate p50 8876.644 ms / p95 20880.465 ms / max 20915.553 ms. Final improvement assertion FAILED. Do not remove this result or claim completed performance. Cold baseline 2/10 Book SUMMARY_SQL statement timeouts; candidate 0/10. Sequential control and previous Book numeric/parity/plan proofs remain valid for their exact coverage, not a substitute for this failed burst gate.

The second candidate phase ran the identical catalogue_reads118.QUERY projection on all 20 requests (5.5–10.5 seconds each). OOM/kill counters remained zero; memory pressure events grew. The trigger of stamp invalidation/ineligibility is not yet proven. No causal code regression, autovacuum, OOM or production incident is inferred from this alone.

Next delta: privately test bounded synchronization of eligible metadata fills, with the unchanged role/snapshot/WAL/readonly validation and no business/auth/ready cache. It is not yet a product release or a native proof. If real stamps are ineligible this mechanism may not help; measure this explicitly.

No Beta writes, schema/index/permission changes, full CI or new access/cost. #123 08bf2e82 remains live. #124 remains draft HOLD.
