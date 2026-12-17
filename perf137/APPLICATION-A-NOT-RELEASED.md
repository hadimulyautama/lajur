# PERF137A application comparison — not released
Product0178a0ec3f0bbbbbb879c95fb850ca4329844959; native integrity49950780867 passed18.
Application run49951634883/job153964705155 SUCCESS at diagnostic4d7eebd149b15227db44393e896d5334c86dcb14.
Factory PG18.7/schema76,83110 public-writer journals in2companies,0.5CPU/500MB
during reads, no network/hosted data. Canonical seed416.419s.192 measured actual ASGI reads.
825 runtime/backend/frontend/contracts Git blobs match product; not browser/TLS/Rust network proof.

5parallel: baseline40/candidate40, both0 errors; p954004.277→3591.293ms(−10.31%),
p502501.495→2518.754ms(+0.69%), CPU11.204504→11.169913s(−0.31%).
Identical1406 SQL calls and76 stamp hits/14 eligible misses pervariant.
Book perroute p95(10 observations each, effectively max)4004.277→4503.877ms worsened.

25parallel: baseline56/candidate56, errors1→0; p9517908.140→17094.713ms(−4.54%),
CPU18.347220→17.272529s(−5.86%), SQL1985→1952.
Baseline41 eligible stamp misses vs candidate0; scope-dependent cost asymmetry means
do not attribute the entire difference to early registry filtering.
The one baseline failure: Book DETAIL query5c03e2be... canceled57014; HTTP200 but
observed0/expected20, correctly marked failure. NOT an identity lease timeout.
Historical identity-starvation failure did not recur here; no identity fix proven.

Wholefixture peak499998720bytes, memory pressure but zeroOOM/OOMkill/lock waits.
Temporary spills measured globally, not attributed pervariant. Virtual reads are not people.
Owned container/volume removed; image tag removed, no active fixture left.
No fullCI, guards/timeouts/workflows/access/cost change or Beta transaction/load/deploy.

Decision: integrity verified and positive limited aggregate metrics, but resource
benefit not persuasive/uniform. Do not call capacity problem solved or releaseA.
B current PR128 f72a411118b5f0c90419c703e1792f59338d4b68 materializes repeated
pg_get_indexdef once inside the current statement; no cross-request caching.
Native B49953636915 inprogress. Reuse unchanged proofs and only test B index delta.
