# Proposed next official review scope — TEXT ONLY, NOT AUTHORIZED/APPLIED

Observed on existing allowed application harness49954081369: candidate one fresh
principal identity lease timeout at25parallel despite registry component improvement.
Same live127 identity source blob 5c865ccfc65f4c412a97d79092009f6e83ca2ee8.
Prior135 measurement already documented later-arriving leases served before older
expiring waiters; no persistent served-lease leak found. This does not establish
that FIFO alone will fix every timeout or the separate Book SQLSTATE57014.

This is a review contract, NOT a code diff, role/access change or permission bypass.
No restricted auth/pool source was reopened/read/changed for this proposal.
Explicit new scope/reviewer authorization is required before implementation because
earlier identity/admission/host changes remain restricted. Current user authorization
was exercised for the137 registry SQL and its reviewed synthetic gates.

Potential narrow scope: examine fair acquisition ordering in identity_pool118 only.
Preserve all fresh-session/principal/tenant/revocation checks, connection limit2,
timeout3seconds, endpoint/config binding, process/ownership/lifetime validation,
release/exception/cancellation cleanup, Secure session behavior and all ACL/RLS.
No global admission/web.py, session decision caching, longer timeouts, extra slots,
new access, workflow/quota/config changes or resurrected scalar/126/136 query.
Read source only after official scope accepts that exact file and review purpose.

Acceptance contract if authorized:
- bounded deterministic waiter order and no stranded ticket after timeout/cancel;
- no leaked/double-issued lease; freshness and cross-tenant binding unchanged;
- reuse passed unchanged registry/UI/business proofs; test only acquisition delta;
- uninstrumented matched actual application benchmark from LIVE127, same83110
canonical synthetic rows/5and25/limits, explicit content+error+tail metrics;
- keep independent Book query cancellation visible; no promise FIFO fixes CPU/query work;
- one normal private PR/release only after real acceptance and native gates.
No executable prototype, job, hosted read/write or deployment is requested by this text.
