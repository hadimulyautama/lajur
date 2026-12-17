# Dashboard integration boundary
Base: #130 ac34b96153e8168e0cb57c0c4d8d7ed950608db5.
Frontend source: clean handoff libfile_fde3_f-5f4444378c708191aaa726ea3f44a531; eight source hashes checked.
No old mixed patch, web.py dashboard edit, login/session/company redirects, new financial API/query, SQL, schema, ACL or flags.
New GET-only /beranda presentation router uses existing company shell and report descriptor gates. Bootstrap and cash snapshot remain the sole financial read path; invoice values remain unavailable.
Settings overlay is separately authorized and not permission for Dashboard host changes.
Visible loading messages removed to honor standing user request; accessible busy status remains. This delta requires only affected component state tests; reuse model/entry proofs if unchanged.
HOLD: Dashboard global navigation has no authorized seam. No CSS/JS sidebar injection. This candidate is not ready for publish/release until official navigation scope and combined visual/build/cleanup are complete. Do not deploy partial package.

User renewed official review authorization for exactly one Beranda sidebar anchor after the prior HOLD. The new overlay inserts that anchor at the top of the existing nav with no header-root change, with no login/session/company-selection changes. Native acceptance and commit-bound code review are separate; remaining combined gates still apply.

The optional Beranda root-map change was rejected as outside the one-anchor scope and is omitted. The existing Settings header root remains as previously accepted. Dashboard owns its heading through frontend_header=True and does not need a root-map edit. No retry or alternate implementation of that header change.
