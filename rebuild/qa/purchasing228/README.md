# G1 native metadata delta — separate scope, not a release

Follows the successful immutable baseline143/schema76 capture in PR144 at49ea9a520152126a4d88fe16194dfccf8deafcd5 (run50594770595). The227 workflow/source/guard is unchanged and its passed evidence reused. This proposal has seven new files: one new workflow, three QA files, and the actual candidate SQL paths for company DP/AP metadata, three replay-first writer guard insertions, and the existing70 reader wrapper. Product SQL is not hidden in fixtures or made a new journal writer.

The new job uses the unchanged143 image built from an immutable git archive. Only after official synthetic seed + sealed75/76 installation does it compile the three explicitly hashed candidate SQL files under the existing owner. It does not register/seal/activate77 or change startup/readiness. Native source hashes are checked against independent227 output before insertion. No old native suite is rerun.

New evidence is limited to G1 pilot metadata: empty/default/invalid account, two-tenant isolation, exact metadata replay, read-only preview, stale mapping, shared/exclusive wait, concurrent update, zero journal changes and connection cleanup. It records current company-principal execution compatibility as a release limitation; it cannot claim role/startup/financial readiness from pilot-only checks.

All old controls remain: genuine GitHub-hosted/public repo, exact QA parent/head, unchanged baseline installer, no hosted DB/env, socket-only/no-network owned disposable PG18.7,0.5CPU/500MB, labelled exact cleanup. No clock change, Beta/production write, new role/grant to live systems, financial posting engine or deployment.

Existing targeted-units/sales-ui workflows may start because a candidate SQL file is under rebuild/migrations; their guards are retained. Sales presentation scope is false, so no browser/artifact upload is selected. New native workflow is one standard public ubuntu-24.04 job, no cache/artifact upload. Baseline PR environment setting was observed disabled. No full CI, budget increase or Railway activation.

A successful job is explicitly VERIFIED_G1_PILOT_METADATA_ONLY and release_ready:false.24 financial journeys, company-principal ACL/seal/startup, exact Order DTO, combined Beranda browser/HTTP, Returns one-click and compatible application recovery remain pending. The rest of product226 is still private. Do not merge/deploy this draft as a complete product or weaken any existing check.
