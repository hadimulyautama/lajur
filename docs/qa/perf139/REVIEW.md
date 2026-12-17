# PERF139 exact identity lease queue review

New direct user authorization,17Dec2026: “boleh”, answering specifically:
“Boleh saya ajukan review khusus perbaikan antrean koneksi identitas?
Ini cakupan baru karena area tersebut masih dibatasi keputusan reviewer sebelumnya.
Pengajuan tadi mencakup optimasi query registry.”
This is the newly authorized exact scope, submitted through the SAME official
GitHub tool reviewer. It is not a change of tool/owner/worktree to bypass a denial.

Baseline is LIVE127 de47b740961d0a3d24329bf6a5f2ce073f7ec408.
Only product file identity_pool118.py, original blob5c865ccfc65f4c412a97d79092009f6e83ca2ee8.
No128 registry/126Book/136General/scalar/admission/host candidate.
Fresh session/principal/LOGIN/expiry/company queries and all caller code unchanged.

Change: one FIFO ticket Event per borrower, with oldest-only reservation and
wakeups under existing condition lock. A signal cannot be lost between clear
and wait. Timeouts/cancellations remove tickets and wake the next. Reservation
cleanup is guarded even during acquisition. Borrowing follows registration
order, not necessarily order that request callers began config validation.
The existing key/endpoint/CA rotation,2physical connections,3second wait,
60second maximum lifetime,15second idle lifetime, health ping, autocommit,
bad connection eviction, fork fallback, close_idle and fresh reads remain.
No longer timeout, extra slots, cached authorization, global request admission,
web.py edit/read/copy, new grant/access/config/workflow/cost or hosted fixture.
No promise FIFO alone fixes shared CPU or separate Book SQLSTATE57014.

Delta QA: deterministic delayed-head anti-barging/one-slot FIFO; max physical2,
deadline/cancel cleanup; factory/ping/caller failure cleanup; unchanged retirement/
key checks on new queue; fresh facade executions. Then the existing approved
synthetic factory and matched83110-journal5/25 application comparison with
unchanged controls if review accepts. Reuse unchanged registry/UI/business
evidence. No full CI; no deploy until actual reliability/performance gate passes.
Keep source128 HOLD and preserve all earlier failed metrics.

## Exact native application QA scope submitted for review
Use existing scale124 workflow06556722 and host28f9af17 unchanged: private GHActions,
network-none/noports owned PG18.7/schema76,2CPU public-writer seed then0.5CPU/500MB
reads,720s seed/300s read stage, existing labels/physical guards/cleanup intact.
Keep83110 journals/2companies/same4actual protected ASGI routes/ABBA5and25.

Only capacity124.py and queue139.py select genuine source variants in isolated
Python subprocesses: baseline module is verbatim127 blob5c865..., candidate new
FIFO module imported normally; import happens BEFORE any app caller import.
No ready()/auth/session result mock, identity verdict cache or runtime source
rewrite. Existing synthetic connector seams/observers remain unchanged.
Use a code-only original pool file, not secrets/session receipts/database copy.
All new helper source hashes/limits pinned. Each phase fresh process for both
variants avoids altering loaded authorization methods or restricted host globals.
This changes test-process setup equally; absolute previous137 latencies are not
used as the before metric. No worker/full suites repeated.

Restore registry SQL/startup/installer renderer to LIVE127 and delete unused
held128 installer copy in this diagnostic tree; ONLY FIFO pool differs in product
runtime. No Book126/General136/scalar variants. Verify tree parity with product.
8new unit tests run once via exact targeted PR check, then reuse that result here.
One existing native job only if unit delta passes. Never deploy on workflow
SUCCESS alone; review errors/full-content/latency/CPU and keep failure visible.

## Initial native49959597237 stopped before seed
Unchanged image build/entry script syntax passed. First seed subprocess failed
within seconds without expected sanitized failure record; owned container/volume
and image cleanup verified. No data/acceptance proof claimed.
Production FIFO source and passed8unit tests unchanged.
Place pure QA helper definitions in capacity124.py so EXISTING mandatory workflow
AST check covers them before any fixture build. Remove unused helper module/imports.
Same native-scope/UID assertions remain first guarded actions; sanitizing try still
rethrows, no fail-open. Safe BOOT stage/mode only, no environment/secret values.
No workflow/runner/owner/network/resource/deadline/cleanup/control changes.

## Host error metadata only
Second run49960386369 also failed before BOOT despite passing syntax/image build.
No real large-fixture result. Cleanup confirmed. Raw stderr is intentionally
suppressed by the existing host; source/module/preflight causes cannot yet be
distinguished. Add ONLY sanitized command returncode/exception class/last5source
basenames+line/missing-module name to host run() failure handling. No stderr text,
credentials/env/SQL or connection args. Exception still rethrows unchanged.
This is an explicit new QA observability delta submitted to the same reviewer,
not a permission/control/runner workaround. Original factory operation order,
GitHub/private/branch/UID checks,720/300s deadlines,network/resource limits,
scope labels/ownership,cleanup and workflow are unchanged. Product/8unit proof unchanged.

## Verified pre-seed cause49960836145
Sanitized diagnostic proves SyntaxError in capacity124.py line99: repeated
identity_diagnostic_run keyword in metadata emit, introduced while composing QA.
ast.parse accepted it but Python compilation rejected it BEFORE main/seed.
Correct only the duplicate metadata key (unit_delta_run now references49959340047).
Add compile(...,'exec') without execution/bytecode as prefixture host preflight
after existing exact GH/branch/private checks. It catches duplicate keywords.
No production change or unit repeat; passed8 unit/runtime hash remain exact.
All previous failed attempts/cleanup retained; no data/load acceptance claimed.
