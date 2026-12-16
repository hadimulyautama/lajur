# Read query and connection candidate118

Baseline: 927145f498f58c2645e2097fecde0388646ab49e (Beta117/schema76).
One complete next release. No changes to writers, posted journal truth, tenant
grants, business rules, System worker, Rust/React or operational data.

- Retain the original request-owned PostgreSQL hash projection. Rejected prototype
97173b3 timed out; revised text-transfer prototype dbe12d3 verified parity but
increased p95 694→788ms and RSS95,820→120,848KiB in run49735754009. Do not ship it.
- Batch only constant pinned registry reads after every scope matches successor76.
No application function is prefetched on drift or partial schemas.
- Short identity-only reader leases, released before tenant loading; pool: maximum2/process, finite3s acquisition, idle15s and
lifetime60s checked on borrow/return, TLS verify-full unchanged. Session, human,
membership, company, LOGIN and role expiry checked on fresh statements. Tenant,
System and write connections remain fresh. Idle leases close at process exit.
- Ordinary SQL projection rather than new stored balance views/materialized data.
- Inventory current indexes and compare representative order plan before proposing
DDL. A hypothetical temp-table result is not evidence to migrate the real ledger.
- Native PG18.7 .5CPU/500MB, ABBA comparable117/118 page20/lookahead1, two tenants,
physical connection/query counters, p50/p95/p99/max, CPU/RSS and fact equality.
Updated projection and pooling require delta parity/revocation tests; unchanged
worker/UI/business results reused from116/117. Full CI not authorized or run.

Rollback: previous117 image; schema76 unchanged in this candidate. A later index
migration requires its own exact compatibility/rollback proof before inclusion.
Synthetic runtime fixtures/images removed after evidence; repository harness kept.
Status: IMPLEMENTED, not verified or released.
