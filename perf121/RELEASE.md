# Sidebar #121 release
Status: RELEASED
Product: 09d3f68c738b20e9c1d60e2c9f34fc54b5279d51; tree a8b46ecf4b8ef876a3a18d202b7c349811043d94
PR: https://github.com/hadimulyautama/lajur/pull/121
Railway: 2e57765a-91b8-4d43-833b-ef7b81e40807 SUCCESS, online one replica; source SHA matches.
Patch 98695b3d-77dc-4245-822f-832607538f9f applied once, no pending work. Database deployment 298feac5-9b95-44aa-b6f1-5d906c089365 and schema76 unchanged.
Health HTTP200 2026-12-16 12:16:10.378 UTC; four startup workers phase complete, scanned2/eligible2 each, timed_out=false, errors0. These are scan evidence, not a proof of all business obligations being posted.

## Scope
Only rebuild/app/sidebar.py changed. Desktop sidebar scroll remains usable with hidden scrollbar. Accessible right-edge separator supports pointer, keyboard, default reset, bounded width and local browser preference. Main content and mobile drawer retain their existing scrolling behavior. No API/polling/business/schema/auth changes.

## Targeted browser evidence
https://github.com/hadimulyautama/lajur/actions/runs/49792799633
Job153404428160: six Chromium cases passed; desktop1366/1024, phone390, long menu scroll, drag/reload/keyboard, main minimum width, denied localStorage still functional.
Screenshots visually inspected:
1366 SHA256 7ac03ae17eff3285089ca79f5341efcb6b9044426fb42b37a0766723989cf086
1024 SHA256 3d7fab3b6c6dc5619c4090584ac715808168a9c0967a479ace34aed07eed0738
390 SHA256 a31d65294eddd1ce93f6ee905dff55899c9fd1c526f7f6fadb02313d6532c9e8
This uses the actual component CSS/JS in a synthetic local-file shell, not an authenticated hosted browser. The synthetic Menu button intentionally has no original production-header class; it is not evidence of a new desktop product button. Existing header code did not change.
Required selected checks run49792870232 passed (targeted tests153404670823; sales UI153404670660, browser steps skipped for unrelated path). No full CI. Diagnostic source52f3f96, component blob6aa4072bf2ff2ab3f03c905d7d9d3f3dfb18539b matches product.
Owned browser temp files/environment removed. Production business data never used for testing.

## Rollback and limits
Application source rollback to #120 8b58e8ec09ecfc8017968732e38a42d999f64e39; no DB restoration/migration needed. Local preference is inert with the old component.
Hosted post-login visual check and Safari/WebKit were not performed. Runtime logs include successful real GETs, not an invented browser smoke.

## Follow-up
Personal-session30days is separate PR122 and native QA, then user-requested large-data/concurrent-user audit. No high-scale performance result is claimed here.
