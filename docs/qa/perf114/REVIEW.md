# PERF114-CAT01 — trigger metadata ordering
Status: IMPLEMENTED, native gate pending.
Base: Beta113 557df0b64f2bf86c77964eaf50509385a53952f9, schema0076.
Only product file: rebuild/app/catalogue_projection111.py QUERY.

Missing full plan captured by run49705977970 on unchanged113, same owned PG18.7,.5CPU/500MB: execution1331.568ms with per-node timing enabled. Trigger aggregate subplan32 loops31 and sums599.602ms inclusive; sort561.162ms inclusive. These instrumented plan numbers are diagnosis, not a public HTTP baseline.

Change: materialize one row_number ordered by original trigger v::text, then aggregate each identical scope's selected triggers ordered by that ordinal. Keep original JSON values, selected relationOID/FK union, role checks, source pins, all31 original hashes and fail-closed behavior. No cross-request cache, skipped validation, schema/index/grant/clock/timeout/resource/worker/writer/frontend/Rust change.

Delta gate: compare all31 hashes and pinned original SQL on both staff tenants and identity; rollback-only trigger-enabled and cross-schema FK drift; actual authenticated streamed Journal/Asset Purchase plus documented no-JS direct-invoice fallback HTTP, ABBA113→candidate on same dataset/config, page20+lookahead, same canonical ledger and two tenants, no leaked connection. Purchases use native seed cardinality, not large business volume; fallback is NOT the React Purchasing API. n20 tail maximum is descriptive. Keep all raw samples. No beta writes or full CI.

Reuse exact113 staggered worker13 proofs and unchanged frontend/Rust/financial/recovery proofs. The trigger projection is no longer used by workers. No unnecessary old suites. Successful result must show measured benefit before merge/release. Owned temporary container/volumes/image removed after evidence. Rollback web only to113 deployment32e61903-5b4a-456e-a004-b219a2c8dadc on unchanged76. Verify later worker polls after rollout, not first scan alone.
