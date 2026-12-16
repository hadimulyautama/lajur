# Metadata decision119 — normal execution and temporary-file cost
Status: REJECTED_FROM_RELEASE. Product branch98005f162e07f64f9e69353ab2e890cacce9af2f restores catalogue_reads118.QUERY byte-for-byte to release118 and removes app/catalogue_grouped119.py.

The earlier EXPLAIN ANALYZE query-plan1687→506–510ms timing alone did not predict routine HTTP latency. Native49759532055 measured Jurnal Umum p95 782.274→792.386ms (20 observations/variant, ABBA10); it is not a demonstrated improvement. Other changes in that candidate improved shipping preview and asset GETs; their proof and exact limits remain separate.

The targeted SQL-only run49763981704 (job153305633064, dbd073eab148ae426b25e9b5c070080e4fdf6969) used normal execution plus EXPLAIN(ANALYZE,TIMING OFF,BUFFERS). Same ownedPG18.7,.5CPU/500MB, same RR/RO snapshot, prepare disabled equally, two principals,31 canonical hashes identical.
TIMING OFF baseline execution494.909/493.988ms; grouped493.880/500.764ms. Grouped plan reported17728 temp-read blocks and1983 temp-write blocks, versus0/0 for baseline. These are PostgreSQL temporary-buffer counters, not a measured physical-disk bill. Warm medians baseline482.200/484.033ms versus grouped491.201/493.955ms. TenantA baseline tail contained cold/backend variability; no false blanket performance claim is made.

Do not increase work_mem, CPU, disable guards or add an index merely to rescue this experiment. Existing118 query is retained. No view/materialized financial cache/DDL is introduced.

A separate early-prime hypothesis is private in d2db469d874526c3a9209d85694261e9377db666: the full successor selector may begin individual catalogue reads before its existing batch becomes eligible. Only a genuine owned RR/RO ReadSnapshot may prime unchanged current metadata, and every original pinned validator still runs. Writers/previews/workers/older scopes retain the original path. This hypothesis is NOT VERIFIED OR APPROVED FOR PRODUCT until its new unit, native HTTP/tenant/parity and resource probes pass. It is not the discarded grouped SQL.

Fixture setup failures in49763451054 (import before source binding),49765531473 (focused callback argument),49766558183 (new owned /qa119 directory not initialized) have no passing benchmark result. Their owned containers/volumes/image tags were removed. Fixes are limited to the owned diagnostic runner/image; no system configuration, Railway service or Beta data was changed.


Final disposition: early metadata priming was also rejected after49767992433 (bank109→110SQL, no latency benefit). Shipping ASGI signature preservation is QA-only. Final fix is a NEW RR/RO principal scope for bank response guard, preserving fresh module+session checks. catalogue_reads118.py and aset_gate62.py remain exactly118. Product8dcbc/merge4da76 contains eight existing read-path files only. Final native49769941665 proves46bankqueries and JSONtenantparity. No groupedmodule, no addedSQLindex/view, no primer in product.
