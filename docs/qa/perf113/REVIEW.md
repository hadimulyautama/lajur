# PERF113 worker statement-budget regression
Base cc901fe8/#112, schema76 unchanged.
Postrelease: first scans completed, next two rounds all four workers logged unavailable.
Database logs confirmed statement_timeout; #110 previous47-minute window had zero unavailable.
Four separate DB backends show later polls did not remain in one event-loop cohort.
One large31-scope projection that passed a single-cohort fixture exceeds4s when these polls overlap.

Fix: restore worker_metadata.py exactly to verified #110 blob116cae5ed07a22f91438372f8a5f7959f036edd5.
Keep current75/76 exact-query reuse allowlist and full validators. Each individual worker SQL
is again small. No increased timeout, changed budget/dispatch/period/role, skipped validation,
DB migration/grant/index/flags/volume/resource change. The synchronous HTTP/health projection
is unchanged, retaining its measured41% Journal improvement. The earlier1.61s worker claim
does not describe this safety correction and is superseded.

New QA only: actual PG18.7 owned socket-only fixture,.5CPU/500MB; three rounds of four
staggered real validators plus overlapping synchronous health, real4s SQL and20s round cap.
Verify four distinct worker connections/close, zero large worker projection queries,
fresh negative76 drift, canonical facts/authority unchanged and cleanup.
No due-picker/job posting. Existing #112 synchronous hashes/HTTP/role/negative-field proofs
and unchanged #110 AsyncCatalogue lifetime/cancellation code are reused. No full CI.

Operational recovery is web-only to known #110 image on unchanged schema76 while this
candidate is proved. Source-pin recovery metadata was ambiguous, so use the official
earlier-deployment build and verify its exact source/image. Do not claim runtime restored
until observed SUCCESS plus metadata/next polling evidence. Final release source must
match the tested commit and final branch HEAD; verify real later polls, not first scan alone.
