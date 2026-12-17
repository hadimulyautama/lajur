# PERF139 checkpoint — official identity-queue scope
User17Dec2026 explicitly approved review of the separate identity-queue correction
(“boleh” to the direct question). Same native tool reviewer accepted source/test
and QA scope; no prior host/admission/SQL/session restrictions are bypassed.

PR129 head197c91804711d40a8eb1d94101b5c5e41fd8ad2a, tree14967bcfe3184fde6261a005e86f1f1b46a95a30.
Only runtime identity_pool118.py differs from live127 de47b740961d0a3d24329bf6a5f2ce073f7ec408.
Old blob5c865ccfc65f4c412a97d79092009f6e83ca2ee8; new SHA256f65be09ea2dc5b47960f428cf2c242145c173851785aa993f0b87b88b57d384a.
FIFO waiter Events, oldest-only reservation/wakeup, no lost wakeup under existing
lock; timeout/cancel ticket removal and guarded reservation cleanup.
Physical2/wait3seconds/age60seconds/idle15seconds/keyCA binding/ping/autocommit/
fresh LOGIN/expiry/company SQL/fork behavior unchanged. No128 query or126/136 code.

Exact targeted49959340047 SUCCESS:8 new synthetic FIFO/cleanup/fresh-facade cases
plus mandatory selector checks. First run49958905183 had7pass/1incorrect test
oracle: real facade appends existingLOGIN/expiry guard. Corrected test to require
identical guarded SQL executions, not bareSESSION. Production code unchanged.
Unchanged registry/Book/UI/business proofs reused; no fullCI or native unit repeat.

Installed official Codex reviewer (resolved from past actual repo review receipt)
triggered once by marking129 ready. It gave +1 on129 at2026-12-17T02:43:51Z,
reaction757734435, with no suggestions. Head remained197c. This is automated
no-suggestions evidence, not a fabricated human APPROVED review.

Three native attempts stopped before any verified large-fixture receipt:
49959597237/153991301629,49960386369/153993916999,49960836145/153995412308.
All owned containers/volumes/image tags removed. Initial stderr was suppressed.
Safe error-category logging then proved SyntaxError capacity124.py99: duplicated
diagnostic metadata keyword. ASTparse accepted it; byte compilation rejected it.
Corrected metadata only; added nonexecuting compile preflight before fixture.
Consolidated pureQA helper in existing ASTchecked file. No workflow/time/limit/
UID/private/branch/owner/network/deadline/cleanup/control weakened. Product unchanged.

Current actual run49961192479/job153996611546 from diagnostic
f2dbe0968b91a18718f21336ab37445cd536b48b is IN PROGRESS, not acceptance.
Existing factory: owned socket-only PG18.7/schema76,83110canonical journals/2tenants,
2CPU seed/.5CPU500MB measured, same4protected routes, ABBA5/25.
824 runtime/backend/frontend/contract blobs match product. Each phase is a fresh
process for BOTHlabels; exact original127 pool imports under canonical module
before callers, candidate imports normally. All genuine guards/fresh checks intact.
No auth-result mock or restricted host method replacement. Existing authorized
synthetic connector/observers retained. Pool/state/leak assertions added.
No hosted tests, new access/cost/services, localMac, fullCI or deploy.
A readonly PythonAST attempt could not run because no executor was selected;
no execution/attachment/file mutation followed. Actual QA remains GitHub only.

Beta remains intended127, no staging/migration/deploy operation started.
128 stays DRAFT_HOLD. Do not infer identity timeout fix or capacity from units/
automated review; evaluate final actual complete-content/errors/perroute/CPU first.
