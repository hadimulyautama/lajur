# Reports117 — centralized general report navigation

Base Beta116 exact69c4f0b96fdc16772047621981d6cc8d1cf15c4f. Separate patch from performance116.

Read-only source audit:94 server presentation/navigation files and57 production frontend TS/TSX files. This is source coverage, not151 browser-verified screens. Exact source hashes/lines retained privately under reports-centralization in evidence/performance112-20261215. No source fetch errors.
The12 existing catalogue descriptors and destination handlers/permissions/SQL/filter/export contracts remain unchanged. No report is removed or relocated to a new URL.

Findings and changes:
- SALES01: invoice header hardcoded Laporan→Umur Piutang, duplicating catalogue Piutang Pelanggan (/penjualan/piutang). Remove the generic report nav, retain operational stages and both invoice types. Report view does not render invoice tabs.
- COST01: Biaya list mixed Saldo Utang per Item with deletion/legacy history. Keep history; report remains /biaya/dokumen/laporan via Laporan. Detail retains the specific source-journal trail; generic report shortcut removed.
- COST02: legacy Biaya list linked a report as Laporan Utang Pemasok although the catalogue correctly scopes it as Saldo Biaya Terdahulu (/biaya-terutang/laporan). Remove duplicate generic link; report and its scope warning unchanged.
- STOCK01: generic Riwayat Mutasi tab opened Kartu Stok. Keep Stok/Transfer/Gudang/Profil/Saldo Awal navigation; Kartu Stok opens from Laporan. Preserve filtered per-item, warehouse/date, opening-balance and transfer trails. Remove only unfiltered Kartu Stok shortcut from conversion detail.
- NAV01: Buku Besar duplicated in sidebar and Laporan. Keep it in catalogue; preserve account-filtered ledger drill-down from Daftar Akun and Kas & Bank.
- REACT01: frontend catalogue whitelist omitted existing Neraca and Arus Kas, dropping server-advertised links after mounting. Add exactly /laporan/neraca and /laporan/arus-kas; server availability/role/mounted-route checks and URL safety rules unchanged.

Operational Kas & Bank, Jurnal Umum, dashboard/account/asset summaries, audit/deletion history, System health evidence and per-item/account drill-down remain. A label containing Laporan does not alone make it a financial report.

QA delta: authenticated catalogue HTTP fixture/filter/company recheck, sales and inventory navigation, stock history/role checks and the existing required targeted checks. Frontend only the report-catalogue Vitest file and typecheck/build. Required Chromium fixture checks navigate Laporan→Piutang→Kembali on desktop1366/phone390 in both themes. Native fallback browser fixture is distinct from compiled React/JSDOM proof. Reuse Beta116 financial, metadata, tenant and worker evidence for unchanged scope. No full CI or write fixture on Beta.

Release/rollback: web-only source pin to one reviewed merge. DB76/image/volume/credentials/role/schema untouched. Rollback known116 web deployment5c2eb902-ea50-4a44-bb40-8226776592e0. Preserve old report URLs and parameters. Hosted postlogin visual smoke requires an existing authorized session; do not fabricate it or request new access for this patch.
