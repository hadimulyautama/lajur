# Centralize remaining report navigation — review142

User explicitly requested completion and release after being told the earlier automated review had rejected the web.py sidebar change. This narrow proposal resubmits that action through the same official GitHub tool/reviewer path. No CSS/JS hiding or alternative owner/transport is used. Source read of exact Beta129 was accepted; mutation still needs official review.

Base `1aa786df4a9736868bdf520b08010e4b92676171`, tree `14967bcfe3184fde6261a005e86f1f1b46a95a30`.

## Findings and resulting behavior
- NAV-JOURNAL: web._page hardcodes Jurnal Umum alongside Jurnal Manual under Pembukuan. Remove only the generic report anchor. Keep manual input/draft fallback and original journal handlers, filters, exports, permissions and catalog descriptor.
- NAV-STATE: sidebar still maps journal detail to now-removed standalone report destinations. Map the existing general report roots and journal detail to Laporan for active-menu presentation. Preserve manual edit/draft mapping; Kas & Bank remains operational.
- Previously completed: Penjualan's piutang shortcut, Biaya current/legacy report shortcuts, unfiltered Persediaan/Konversi report shortcuts, Buku Besar sidebar and Pembelian Utang stage are absent. Per-item/account drill-down, trace/deletion history and report-to-report scope clarification remain.
- Existing12 catalogue descriptors remain byte-identical in Python and React; catalogue native fallback, filter/category, report links, access and export behavior are unchanged.

## Audit reuse and delta
Compare the151-source-file inventory of116 (94server and57frontend) against exact129 Git tree.136 files are byte-identical;15 changed files were read again for navigation/report links. Also inspect new shared sidebar and ReportLocation; generated API type files do not form menu links. This is source coverage, not proof of151 browser screens. The legacy SQLite model in lajur/report_catalog.py is not the live rebuild catalogue and is not modified.

Only2 runtime presentation files change: one anchor deletion in web._page and active-menu mapping in sidebar.NAVIGATION_SCRIPT. All SQL, identities, roles, session, pool129, posting, reports, schema76, backend/Rust, frontend bundles, workflows and variables remain unchanged.

## Validation and release
Do not rerun financial/PG/load/compiled-React tests for unchanged code. Existing required targeted units and official synthetic browser presentation workflow may run when PR opens; full CI remains manual and is not requested. No new cosmetic test suite. Check exact diff, catalog/operational-menu preservation, installed independent reviewer, and required checks before merge. Hosted smoke must use deployment-scoped health/login and existing official verifier; protected login is not fabricated.

One application-only Beta rollout after review. Database unchanged; previous129 web commit is schema-compatible rollback. No hosted test writes, no new services/access/billing, no data migration or restore.
