# All-page performance audit119

Live baseline118: 1be3841dfd593ca3749d64b344afa81ea44a1a2e, schema76.
User authorization: audit every page and deepest detail, fix expensive queries and
latency; views/indexes are permitted when justified. No full CI or operational
test writes. Existing valid proof is reused; synthetic runtime fixtures cleaned.

Baseline source census49742529529: 501 registered routes including283 non-API GET
routes (aliases, selectors and receipt routes are not separate screens), 329
Python modules,111 frontend and99 Rust sources,1088 static SQL call sites.
Source census is not runtime coverage. All registered routes remain in the matrix.

Confirmed delta candidates:
- Depreciation reconciliation and reversal: two client queries per journal entry;
batch the identical header/scalar audit/number proof and ordered journal legs,
retaining every per-entry invariant and tenant authorization.
- Sales/delivery preview: one owned RR/RW rollback-only connection supports share
locks/savepoints. Reuse only exact metadata reads while contiguous; never cache
business results. Clear around every unlisted operation/savepoint and permanently
disable reuse on transaction/session escape. Save still opens its normal fresh
writer transaction.
- Asset purchase details/forms: inspect duplicate snapshots before altering;
preserve404/redirect, source version and late authorization semantics.
- Representative database plans, search/filter/pagination, all list/detail/
descendant/API routes: profile through approved isolated factory with actual data.
Track source-only, empty, populated, invalid and blocked cases distinctly.
- Index/view choices require canonical workload plans and before/after evidence;
no inference from the rejected/temp-only118 probe to production DDL.

Status: PRIVATE_IN_PROGRESS. No claim of full runtime coverage or release.
No new access/services, stale balance caches, clock manipulation, data Beta, or
reuse of a failed/changed source proof. One release owner; no partial release.
