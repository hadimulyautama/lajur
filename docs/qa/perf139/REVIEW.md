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
