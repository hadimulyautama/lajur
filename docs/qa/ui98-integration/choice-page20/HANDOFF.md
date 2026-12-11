# UI98 legacy choice main-page20

Baseline `09810e1fc40c1db7f30c7dd3ff4d07751e53e523`, isolated worktree `lajur-ui98-choice-page20`. Integrator owns cherry-pick, combined checks and Beta release; this candidate was not pushed or deployed.

## Result and response contract

The old readers returned up to40 main results while `legacy/ports.pageFromPort` accepts20. They now query21 rows at offset `(page−1)×20`, return the first20, and derive `more` from the look-ahead row. The extra row is never rendered or used to consume a selected-choice slot. SQL filters, selected-record queries, tenant context, record eligibility and business writers remain unchanged.

`bounded=True` is used only by GET lookup callers. Its `items` contains the main20 at most. A retained selection outside that window is metadata: `selected_extra` is one object or null, and `selected_extras` carries all retained out-of-page choices when a helper accepts multiple selected values. The strict TypeScript bridge is unchanged and never receives21/40 candidates to trim. The native port still owns the selected value and cached metadata.

Default SSR mode keeps all allowed retained selections alongside the main window. Manufaktur retains its prior extra-first order; other forms retain their prior main-then-exact merge, including metadata replacement on identical IDs. Goods/formula unit, revision, price/tax and archived labels survive. The existing20-cost/40-selected limits are not expanded or narrowed. No form payload, posting, valuation or schema change.

## Scope

Read helpers: `saldo_awal.choices` (gudang/barang/ekuitas), `manufaktur.goods/accounts`, `konversi_produk.choices` (including formula and delegated choices), `penawaran_read.choices` (pelanggan/produk/ppn), `penjualan_barang.choices` (including gudang/account delegation), and `tagihan47_read.choices` (including multiple retained revenue accounts).

GET callers opt in: `saldo_awal_web.choices`, `transfer_web.choices`, `manufaktur_web.lookup`, `konversi_web.choices`, `penawaran_web.choices`, `pemesanan_web.choices`, `penjualan_barang_web.choices`, `tagihan47_web.choices`. SSR options, master forms and stock-card filters retain default behavior.

## Evidence

- New `test_choice_paging20.py`:9 test methods pass. They cover11 reader branches at20/21/40/41 rows, page2 offset, no overlap/missing main result20, retained selections in/out of page, multiple retained items, unit/revision/tax/account metadata, eight GET caller opt-ins and company-guard invocation.
- The actual unchanged `pageFromPort` and `ChoiceAccessChanged` class were compiled in isolation and fed candidate warehouse pages20/20/1. All41 main IDs are unique, all pages accepted, and the cached selected value remained unchanged. `STRICT-PORT-RESULT.json` records the TS source hash.
- `git diff --check` passed. No frontend/backend-Rust/contracts/migrations change. No database, browser, CI suite or hosted transaction was used. Synthetic runtime rows existed only in process memory; no DB/container cleanup was needed. The diagnostic baseline was not repeated.

Raw own recipes and additional receipt: `/workspace/scratch/5fd41163748f/output/lajur-release98/qa-choice-page20/`. Unit receipt is recorded from the successful targeted tool result; it is not a full-CI receipt. Early new-test syntax/query-matcher/alias-mock mistakes were corrected in the tests without changing business assertions.

## Remaining verification and rollback

This is helper/caller and unchanged frontend-port contract proof, not native PostgreSQL/RLS/eligibility or full browser acceptance. The relevant existing module suites were not rerun: `test_saldo_awal.py` (including the company-switch/revoked-reader tests), `test_transfer.py`, `test_manufaktur.py`, `test_konversi_produk.py`, `test_konversi_koreksi.py` (including main-unit40-row retention), `test_penawaran_form.py`, `test_pemesanan_form.py`, `test_penjualan_barang.py`, and `test_tagihan47_web.py`/`test_tagihan47_tampilan.py`. Reuse earlier results only where source/config/case still match; integrator decides the required combined delta after cherry-pick. No assertions in those suites were weakened.

Rollback is a code revert of this isolated commit. It requires no schema/data rollback and restores the former lookup behavior (including the diagnosed size mismatch). No database or operational transactions should be overwritten.
