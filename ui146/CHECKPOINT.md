# Combined UI candidate checkpoint

Private candidate `e42ef1f7172cbf46915102bcec8c623368563469`; PR #131 branch is still `c60c6ec` and draft. Not released.

The user's renewed Settings route/navigation scope was submitted in the existing official GitHub review path: https://github.com/hadimulyautama/lajur/pull/131#issuecomment-7795659175. A review bound only to the old PR HEAD does not certify this private commit.

Settings uses existing membership/session/company checks. Dashboard uses only the clean eight-file frontend handoff plus a GET-only presentation router, existing report descriptor gates, and strict asset entry registration. The old mixed server patch and its login/company redirects were not read or applied. No Dashboard web.py edit was performed; the only retained host edit is the separately authorized Settings navigation overlay.

All eight clean frontend source hashes match. The loading-state presentation delta removes visible loading text without removing accessible busy state. Cash comes from the full existing report snapshot, invoice totals stay unavailable. No financial query/API/schema/ACL/writer changes.

Reuse 24 mobile + 12 desktop Journal checks, 70 required units, and Dashboard's unchanged 31 model + 6 entry tests when configuration/caller remain identical. Six affected component tests and eleven new ingress cases are prepared, not run. Python compilation is not runtime or database proof.

Hold for the Dashboard navigation seam, final commit-bound review, exact combined frontend/browser delta and job-owned cleanup. Do not publish to the old journal-only workflow or deploy a partial package. No paid job or Railway action was started this turn. No runtime fixture was created.
