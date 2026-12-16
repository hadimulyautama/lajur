# Independent Utang navigation delta — #127 pending release

Base Beta#125 `71b940365d61776763bc762806493c626e94290d`; original UI blob71f6219397cb1c32173b543b4df45167e6f3064e. Tim Tiga audit at Library libfile_fde3_f-5e764ed12b00819197fc2c223958a5cb_97f143682cdc8191895645f28a6c24f3 read; ZIP text is unavailable. Implemented its documented source-equivalent contract and reverify rather than claim unseen byte-identical patch reuse.

Only runtime file `pembelian_navigasi67.py`: remove tuple Utang from operational LINKS, and nav('utang') returns empty. Report descriptor/URL stays /pembelian/utang; no report renderer, filters, data/query, RBAC, writer, schema, workflow, frontend or other navigation changes. Performance#126 remains HOLD and is not included.

[PR127](https://github.com/hadimulyautama/lajur/pull/127), source `646c1504ec458744694491b9ae3598808a577cfb`, one runtime UI file. Sixteen feature-gate combinations compare exact125 frozen renderer minus one Utang li; all operational destinations/labels/current semantics retained. Catalogue keeps its12descriptors and original debt/journal URLs.

First exact runtime-source browser job153681907078/run49871298120 SUCCESS:120 actual presentation cases +42 unchanged compiled React cases at1366/360/390, light/dark, including operational tabs, absence of debt report duplication, filtered Laporan→Utang→keyboard Back. Fixtures are synthetic presentation only, not DB/auth/financial/physical-iPhone evidence. Current tests-only correction updates legacy expectations that explicitly required the duplicated tab: now absence from operations plus presence of unchanged catalogue route. Access/form/asset-off conditions and gates remain asserted. Exact-current required job pending; no full CI.

## Jurnal Umum boundary remains unresolved
Sidebar Jurnal Umum points to the same /jurnal-umum report as the catalogue. Host web.py was previously rejected for copy/escalation; it is not reopened, copied, edited, hidden by DOM/CSS/JS, or moved to another tool/owner. Jurnal Manual/source routes/access remain unchanged.

Available tool metadata was checked once: GitHub PR code-review tools are available, but no independent non-executing platform permission-review API exists in the current toolset. A PR code review does not resolve native authorization. No rejected host mutation was submitted to elicit a review. The requirement is a narrow official non-executing review route for that host/presentation boundary, preserving Jurnal Manual and active report/sidebar context. Do not ask for another login or claim all report duplicates are fixed.

If current#127 gates pass, release independently through one normal merge and one existing Beta web source pin. Rollback is app-only to125; no migration or operational writes. Verify health/version, record hosted authenticated UI limitation if no existing session can be used.
