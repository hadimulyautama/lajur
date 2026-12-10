# Lot72 — independent runtime review plan

Status: **NOT RUN**. This document records a read-only review and proposed
targeted runtime oracles. The root-reported catalogue/parser rollback probe
`3db31586` is not evidence of posting, callbacks, concurrency, HTTP or browser QA.
No fixture was started, modified or reseeded for this review.

## Exact files reviewed

| File under `backend/migrations/` | SHA256 |
| --- | --- |
| `0072_physical_lots_hooks.sql` | `057380397861cce6931b1f24dce16406cfece15b7cd1b7d089321f05cb299432` |
| `0072_physical_lots_correction.sql` | `3a1b50c9c4964ba7eac1eece305c34a4a5010f40768d5be46844bfa9dbba0a6d` |
| `0072_physical_lots_documents.sql` | `50e4e83edfc396ccefa29139698e52723ad52d126c511bc64bb54e34abde16f7` |
| `0072_physical_lots_write.sql` | `23b6e208ecc127dfe0115dd032e716f7ad4dfa0f23ca544259f22ad6cbba24f1` |
| `0072_physical_lots_guards.sql` | `b5f50af256d3e86b1cb5588e6da40d64798f6423781238383e929def8290ad88` |

The prior P1 is closed **in static control flow**: the five-argument canonical33
snapshot calls `_jaga_pemilik_konversi_lot72` for both Ubah and Hapus, before
delegating to the private six-argument snapshot. An owned source requires the
same document, previous version, next revision, current actor/principal/OID,
current transaction timestamp and exact shared nonce receipt. Unowned legacy
sources retain the original path. Runtime rejection/rollback remains unproved.

The prior P2 now has four durable cancel receipts, one for each locked alias.
The existing shared request guard reads those exact keys. Its idempotent
cancel path returns before trying to recreate the family. Runtime proof must
show all four receipts and denial through a different public canonical entry.

No further P1 is confirmed by this static delta review. This is not a promotion
approval. Reader redirects, grants from the official installer, runtime seals,
HTTP commit-before-success and browser behaviour remain separate gates.

## Preconditions and small synthetic fixture

- One disposable PostgreSQL18 fixture with the exact composed candidate and
  existing authoritative native manifest/receipt. Resume successful steps by
  recorded IDs; do not replay a successful POST to reconstruct setup.
- Use the officially provisioned application principal/tenant and approved
  synthetic installer. Do not add ad-hoc GRANTs, run application writes as a
  private owner helper, or weaken a readiness check to execute a positive case.
- Two synthetic tenants, each with an admin; preserve a viewer/revoked-user
  negative case. Use only the identities already authorized by the fixture.
- Open dates determined in Asia/Jakarta; one closed-period negative case. No
  calendar-day substitution, production date assumption or shifted journal date.
- Dedicated case IDs, SKUs, warehouses, request families and receipt labels.
  For lock tests use two warehouses AND disjoint input/output SKUs, so shared
  warehouse/product locks cannot conceal the auxiliary/counter lock topology.
- For each valuation method use a tenant whose existing approved fixture policy
  has that method. Do not change a nonzero policy to obtain a convenient result.
- New post-install incoming lots: A5kg/book5000 minor and B5kg/book15000 minor.
  Selecting B2kg has operational6000 minor, book2000 under FIFO or4000 under
  AVERAGE. Make source/output inventory accounts differ if a nonzero journal
  count is asserted; a legitimate same-account conversion may have no journal.
- Create one owned document through72 and one unowned legacy conversion through
  native30. Prefer isolated fixture branches/case-specific products, so a later
  activity does not invalidate the source required by another test.

## Public entry points

Use application HTTP ingress when available, backed by these exact SQL entries:

| Purpose | Signature |
| --- | --- |
| New preview | `lajur.pratinjau_konversi_lot72(jsonb)` |
| New apply/update/delete/retry | `lajur.simpan_konversi_lot72(jsonb)` |
| Cancel uncertain command | `lajur.batalkan_permintaan_konversi_lot72(jsonb)` |
| Legacy preview | `lajur.snapshot_aksi_konversi33(uuid,uuid,text,jsonb)` |
| Legacy correction/deletion | `lajur.simpan_aksi_konversi33(uuid,uuid,uuid,text,text,jsonb)` |
| Legacy conversion | `lajur.simpan_konversi30(uuid,uuid,text,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb,jsonb,text)` |

All write attempts enter a fresh READ COMMITTED transaction. Separate role-bound
connections perform concurrent requests. Privileged **read-only oracle queries**
may measure private tables/locks and derive a correct canonical fingerprint for
a negative entry-point test; they must never become the application writer.
Private helpers and table writes must remain denied to application principals.

## Priority oracles

