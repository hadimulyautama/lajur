# Performance119: ongoing comprehensive page/deep-detail audit

Live remains #118 `1be3841dfd593ca3749d64b344afa81ea44a1a2e`, schema0076. No #119 PR/deploy yet.
Current private candidate: `07152ba9ffd77028b00de2ca17925c2ffc64e333` on diag/perf119-fixes.
Owned native diagnostic branch diag/source120-owned-tls is a separate actual authorized QA profile, not release/autodeploy.

Implemented five read-only app deltas: rollback-only sales preview metadata reuse; two batched depreciation proof readers; same-snapshot asset document/form options; bounded bank selected-evidence reads. Writers, schemas, account rules and privileges unchanged.
33 targeted unit checks have passing receipts; only new harness syntax/source binding runs since then.

Native first: successful run49746697050/job153247933639, candidate bc642830..., exact source118 baseline on same owned .5CPU/500MB PG18.7.
153 successful baseline cases;31 require better input/fixture. Candidate27 successful cases/4 gaps;139 unchanged scopes retained.
Shipping edit one observation:274→67 SQL calls,6098.270→2116.878ms. These are not p95.
120 canonical manual-journal proof reads:240→2 SQL calls, exact header/leg equality in both tenants; other tenant sees0. Does not invent positive depreciation posting.
All canonical facts unchanged during reads. Owned container, volumes, ephemeral secrets and exact job image tags removed.

Next: source-bound native run for newly populated expense/prepaid/recurring/bank deep pages, actual bank POST preview50pairs, asset same-snapshot GET changes, and read-only grouped metadata EXPLAIN experiment. Prototype is QA-only, not product SQL. Do not add index/view without representative plan evidence.
Native first seven release-build/TLS prefix cases have279 unchanged source bindings and are explicitly reused, not rerun.
Do not claim comprehensive runtime completion while coverage gaps remain. Continue audit/optimization to a verified release, reuse exact passing proof, no fullCI/Beta test writes.
