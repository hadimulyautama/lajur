# PERF137B final gate: HOLD — not released

PR128 headf72a411118b5f0c90419c703e1792f59338d4b68, producttree7fd29f4a237dc899ece99316881b39ee39a8cfaa.
Official reviewed source/QA operations completed; no independent GitHub approval fabricated.
Native component49953636915 passed12 new delta checks;18 prior cases reused on
unchanged branches. Original immutable76 manifest/SQL hashes preserved.
Component CPU−9.75%, median−7.59%, p95−12.97% does NOT prove end-to-end acceptance.

Final actual application49954081369/job153972848864, diagnosticcb3f0ec4e55cfa339d3b06f435d958b1b03ccf5e, completed with proof and cleanup.
83110 canonical synthetic journals/two companies; same4 protected ASGI routes;
same0.5CPU/500MB measured budget.192 measured reads, matched ABBA5/25.
825 runtime/backend/frontend/contract blobs exactly equal product.

5parallel,40observations pervariant:
errors0→0; p503504.611→3320.132ms(−5.26%);
p954900.587→5000.128ms(+2.03%); CPU15.378610→14.748416s(−4.10%).
Querycalls1396→1392; baseline4eligible misses,candidate0.

25parallel,56observations pervariant:
errors1→1; p5023742.314→22215.020ms(−6.43%);
p9524232.338→25910.596ms(+6.93%); CPU25.459086→25.221027s(−0.94%).
Same112metadatahits/224eligible stamps pervariant.
Candidate failure was Jurnal Umum fresh-principal TimeoutError in identity_pool118.lease line70.
Baseline failure was Book SUMMARY c89c2700... SQLSTATE57014.
Both HTTP200 shells were correctly classified incomplete; failures remain visible.
No claim that registry optimization fixes identity timeouts, CPU saturation or capacity.
Small perroute cohorts/phase jitter do not justify cherry-picking a winning median.

Peak499998720bytes, zeroOOM/OOMkill/lock waits; spills measured globally, not pervariant.
Virtual requests are not people or capacity guarantee; TLS/browser/million-row scales not tested.
Owned fixture container/volume removal and image-tag removal confirmed.
No hosted data/write/load, control/auth/pool/timeout/workflow/DDL/access/cost change or fullCI.
All Actions steps SUCCESS means diagnostic completed, NOT performance release gate passed.

Decision: HOLD. Do not merge, source-pin, stage, deploy, or relabel component/CI success
as application acceptance. Beta127 remains intended target/rollback, not new release.
Remaining effective hypothesis concerns identity lease queuing and shared CPU,
outside the explicitly reviewed137 query scope. Prior restricted auth/pool/admission
actions are not retried or rerouted. Prepare a new exact official scope before code.