| ID | Action and risk | Required evidence |
| --- | --- | --- |
| R1 | Owned72 source, fresh legacy Ubah with real book change; repeat on a separate source for legacy Hapus. | Public preview denies with owner-route message. Public writer denies before posting even with a structurally valid/correct oracle fingerprint. No new canonical correction, replacement, aux rows, journal, source version, nonce or stock delta; original version remains active. A random invalid fingerprint alone is not sufficient evidence of the owner guard. |
| R2 | Valid new72 Ubah/Hapus on an owned source. Include lot-only change A→B with unchanged book arguments, then a separate operational-basis-only change. | Pending trusted sidecar/nonce satisfies the owner guard; one inverse plus permitted replacement, exact old allocation restoration, no duplicate source posting. Journal, book cost and period guards remain canonical. A replay returns the same result without another inverse, replacement, version or aux event. |
| R3 | Unowned native30 source, native33 Ubah/Hapus. | Existing public path still succeeds when its period/stock dependencies permit; no unintended72 document is manufactured. Deferred lot bridge uses the declared legacy physical policy without changing book method. |
| R4 | Cancel an unposted, syntactically valid72 command. Repeat the exact cancel; then retry apply. | Exactly four durable `conversion_lot72_cancel` receipts for master, create child, correction child and replacement child; identical actor/principal/original command/result identity. Exact repeat returns cancelled. Apply is rejected. No policy initialization, lot, canonical source or journal is created by cancellation. |
| R5 | After R4, attempt fresh public native30 with the retired create child key; native33 with correction/replacement child keys on independent valid unowned sources; another financial public path using the retired master. | Each is denied by the shared nonce family, not by an unrelated invalid input. Use new noncolliding document IDs and otherwise valid sources/fingerprints. Four tombstones stay unchanged and no attempted financial/stock writes commit. |
| R6 | Apply-versus-cancel race on the same command family, both arrival orders. | One terminal outcome: either successful apply with one immutable result or four cancel receipts with no posting. The loser reconciles/rejects; no partial family and no resurrection. Preserve exact command body/IDs on dropped-response recovery. |
| R7 | New72 correction creates inverse and replacement; explicit mirror is followed by deferred queue callbacks. Also test native33 deferred-only mirroring. | After the public call and after COMMIT, counts agree; callbacks do not add a second mirror. Queue is empty for that txid; no foreign txid/tenant rows are drained. Full canonical-versus-aux quantities agree for every touched pair, including both legs. Input/output costs, original journals and selected lot genealogy reconcile. |
| R8 | At a valid completed application-call boundary, force deferred constraints immediately, then commit. Exercise multiple queued rows whose later callbacks find an empty queue. | Same result as normal deferred COMMIT, with no missing source items, false ownership failure, duplicate mirror or repeated allocation. Do not force constraints halfway through header/item construction and call that an application regression. |
| R9 | Explicitly fail the disposable test transaction after the public writer returns but before COMMIT. | Canonical sources, journal, shared nonce, sidecar, lazy activation and aux writes all roll back to the recorded pre-case state. No success is emitted to the HTTP user before commit. Do not corrupt canonical tables or disable guards to induce this failure. |
| R10 | TenantB/admin and viewer/revoked-user attempts on TenantA source/document/request IDs. | No cross-tenant disclosure, posting, cancellation or recovery. Correct existing permission/not-found behaviour; unchanged TenantA and TenantB controls. Direct private six-argument override, writer tail, mirror and queue execution remain denied. |

R1 and R4/R5 are highest priority because they prove the exact reviewed fixes.
R2/R7/R8 prove that the fixes did not block the intended same-transaction path.

## Controlled old/new lock-order schedules

Run two connections only; this is targeted concurrency QA, not a load benchmark.
Use existing client barriers and bounded observation, not long sleeps or user
process/tab changes. Record the actual overlap and wait graph.

1. ConnectionA runs unowned native30 on warehouseG1/SKU-set1 and holds its
   completed transaction briefly before COMMIT. ConnectionB starts new72 on
   warehouseG2/SKU-set2. Inspect `pg_blocking_pids`, `pg_locks` and request state
   read-only; B should wait consistently at the auxiliary company gate before
   obtaining the canonical counter row. Release A; B commits or reports a
   specifically justified stale preview that can be freshly re-previewed.
2. Reverse A/B roles. New72 holds its completed transaction; legacy native30
   starts on the other warehouse/SKU set. It must not hold a counter row that
   the owner of the auxiliary company lock needs in order to finish.
3. Repeat one schedule with native33 inverse+replacement against new72. Both
   callers acquire their canonical union lock sets first. Capture order of
   physical ordinals, complete callback drain and final parity.

Fail on `40P01`, unexplained timeout, partial queue drain or unproved overlap.
Table-level ROW EXCLUSIVE on `nomor_transfer_stok` is not evidence that the
counter row is held; distinguish relation locks, row/transaction waits and the
advisory gate. Restore/rollback and release test connections after every case.

## Receipt and stop conditions

Every result records composed source SHA, case ID, tenant/principal label,
exact public entry, canonical and sidecar/aux IDs, transaction outcome, counts,
quantity/value controls, SQLSTATE and a redacted wait graph where relevant.
Do not mark a catalogue/parser pass as a runtime pass. On failure stop the
affected promotion gate, keep the pre/post receipt, and do not retry an unclear
POST. No CI/full suite, hosted write, deployment, benchmark or fixture execution
is authorized by this plan document.
